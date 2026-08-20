import { Drawer } from "./Drawer";
import { useI18n } from "../i18n/I18nContext";
import type { WorkspaceSummary } from "../api/types";

const SEV_CLS: Record<string, string> = { critical: "crit", high: "high", medium: "med", low: "low" };
const ECO_COLOR: Record<string, string> = {
  ros: "var(--c-ros)", apt: "var(--c-apt)", pip: "var(--c-pip)", unknown: "var(--c-unk)",
};

/* 플릿 워크스페이스 실측 요약 드릴다운 — experiments/workspaces 데이터 기반.
   full export가 있는 현재 스캔과 달리, 여기서는 요약·finding 상세까지만 제공. */
export function WorkspaceDrawer({ ws, onClose }: { ws: WorkspaceSummary | null; onClose: () => void }) {
  const { lang } = useI18n();
  const ecoTotal = ws ? Object.values(ws.ecosystems).reduce((a, b) => a + b, 0) : 0;

  return (
    <Drawer
      open={ws != null}
      onClose={onClose}
      eyebrow={ws ? <>{ws.id} · {ws.exportedAt?.slice(0, 10)}{ws.gitCommit ? <> · {ws.gitCommit}</> : null}</> : null}
      title={ws?.name ?? ""}
      width={460}
    >
      {ws && (
        <>
          <div className="hero-sub" style={{ marginBottom: 18 }}>
            <div><b>{ws.packages}</b><span>{lang === "ko" ? "패키지" : "packages"}</span></div>
            <div><b>{ws.components}</b><span>{lang === "ko" ? "구성요소" : "components"}</span></div>
            <div><b style={{ color: ws.findings ? "var(--med)" : "var(--good)" }}>{ws.findings}</b><span>{lang === "ko" ? "진단" : "findings"}</span></div>
            {ws.nisScore != null && <div><b style={{ color: "var(--accent-ink)" }}>{ws.nisScore}%</b><span>NIS</span></div>}
          </div>

          {ecoTotal > 0 && (
            <>
              <div className="sec-lab">{lang === "ko" ? "생태계 구성" : "Ecosystems"}</div>
              <div className="stackbar" style={{ height: 30, marginBottom: 6 }}>
                {Object.entries(ws.ecosystems).map(([k, v]) => (
                  <i key={k} style={{ width: `${(v / ecoTotal) * 100}%`, background: ECO_COLOR[k] ?? "var(--c-unk)" }}>
                    {v / ecoTotal > 0.15 && <span>{k} <b>{v}</b></span>}
                  </i>
                ))}
              </div>
              <div className="legend" style={{ marginBottom: 14 }}>
                {Object.entries(ws.ecosystems).map(([k, v]) => (
                  <span key={k}><i style={{ background: ECO_COLOR[k] ?? "var(--c-unk)" }} />{k} · {v}</span>
                ))}
              </div>
            </>
          )}

          <div className="sec-lab">{lang === "ko" ? "행동 기반 진단 (Stage 4)" : "Behavior findings (Stage 4)"}</div>
          {ws.findingsDetail.length ? (
            <div className="link-list" style={{ marginBottom: 14 }}>
              {ws.findingsDetail.map((f, i) => (
                <div className="link-item" key={i} style={{ gap: 10 }}>
                  <span className={`badge ${SEV_CLS[f.severity] ?? "med"}`}>{f.severity.toUpperCase()}</span>
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <b style={{ fontSize: 12.5 }}>{f.package}</b>
                    <span className="mono" style={{ display: "block", color: "var(--ink-3)", fontSize: 10.5 }}>{f.finding.replace(/_/g, " ")}</span>
                  </div>
                  <span className="mono" style={{ color: "var(--ink-2)", fontSize: 11 }}>
                    {Math.round(f.confidence * 100)}%
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <p style={{ fontSize: 12.5, color: "var(--good)", margin: "0 0 14px" }}>
              {lang === "ko" ? "행동 기반 진단 0건" : "No behavior findings"}
            </p>
          )}

          <div className="sec-lab">{lang === "ko" ? "그래프 · 도달성" : "Graph · reachability"}</div>
          <dl className="kv">
            <dt>{lang === "ko" ? "그래프" : "Graph"}</dt>
            <dd className="mono">{ws.graphNodes}N / {ws.graphEdges}E</dd>
            <dt>{lang === "ko" ? "도달 패키지" : "Reachable"}</dt>
            <dd>{ws.reachable}</dd>
          </dl>

          <p className="nis-kv-foot" style={{ marginTop: 6 }}>
            {lang === "ko"
              ? "일반화 실험 실측 요약입니다. SBOM 테이블·영향 그래프 등 상세 화면은 현재 스캔 워크스페이스 기준으로 표시됩니다."
              : "Measured generalization summary. Detail pages (SBOM table, impact graph) reflect the current scan workspace."}
          </p>
        </>
      )}
    </Drawer>
  );
}
