import Layout from "@/app/layout/Layout";
import { legacyLabTarget } from "@/app/layout/navigation";
import Overview from "@/features/learning/pages/Overview";
import { WorkspaceProvider } from "@/features/workspace/WorkspaceProvider";
import { Loading } from "@/shared/components/ui";
import { useI18n } from "@/i8n/I18nProvider";
import LocaleHead, { useNoIndex } from "@/i8n/LocaleHead";

import { lazy, Suspense } from "react";
import {
  BrowserRouter,
  Link,
  Navigate,
  Route,
  Routes,
  useLocation,
} from "react-router-dom";
// Overview is the landing route and stays eager. Curriculum was the only
// other one: it renders TrackCard, which renders a course description through
// MarkdownRenderer, which pulls react-markdown and KaTeX — so the landing page
// was preloading 405 kB of maths typesetting to draw a card title. Both
// Suspense boundaries this needs already exist, in App and in Layout.
const Curriculum = lazy(() => import("@/features/learning/pages/Curriculum"));
const TrackDetail = lazy(() => import("@/features/learning/pages/TrackDetail"));
const LessonReader = lazy(
  () => import("@/features/learning/pages/LessonReader"),
);
const CourseMap = lazy(() => import("@/features/learning/pages/CourseMap"));
const Specializations = lazy(
  () => import("@/features/learning/pages/Specializations"),
);
// The Research Workbench hub (labs M15B); its Sandbox tab is the strategy lab.
const Workbench = lazy(() => import("@/features/research/pages/Workbench"));
const Notebook = lazy(() => import("@/features/notebook/pages/Notebook"));
const Experiments = lazy(() => import("@/features/research/pages/Experiments"));
const ResearchHome = lazy(
  () => import("@/features/research/pages/ResearchHome"),
);
const NewExperiment = lazy(
  () => import("@/features/research/pages/NewExperiment"),
);
const ExperimentDetail = lazy(
  () => import("@/features/research/pages/ExperimentDetail"),
);
const CompareExperiments = lazy(
  () => import("@/features/research/pages/Compare"),
);
const ArtifactExplorer = lazy(
  () => import("@/features/research/pages/ArtifactExplorer"),
);
const ReproducibilityReport = lazy(
  () => import("@/features/research/pages/ReproducibilityReport"),
);
const ModelRegistry = lazy(
  () => import("@/features/research/pages/ModelRegistry"),
);
const ModelDetail = lazy(() => import("@/features/research/pages/ModelDetail"));
const ModelCompare = lazy(
  () => import("@/features/research/pages/ModelCompare"),
);
const Library = lazy(() => import("@/features/references/pages/Library"));
const Resources = lazy(() => import("@/features/references/pages/Resources"));
const ExamRoom = lazy(() => import("@/features/assessments/pages/ExamRoom"));
const Certifications = lazy(
  () => import("@/features/certifications/pages/Certifications"),
);
const CertificateCourse = lazy(
  () => import("@/features/certifications/pages/CertificateCourse"),
);
const CertificateDetail = lazy(
  () => import("@/features/certifications/pages/CertificateDetail"),
);
const VerifyCertificate = lazy(
  () => import("@/features/certifications/pages/VerifyCertificate"),
);
const TradingSimulator = lazy(
  () => import("@/features/simulator/pages/TradingSimulator"),
);
const MarketTerminal = lazy(() => import("@/features/terminal/pages/Terminal"));
const MarketSimLab = lazy(
  () => import("@/features/marketsim/pages/MarketSimLab"),
);
const DataLab = lazy(() => import("@/features/data/pages/DataLab"));
const RiskLab = lazy(() => import("@/features/risk/pages/RiskLab"));
const LabExercises = lazy(() => import("@/features/labs/pages/ExercisesPage"));
const LabExercise = lazy(() => import("@/features/labs/pages/ExerciseDetail"));
const LegalPage = lazy(() => import("@/features/legal/LegalPage"));

/** /lab was the strategy sandbox; old links keep their `?tool=` and hash. */
function LegacyLab() {
  const { search, hash } = useLocation();
  return <Navigate to={legacyLabTarget(search, hash)} replace />;
}

function NotFound() {
  const { t } = useI18n();
  useNoIndex();
  return (
    <div className="page">
      <h1>{t("This page is outside the curriculum.")}</h1>
      <p className="page-subtitle">
        {t("Return to your workspace and pick up a new idea.")}
      </p>
      <Link className="button primary" to="/">
        {t("Back to overview")}
      </Link>
    </div>
  );
}

/** `basename` is the locale's URL prefix (`/ja`), or empty for English. */
export default function App({ basename = "" }: { basename?: string }) {
  return (
    <BrowserRouter basename={basename || undefined}>
      <LocaleHead />
      <WorkspaceProvider>
        <Suspense fallback={<Loading />}>
          <Routes>
            <Route path="verify" element={<VerifyCertificate />} />
            <Route
              path="verify/:certificateId"
              element={<VerifyCertificate />}
            />
            <Route element={<Layout />}>
              <Route index element={<Overview />} />
              <Route path="curriculum" element={<Curriculum />} />
              <Route path="curriculum/:trackId" element={<TrackDetail />} />
              <Route path="course-map" element={<CourseMap />} />
              <Route path="specializations" element={<Specializations />} />
              <Route path="pathways" element={<CourseMap />} />
              <Route path="learn/:lessonId" element={<LessonReader />} />
              <Route path="exams/:examId" element={<ExamRoom />} />
              <Route path="certifications" element={<Certifications />} />
              <Route
                path="certifications/course/:trackId"
                element={<CertificateCourse />}
              />
              <Route
                path="certifications/:certificateId"
                element={<CertificateDetail />}
              />
              <Route path="simulator" element={<TradingSimulator />} />
              <Route path="simulator/markets/*" element={<MarketSimLab />} />
              <Route path="simulator/terminal" element={<MarketTerminal />} />
              <Route path="data-lab/*" element={<DataLab />} />
              <Route path="risk/*" element={<RiskLab />} />
              <Route path="labs/exercises" element={<LabExercises />} />
              <Route
                path="labs/exercises/:exerciseId"
                element={<LabExercise />}
              />
              <Route path="workbench/*" element={<Workbench />} />
              <Route path="lab" element={<LegacyLab />} />
              <Route path="notebook" element={<Notebook />} />
              <Route path="experiments" element={<Experiments />} />
              <Route path="research" element={<ResearchHome />} />
              <Route path="research/new" element={<NewExperiment />} />
              <Route path="research/compare" element={<CompareExperiments />} />
              <Route path="research/artifacts" element={<ArtifactExplorer />} />
              <Route
                path="research/runs/:runId/report"
                element={<ReproducibilityReport />}
              />
              <Route
                path="research/:experimentId"
                element={<ExperimentDetail />}
              />
              <Route path="models" element={<ModelRegistry />} />
              <Route path="models/:modelId" element={<ModelDetail />} />
              <Route
                path="models/:modelId/compare"
                element={<ModelCompare />}
              />
              <Route path="library" element={<Library />} />
              <Route path="resources" element={<Resources />} />
              <Route path="methodology" element={<Library />} />
              <Route path="privacy" element={<LegalPage />} />
              <Route path="terms" element={<LegalPage />} />
              <Route path="*" element={<NotFound />} />
            </Route>
          </Routes>
        </Suspense>
      </WorkspaceProvider>
    </BrowserRouter>
  );
}
