import "@/features/data/data-lab.css";
import "@/features/marketsim/market-sim.css";
import "@/features/risk/risk-lab.css";
import { Loading } from "@/shared/components/ui";
import { lazy, Suspense } from "react";
import { Route, Routes } from "react-router-dom";

const SimulationsPage = lazy(
  () => import("@/features/marketsim/pages/SimulationsPage"),
);
const ComparePage = lazy(
  () => import("@/features/marketsim/pages/ComparePage"),
);
const WorkspacePage = lazy(
  () => import("@/features/marketsim/pages/WorkspacePage"),
);

/**
 * The Market Simulator lab (PRD §5.3): simulated participants on a simulated
 * order book. The list and the run form live at /simulator/markets; a stored
 * run opens at /simulator/markets/:id, where it is replayed from its snapshots.
 */
export default function MarketSimLab() {
  return (
    <div className="page dl ms rl">
      <Suspense fallback={<Loading label="Loading the market simulator…" />}>
        <Routes>
          <Route index element={<SimulationsPage />} />
          <Route path="compare" element={<ComparePage />} />
          <Route path=":simulationId" element={<WorkspacePage />} />
        </Routes>
      </Suspense>
    </div>
  );
}
