import { workbenchSections } from "@/app/layout/navigation";
import { LabSessionActions } from "@/features/labs/session/LabSession";
import { PageHeader } from "@/design-system";
import "@/features/data/data-lab.css";
import { LabExercisesLink } from "@/features/labs/components/LabExercisesLink";
import "@/features/research/experiment-detail.css";
import "@/features/research/research-registry.css";
import "@/features/research/workbench.css";
import { Loading } from "@/shared/components/ui";
import { Plus } from "lucide-react";
import { lazy, Suspense } from "react";
import { Link, Navigate, NavLink, Route, Routes } from "react-router-dom";

const OverviewPanel = lazy(
  () => import("@/features/research/components/workbench/OverviewPanel"),
);
const StudiesPanel = lazy(
  () => import("@/features/research/components/workbench/StudiesPanel"),
);
const WalkForwardPanel = lazy(
  () => import("@/features/research/components/workbench/WalkForwardPanel"),
);
const ComparisonsPanel = lazy(
  () => import("@/features/research/components/workbench/ComparisonsPanel"),
);
const ModelsPanel = lazy(
  () => import("@/features/research/components/workbench/ModelsPanel"),
);
const ArtifactsPanel = lazy(
  () => import("@/features/research/components/workbench/ArtifactsPanel"),
);
const StrategyLab = lazy(() => import("@/features/research/pages/StrategyLab"));

/**
 * The Research Workbench (PRD §6, §11.2; labs M15B): one hub over every
 * experiment's studies, walk-forward results, comparisons, models and
 * artifacts, with the strategy sandbox that used to be /lab as a tab.
 */
export default function Workbench() {
  return (
    <div className="page wb">
      <PageHeader
        eyebrow="Research platform"
        title="Research Workbench"
        subtitle="Studies, walk-forward results, comparisons, models and artifacts across all of your experiments, with the strategy sandbox beside them."
        actions={
          <div className="wb-actions">
            <Link className="button primary" to="/research/new">
              <Plus size={16} aria-hidden="true" />
              New experiment
            </Link>
            <LabSessionActions />
            <LabExercisesLink lab="research-workbench" />
          </div>
        }
      />
      <p className="wb-notice">
        <span className="registry-badge tone-info">Simulated data</span>
        marks a figure computed on generated prices rather than market history.
        In-sample figures come from the data a configuration was chosen on;
        out-of-sample (OOS) figures come from data it never saw.
      </p>
      <nav
        className="dl-tabs wb-tabs"
        aria-label="Research Workbench tabs"
        data-lab-tabs
      >
        {workbenchSections.map(([path, label]) => (
          <NavLink
            key={path}
            to={path ? `/workbench/${path}` : "/workbench"}
            end
          >
            {label}
          </NavLink>
        ))}
      </nav>
      <Suspense fallback={<Loading label="Loading the workbench…" />}>
        <Routes>
          <Route index element={<OverviewPanel />} />
          <Route path="studies" element={<StudiesPanel />} />
          <Route path="walk-forward" element={<WalkForwardPanel />} />
          <Route path="comparisons" element={<ComparisonsPanel />} />
          <Route path="models" element={<ModelsPanel />} />
          <Route path="artifacts" element={<ArtifactsPanel />} />
          <Route path="sandbox" element={<StrategyLab />} />
          <Route path="*" element={<Navigate to="/workbench" replace />} />
        </Routes>
      </Suspense>
    </div>
  );
}
