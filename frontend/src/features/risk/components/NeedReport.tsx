import { Button, EmptyState } from "@/design-system";
import { useRiskLab } from "@/features/risk/context";
import type { RiskReport } from "@/features/risk/model/types";
import { Loading } from "@/shared/components/ui";
import { Briefcase, FileBarChart } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";

/** The selected report, or what to show instead: a prompt, or the loading state. */
export function useReport(): {
  report: RiskReport | null;
  fallback: ReactNode;
} {
  const {
    portfolios,
    portfolioId,
    report,
    reportId,
    reportLoading,
    openComposer,
  } = useRiskLab();
  if (report && report.id === reportId) return { report, fallback: null };
  if (!portfolios || reportLoading)
    return { report: null, fallback: <Loading label="Loading the report…" /> };
  if (!portfolioId)
    return {
      report: null,
      fallback: (
        <EmptyState
          icon={<Briefcase size={22} />}
          title="No portfolio yet"
          description="Load the synthetic fixture or build a portfolio from a universe snapshot first."
        >
          <Link className="button primary small" to="/risk">
            Go to Portfolio
          </Link>
        </EmptyState>
      ),
    };
  return {
    report: null,
    fallback: (
      <EmptyState
        icon={<FileBarChart size={22} />}
        title="No report for this portfolio yet"
        description="Run a report to compute VaR and ES, Monte Carlo, the scenario and the M12 sections."
      >
        <Button tone="primary" size="sm" onClick={() => openComposer()}>
          New report
        </Button>
      </EmptyState>
    ),
  };
}
