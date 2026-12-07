import { loadSearchText } from "@/features/learning/model/catalog-body";
import { tracks } from "@/features/learning/model/catalog";
import { exerciseKey, trackProgress } from "@/features/learning/model/progress";
import type { TrackMeta } from "@/features/learning/model/types";
import { useWorkspace } from "@/features/workspace/WorkspaceProvider";
import { Network, Search, Sparkles, X } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import TrackCard from "../components/TrackCard";

/**
 * What a course can be matched on before its lesson texts arrive. The full
 * text, lesson contents included, is downloaded on the first search; until it
 * lands, a query still matches titles, descriptions and lesson headings.
 */
const headingText = (track: TrackMeta) =>
  [
    track.title,
    track.description,
    track.readingGuide,
    ...track.modules.map((lesson) => `${lesson.title} ${lesson.subtitle}`),
  ]
    .join(" ")
    .toLowerCase();

export default function Curriculum() {
  const [query, setQuery] = useState(""),
    [filter, setFilter] = useState("All tracks");
  const [searchText, setSearchText] = useState<Record<string, string>>();
  const [searchWanted, setSearchWanted] = useState(false);
  const { state } = useWorkspace();
  const searching = query.trim().length > 0;
  // A search is only final once the lesson text is here; before that the page
  // says it is still searching rather than reporting a count or "no matches".
  const pendingSearch = searching && !searchText;
  // The lesson texts are about 2.2 MB, so they are fetched when someone turns
  // to the search box rather than on every visit to this page.
  useEffect(() => {
    if ((!searching && !searchWanted) || searchText) return;
    let current = true;
    void loadSearchText().then((text) => {
      if (current) setSearchText(text);
    });
    return () => {
      current = false;
    };
  }, [searching, searchWanted, searchText]);
  const filtered = tracks.filter((track) => {
    const progress = trackProgress(track, state);
    const started =
      progress.percent > 0 ||
      track.modules.some(
        (lesson) =>
          state.drafts[lesson.id] ||
          Array.from({ length: lesson.exerciseCount }).some(
            (_, index) => state.submissions[exerciseKey(lesson.id, index)],
          ),
      ) ||
      track.exams.some(
        (exam) =>
          state.examDrafts[exam.id] || state.examAttempts[exam.id]?.length,
      );
    const text = searchText?.[track.id] ?? headingText(track);
    return (
      text.includes(query.trim().toLowerCase()) &&
      (filter === "All tracks" ||
        (filter === "In progress" && started && !progress.complete) ||
        (filter === "Not started" && !started) ||
        (filter === "Completed" && progress.complete))
    );
  });
  return (
    <div className="page curriculum-page">
      <div className="page-eyebrow">A CONNECTED CURRICULUM</div>
      <div className="page-title-row">
        <div>
          <h1>Start with the basics. Build your perspective.</h1>
          <p className="page-subtitle">
            Explore {tracks.length} connected courses, from market fundamentals
            and careful investing to company analysis, strategy research, and
            algorithm evaluation.
          </p>
        </div>
        <div>
          <Link to="/course-map" className="button secondary">
            <Network size={16} /> Course connections & map
          </Link>
        </div>
      </div>
      <div className="catalog-toolbar">
        <div className="tabs">
          {["All tracks", "In progress", "Not started", "Completed"].map(
            (f) => (
              <button
                key={f}
                className={filter === f ? "active" : ""}
                aria-pressed={filter === f}
                onClick={() => setFilter(f)}
              >
                {f}
              </button>
            ),
          )}
        </div>
        <div className="search-input compact">
          <Search size={16} />
          <input
            aria-label="Search curriculum"
            value={query}
            onFocus={() => setSearchWanted(true)}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search curriculum…"
          />
          {query ? (
            <button
              className="icon-button"
              aria-label="Clear curriculum search"
              onClick={() => setQuery("")}
            >
              <X size={16} />
            </button>
          ) : null}
        </div>
      </div>
      <p className="catalog-results" role="status">
        {/* Until the lesson text arrives a query has only been matched against
            titles and descriptions, so the count is not the answer yet and is
            not announced as one. */}
        {pendingSearch ? (
          "Searching lesson text…"
        ) : (
          <>
            {filtered.length} {filtered.length === 1 ? "course" : "courses"}
            {filter !== "All tracks"
              ? ` · ${filter.toLowerCase()}`
              : " to explore"}
            {query.trim() ? ` matching “${query.trim()}”` : ""}
          </>
        )}
      </p>
      <div className="track-grid">
        {filtered.map((t) => (
          <TrackCard key={t.id} track={t} />
        ))}
      </div>
      {!filtered.length && !pendingSearch ? (
        <div className="empty-state">
          <Search size={28} />
          <h2>No matching tracks</h2>
          <p>Try another topic or switch to all tracks.</p>
          <button
            className="button secondary"
            onClick={() => {
              setQuery("");
              setFilter("All tracks");
            }}
          >
            Show all courses
          </button>
        </div>
      ) : null}
      <div className="curriculum-note">
        <Sparkles size={20} />
        <p>
          <strong>Learning happens in the details.</strong> Each module includes
          original reading, a worked example, a practical code worksheet, and a
          practice check. Course exams bring the ideas together with new
          scenarios, feedback, and retakes.
        </p>
      </div>
    </div>
  );
}
