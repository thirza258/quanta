/**
 * What the exercise pages compute from the API's answer: the filters in the
 * address, the counts beside them, the lesson behind each prerequisite, the
 * page behind each step, and the request each step sends.
 *
 * Kept apart from the pages so that it can be tested without a browser.
 */
import { breadcrumbsFor } from "@/app/layout/navigation";
import { findLesson, lessonTrack } from "@/features/learning/model/catalog";
import type {
  DatasetRequirement,
  ExerciseListing,
  ExerciseMode,
  ExerciseStep,
  ExerciseSummary,
  JsonObject,
  LabId,
  LabInfo,
} from "@/features/labs/model/types";

/** In the catalogue's order: the PRD's §5, §6, §7 and §8. */
export const LAB_IDS = [
  "market-simulator",
  "research-workbench",
  "risk-lab",
  "data-lab",
] as const satisfies readonly LabId[];

export const MODE_IDS = [
  "guided",
  "research",
  "challenge",
] as const satisfies readonly ExerciseMode[];

/**
 * Each lab's name in the navigation and the page where its work happens. The
 * research workbench's exercises run in the research registry (/research),
 * where its experiments, runs and studies are.
 */
export const LABS: Record<
  LabId,
  {
    label: string;
    path: string;
    /** The PRD's list of its exercises. */ section: string;
  }
> = {
  "market-simulator": {
    label: "Market Simulator",
    path: "/simulator/markets",
    section: "§5.4",
  },
  "research-workbench": {
    label: "Research Workbench",
    path: "/research",
    section: "§6.4",
  },
  "risk-lab": { label: "Risk Management Lab", path: "/risk", section: "§7.4" },
  "data-lab": {
    label: "Financial Data Lab",
    path: "/data-lab",
    section: "§8.4",
  },
};

/** PRD §16's names for the three operating modes. */
export const MODES: Record<ExerciseMode, string> = {
  guided: "Guided Lab",
  research: "Research Mode",
  challenge: "Challenge Mode",
};

export const EXERCISES_PATH = "/labs/exercises";

/** The exercise list, filtered to one lab when one is given. */
export function exercisesHref(lab?: LabId): string {
  return lab ? `${EXERCISES_PATH}?lab=${lab}` : EXERCISES_PATH;
}

export function isLab(value: unknown): value is LabId {
  return (LAB_IDS as readonly unknown[]).includes(value);
}

export function isMode(value: unknown): value is ExerciseMode {
  return (MODE_IDS as readonly unknown[]).includes(value);
}

export type ExerciseFilters = {
  lab: LabId | null;
  mode: ExerciseMode | null;
  /** As typed: the search box shows it back unchanged. */
  q: string;
};

/** The filters in the address; an unknown lab or mode means no filter. */
export function readFilters(params: URLSearchParams): ExerciseFilters {
  const lab = params.get("lab");
  const mode = params.get("mode");
  return {
    lab: isLab(lab) ? lab : null,
    mode: isMode(mode) ? mode : null,
    q: params.get("q") ?? "",
  };
}

function matches(
  exercise: ExerciseSummary,
  { lab, mode, q }: ExerciseFilters,
): boolean {
  const needle = q.trim().toLowerCase();
  return (
    (!lab || exercise.lab === lab) &&
    (!mode || exercise.mode === mode) &&
    (!needle || exercise.title.toLowerCase().includes(needle))
  );
}

/** The exercises the filters keep, in the catalogue's order. */
export function filterExercises<T extends ExerciseSummary>(
  exercises: T[],
  filters: ExerciseFilters,
): T[] {
  return exercises.filter((exercise) => matches(exercise, filters));
}

export type ExerciseCounts = {
  total: number;
  shown: number;
  /** What choosing each lab would show, with the mode and search kept. */
  byLab: Record<LabId, number>;
  allLabs: number;
  /** What choosing each mode would show, with the lab and search kept. */
  byMode: Record<ExerciseMode, number>;
  allModes: number;
};

export function countExercises(
  exercises: ExerciseSummary[],
  filters: ExerciseFilters,
): ExerciseCounts {
  const count = (next: ExerciseFilters) =>
    exercises.filter((exercise) => matches(exercise, next)).length;
  return {
    total: exercises.length,
    shown: count(filters),
    byLab: Object.fromEntries(
      LAB_IDS.map((lab) => [lab, count({ ...filters, lab })]),
    ) as Record<LabId, number>,
    allLabs: count({ ...filters, lab: null }),
    byMode: Object.fromEntries(
      MODE_IDS.map((mode) => [mode, count({ ...filters, mode })]),
    ) as Record<ExerciseMode, number>,
    allModes: count({ ...filters, mode: null }),
  };
}

export type LessonLink = {
  id: string;
  /** The lesson reader's page, or null when the catalogue has no such lesson. */
  path: string | null;
  title: string | null;
  course: string | null;
};

/** Each prerequisite with its title and course, from the catalogue the app loads. */
export function lessonLinks(ids: string[]): LessonLink[] {
  return ids.map((id) => {
    const lesson = findLesson(id);
    if (!lesson) return { id, path: null, title: null, course: null };
    return {
      id,
      path: `/learn/${id}`,
      title: lesson.title,
      course: lessonTrack(id)?.title ?? null,
    };
  });
}

