/**
 * Splits the generated curriculum into one small eager index and many lazy
 * chunks, at build time, without changing anything under `content/`.
 *
 * Why this exists: `content/catalog/curriculum.json` is about 5.4 MB, and over
 * four fifths of it is lesson prose, exercises, exam questions and case
 * studies that no page needs before a learner opens a specific lesson. A plain
 * `import data from "@content/catalog/curriculum.json"` put all of it in the
 * entry chunk, so every first paint paid for all 471 lessons. The split keeps
 * the single JSON file as the only source of truth and derives the chunks from
 * it while bundling, so the chunks can never drift from the content.
 *
 * The modules this plugin serves:
 *   virtual:curriculum-index            every field a page can need before a
 *                                       lesson opens (titles, minutes, parts,
 *                                       exam metadata, course references)
 *   virtual:curriculum-chunks           maps a course id to a dynamic import
 *                                       of the two modules below, so Rollup
 *                                       emits one chunk per course
 *   virtual:curriculum-lessons/<id>     lesson bodies and exam questions
 *   virtual:curriculum-cases/<id>       case studies and the lesson-to-case map
 *   virtual:curriculum-search           the lowercased text the curriculum
 *                                       page searches
 *   virtual:curriculum-references       per-lesson reference lists, for the
 *                                       reference library, the one page that
 *                                       lists every course's sources at once
 */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import type { Plugin } from "vite";

const CURRICULUM_PATH = fileURLToPath(
  new URL("../../content/catalog/curriculum.json", import.meta.url),
);

const PREFIX = "virtual:curriculum-";

/** Lesson fields that are only read once a learner opens that lesson. */
const LESSON_BODY_FIELDS = [
  "objective",
  "content",
  "formula",
  "code",
  "expectedOutput",
  "exercise",
  "exercises",
  "terms",
  "reading",
  "references",
  "assignment",
  "realWorld",
] as const;

type Json = Record<string, unknown>;

const COURSE_TYPES = [
  "core",
  "foundation",
  "specialization",
  "workshop",
  "capstone",
  "reference",
  "on-ramp",
];
const CASE_KINDS = ["documented", "implementation", "illustrative"];
const CODE_LANGUAGES = [undefined, "python", "c"];

/**
 * The runtime used to validate these fields while building the catalog in the
 * browser. That work now happens here instead, so bad content fails the build
 * rather than the page.
 */
function validate(tracks: Json[]) {
  for (const track of tracks) {
    const id = String(track.id);
    if (
      track.course_type !== undefined &&
      !COURSE_TYPES.includes(String(track.course_type))
    )
      throw new Error(`Unsupported course type in ${id}: ${track.course_type}`);
    for (const item of track.caseStudies as Json[]) {
      if (!CASE_KINDS.includes(String(item.kind)))
        throw new Error(`Unsupported case kind in ${id}: ${item.kind}`);
    }
    for (const lesson of track.modules as Json[]) {
      if (!CODE_LANGUAGES.includes(lesson.codeLanguage as undefined | string))
        throw new Error(
          `Unsupported course language in ${id}: ${lesson.codeLanguage}`,
        );
    }
  }
}

function exerciseCount(lesson: Json) {
  const many = lesson.exercises as unknown[] | undefined;
  return many ? many.length : 1;
}

function buildIndex(tracks: Json[]) {
  return tracks.map((track) => {
    const { modules, exams, caseStudies, ...rest } = track as Json & {
      modules: Json[];
      exams: Json[];
      caseStudies: unknown;
    };
    void caseStudies;
    return {
      ...rest,
      modules: modules.map((lesson) => {
        const meta: Json = { exerciseCount: exerciseCount(lesson) };
        for (const [key, value] of Object.entries(lesson)) {
          if (!(LESSON_BODY_FIELDS as readonly string[]).includes(key))
            meta[key] = value;
        }
        return meta;
      }),
      exams: exams.map((exam) => {
        const { questions, ...examRest } = exam as Json & {
          questions: unknown[];
        };
        return { ...examRest, questionCount: questions.length };
      }),
    };
  });
}

