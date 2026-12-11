import { dataLabSections } from "@/app/layout/navigation";
import { LabSessionActions } from "@/features/labs/session/LabSession";
import { PageHeader } from "@/design-system";
import { dataApi } from "@/features/data/api/client";
import { SyntheticNotice } from "@/features/data/components/DataBadge";
import { DataLabContext, type DataLabState } from "@/features/data/context";
import "@/features/data/data-lab.css";
import { useLoad } from "@/features/data/hooks/useLoad";
import { showsSyntheticNotice } from "@/features/data/model/labels";
import { LabExercisesLink } from "@/features/labs/components/LabExercisesLink";
import { Loading } from "@/shared/components/ui";
import { lazy, Suspense, useCallback, useMemo } from "react";
import { NavLink, Route, Routes, useSearchParams } from "react-router-dom";

const Catalog = lazy(() => import("@/features/data/pages/Catalog"));
const Explorer = lazy(() => import("@/features/data/pages/Explorer"));
const Ingestion = lazy(() => import("@/features/data/pages/Ingestion"));
const Versions = lazy(() => import("@/features/data/pages/Versions"));
const Lineage = lazy(() => import("@/features/data/pages/Lineage"));
const Quality = lazy(() => import("@/features/data/pages/Quality"));
const Actions = lazy(() => import("@/features/data/pages/Actions"));
const PointInTime = lazy(() => import("@/features/data/pages/PointInTime"));
const Pipelines = lazy(() => import("@/features/data/pages/Pipelines"));
const Streams = lazy(() => import("@/features/data/pages/Streams"));

// The labels live with the navigation, so the tabs and the breadcrumb agree.
export const TABS = dataLabSections.map(([path, label]) => ({ path, label }));

/** The Financial Data Lab: one route, ten pages sharing the catalogue. */
export default function DataLab() {
  const [params, setParams] = useSearchParams();
  const datasetId = params.get("dataset") ?? "";
  const catalog = useLoad(() => dataApi.list(), "catalog");
  const selectDataset = useCallback(
    (id: string) =>
      setParams(
        (current) => {
          const next = new URLSearchParams(current);
          if (id) next.set("dataset", id);
          else next.delete("dataset");
          return next;
        },
        { replace: true },
      ),
    [setParams],
  );
  const state = useMemo<DataLabState>(
    () => ({
      catalog: catalog.data,
      catalogError: catalog.error,
      reloadCatalog: catalog.reload,
      datasetId,
      selectDataset,
    }),
    [catalog.data, catalog.error, catalog.reload, datasetId, selectDataset],
  );
  // The notice follows the dataset being viewed; on the catalogue, any synthetic one.
  const synthetic = showsSyntheticNotice(
    catalog.data?.datasets ?? [],
    datasetId,
  );
  const search = datasetId ? `?dataset=${encodeURIComponent(datasetId)}` : "";
  return (
    <DataLabContext.Provider value={state}>
      <div className="page dl">
        <PageHeader
          eyebrow="Research platform"
          title="Financial Data Lab"
          subtitle="Versioned, point-in-time datasets: ingest your own files, compare versions, trace lineage and check quality."
          actions={
            <div className="lab-head-actions">
              <LabSessionActions />
              <LabExercisesLink lab="data-lab" />
            </div>
          }
        />
        <nav className="dl-tabs" aria-label="Data Lab pages" data-lab-tabs>
          {TABS.map((tab) => (
            <NavLink
              key={tab.path}
              to={`/data-lab${tab.path ? `/${tab.path}` : ""}${search}`}
              end
            >
              {tab.label}
            </NavLink>
          ))}
        </nav>
        {synthetic ? <SyntheticNotice /> : null}
        <Suspense fallback={<Loading label="Loading the Data Lab…" />}>
          <Routes>
            <Route index element={<Catalog />} />
            <Route path="explorer" element={<Explorer />} />
            <Route path="ingestion" element={<Ingestion />} />
            <Route path="versions" element={<Versions />} />
            <Route path="lineage" element={<Lineage />} />
            <Route path="quality" element={<Quality />} />
            <Route path="actions" element={<Actions />} />
            <Route path="point-in-time" element={<PointInTime />} />
            <Route path="pipelines" element={<Pipelines />} />
            <Route path="streams" element={<Streams />} />
            <Route path="*" element={<Catalog />} />
          </Routes>
        </Suspense>
      </div>
    </DataLabContext.Provider>
  );
}
