import { useMemo, useState } from "react";
import { useApi } from "../api/useApi";
import { getImpact } from "../api/client";
import { useI18n } from "../i18n/I18nContext";
import { PageHead } from "../components/PageHead";
import { PageError, PageLoading } from "../components/DataState";
import { ChartTip } from "../components/charts/ChartTip";
import type { TipState } from "../components/charts/ChartTip";
import type { GraphNodeType, ImpactData } from "../api/types";
import type { DictKey } from "../i18n/dict";

const TCOL: Record<GraphNodeType, string> = {
  comp: "var(--c-apt)", exe: "var(--c-ros)", node: "var(--accent)", topic: "var(--c-pip)", crit: "var(--crit)",
};
const TNAME: Record<GraphNodeType, DictKey> = {
  comp: "lgComp", exe: "lgExe", node: "lgNode", topic: "lgTopic", crit: "lgCrit",
};

/* mockup's chip width heuristic: CJK chars count wider */
function chipW(s: string): number {
  let u = 0;
  for (const ch of s) u += ch.charCodeAt(0) > 0x2e80 ? 1.78 : 1;
  return Math.max(68, Math.round(u * 7.1 + 30));
}

function ReachGraph({ data, sel }: { data: ImpactData["graph"]; sel: number }) {
  const { t } = useI18n();
  const [tip, setTip] = useState<TipState | null>(null);

  const { byId, onPath } = useMemo(() => {
    const byId = Object.fromEntries(data.nodes.map((n) => [n.id, { ...n, w: chipW(n.label) }]));
    const onPath = new Set<string>();
    data.edges.forEach((e) => {
      if (e.paths.includes(sel)) { onPath.add(e.from); onPath.add(e.to); }
    });
    return { byId, onPath };
  }, [data, sel]);

  return (
    <>
      <svg className="graph-svg" viewBox="0 0 880 470" role="img" aria-label="Dependency reachability graph">
        {data.layers.map((L) => (
          <text key={L.label} x={L.x} y={32} className="g-layer" textAnchor="middle">{L.label}</text>
        ))}
        {data.edges.map((e, i) => {
          const a = byId[e.from], b = byId[e.to];
          const sx = a.x + a.w / 2 + 3, tx = b.x - b.w / 2 - 5, mx = (sx + tx) / 2;
          return (
            <path
              key={i}
              d={`M${sx},${a.y} C${mx},${a.y} ${mx},${b.y} ${tx},${b.y}`}
              className={"g-edge" + (e.paths.includes(sel) ? " hl" : "")}
            />
          );
        })}
        {data.nodes.map((n0) => {
          const n = byId[n0.id];
          const hl = onPath.has(n.id);
          const w = n.w, h = 30, x = n.x - w / 2, y = n.y - h / 2;
          return (
            <g
              key={n.id}
              className={"g-node" + (hl ? " hl" : onPath.size ? " dim" : "")}
              onMouseMove={(e) =>
                setTip({
                  x: e.clientX, y: e.clientY,
                  content: (
                    <>
                      <b>{n.label}</b>
                      <div className="row">
                        <span>{t(TNAME[n.type])}</span>
                        {n.vuln && <span style={{ color: "var(--crit)" }}>CVE</span>}
                      </div>
                    </>
                  ),
                })
              }
              onMouseLeave={() => setTip(null)}
            >
              {n.vuln && (
                <rect x={x - 4} y={y - 4} width={w + 8} height={h + 8} rx={3} fill="none"
                  stroke="var(--crit)" strokeWidth={1.2} strokeDasharray="4 3" />
              )}
              <rect
                x={x} y={y} width={w} height={h} rx={2}
                fill={hl ? "var(--accent-wash)" : "var(--surface-2)"}
                stroke={hl ? "var(--accent)" : n.type === "crit" ? "var(--crit)" : "var(--border-strong)"}
                strokeWidth={hl ? 1.6 : n.type === "crit" ? 1.4 : 1}
              />
              <rect x={x + 9} y={n.y - 4} width={8} height={8} fill={TCOL[n.type]} />
              <text x={x + 23} y={n.y + 4} textAnchor="start">{n.label}</text>
              {n.sub && (
                <text x={n.x} y={y + h + 14} textAnchor="middle" fill="var(--ink-3)" style={{ fontSize: 10.5 }}>
                  {n.sub}
                </text>
              )}
            </g>
          );
        })}
      </svg>
      <ChartTip tip={tip} />
    </>
  );
}

