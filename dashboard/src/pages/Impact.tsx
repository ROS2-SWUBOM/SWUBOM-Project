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
import type { GraphEdge, GraphNodeType, ImpactData, ImpactPath, VerificationStatus } from "../api/types";
import type { DictKey } from "../i18n/dict";

const TCOL: Record<GraphNodeType, string> = {
  comp: "var(--c-apt)", exe: "var(--c-ros)", node: "var(--accent)", topic: "var(--c-pip)", crit: "var(--crit)",
  finding: "var(--crit)", file: "var(--c-unk)",
};
const TNAME: Record<GraphNodeType, DictKey> = {
  comp: "lgComp", exe: "lgExe", node: "lgNode", topic: "lgTopic", crit: "lgCrit",
  finding: "lgFinding", file: "lgFile",
};
const TORDER: GraphNodeType[] = ["finding", "file", "comp", "exe", "node", "topic", "crit"];

/* CRG v3 검증 상태 → 배지 색. 상태 자체는 CRG 출력값을 그대로 쓴다 */
/* POSSIBLE 은 --high(보라): --med 는 강조색(--accent)과 같은 파랑이라 경로 강조와 구분되지 않는다 */
const VCLS: Record<VerificationStatus, string> = { CONFIRMED: "ok", POSSIBLE: "high", UNRESOLVED: "neutral" };
const VORDER: VerificationStatus[] = ["CONFIRMED", "POSSIBLE", "UNRESOLVED"];

function VBadge({ v }: { v: VerificationStatus }) {
  return <span className={`badge ${VCLS[v]} plain`}>{v}</span>;
}

/* 경로 k 에 속한 엣지를 경로 순서대로 (시작 노드부터 이어 붙임) */
function pathEdges(edges: GraphEdge[], k: number): GraphEdge[] {
  const mine = edges.filter((e) => e.paths.includes(k));
  const targets = new Set(mine.map((e) => e.to));
  const out: GraphEdge[] = [];
  let cur = mine.find((e) => !targets.has(e.from));
  while (cur && out.length < mine.length) {
    out.push(cur);
    const next: string = cur.to;
    cur = mine.find((e) => e.from === next);
  }
  return out.length === mine.length ? out : mine;
}

/* mockup's chip width heuristic: CJK chars count wider */
function chipW(s: string): number {
  let u = 0;
  for (const ch of s) u += ch.charCodeAt(0) > 0x2e80 ? 1.78 : 1;
  return Math.max(68, Math.round(u * 7.1 + 30));
}

const SX = 1200 / 880, SY = 560 / 470; // scale mockup coordinates to the larger hero canvas

function ReachGraph({ data, sel, onEdgeClick }: { data: ImpactData["graph"]; sel: number; onEdgeClick?: (e: GraphEdge) => void }) {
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
          const v = e.verification;
          const on = e.paths.includes(sel);
          return (
            <g
              key={i}
              onMouseMove={v ? (ev) => setTip({
                x: ev.clientX, y: ev.clientY,
                content: (
                  <>
                    <b>{e.kind}</b>
                    <div className="row"><span>{t("imVerif")}</span><span>{v}</span></div>
                    <div className="row"><span>{t("imObs")}</span><span>{e.observation}</span></div>
                    {(e.evidence ?? []).map((x, j) => (
                      <div className="row" key={j}><span>{x.type}</span><span>{x.validation}</span></div>
                    ))}
                  </>
                ),
              }) : undefined}
              onMouseLeave={v ? () => setTip(null) : undefined}
              /* CRG v3 엣지는 클릭(또는 Enter)하면 그 엣지 하나의 근거를 서랍으로 연다 */
              onClick={v && onEdgeClick ? () => { setTip(null); onEdgeClick(e); } : undefined}
              onKeyDown={v && onEdgeClick ? (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); onEdgeClick(e); } } : undefined}
              tabIndex={v && onEdgeClick ? 0 : undefined}
              role={v && onEdgeClick ? "button" : undefined}
              aria-label={v && onEdgeClick ? `${e.kind}: ${a.label} → ${b.label} (${v})` : undefined}
              className={v && onEdgeClick ? "g-edge-btn" : undefined}
            >
              <path
                d={`M${sx},${a.y} C${mx},${a.y} ${mx},${b.y} ${tx},${b.y}`}
                className={"g-edge" + (on ? " hl" : "") + (v ? ` v-${v.toLowerCase()}` : "")}
                pathLength={on ? undefined : 1}
                style={on ? undefined : { animation: "drawPath 1s ease forwards", strokeDasharray: 1, strokeDashoffset: 1, animationDelay: `${(i % 7) * 60}ms` }}
              />
              {v && v !== "CONFIRMED" && (
                /* POSSIBLE/UNRESOLVED 는 색 외에 "?" 표시로도 구분 (색각 이상 대응) */
                <g className={`g-vmark v-${v.toLowerCase()}`} transform={`translate(${mx},${(a.y + b.y) / 2})`}>
                  <circle r={8} />
                  <text y={3.5} textAnchor="middle">?</text>
                </g>
              )}
              {v && <path d={`M${sx},${a.y} C${mx},${a.y} ${mx},${b.y} ${tx},${b.y}`} className="g-edge-hit" />}
            </g>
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
                      {n.sub && <div className="row"><span className="mono">{n.sub}</span></div>}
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

