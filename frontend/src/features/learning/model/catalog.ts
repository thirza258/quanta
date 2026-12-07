/**
 * The catalogue every page starts from: all 28 courses and all 471 lessons,
 * but only the fields a page needs before a learner opens one of them.
 *
 * The lesson texts, exam questions and case studies live in per-course chunks
 * that `model/catalog-body` downloads on demand. Importing the whole
 * `content/catalog/curriculum.json` here would put about 5.4 MB of lesson
 * prose in the entry bundle, which every first paint would wait for.
 * `catalog-full.ts` still reads that file whole, for the tests.
 */
import { createCatalog } from "@/features/learning/model/catalog-core";
import index from "virtual:curriculum-index";

const catalog = createCatalog(index);

export const { tracks, lessons, exams } = catalog;
export const { findLesson, lessonTrack, findExam, examTrack, trackLabel } =
  catalog;
