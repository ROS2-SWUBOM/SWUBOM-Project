import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { ThemeProvider } from "./theme/ThemeContext";
import { I18nProvider } from "./i18n/I18nContext";
import { WorkspaceProvider } from "./api/WorkspaceContext";
import "pretendard/dist/web/variable/pretendardvariable-dynamic-subset.css";
import "@fontsource/archivo/600.css";
import "@fontsource/archivo/700.css";
import "@fontsource/archivo/800.css";
import "./styles/swubom.css";
import "./styles/app.css";
import { applyDemoParams } from "./utils/demoParams";

applyDemoParams();

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ThemeProvider>
      <I18nProvider>
        <WorkspaceProvider>
          <App />
        </WorkspaceProvider>
      </I18nProvider>
    </ThemeProvider>
  </StrictMode>,
);
