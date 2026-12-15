import {
  TrackArt,
  TrackIcon,
} from "@/features/learning/components/TrackVisuals";
import { trackLabel } from "@/features/learning/model/catalog";
import { trackProgress } from "@/features/learning/model/progress";
import type { TrackMeta } from "@/features/learning/model/types";
import { useWorkspace } from "@/features/workspace/WorkspaceProvider";
import { useI18n } from "@/i8n/I18nProvider";
import { formatTrackLabel } from "@/i8n/translate";
import { ArrowUpRight, BookOpen } from "lucide-react";
import { Suspense, lazy } from "react";
import { Link } from "react-router-dom";

/**
 * The course description is the only markdown on the landing page, and no
 * course description in the catalogue contains a markdown character — all
 * twenty-eight are plain sentences. Importing the renderer eagerly therefore
 * pulled react-markdown and KaTeX, 405 kB of maths typesetting, into the
 * first paint to draw text that needed none of it. Loaded late, with the raw
 * text as the fallback, the card reads identically either way.
 */
const MarkdownRenderer = lazy(
  () => import("@/shared/components/MarkdownRenderer"),
);
export default function TrackCard({ track }: { track: TrackMeta }) {
  const { t } = useI18n();
  const { state } = useWorkspace(),
    progress = trackProgress(track, state);
  return (
    <Link className="track-card" to={`/curriculum/${track.id}`}>
      <div className="track-card-top">
        <span className="track-number">
          {formatTrackLabel(trackLabel(track), t)}
        </span>
        <span className={`level-badge ${track.level.toLowerCase()}`}>
          {t(track.level)}
        </span>
      </div>
      <div className="track-art-wrap">
        <TrackArt kind={track.icon} />
        <span className="track-icon">
          <TrackIcon kind={track.icon} />
        </span>
      </div>
      <h2>{t(track.title)}</h2>
      <p>
        <Suspense fallback={t(track.description)}>
          <MarkdownRenderer content={t(track.description)} inline />
        </Suspense>
      </p>
      <div className="track-card-footer">
        <span>
          <BookOpen size={13} />
          {t("{0} modules", track.modules.length)}
          <span className="dot-separator">·</span>
          {t(
            "{0} hrs",
            Math.round(
              (track.modules.reduce((n, l) => n + l.minutes, 0) / 60) * 10,
            ) / 10,
          )}
        </span>
        <ArrowUpRight size={17} />
      </div>
      <div className="track-assessment-meta">
        <span>
          {track.exams.length === 1
            ? t("{0} exam", 1)
            : t("{0} exams", track.exams.length)}
        </span>
        <span>
          {progress.complete
            ? t("Course complete")
            : t("{0}% complete", progress.percent)}
        </span>
      </div>
      {progress.percent > 0 ? (
        <div
          className="card-progress"
          style={{ width: `${progress.percent}%` }}
        />
      ) : null}
    </Link>
  );
}
