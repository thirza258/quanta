import { PageHeader, StatusBadge } from "@/design-system";
import "@/features/data/data-lab.css";
import { useLoad } from "@/features/data/hooks/useLoad";
import { exercisesApi } from "@/features/labs/api/client";
import { ModeBadge, SyntheticNote } from "@/features/labs/components/bits";
import "@/features/labs/labs.css";
import {
  countExercises,
  EXERCISES_PATH,
  filterExercises,
  LAB_IDS,
  LABS,
  MODE_IDS,
  MODES,
  readFilters,
  type ExerciseFilters,
} from "@/features/labs/model/exercises";
import type { ExerciseSummary, LabId } from "@/features/labs/model/types";
import { EmptyState, Loading } from "@/shared/components/ui";
import { CloudOff, RotateCcw, Search } from "lucide-react";
import { useCallback } from "react";
import { Link, useSearchParams } from "react-router-dom";

function Facet<T extends string>({
  name,
  label,
  options,
  value,
  all,
  onChange,
}: {
  name: string;
  label: string;
  options: { id: T; label: string; count: number }[];
  value: T | null;
  all: number;
  onChange: (value: T | null) => void;
}) {
  return (
    <div className="lx-facet" role="group" aria-label={label}>
      <span className="lx-facet-label" aria-hidden="true">
        {name}
      </span>
      <button
        type="button"
        aria-pressed={value === null}
        onClick={() => onChange(null)}
      >
        All <span className="lx-count">{all}</span>
      </button>
      {options.map((option) => (
        <button
          key={option.id}
          type="button"
          aria-pressed={value === option.id}
          onClick={() => onChange(option.id)}
        >
          {option.label} <span className="lx-count">{option.count}</span>
        </button>
      ))}
    </div>
  );
}

function ExerciseRow({ exercise }: { exercise: ExerciseSummary }) {
  return (
    <li className="lx-row">
      <Link className="lx-row-title" to={`${EXERCISES_PATH}/${exercise.id}`}>
        {exercise.title}
      </Link>
      <div className="lx-meta">
        <ModeBadge mode={exercise.mode} />
        <span>About {exercise.estimated_minutes} min</span>
        <span>
          {exercise.prerequisites.length}{" "}
          {exercise.prerequisites.length === 1
            ? "prerequisite lesson"
            : "prerequisite lessons"}
        </span>
        {exercise.verified ? (
          <StatusBadge tone="positive" symbol="✓">
            Tested end to end
          </StatusBadge>
        ) : null}
      </div>
    </li>
  );
}

/** The labs' practical exercises (PRD §16), filtered by lab, mode and title. */
export default function ExercisesPage() {
  const [params, setParams] = useSearchParams();
  const filters = readFilters(params);
  const listing = useLoad(() => exercisesApi.list(), "exercises");
  const setFilter = useCallback(
    (name: keyof ExerciseFilters, value: string | null) =>
      setParams(
        (current) => {
          const next = new URLSearchParams(current);
          if (value) next.set(name, value);
          else next.delete(name);
          return next;
        },
        { replace: true },
      ),
    [setParams],
  );

  const data = listing.data;
  const exercises = data?.exercises ?? [];
  const shown = filterExercises(exercises, filters);
  const counts = countExercises(exercises, filters);
  const filtered = Boolean(filters.lab || filters.mode || filters.q.trim());
  const labInfo = filters.lab
    ? data?.labs.find((lab) => lab.id === filters.lab)
    : undefined;
  const groups = LAB_IDS.map((lab) => ({
    lab,
    items: shown.filter((exercise) => exercise.lab === lab),
  })).filter((group) => group.items.length);

  return (
    <div className="page dl lx">
      <PageHeader
        eyebrow="Research platform · Curriculum"
        title="Lab exercises"
        subtitle="Practical modules for the four labs, attached to the curriculum: step-by-step guided labs, open research questions and challenges judged against stated criteria."
      />
      {listing.loading && !data ? (
        <Loading label="Loading the exercises…" />
      ) : listing.error && !data ? (
        <div role="alert">
          <EmptyState
            icon={<CloudOff size={28} />}
            title="The exercises are unavailable."
            description={listing.error}
          >
            <button
              type="button"
              className="button secondary"
              onClick={listing.reload}
            >
              <RotateCcw size={15} />
              Try again
            </button>
          </EmptyState>
        </div>
      ) : data ? (
        <>
          <SyntheticNote text={data.note} />
          <section className="dl-toolbar lx-toolbar" aria-label="Filters">
            <Facet<LabId>
              name="Lab"
              label="Filter by lab"
              value={filters.lab}
              all={counts.allLabs}
              options={LAB_IDS.map((id) => ({
                id,
                label: LABS[id].label,
                count: counts.byLab[id],
              }))}
              onChange={(value) => setFilter("lab", value)}
            />
            <Facet
              name="Mode"
              label="Filter by mode"
              value={filters.mode}
              all={counts.allModes}
              options={MODE_IDS.map((id) => ({
                id,
                label: MODES[id],
                count: counts.byMode[id],
              }))}
              onChange={(value) => setFilter("mode", value)}
            />
            <label className="search-input compact lx-search">
              <Search size={16} aria-hidden="true" />
              <input
                type="search"
                aria-label="Search exercises by title"
                placeholder="Search titles…"
                value={filters.q}
                onChange={(event) => setFilter("q", event.target.value)}
              />
            </label>
          </section>
          <p className="dl-muted lx-status" role="status">
            {filtered
              ? `${counts.shown} of ${counts.total} exercises`
              : `${counts.total} exercises in ${LAB_IDS.length} labs`}
            {filters.mode ? ` · ${data.modes[filters.mode]}` : ""}
          </p>
          {labInfo ? (
            <p className="lx-lab-note">
              <strong>{labInfo.title}</strong> ({labInfo.prd_section}):{" "}
              {labInfo.purpose}{" "}
              <Link className="dl-link" to={LABS[labInfo.id].path}>
                Open the lab
              </Link>
            </p>
          ) : null}
          {groups.length ? (
            groups.map(({ lab, items }) => (
              <section
                key={lab}
                className="dl-panel"
                aria-labelledby={`lx-${lab}`}
              >
                <h2 id={`lx-${lab}`}>
                  {LABS[lab].label} · {items.length}
                </h2>
                <ul className="lx-list">
                  {items.map((exercise) => (
                    <ExerciseRow key={exercise.id} exercise={exercise} />
                  ))}
                </ul>
              </section>
            ))
          ) : (
            <EmptyState
              icon={<Search size={28} />}
              title="No exercise matches"
              description="Try another lab, another mode or another title."
            >
              <button
                type="button"
                className="button secondary"
                onClick={() => setParams({}, { replace: true })}
              >
                Clear filters
              </button>
            </EmptyState>
          )}
        </>
      ) : null}
    </div>
  );
}