/* 엣지 하나의 근거 (증거 체인 서랍·엣지 클릭 서랍 공용) — CRG 출력 필드를 그대로 표시 */
function EdgeEvidence({ e, title, label }: { e: GraphEdge; title: string; label: (id: string) => string }) {
  const { t } = useI18n();
  return (
    <div className="im-edge">
      <b>{title}</b>
      <span>{label(e.from)} → {label(e.to)}</span>
      <div className="im-edge-st">
        {e.verification && <VBadge v={e.verification} />}
        <span className="badge neutral plain">{e.observation}</span>
      </div>
      {e.kind === "configuration_consumed_by_node" && e.verification === "POSSIBLE" && (
        <p className="im-edge-note">{t("imConsumerTip")}</p>
      )}
      {(e.evidence ?? []).map((x, j) => (
        <dl className="kv im-ev" key={j}>
          <dt>type</dt><dd className="mono">{x.type}</dd>
          <dt>{t("imValid")}</dt><dd className="mono">{x.validation} · {x.observed ? t("imObserved") : t("imInferred")}</dd>
          <dt>artifact</dt><dd className="mono">{x.artifact}</dd>
          <dt>locator</dt><dd className="mono">{x.locator}</dd>
        </dl>
      ))}
    </div>
  );
}

export function Impact() {
  const { t, lang } = useI18n();
  const { data, error, loading, refetch } = useWsApi(getImpact);
  const summary = useWsApi(getSummary);
  const [sel, setSel] = useState(1);
  const [mode, setMode] = useState<"vuln" | "full">("vuln");
  const [chainOpen, setChainOpen] = useState(false);
  const [edgeOpen, setEdgeOpen] = useState<GraphEdge | null>(null);

  if (loading) return <PageLoading />;
  if (error || !data) return <PageError error={error} onRetry={refetch} />;

  const v3 = data.kind === "crg_v3";
  const selPath: ImpactPath = data.paths.find((p) => p.k === sel) ?? data.paths[0];
  const reach = summary.data?.reachability;
  const presentTypes = TORDER.filter((ty) => data.graph.nodes.some((n) => n.type === ty));
  const presentV = VORDER.filter((v) => data.graph.edges.some((e) => e.verification === v));
  const selEdges = v3 ? pathEdges(data.graph.edges, selPath.k) : [];
  const label = (id: string) => data.graph.nodes.find((n) => n.id === id)?.label ?? id;
  const es = data.edgeSummary;
  const limitText = v3 && es
    ? t("imLimitBody")
        .replace("{phase}", data.runtimeCapture?.phase ?? "—")
        .replace("{paths}", String(data.paths.length))
        .replace("{possible}", String(data.paths.filter((p) => p.evidenceStatus === "POSSIBLE").length))
        .replace("{ev}", String((es.validation.VERIFIED ?? 0) + (es.validation.UNVERIFIED ?? 0)))
        .replace("{unv}", String(es.validation.UNVERIFIED ?? 0))
    : "";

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
            <span><b style={{ color: "var(--crit)" }}><Num value={reach.reachable} /></b>{v3 ? t("imPkgUnit") + " " : ""}{t("imReach")}</span>
            <span><b style={{ color: "var(--good)" }}><Num value={reach.verifiedNotReachable} /></b>{t("imNotReach")}</span>
            <span><b style={{ color: "var(--med)" }}><Num value={reach.evidenceMissing} /></b>{t("imNeeds")}</span>
            <span className="sep" />
          </>
        )}
        {v3 ? (
          <>
            <span><b><Num value={data.stats.nodes} /></b>{t("imNodes")}</span>
            <span><b><Num value={data.stats.edges} /></b>{t("imEdges")}</span>
            <span><b><Num value={data.stats.coverage * 100} decimals={1} suffix="%" /></b>{t("imCovV3")}</span>
            <span><b>{data.stats.candidatePaths}</b>{t("imPaths")} <span className="mono">{data.stats.target}</span></span>
          </>
        ) : summary.data && (
          /* 예시 그래프의 stats 는 손으로 만든 값이라 쓰지 않는다 — 실제 스캔 값(상단 띠·SCTS 와 동일 출처)만 표시 */
          <>
            <span><b><Num value={summary.data.scan.graphNodes} /></b>{t("imNodes")}</span>
            <span><b><Num value={summary.data.scan.graphEdges} /></b>{t("imEdges")}</span>
            <span><b><Num value={summary.data.scan.evidenceCoverage * 100} decimals={1} suffix="%" /></b>{t("imCov")}</span>
          </>
        )}
      </div>

      {!v3 && (
        <div className="im-limit im-demo" role="note">
          <b>{t("imDemoT")}</b>
          <span>{t("imDemoBody").replace("{pkg}", data.focus.pkg).replace("{cve}", data.focus.cve)}</span>
        </div>
      )}

      {v3 && limitText && (
        <div className="im-limit" role="note">
          <b>{t("imLimitT")}</b>
          <span>{limitText}</span>
          {data.source && (
            <span className="mono im-src">
              {t("imSource")}: {data.source.branch} @ {data.source.commit} · {data.source.condition}·{data.source.model} · {data.source.run} ({data.source.identicalRuns}{lang === "ko" ? "" : " "}{t("imIdentical")})
            </span>
          )}
        </div>
      )}

      <div className="grid">
        <section className="hero single" style={{ padding: "20px 22px" }}>
          <div className="hero-col">
            <div className="hero-lab">
              {t("imGraphT")}
              <span style={{ color: "var(--ink-3)", fontWeight: 500, letterSpacing: 0, textTransform: "none" }}>
                {data.focus.pkg} · {v3 ? `${t("imFocusFinding")}: ` : ""}{data.focus.cve}
              </span>
              {!v3 && <span className="badge neutral plain" title={t("imDemoTip")}>{t("imDemo")}</span>}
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
                    {p.evidenceStatus && <VBadge v={p.evidenceStatus} />}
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
              <ReachGraph data={data.graph} sel={mode === "vuln" ? sel : 0} onEdgeClick={v3 ? setEdgeOpen : undefined} />
            </div>
            <div className="legend">
              {presentTypes.map((ty) => (
                <span key={ty}><i style={{ background: TCOL[ty] }} />{t(TNAME[ty])}</span>
              ))}
              {presentV.length > 0 && (
                <>
                  <span className="sep" />
                  <span style={{ color: "var(--ink-3)" }}>{t("imStatusLegend")}</span>
                  {presentV.map((v) => <VBadge key={v} v={v} />)}
                  <span style={{ color: "var(--ink-3)", fontSize: 11.5 }}>· {t("imEdgeClickHint")}</span>
                </>
              )}
              <span style={{ marginLeft: "auto", color: "var(--ink-3)" }} className="mono">{selPath.route}</span>
            </div>
          </div>
        </section>

        {v3 && data.findings && (
          <section className="card span-12">
            <div className="card-head">
              <h2>{t("imFindingT")}</h2>
              <span className="hint">{t("imFindingH")}</span>
            </div>
            <div className="im-findings">
              {data.findings.map((f) => {
                const [cls, lab] = (() => {
                  const p = data.paths.find((x) => x.finding === f.reportId);
                  return p ? [p.verdict.cls, p.verdict.label[lang]] : ["neutral", f.impactStatus];
                })();
                return (
                  <div className="im-finding" key={f.reportId}>
                    <div className="im-f-top">
                      <b className="mono">{f.findingId}</b>
                      <span className={`badge ${cls} plain`}>{lab}</span>
                    </div>
                    <dl className="kv">
                      <dt>{t("imSev4")}</dt><dd className="mono">{f.severity}</dd>
                      <dt>impact_status</dt><dd className="mono">{f.impactStatus}</dd>
                      <dt>{t("imScore")}</dt><dd className="mono">{f.impactScore}</dd>
                      <dt>{t("imRisk")}</dt><dd className="mono">{f.riskBand} <span className="im-note">{t("imRiskNote")}</span></dd>
                      <dt>{t("imPathEv")}</dt><dd><VBadge v={f.evidenceStatus} /></dd>
                      <dt>file</dt><dd className="mono">{f.file}</dd>
                    </dl>
                  </div>
                );
              })}
            </div>
          </section>
        )}

        {v3 && data.behavior && (
          <section className="card span-6">
            <div className="card-head">
              <h2>{t("imBehT")}</h2>
              <span className="hint">{t("imBehH")}</span>
            </div>
            <div className="im-tbl-wrap"><table className="tbl im-tbl">
              <thead>
                <tr><th /><th>{t("imBehChange")}</th><th className="num">{t("imBehP95")}</th><th className="num">{t("imBehGoal")}</th></tr>
              </thead>
              <tbody>
                {Object.entries(data.behavior.scenarios).map(([exp, sc]) => (
                  <tr key={exp}>
                    <td className="mono"><b>{exp}</b> <small>×{sc.runs.length}</small></td>
                    <td className="mono im-change">{data.behavior!.change[exp]}</td>
                    <td className="mono num"><b>{sc.cmdVelP95.toFixed(3)}</b></td>
                    <td className="mono num im-goal">{sc.runs.map((r, i) => <span key={i}>{r.goalTimeS?.toFixed(1) ?? "—"}</span>)}</td>
                  </tr>
                ))}
              </tbody>
            </table></div>
            <p className="im-note">{t("imBehNote").replace("{pct}", String(data.behavior.p95ReductionPct))}</p>
            <p className="mono im-src">{t("imSource")}: {data.behavior.source}</p>
            {data.behavior.video && (
              /* 시연 대본 ⑤: 펼칠 때만 로드 (preload none) — 측정 실행이 아니라는 점을 함께 적는다 */
              <details className="im-video">
                <summary>{t("imVideoT")}</summary>
                <video src={data.behavior.video.src} poster={data.behavior.video.poster} controls muted preload="none" playsInline />
                <p className="im-note">{t("imVideoNote")}</p>
                <p className="mono im-src">{t("imSource")}: {data.behavior.video.source} · sha256 {data.behavior.video.sha256.slice(0, 12)}…</p>
              </details>
            )}
          </section>
        )}

        {v3 && data.validation && (
          <section className="card span-6">
            <div className="card-head">
              <h2>{t("imValT")}</h2>
              <span className="hint">{t("imValH")}</span>
            </div>
            <div className="sec-lab" style={{ marginTop: 0 }}>{t("imValCondT")}</div>
            <div className="im-tbl-wrap"><table className="tbl im-tbl">
              <thead>
                <tr><th /><th>{t("imValRuntime")}</th><th>{t("imValConsumer")}</th><th>{t("imValBinding")}</th><th className="num">TP</th><th className="num">{t("imValAbst")}</th><th className="num">Recall</th></tr>
              </thead>
              <tbody>
                {data.validation.conditions.map((c) => (
                  <tr key={c.condition}>
                    <td className="mono"><b>{c.condition}</b></td>
                    <td>{c.runtime ? "✓" : "–"}</td><td>{c.consumerMap ? "✓" : "–"}</td><td>{c.processBinding ? "✓" : "–"}</td>
                    <td className="mono num">{c.tp}</td><td className="mono num">{c.positive_abstention}</td>
                    <td className="mono num"><b>{c.recall.toFixed(0)}%</b></td>
                  </tr>
                ))}
              </tbody>
            </table></div>
            <div className="sec-lab">{t("imValEvalT")}</div>
            <div className="im-tbl-wrap"><table className="tbl im-tbl">
              <thead>
                <tr><th /><th className="num">{t("imValRuns")}</th><th className="num">Finding</th><th className="num">Recall</th><th className="num">F1</th><th className="num">Coverage</th><th className="num">Precision</th></tr>
              </thead>
              <tbody>
                {data.validation.evaluations.map((e) => (
                  <tr key={e.evaluation}>
                    <td>{t(e.evaluation.startsWith("A") ? "imValEvalA" : e.evaluation.startsWith("B") ? "imValEvalB" : "imValEvalC")}</td>
                    <td className="mono num">{e.runs}</td><td className="mono num">{e.findings}</td>
                    <td className="mono num"><b>{e.recall.toFixed(0)}%</b></td>
                    <td className="mono num">{e.f1.toFixed(0)}%</td>
                    <td className="mono num">{e.decision_coverage.toFixed(1)}%</td>
                    <td className="mono num">{e.precision == null ? "—" : `${e.precision.toFixed(0)}%`}</td>
                  </tr>
                ))}
              </tbody>
            </table></div>
            <p className="im-note">{t("imValNote")}</p>
            <p className="mono im-src">{t("imSource")}: {data.validation.source}</p>
          </section>
        )}
      </div>

      <Drawer
        open={chainOpen}
        onClose={() => setChainOpen(false)}
        eyebrow={`Path P-${selPath.k} · ${selPath.verdict.label[lang]} · ${selPath.confidence.toFixed(2)}${selPath.evidenceStatus ? ` · ${selPath.evidenceStatus}` : ""}`}
        title={lang === "ko" ? "증거 체인" : "Evidence chain"}
      >
        <p className="mono" style={{ color: "var(--ink-3)", wordBreak: "break-all" }}>{selPath.route}</p>
        {v3 ? (
          <div className="step-detail" style={{ borderTop: "none", marginTop: 0, paddingTop: 0 }}>
            {selEdges.map((e, i) => (
              <div className="step" key={i}>
                <span className="step-n">{i + 1}</span>
                <EdgeEvidence e={e} title={selPath.steps[lang][i]?.[0] ?? e.kind} label={label} />
              </div>
            ))}
          </div>
        ) : (
          <div className="step-detail" style={{ borderTop: "none", marginTop: 0, paddingTop: 0 }}>
            {selPath.steps[lang].map((st, i) => (
              <div className="step" key={i}>
                <span className="step-n">{i + 1}</span>
                <div><b>{st[0]}</b><span>{st[1]}</span></div>
              </div>
            ))}
          </div>
        )}
        <div className="sec-lab">{t("imPathsT")}</div>
        <div>
          {data.paths.map((p) => (
            <button key={p.k} className="path-item" aria-pressed={p.k === sel} onClick={() => { setSel(p.k); setMode("vuln"); }}>
              <span className="rt">
                <span className={`badge ${p.verdict.cls} plain`}>{p.verdict.label[lang]}</span>
                Path P-{p.k}
                {p.evidenceStatus && <VBadge v={p.evidenceStatus} />}
                <span className="cf">{p.confidence.toFixed(2)}</span>
              </span>
              <span className="steps">{p.route}</span>
            </button>
          ))}
        </div>
      </Drawer>

      {v3 && (
        <Drawer
          open={edgeOpen !== null}
          onClose={() => setEdgeOpen(null)}
          eyebrow={edgeOpen ? `${edgeOpen.kind ?? ""}${edgeOpen.verification ? ` · ${edgeOpen.verification}` : ""}` : ""}
          title={t("imEdgeEvT")}
        >
          {edgeOpen && (
            <>
              <div className="step-detail" style={{ borderTop: "none", marginTop: 0, paddingTop: 0 }}>
                <div className="step">
                  <span className="step-n">•</span>
                  <EdgeEvidence e={edgeOpen} title={edgeOpen.kind ?? ""} label={label} />
                </div>
              </div>
              <div className="sec-lab">{t("imEdgeInPaths")}</div>
              <div>
                {data.paths.filter((p) => edgeOpen.paths.includes(p.k)).map((p) => (
                  <button key={p.k} className="path-item" aria-pressed={p.k === sel}
                    onClick={() => { setSel(p.k); setMode("vuln"); setEdgeOpen(null); setChainOpen(true); }}>
                    <span className="rt">
                      <span className={`badge ${p.verdict.cls} plain`}>{p.verdict.label[lang]}</span>
                      Path P-{p.k}
                      {p.evidenceStatus && <VBadge v={p.evidenceStatus} />}
                      <span className="cf">{p.confidence.toFixed(2)}</span>
                    </span>
                    <span className="steps">{p.route}</span>
                  </button>
                ))}
              </div>
            </>
          )}
        </Drawer>
      )}
    </>
  );
}