function buildLessons(track: Json) {
  const lessons: Json = {};
  for (const lesson of track.modules as Json[]) {
    const body: Json = {};
    for (const field of LESSON_BODY_FIELDS) {
      if (field in lesson) body[field] = lesson[field];
    }
    lessons[String(lesson.id)] = body;
  }
  const exams: Json = {};
  for (const exam of track.exams as Json[])
    exams[String(exam.id)] = exam.questions as unknown[];
  return { lessons, exams };
}

function buildCases(track: Json) {
  const caseIds: Json = {};
  for (const lesson of track.modules as Json[]) {
    const realWorld = lesson.realWorld as Json | undefined;
    if (realWorld) caseIds[String(lesson.id)] = realWorld.caseId;
  }
  return { caseStudies: track.caseStudies, caseIds };
}

/**
 * The curriculum page matches a query against this text. It used to build the
 * same strings in the browser on every load, which cost both bytes and main
 * thread time; the strings are identical, so search results do not change.
 */
function buildSearch(tracks: Json[]) {
  const search: Record<string, string> = {};
  for (const track of tracks) {
    search[String(track.id)] = [
      track.title,
      track.description,
      track.readingGuide,
      ...(track.modules as Json[]).map(
        (lesson) => `${lesson.title} ${lesson.subtitle} ${lesson.content}`,
      ),
    ]
      .join(" ")
      .toLowerCase();
  }
  return search;
}

function buildReferences(tracks: Json[]) {
  const references: Json = {};
  for (const track of tracks) {
    for (const lesson of track.modules as Json[]) {
      if (lesson.references) references[String(lesson.id)] = lesson.references;
    }
  }
  return references;
}

function buildChunkMap(tracks: Json[]) {
  const entries = (kind: string) =>
    tracks
      .map(
        (track) =>
          `  ${JSON.stringify(track.id)}: () => import(${JSON.stringify(
            `${PREFIX}${kind}/${track.id}`,
          )}),`,
      )
      .join("\n");
  return `export const lessonChunks = {\n${entries("lessons")}\n};\nexport const caseChunks = {\n${entries("cases")}\n};\n`;
}

export default function curriculumSplit(): Plugin {
  let tracks: Json[] | undefined;
  const read = () => {
    if (!tracks) {
      tracks = JSON.parse(readFileSync(CURRICULUM_PATH, "utf8")) as Json[];
      validate(tracks);
    }
    return tracks;
  };
  const module = (value: unknown) => {
    const json = JSON.stringify(value);
    // A JavaScript engine parses a long string handed to JSON.parse faster
    // than the same data written as an object literal, and these modules are
    // hundreds of kilobytes. Vite does this for large `.json` imports; the
    // modules here are generated, so they have to do it themselves.
    return json.length > 10_000
      ? `export default /* @__PURE__ */ JSON.parse(${JSON.stringify(json)});\n`
      : `export default ${json};\n`;
  };
  return {
    name: "quanta:curriculum-split",
    resolveId(id) {
      if (id.startsWith(PREFIX)) return `\0${id}`;
      return null;
    },
    load(id) {
      if (!id.startsWith(`\0${PREFIX}`)) return null;
      // A content edit has to invalidate every derived module in dev.
      this.addWatchFile(CURRICULUM_PATH);
      const name = id.slice(`\0${PREFIX}`.length);
      const data = read();
      if (name === "index") return module(buildIndex(data));
      if (name === "search") return module(buildSearch(data));
      if (name === "references") return module(buildReferences(data));
      if (name === "chunks") return buildChunkMap(data);
      const [kind, trackId] = [
        name.slice(0, name.indexOf("/")),
        name.slice(name.indexOf("/") + 1),
      ];
      const track = data.find((item) => item.id === trackId);
      if (!track) throw new Error(`Unknown course in ${id}`);
      if (kind === "lessons") return module(buildLessons(track));
      if (kind === "cases") return module(buildCases(track));
      throw new Error(`Unknown curriculum module ${id}`);
    },
    handleHotUpdate({ file, server }) {
      if (file !== CURRICULUM_PATH) return;
      tracks = undefined;
      server.moduleGraph.invalidateAll();
      server.hot.send({ type: "full-reload" });
    },
  };
}
