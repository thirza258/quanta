import type { Exam, ExamMeta } from "@/features/assessments/model/types";
export type Exercise = {
  question: string;
  options: string[];
  answer: number;
  explanation: string;
};

export type CaseStudy = {
  id: string;
  title: string;
  kind: "documented" | "implementation" | "illustrative";
  setting: string;
  period: string;
  context: string;
  boundary: string;
  references: { title: string; url: string; scope: string }[];
};

export type RealWorldApplication = {
  caseId: string;
  connection: string;
  task: string;
  walkthrough: string;
};

/**
 * What every page can know about a lesson without downloading its text. This
 * is the half of a lesson that ships in the eager catalogue index.
 */
export type LessonMeta = {
  id: string;
  title: string;
  subtitle: string;
  minutes: number;
  codeLanguage?: "python" | "c";
  kind: string;
  part?: string;
  /**
   * How many practice questions the lesson holds. Progress is keyed by
   * question index, so course and curriculum pages can show and count
   * progress without loading the questions themselves.
   */
  exerciseCount: number;
};

/**
 * The part of a lesson that only the lesson itself needs. It is downloaded per
 * course, on demand, by `loadTrack` in `model/catalog-body`.
 */
export type LessonBody = {
  content: string;
  formula: string;
  exercise: Exercise;
  code: string;
  expectedOutput?: string;
  objective?: string;
  exercises?: Exercise[];
  terms?: { term: string; definition: string }[];
  reading?: string;
  references?: { title: string; url: string }[];
  assignment?: { prompt: string; solution: string };
  realWorld: RealWorldApplication;
};

export type Lesson = LessonMeta & LessonBody;

export type FunnelCta = {
  label: string;
  target_course_id?: string;
  target_url?: string;
  secondary_label?: string;
  secondary_target_course_id?: string;
  secondary_target_url?: string;
};

export type CourseCompletionCriteria = {
  lessons_pct: number;
  assessment_pass_pct: number;
};

export type CourseCertificateConfig = {
  enabled: boolean;
  template_id: string;
  verification_required: boolean;
};

/**
 * A course without its lesson texts, exam questions or case studies. Pages
 * that list, filter or link courses need nothing more, so this is what the
 * eager catalogue holds. `Track` below is the same course once its bodies
 * have been loaded; a `Track` is usable anywhere a `TrackMeta` is expected.
 */
export type TrackMeta = {
  id: string;
  number: number;
  title: string;
  description: string;
  source: string;
  level: string;
  icon: string;
  modules: LessonMeta[];
  exams: ExamMeta[];
  outcomes?: string[];
  prerequisites?: string;
  readingGuide?: string;
  studyType?: string;
  resources?: { title: string; url: string }[];
  references?: { title: string; url: string }[];
  parts?: { id: string; title: string; description: string }[];
  slug?: string;
  subtitle?: string;
  audience_tags?: string[];
  estimated_minutes?: number;
  estimated_hours?: number;
  lesson_count?: number;
  assessment_count?: number;
  completion_criteria?: CourseCompletionCriteria;
  certificate?: CourseCertificateConfig;
  funnel_cta?: FunnelCta;
  language?: string[];
  /** Canonical curriculum architecture metadata. IDs above remain stable. */
  stage?: string;
  stage_number?: number;
  stage_name?: string;
  sequence?: number;
  difficulty?: number;
  prerequisite_course_ids?: string[];
  prerequisite_any_of?: string[];
  recommended_course_ids?: string[];
  learning_outcomes?: string[];
  skills?: string[];
  focus_summary?: string;
  domain?: string;
  course_type?:
    | "core"
    | "foundation"
    | "specialization"
    | "workshop"
    | "capstone"
    | "reference"
    | "on-ramp";
  is_core?: boolean;
  is_specialization?: boolean;
  is_capstone?: boolean;
  /** Academic specialization (content/authoring/academic_tracks.py). */
  academic_track?: string;
  academic_track_number?: number;
  academic_track_title?: string;
  elective_in_tracks?: string[];
  career_paths?: string[];
};

/** A course with every lesson body, exam question and case study loaded. */
export type Track = Omit<TrackMeta, "modules" | "exams"> & {
  modules: Lesson[];
  exams: Exam[];
  caseStudies: CaseStudy[];
};
