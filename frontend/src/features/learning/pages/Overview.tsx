import ExamCard from "@/features/assessments/components/ExamCard";
import { TrackArt } from "@/features/learning/components/TrackVisuals";
import {
  exams,
  findLesson,
  lessons,
  lessonTrack,
  trackLabel,
  tracks,
} from "@/features/learning/model/catalog";
import { examPassed } from "@/features/learning/model/progress";
import { useWorkspace } from "@/features/workspace/WorkspaceProvider";
import { useI18n } from "@/i8n/I18nProvider";
import { formatTrackLabel } from "@/i8n/translate";
import {
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  Check,
  ChevronRight,
  Clock3,
  FlaskConical,
  Play,
} from "lucide-react";
import { PageHeader, format } from "@/design-system";
import { Link } from "react-router-dom";
import WorkspaceSummary from "../components/WorkspaceSummary";
import TrackCard from "../components/TrackCard";
export default function Overview() {
  const { t } = useI18n();
  const { state, user } = useWorkspace(),
    next = lessons.find((l) => !state.completed.includes(l.id)) || lessons[0],
    last = findLesson(state.lastLesson) || next,
    track = lessonTrack(last.id)!,
    completed = lessons.filter((lesson) =>
      state.completed.includes(lesson.id),
    ).length,
    passedExams = exams.filter((exam) => examPassed(exam, state)).length,
    totalProgress = Math.round(
      ((completed + passedExams) / (lessons.length + exams.length)) * 100,
    ),
    pendingExams = exams.filter(
      (exam) =>
        state.examDrafts[exam.id] ||
        (!examPassed(exam, state) &&
          exam.moduleIds.every((id) => state.completed.includes(id))),
    ),
    hasStarted =
      state.lastLesson !== lessons[0].id ||
      state.runs > 0 ||
      completed > 0 ||
      Object.keys(state.drafts).length > 0 ||
      Object.keys(state.submissions).length > 0 ||
      Object.keys(state.examDrafts).length > 0 ||
      Object.keys(state.examAttempts).length > 0;
  return (
    <div className="page overview-page">
      <PageHeader
        eyebrow={
          <>
            <span className="green-dot" /> {t("YOUR LEARNING WORKSPACE")}
          </>
        }
        title={
          user
            ? t("Welcome back, {0}.", user.name.split(" ")[0])
            : t("A little theory. A lot of understanding.")
        }
        subtitle={t(
          "Build a deeper understanding of markets, one principle at a time.",
        )}
        actions={
          <Link to="/lab" className="button secondary">
            <FlaskConical size={16} />
            {t("Open sandbox")}
            <ArrowUpRight size={15} />
          </Link>
        }
      />
      <div className="stats-strip">
        <div>
          <span className="stat-icon">
            <BookOpen size={18} />
          </span>
          <span>
            <strong>
              {completed}
              <small> / {lessons.length}</small>
            </strong>
            <label>{t("Modules completed")}</label>
          </span>
        </div>
        <div>
          <span className="stat-icon">
            <Check size={18} />
          </span>
          <span>
            <strong>
              {totalProgress}
              <small>%</small>
            </strong>
            <label>{t("Overall progress")}</label>
          </span>
          <div className="mini-progress">
            <span style={{ width: `${totalProgress}%` }} />
          </div>
        </div>
        <div>
          <span className="stat-icon">
            <FlaskConical size={18} />
          </span>
          <span>
            <strong>{format.shares(state.runs)}</strong>
            <label>{t("Experiments run")}</label>
          </span>
        </div>
        <div>
          <span className="stat-icon">
            <Clock3 size={18} />
          </span>
          <span>
            <strong>{format.shares(state.notes.length)}</strong>
            <label>{t("Research notes")}</label>
          </span>
        </div>
      </div>
      <WorkspaceSummary />
      <div className="feature-row">
        <section className="continue-card">
          <div className="continue-copy">
            <span className="eyebrow">
              <span className="small-circle">
                <Play size={9} fill="currentColor" />
              </span>
              {hasStarted
                ? t("PICK UP WHERE YOU LEFT OFF")
                : t("A GOOD PLACE TO BEGIN")}
            </span>
            <div className="continue-track">
              {formatTrackLabel(trackLabel(track), t)}
              <span>/</span>
              {t(track.title)}
            </div>
            <h2>{last.title}</h2>
            <p>
              {t(
                "{0}. Read the idea, work through the numbers, and test it for yourself.",
                last.subtitle.replace(/\.+$/, ""),
              )}
            </p>
            <div className="continue-bottom">
              <Link to={`/learn/${last.id}`} className="button primary">
                {hasStarted ? t("Continue learning") : t("Start learning")}
                <ArrowRight size={16} />
              </Link>
              <span>
                <Clock3 size={14} />
                {t("{0} min read", last.minutes)}
              </span>
            </div>
          </div>
          <div className="continue-art">
            <div className="orbital-line" />
            <TrackArt kind="book" large />
            <span className="formula-tag">
              {track.id === "trading-fundamentals"
                ? t("Understand before you trade")
                : t("Value ≠ Price")}
            </span>
          </div>
        </section>
        <section className="toolkit-card">
          <span className="eyebrow">{t("THEORY, MEET PRACTICE")}</span>
          <h3>{t("Your ideas. Put to the test.")}</h3>
          <p>{t("A research environment built into every lesson.")}</p>
          <div className="toolkit-links">
            <Link to="/workbench/sandbox?tool=market">
              <span>
                <FlaskConical size={17} />
              </span>
              <div>
                <strong>{t("Synthetic market lab")}</strong>
                <small>{t("Explore what-if scenarios")}</small>
              </div>
              <ChevronRight size={16} />
            </Link>
            <Link to="/workbench/sandbox?tool=valuation">
              <span>
                <BookOpen size={17} />
              </span>
              <div>
                <strong>{t("Fundamental valuation")}</strong>
                <small>{t("Find your margin of safety")}</small>
              </div>
              <ChevronRight size={16} />
            </Link>
          </div>
        </section>
      </div>
      {pendingExams.length ? (
        <section
          className="overview-exams"
          aria-label={t("Continue your assessments")}
        >
          <div className="section-heading">
            <div>
              <h2>{t("Your next assessments")}</h2>
              <p>
                {t(
                  "{0} of {1} exams passed. Apply what you have learned.",
                  passedExams,
                  exams.length,
                )}
              </p>
            </div>
          </div>
          {pendingExams.slice(0, 3).map((exam) => (
            <ExamCard key={exam.id} exam={exam} />
          ))}
        </section>
      ) : null}
      <div className="section-heading">
        <div>
          <h2>
            {t("Your learning path")}{" "}
            <span className="count-pill">
              {t("{0} courses", tracks.length)}
            </span>
          </h2>
          <p>{t("From fundamental principles to systematic strategies.")}</p>
        </div>
        <Link to="/curriculum" className="text-link">
          {t("View curriculum")}
          <ArrowRight size={15} />
        </Link>
      </div>
      <div className="track-grid">
        {tracks.map((item) => (
          <TrackCard key={item.id} track={item} />
        ))}
      </div>
      <div className="overview-footer">
        <span>
          <span className="green-dot" />
          {t("Built for thoughtful investors.")}
        </span>
        <span>{t("Read. Question. Experiment. Repeat.")}</span>
      </div>
    </div>
  );
}