export type PageLink = {
  /** The page as the exercise names it, parameters included. */
  pattern: string;
  /** Where the link goes: the page itself, or the nearest one that exists. */
  to: string;
  concrete: boolean;
  /** The page's name in the navigation, e.g. "Financial Data Lab · Quality". */
  label: string;
  /** What the learner picks on that page, e.g. "experiment", when not concrete. */
  placeholder: string | null;
};

/**
 * The link for a step's page. A page such as `/research/:experimentId` names
 * the learner's own object, which only the learner knows, so it links to the
 * page above it (`/research`), where that object is listed.
 */
export function resolvePage(page: string): PageLink {
  const segments = page.split("/").filter(Boolean);
  const at = segments.findIndex((segment) => segment.startsWith(":"));
  const concrete = at === -1;
  const to = `/${(concrete ? segments : segments.slice(0, at)).join("/")}`;
  const label = breadcrumbsFor(to)
    .slice(1)
    .map((crumb) => crumb.label)
    .join(" · ");
  const placeholder = concrete
    ? null
    : segments[at]
        .slice(1)
        .replace(/Id$/, "")
        .replace(/([a-z])([A-Z])/g, "$1 $2")
        .toLowerCase();
  return { pattern: page, to, concrete, label, placeholder };
}

/** `POST /api/v1/x` as its method and its path. */
export function splitEndpoint(endpoint: string): {
  method: string;
  path: string;
} {
  const match = /^([A-Z]+)\s+(\S+)$/.exec(endpoint.trim());
  return match
    ? { method: match[1], path: match[2] }
    : { method: "", path: endpoint.trim() };
}

/**
 * A query value as it reads in the docs: encoded where a character would break
 * the line, but with `{placeholder}`, commas and colons left as they are.
 */
function readable(value: unknown): string {
  return encodeURIComponent(String(value))
    .replace(/%7B/g, "{")
    .replace(/%7D/g, "}")
    .replace(/%2C/g, ",")
    .replace(/%3A/g, ":");
}

function queryText(query: JsonObject | null | undefined): string {
  if (!query) return "";
  const pairs = Object.entries(query).flatMap(([name, value]) =>
    (Array.isArray(value) ? value : [value]).map(
      (item) => `${readable(name)}=${readable(item)}`,
    ),
  );
  return pairs.length ? `?${pairs.join("&")}` : "";
}

/**
 * The request a step or a dataset sends, as text for a code block: the request
 * line with its query, then the body as JSON, or an uploaded file verbatim.
 */
export function requestText(
  request: Pick<ExerciseStep, "endpoint" | "body" | "query"> &
    Pick<Partial<DatasetRequirement>, "content">,
): string {
  if (!request.endpoint) return "";
  const line = `${request.endpoint.trim()}${queryText(request.query)}`;
  if (request.content) return `${line}\n\n${request.content.trimEnd()}`;
  if (request.body)
    return `${line}\n\n${JSON.stringify(request.body, null, 2)}`;
  return line;
}

/** The page of one exercise. */
export function exerciseHref(exerciseId: string): string {
  return `${EXERCISES_PATH}/${encodeURIComponent(exerciseId)}`;
}

/**
 * The exercises that name `lessonId` as a prerequisite: where a lesson page
 * sends the learner to practise it (PRD §16, modules attached to courses).
 * In the catalogue's order of labs, then by PRD item.
 */
export function exercisesForLesson(
  listing: Pick<ExerciseListing, "exercises">,
  lessonId: string,
): ExerciseSummary[] {
  return sortByLab(
    listing.exercises.filter((e) => e.prerequisites.includes(lessonId)),
  );
}

export type CourseLab = {
  lab: LabInfo;
  /** The lab lists the course among its related courses. */
  related: boolean;
  /** Its exercises that build on one of the course's lessons. */
  exercises: ExerciseSummary[];
};

/**
 * The labs a course attaches to: those that list it as a related course, and
 * those with an exercise built on one of its lessons. Each lab with the
 * exercises that use the course's lessons, in the catalogue's order of labs.
 */
export function labsForCourse(
  listing: Pick<ExerciseListing, "labs" | "exercises">,
  courseId: string,
  lessonIds: string[],
): CourseLab[] {
  const lessons = new Set(lessonIds);
  return LAB_IDS.flatMap((id) => {
    const lab = listing.labs.find((l) => l.id === id);
    if (!lab) return [];
    const related = lab.related_courses.includes(courseId);
    const exercises = sortByLab(
      listing.exercises.filter(
        (e) => e.lab === id && e.prerequisites.some((p) => lessons.has(p)),
      ),
    );
    return related || exercises.length ? [{ lab, related, exercises }] : [];
  });
}

function sortByLab<T extends ExerciseSummary>(exercises: T[]): T[] {
  const order = (lab: LabId) =>
    LAB_IDS.indexOf(lab as (typeof LAB_IDS)[number]);
  return [...exercises].sort(
    (a, b) =>
      order(a.lab) - order(b.lab) ||
      a.prd_item - b.prd_item ||
      MODE_IDS.indexOf(a.mode as (typeof MODE_IDS)[number]) -
        MODE_IDS.indexOf(b.mode as (typeof MODE_IDS)[number]) ||
      a.id.localeCompare(b.id),
  );
}
