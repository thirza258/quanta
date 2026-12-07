import type { Exercise } from "@/features/learning/model/types";

export type ExamQuestion = Exercise & { id: string; lessonId: string };

/**
 * An exam without its questions. Course and overview pages announce and score
 * exams, which needs only the count, so the questions are downloaded with the
 * rest of a course's bodies when the exam room opens.
 */
export type ExamMeta = {
  id: string;
  title: string;
  kind: string;
  version: number;
  description: string;
  minutes: number;
  passingScore: number;
  moduleIds: string[];
  questionCount: number;
};

export type Exam = ExamMeta & { questions: ExamQuestion[] };

export type ExamDraft = {
  id: string;
  version: number;
  startedAt: string;
  answers: Record<string, number>;
};

export type ExamAttempt = ExamDraft & {
  examId: string;
  submittedAt: string;
  correctCount: number;
  total: number;
  score: number;
  passed: boolean;
  grading: "server" | "device";
};