export function Impact() {
  const { t, lang } = useI18n();
  const { data, error, loading, refetch } = useApi(getImpact);
  const [sel, setSel] = useState(1);
  const [mode, setMode] = useState<"vuln" | "full">("vuln");

  if (loading) return <PageLoading />;
  if (error || !data) return <PageError error={error} onRetry={refetch} />;

  const selPath = data.paths.find((p) => p.k === sel) ?? data.paths[0];

  return (
    <>
      <PageHead
        code="IM·04"
        title={t("imTitle")}
        sub={t("imSub")}
        actions={
          <div className="pill-time" role="group" aria-label="Graph focus">
            <button aria-pressed={mode === "vuln"} onClick={() => setMode("vuln")}>{t("imVuln")}</button>
            <button aria-pressed={mode === "full"} onClick={() => setMode("full")}>{t("imFull")}</button>
          </div>
        }
      />

      <div className="stat-strip">
        <div className="stat-cell"><b>{data.stats.nodes}</b><span>{t("imNodes")}</span></div>
        <div className="stat-cell"><b>{data.stats.edges}</b><span>{t("imEdges")}</span></div>
        <div className="stat-cell"><b>{(data.stats.coverage * 100).toFixed(1)}%</b><span>{t("imCov")}</span></div>
        <div className="stat-cell">
          <b>{data.stats.candidatePaths}</b>
          <span>{t("imPaths")} <span className="mono">{data.stats.target}</span></span>
        </div>
      </div>

      <div className="grid">
        <div className="card span-8">
          <div className="card-head">
            <h2>{t("imGraphT")}</h2>
            <span className="hint">{data.focus.pkg} · {data.focus.cve}</span>
          </div>
          <div className="graph-wrap">
            {/* full 모드는 경로 하이라이트 없이 전체 그래프를 동일 강조로 표시 */}
            <ReachGraph data={data.graph} sel={mode === "vuln" ? sel : 0} />
          </div>
          <div className="legend">
            <span><i style={{ background: "var(--c-apt)" }} />{t("lgComp")}</span>
            <span><i style={{ background: "var(--c-ros)" }} />{t("lgExe")}</span>
            <span><i style={{ background: "var(--accent)" }} />{t("lgNode")}</span>
            <span><i style={{ background: "var(--c-pip)" }} />{t("lgTopic")}</span>
            <span><i style={{ background: "var(--crit)" }} />{t("lgCrit")}</span>
          </div>
        </div>

        <div className="card span-4">
          <div className="card-head"><h2>{t("imCandT")}</h2><span className="hint">{t("imCandH")}</span></div>
          <div>
            {data.paths.map((p) => (
              <button
                key={p.k}
                className="path-item"
                aria-pressed={mode === "vuln" && p.k === sel}
                onClick={() => { setSel(p.k); setMode("vuln"); }}
              >
                <span className="rt">
                  <span className={`badge ${p.verdict.cls} plain`}>{p.verdict.label[lang]}</span>
                  Path P-{p.k}
                  <span className="cf">{p.confidence.toFixed(2)}</span>
                </span>
                <span className="steps">{p.route}</span>
              </button>
            ))}
          </div>
          <div className="step-detail">
            <div className="sec-lab" style={{ marginTop: 0 }}>
              {lang === "ko" ? `경로 P-${selPath.k} · 증거 체인` : `Path P-${selPath.k} · evidence chain`}
            </div>
            {selPath.steps[lang].map((s, i) => (
              <div className="step" key={i}>
                <span className="step-n">{i + 1}</span>
                <div><b>{s[0]}</b><span>{s[1]}</span></div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </>
  );
}
