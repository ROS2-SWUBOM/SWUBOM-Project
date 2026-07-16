import { lazy, Suspense } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/layout/AppShell";
import { PageLoading } from "./components/DataState";

const Overview = lazy(() => import("./pages/Overview").then((m) => ({ default: m.Overview })));
const Sbom = lazy(() => import("./pages/Sbom").then((m) => ({ default: m.Sbom })));
const Findings = lazy(() => import("./pages/Findings").then((m) => ({ default: m.Findings })));
const Impact = lazy(() => import("./pages/Impact").then((m) => ({ default: m.Impact })));
const Scts = lazy(() => import("./pages/Scts").then((m) => ({ default: m.Scts })));
const Reports = lazy(() => import("./pages/Reports").then((m) => ({ default: m.Reports })));
const Assistant = lazy(() => import("./pages/Assistant").then((m) => ({ default: m.Assistant })));
const Settings = lazy(() => import("./pages/Settings").then((m) => ({ default: m.Settings })));

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<Suspense fallback={<PageLoading />}><Overview /></Suspense>} />
          <Route path="sbom" element={<Suspense fallback={<PageLoading />}><Sbom /></Suspense>} />
          <Route path="findings" element={<Suspense fallback={<PageLoading />}><Findings /></Suspense>} />
          <Route path="impact" element={<Suspense fallback={<PageLoading />}><Impact /></Suspense>} />
          <Route path="scts" element={<Suspense fallback={<PageLoading />}><Scts /></Suspense>} />
          <Route path="reports" element={<Suspense fallback={<PageLoading />}><Reports /></Suspense>} />
          <Route path="assistant" element={<Suspense fallback={<PageLoading />}><Assistant /></Suspense>} />
          <Route path="settings" element={<Suspense fallback={<PageLoading />}><Settings /></Suspense>} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
