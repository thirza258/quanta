import { PageHeader, StatusBadge } from "@/design-system";
import {
  academicTracks,
  careerPaths,
  pathProgress,
  type CourseStanding,
} from "@/features/learning/model/academic";
import { tracks } from "@/features/learning/model/catalog";
import { trackProgress } from "@/features/learning/model/progress";
import { useWorkspace } from "@/features/workspace/WorkspaceProvider";
import { Link } from "react-router-dom";
import "./specializations.css";

const STANDING: Record<
  CourseStanding,
  { text: string; tone: "positive" | "info" | "neutral" }
> = {
  complete: { text: "Complete", tone: "positive" },
  available: { text: "Open", tone: "info" },
  locked: { text: "Needs prerequisites", tone: "neutral" },
};

/** Academic specializations and career paths over the shared catalogue. */
export default function Specializations() {
  const { state } = useWorkspace();
  const byId = new Map(tracks.map((course) => [course.id, course]));
  const done = (id: string) => {
    const course = byId.get(id);
    return course ? trackProgress(course, state).complete : false;
  };
  return (
    <div className="page specializations">
      <PageHeader
        eyebrow="Curriculum"
        title="Specializations and career paths"
        subtitle="Seven academic tracks share one set of courses. A career path is a goal: it lists those goals and every prerequisite they need, in order, and marks where you stand."
      />
      <section aria-labelledby="paths-title">
        <h2 id="paths-title">Career paths</h2>
        <div className="sp-paths">
          {careerPaths.map((path) => {
            const progress = pathProgress(path, byId, done);
            return (
              <article key={path.id} className="sp-path">
                <header>
                  <h3>{path.title}</h3>
                  <p className="sp-muted">
                    {path.audience} · {progress.complete} of {progress.total}{" "}
                    courses complete ({progress.percent}%)
                  </p>
                  <p>{path.summary}</p>
                  {progress.next ? (
                    <Link
                      className="button secondary small"
                      to={`/curriculum/${progress.next.course.id}`}
                    >
                      Next: {progress.next.course.title}
                    </Link>
                  ) : progress.complete === progress.total ? (
                    <StatusBadge tone="positive" symbol="✓">
                      Path complete
                    </StatusBadge>
                  ) : null}
                </header>
                <ol className="sp-steps">
                  {progress.steps.map((step) => (
                    <li key={step.course.id}>
                      <Link to={`/curriculum/${step.course.id}`}>
                        {step.course.title}
                      </Link>{" "}
                      {step.goal ? <span className="sp-goal">goal</span> : null}{" "}
                      <StatusBadge tone={STANDING[step.standing].tone}>
                        {STANDING[step.standing].text}
                      </StatusBadge>
                    </li>
                  ))}
                </ol>
              </article>
            );
          })}
        </div>
      </section>
      <section aria-labelledby="tracks-title">
        <h2 id="tracks-title">Academic tracks</h2>
        <div className="sp-tracks">
          {academicTracks.map((track) => (
            <article key={track.id} className="sp-track" id={track.id}>
              <h3>
                <span className="sp-number">
                  {String(track.number).padStart(2, "0")}
                </span>{" "}
                {track.title}
              </h3>
              <p className="sp-muted">{track.summary}</p>
              <ul className="sp-courses">
                {track.courses.map((id) => {
                  const course = byId.get(id);
                  return course ? (
                    <li key={id}>
                      <Link to={`/curriculum/${id}`}>{course.title}</Link>
                      <span className="sp-muted"> · {course.level}</span>
                    </li>
                  ) : null;
                })}
              </ul>
              {track.electives.length ? (
                <p className="sp-muted">
                  Electives from other tracks:{" "}
                  {track.electives
                    .map((id) => byId.get(id)?.title)
                    .filter(Boolean)
                    .join(", ")}
                </p>
              ) : null}
            </article>
          ))}
        </div>
      </section>
    </div>
  );
}
