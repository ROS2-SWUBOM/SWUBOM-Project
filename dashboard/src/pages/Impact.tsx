import { useMemo, useState } from "react";
import { useWsApi } from "../api/WorkspaceContext";
import { getImpact, getSummary } from "../api/client";
import { Drawer } from "../components/Drawer";
import { Num } from "../components/Num";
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

const SX = 1200 / 880, SY = 560 / 470; // scale mockup coordinates to the larger hero canvas

function ReachGraph({ data, sel }: { data: ImpactData["graph"]; sel: number }) {
  const { t } = useI18n();
  const [tip, setTip] = useState<TipState | null>(null);

  const { byId, onPath } = useMemo(() => {
    const byId = Object.fromEntries(data.nodes.map((n) => [n.id, { ...n, x: n.x * SX, y: n.y * SY, w: chipW(n.label) + 10 }]));
    const onPath = new Set<string>();
    data.edges.forEach((e) => {
      if (e.paths.includes(sel)) { onPath.add(e.from); onPath.add(e.to); }
    });
    return { byId, onPath };
  }, [data, sel]);

  return (
    <>
      <svg className="graph-svg" viewBox="0 0 1200 560" role="img" aria-label="Dependency reachability graph">
        {data.layers.map((L) => (
          <text key={L.label} x={L.x * SX} y={34} className="g-layer" textAnchor="middle">{L.label}</text>
        ))}
        {data.edges.map((e, i) => {
          const a = byId[e.from], b = byId[e.to];
          const sx = a.x + a.w / 2 + 3, tx = b.x - b.w / 2 - 5, mx = (sx + tx) / 2;
          return (
            <path
              key={i}
              d={`M${sx},${a.y} C${mx},${a.y} ${mx},${b.y} ${tx},${b.y}`}
              className={"g-edge" + (e.paths.includes(sel) ? " hl" : "")}
              pathLength={e.paths.includes(sel) ? undefined : 1}
              style={e.paths.includes(sel) ? undefined : { animation: "drawPath 1s ease forwards", strokeDasharray: 1, strokeDashoffset: 1, animationDelay: `${(i % 7) * 60}ms` }}
            />
          );
        })}
        {data.nodes.map((n0) => {
          const n = byId[n0.id];
          const hl = onPath.has(n.id);
          const w = n.w, h = 34, x = n.x - w / 2, y = n.y - h / 2;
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
                fill={hl ? "var(--accent-wash)" : n.type === "crit" ? "var(--crit-wash)" : "var(--surface-2)"}
                stroke={n.type === "crit" ? "var(--crit)" : hl ? "var(--accent)" : "var(--border-strong)"}
                strokeWidth={n.type === "crit" ? (hl ? 2.4 : 2) : hl ? 1.6 : 1}
              />
              <rect x={x + 10} y={n.y - 4} width={8} height={8} fill={TCOL[n.type]} />
              <text x={x + 25} y={n.y + 4} textAnchor="start" style={n.type === "crit" ? { fontWeight: 800, fill: "var(--crit)" } : undefined}>{n.label}</text>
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
  const { data, error, loading, refetch } = useWsApi(getImpact);
  const summary = useWsApi(getSummary);
  const [sel, setSel] = useState(1);
  const [mode, setMode] = useState<"vuln" | "full">("vuln");
  const [chainOpen, setChainOpen] = useState(false);

  if (loading) return <PageLoading />;
  if (error || !data) return <PageError error={error} onRetry={refetch} />;

  const selPath = data.paths.find((p) => p.k === sel) ?? data.paths[0];
  const reach = summary.data?.reachability;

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

      <div className="inline-stats">
        {reach && (
          <>
            <span><b style={{ color: "var(--crit)" }}><Num value={reach.reachable} /></b>{t("imReach")}</span>
            <span><b style={{ color: "var(--good)" }}><Num value={reach.verifiedNotReachable} /></b>{t("imNotReach")}</span>
            <span><b style={{ color: "var(--med)" }}><Num value={reach.evidenceMissing} /></b>{t("imNeeds")}</span>
            <span className="sep" />
          </>
        )}
        <span><b><Num value={data.stats.nodes} /></b>{t("imNodes")}</span>
        <span><b><Num value={data.stats.edges} /></b>{t("imEdges")}</span>
        <span><b><Num value={data.stats.coverage * 100} decimals={1} suffix="%" /></b>{t("imCov")}</span>
        <span><b>{data.stats.candidatePaths}</b>{t("imPaths")} <span className="mono">{data.stats.target}</span></span>
      </div>

      <div className="grid">
        <section className="hero single" style={{ padding: "20px 22px" }}>
          <div className="hero-col">
            <div className="hero-lab">
              {t("imGraphT")}
              <span style={{ color: "var(--ink-3)", fontWeight: 500, letterSpacing: 0, textTransform: "none" }}>{data.focus.pkg} · {data.focus.cve}</span>
            </div>
            <div className="path-chips" role="group" aria-label={t("imPathsT")}>
              <span className="hero-lab" style={{ color: "var(--ink-3)" }}>{t("imPathsT")}</span>
              {data.paths.map((p) => (
                <button
                  key={p.k}
                  className="path-item"
                  aria-pressed={mode === "vuln" && p.k === sel}
                  onClick={() => { setSel(p.k); setMode("vuln"); }}
                  title={p.route}
                >
                  <span className="rt">
                    <span className={`badge ${p.verdict.cls} plain`}>{p.verdict.label[lang]}</span>
                    P-{p.k}
                    <span className="cf">{p.confidence.toFixed(2)}</span>
                  </span>
                </button>
              ))}
              <button className="btn" style={{ marginLeft: "auto", padding: "6px 12px", fontSize: 12 }} onClick={() => setChainOpen(true)}>
                {t("imChainBtn")} · P-{selPath.k} ▸
              </button>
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
              <span style={{ marginLeft: "auto", color: "var(--ink-3)" }} className="mono">{selPath.route}</span>
            </div>
          </div>
        </section>
      </div>

      <Drawer
        open={chainOpen}
        onClose={() => setChainOpen(false)}
        eyebrow={`Path P-${selPath.k} · ${selPath.verdict.label[lang]} · ${selPath.confidence.toFixed(2)}`}
        title={lang === "ko" ? "증거 체인" : "Evidence chain"}
      >
        <p className="mono" style={{ color: "var(--ink-3)", wordBreak: "break-all" }}>{selPath.route}</p>
        <div className="step-detail" style={{ borderTop: "none", marginTop: 0, paddingTop: 0 }}>
          {selPath.steps[lang].map((st, i) => (
            <div className="step" key={i}>
              <span className="step-n">{i + 1}</span>
              <div><b>{st[0]}</b><span>{st[1]}</span></div>
            </div>
          ))}
        </div>
        <div className="sec-lab">{t("imPathsT")}</div>
        <div>
          {data.paths.map((p) => (
            <button key={p.k} className="path-item" aria-pressed={p.k === sel} onClick={() => { setSel(p.k); setMode("vuln"); }}>
              <span className="rt">
                <span className={`badge ${p.verdict.cls} plain`}>{p.verdict.label[lang]}</span>
                Path P-{p.k}
                <span className="cf">{p.confidence.toFixed(2)}</span>
              </span>
              <span className="steps">{p.route}</span>
            </button>
          ))}
        </div>
      </Drawer>
    </>
  );
}
