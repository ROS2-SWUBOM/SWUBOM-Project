import { useState } from "react";
import { useApi } from "../api/useApi";
import { useWorkspace, useWsApi } from "../api/WorkspaceContext";
import { getSummary, getWorkspaces } from "../api/client";
import { useI18n } from "../i18n/I18nContext";
import { useTheme } from "../theme/ThemeContext";
import { WorkspaceDrawer } from "../components/WorkspaceDrawer";
import type { WorkspaceSummary } from "../api/types";
import { PageHead } from "../components/PageHead";

function Toggle({ pressed, onClick, label }: { pressed: boolean; onClick?: () => void; label: string }) {
  return <button className="toggle" aria-pressed={pressed} aria-label={label} onClick={onClick} />;
}

export function Settings() {
  const { t, lang } = useI18n();
  const { theme, toggle } = useTheme();
  const fleet = useApi(getWorkspaces);
  const summary = useWsApi(getSummary);
  const { ws, setWs } = useWorkspace();
  void summary;
  const [autoRescan, setAutoRescan] = useState(true);
  const [selWs, setSelWs] = useState<WorkspaceSummary | null>(null);
  const [runtimeCapture, setRuntimeCapture] = useState(true);

  return (
    <>
      <PageHead code="ST·08" title={t("stTitle")} sub={t("stSub")} />
      <div className="grid">
        <div className="card span-6">
          <div className="card-head"><h2>{t("stWsT")}</h2><button className="more">{t("stWsAdd")}</button></div>
          {(fleet.data ?? []).map((w) => {
            const active = w.id === ws;
            return (
              <div
                className="set-row tap"
                key={w.id}
                role="button"
                tabIndex={0}
                onClick={() => { if (w.hasDetail === false) setSelWs(w); else setWs(w.id); }}
                onKeyDown={(e) => { if (e.key !== "Enter") return; if (w.hasDetail === false) setSelWs(w); else setWs(w.id); }}
              >
                <span className="ws-dot" style={active ? undefined : { background: "var(--ink-3)", boxShadow: "none" }} />
                <div className="grow">
                  <b>{w.name}</b>
                  <span className="mono">
                    {w.id} · {w.packages} {lang === "ko" ? "패키지" : "packages"} · {lang === "ko" ? "진단" : "findings"} {w.findings}
                    {w.nisScore != null && <> · NIS {w.nisScore}%</>}
                    {" · "}{w.exportedAt?.slice(0, 10)}
                  </span>
                </div>
                <span className={active ? "badge ok plain" : "badge neutral plain"}>{active ? t("stActive") : t("stIdle")}</span>
              </div>
            );
          })}
          {!fleet.data?.length && (
            <p style={{ fontSize: 12.5, color: "var(--ink-3)", margin: "8px 0 0" }}>
              {lang === "ko"
                ? "워크스페이스 요약이 없습니다. scripts/export_dashboard.py --workspaces 를 실행하세요."
                : "No workspace summaries. Run scripts/export_dashboard.py --workspaces."}
            </p>
          )}
        </div>

        <div className="card span-6">
          <div className="card-head"><h2>{t("stIfT")}</h2><span className="hint">{t("stIfH")}</span></div>
          <div className="iface-chips">
            {(summary.data?.reachability.interfaces ?? []).map((i) => (
              <span className="iface-chip" key={i}>
                {i} <button aria-label={`Remove ${i}`}>×</button>
              </span>
            ))}
            <button className="chip" style={{ borderStyle: "dashed" }}>{t("stIfAdd")}</button>
          </div>
          <p style={{ fontSize: 11.5, color: "var(--ink-3)", margin: "12px 0 0" }}>{t("stIfP")}</p>
        </div>

        <div className="card span-6">
          <div className="card-head"><h2>{t("stBaseT")}</h2></div>
          <div className="tbl-wrap">
            <table className="tbl">
              <thead>
                <tr>
                  <th>{t("thSnap")}</th><th>{t("thDate")}</th>
                  <th className="num">{t("thPkg2")}</th><th className="num">Δ {t("thFind")}</th><th></th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td className="mono">baseline-47</td><td>2026-06-02</td>
                  <td className="num">139</td><td className="num" style={{ color: "var(--good)" }}>—</td>
                  <td><span className="badge ok plain">{t("stPinned")}</span></td>
                </tr>
                <tr>
                  <td className="mono">scan-51</td><td>2026-07-04</td>
                  <td className="num">141</td><td className="num" style={{ color: "var(--crit)" }}>+6</td>
                  <td></td>
                </tr>
                <tr>
                  <td className="mono">scan-52</td><td>2026-07-11</td>
                  <td className="num">142</td><td className="num" style={{ color: "var(--good)" }}>−8</td>
                  <td><span className="badge neutral plain">{t("stLatest")}</span></td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <div className="card span-6">
          <div className="card-head"><h2>{t("stAppT")}</h2></div>
          <div className="set-row">
            <div className="grow"><b>{t("stDarkT")}</b><span>{t("stDarkP")}</span></div>
            <Toggle pressed={theme === "dark"} onClick={toggle} label="Dark theme" />
          </div>
          <div className="set-row">
            <div className="grow">
              <b>{t("stScanT")}</b>
              <span>{t("stScanP")} <span className="mono">colcon build</span></span>
            </div>
            <Toggle pressed={autoRescan} onClick={() => setAutoRescan(!autoRescan)} label="Auto re-scan" />
          </div>
          <div className="set-row">
            <div className="grow"><b>{t("stRtT")}</b><span>{t("stRtP")}</span></div>
            <Toggle pressed={runtimeCapture} onClick={() => setRuntimeCapture(!runtimeCapture)} label="Runtime evidence" />
          </div>
        </div>
      </div>
      <WorkspaceDrawer ws={selWs} onClose={() => setSelWs(null)} />
    </>
  );
}
