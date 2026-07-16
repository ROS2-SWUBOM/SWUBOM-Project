import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/layout/AppShell";
import { Overview } from "./pages/Overview";
import { Sbom } from "./pages/Sbom";
import { Findings } from "./pages/Findings";
import { Impact } from "./pages/Impact";
import { Scts } from "./pages/Scts";
import { Reports } from "./pages/Reports";
import { Assistant } from "./pages/Assistant";
import { Settings } from "./pages/Settings";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<Overview />} />
          <Route path="sbom" element={<Sbom />} />
          <Route path="findings" element={<Findings />} />
          <Route path="impact" element={<Impact />} />
          <Route path="scts" element={<Scts />} />
          <Route path="reports" element={<Reports />} />
          <Route path="assistant" element={<Assistant />} />
          <Route path="settings" element={<Settings />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
