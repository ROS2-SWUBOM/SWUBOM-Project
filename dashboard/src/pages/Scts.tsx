import { useWsApi } from "../api/WorkspaceContext";
import { getSummary } from "../api/client";
import { useI18n } from "../i18n/I18nContext";
import { PageHead } from "../components/PageHead";
import { PageError, PageLoading } from "../components/DataState";
import { LineChart } from "../components/charts/LineChart";
import { formatKst, scanAxis, trendHint } from "../utils/time";
import { Gauge } from "../components/charts/Gauge";
import { Disclosure } from "../components/Disclosure";
import { Num } from "../components/Num";
import { IconList, IconShield } from "../components/icons";
import { useCountUp } from "../hooks/useCountUp";
import type { EvidenceMetric } from "../api/types";
import type { DictKey } from "../i18n/dict";
import { SctsPending } from "../components/SctsPending";
import { SctsFactors } from "../components/SctsFactors";
import { sctsGrade } from "../utils/sctsGrade";

function EvidenceTable({ metrics, title, color }: { metrics: EvidenceMetric[]; title: string; color: string }) {
  const { t } = useI18n();
  return (
    <div className="tbl-wrap" style={{ margin: 0, padding: 0 }}>
      <table className="tbl evid-table">
        <thead>
          <tr>
            <th><i style={{ display: "inline-block", width: 8, height: 8, background: color, marginRight: 7, verticalAlign: 0 }} />{title}</th>
            <th className="num">{t("thVal")}</th>
            <th className="num">{t("thW")}</th>
            <th className="num">{t("thContrib")}</th>
          </tr>
        </thead>
        <tbody>
          {metrics.map((m) => (
            <tr key={m.labelKey}>
              <td>{t(m.labelKey as DictKey)}</td>
              <td className="num" style={m.negative ? { color: "var(--crit)" } : undefined}>{m.value}</td>
              <td className="num">{m.weight.toFixed(2)}</td>
              <td className="num" style={m.negative ? { color: "var(--crit)" } : undefined}>{m.contrib}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/* value strings like "0.932", "5 / 5", "−0.30" → 0..1 ratio for the meter */
function ratioOf(v: string): number {
  const frac = v.match(/^(\d+)\s*\/\s*(\d+)$/);
  if (frac) return Number(frac[1]) / Math.max(1, Number(frac[2]));
  const n = parseFloat(v.replace("−", "-"));
  return Number.isFinite(n) ? Math.max(0, Math.min(1, Math.abs(n))) : 0;
}

export function Scts() {
  const { t, lang } = useI18n();
  const { data, error, loading, refetch } = useWsApi(getSummary);
  const sctsAnim = useCountUp(data?.trust.scts ?? 0, 1100, 2);

  if (loading) return <PageLoading />;
  if (error || !data) return <PageError error={error} onRetry={refetch} />;

  if (data.trust.status === "pending") {
    return (
      <>
        <PageHead code="SC·05" title={t("scTitle")} sub={t("scSub")} />
        <SctsPending />
      </>
    );
  }
  /* v2.1(6요소) 외부 계산값: 기존 2요소 화면(Behavior/Impact 근거·추이)과 모델이 달라 별도 화면으로 보여준다 */
  if (data.trust.model === "v2.1") {
    const g = sctsGrade(data.trust.scts);
    return (
      <>
        <PageHead code="SC·05" title={t("scTitle")} sub={<>{t("scV21Short")} · <span className="mono">#{data.scan.scanId} · {formatKst(data.scan.scannedAt)} KST</span></>} />
        <div className="grid">
          <section className="card span-12">
            <div style={{ display: "flex", gap: 28, alignItems: "center", flexWrap: "wrap" }}>
              <div className="hero-gauge">
                <Gauge value={data.trust.scts} size={220} thick={16} />
                <div className="scts-final-num">
                  <b>{sctsAnim.toFixed(2)}</b>
                  <span>SCTS · <span style={{ color: g.color, fontWeight: 750 }}>{g.label}</span></span>
                </div>
              </div>
              <div style={{ flex: 1, minWidth: 280 }}><SctsFactors trust={data.trust} /></div>
            </div>
          </section>
        </div>
      </>
    );
  }
  const { trust, sctsEvidence, trend, reachability, scan, kpi, runtimeSurface } = data;
  const evaluatedAt = formatKst(scan.scannedAt);
  const grade = sctsGrade(trust.scts);
  const ifaceTotal = reachability.interfaces.length;
  const withVerdict = sctsEvidence.impact.find((m) => m.labelKey === "im1")?.value ?? `${ifaceTotal} / ${ifaceTotal}`;

  /* evidence coverage rows: what SCTS actually measured in this scan */
  const coverage: { key: string; label: string; value: string; ratio: number; color: string }[] = [
    { key: "rt", label: t("scCovRuntime"), value: `${(scan.evidenceCoverage * 100).toFixed(1)}%`, ratio: scan.evidenceCoverage, color: "var(--accent)" },
    { key: "if", label: t("scCovIfaces"), value: withVerdict, ratio: ratioOf(withVerdict), color: "var(--accent)" },
    ...sctsEvidence.behavior.filter((m) => !m.negative).map((m) => ({
      key: m.labelKey, label: t(m.labelKey as DictKey), value: m.value, ratio: ratioOf(m.value), color: "var(--c-apt)",
    })),
    ...sctsEvidence.impact.filter((m) => m.labelKey !== "im1").map((m) => ({
      key: m.labelKey, label: t(m.labelKey as DictKey), value: m.value, ratio: ratioOf(m.value), color: "var(--accent)",
    })),
  ];

  return (
    <>
      <PageHead
        code="SC·05"
        title={t("scTitle")}
        sub={<>{t("scSub")} · {t("scLastEval")} <span className="mono">#{scan.scanId} · {evaluatedAt} KST</span></>}
      />

      <section className="def-banner">
        <div className="def-badges">
          <span className="def-pill">{t("scDefEyebrow")}</span>
          <span className="def-pill-label">{t("scDefScoreLab")}</span>
        </div>
        <h3>{t("scDefTitle")}</h3>
        <p>{t("scDefBody")}</p>

        <div className="def-scale-full">
          <div className="def-track-full" />
          <div className="def-marker" style={{ left: `${Math.min(100, Math.max(0, trust.scts * 100))}%` }}>
            <div className="def-tooltip">{trust.scts.toFixed(2)} · {grade.label}</div>
            <div className="def-tick" />
          </div>
        </div>
        <div className="def-scale-labs">
          <span className="risk">{t("scaleLo")}</span>
          <span className="mid">0.5</span>
          <span className="safe">{t("scaleHi")}</span>
        </div>

        <hr className="def-hr" />

        <div className="def-compare">
          <div className="def-compare-col">
            <div className="def-compare-icon"><IconList size={20} /></div>
            <div className="def-compare-title">{t("scDefCmpOldT")}</div>
            <div className="def-compare-desc">{t("scDefCmpOldD")}</div>
          </div>
          <div className="def-compare-col ours">
            <div className="def-compare-icon"><IconShield size={20} /></div>
            <div className="def-compare-title">{t("scDefCmpNewT")}</div>
            <div className="def-compare-desc">{t("scDefCmpNewD")}</div>
          </div>
        </div>
      </section>

      <div className="grid">
        {/* HERO: score + breakdown | method */}
        <section className="hero">
          <div className="hero-col">
            <div className="hero-lab">Supply-Chain Trust Score</div>
            <div style={{ display: "flex", alignItems: "center", gap: 28, flexWrap: "wrap" }}>
              <div className="hero-gauge">
                <Gauge value={trust.scts} size={220} thick={16} />
                <div className="scts-final-num">
                  <b>{sctsAnim.toFixed(2)}</b>
                  <span>SCTS · <span style={{ color: grade.color, fontWeight: 750 }}>{grade.label}</span></span>
                </div>
              </div>
              <div style={{ flex: 1, minWidth: 260, display: "flex", flexDirection: "column", gap: 16 }}>
                <div className="tm-row">
                  <span>{t("behavior")}<small>weight × {trust.behaviorWeight}</small></span>
                  <div className="tm-track"><i className="grow-x" style={{ width: `${trust.behavior * 100}%`, background: "var(--c-apt)" }} /></div>
                  <b><Num value={trust.behavior} decimals={2} /></b>
                </div>
                <div className="tm-row">
                  <span>{t("impactT")}<small>weight × {trust.impactWeight}</small></span>
                  <div className="tm-track"><i className="grow-x" style={{ width: `${trust.impact * 100}%`, background: "var(--accent)", animationDelay: "120ms" }} /></div>
                  <b><Num value={trust.impact} decimals={2} /></b>
                </div>
                <div className="scale-row" style={{ marginTop: -6 }}>
                  <span>{t("scaleLo")}</span><span className="hi">{t("scaleHi")}</span>
                </div>
              </div>
            </div>
            <Disclosure label={t("scCalc")}>
              <p className="hero-note" style={{ marginBottom: 10 }}>
                <span className="mono" style={{ fontSize: 12.5, color: "var(--ink)" }}>
                  {t("scFormula").replace("{bw}", String(trust.behaviorWeight)).replace("{iw}", String(trust.impactWeight))}
                  {" = "}{trust.behaviorWeight} × {trust.behavior.toFixed(2)} + {trust.impactWeight} × {trust.impact.toFixed(2)} = <b>{trust.scts.toFixed(2)}</b>
                </span>
              </p>
              <div style={{ display: "grid", gridTemplateColumns: "1fr", gap: 14 }} className="evid-cols">
                <EvidenceTable metrics={sctsEvidence.behavior} title={t("behavior")} color="var(--c-apt)" />
                <EvidenceTable metrics={sctsEvidence.impact} title={t("impactT")} color="var(--accent)" />
              </div>
            </Disclosure>
          </div>

          <div className="hero-col split">
            <div className="hero-lab">{t("scMethodT")}</div>
            <dl className="method">
              <dt><i style={{ background: "var(--c-apt)" }} />{t("behavior")} <small>× {trust.behaviorWeight}</small></dt>
              <dd>{t("scMethodBeh")}</dd>
              <dt><i style={{ background: "var(--accent)" }} />{t("impactT")} <small>× {trust.impactWeight}</small></dt>
              <dd>
                {t("scMethodImp")}
                <span className="method-ifaces">
                  {reachability.interfaces.map((i) => <code key={i}>{i}</code>)}
                </span>
              </dd>
            </dl>
            <dl className="kv method-kv">
              <dt>{t("scScale")}</dt><dd>{t("scScaleP")}</dd>
              <dt>{t("scGrade")}</dt><dd><span className={`badge ${grade.badge} plain`}>{grade.label}</span> <span style={{ color: "var(--ink-3)", fontSize: 11.5 }}>Good ≥ 0.80 · Fair ≥ 0.61 · Poor ≥ 0.31 · Critical ≤ 0.30</span></dd>
              <dt>{t("scScope")}</dt>
              <dd>{scan.workspace} · {kpi.packages} {lang === "ko" ? "패키지" : "packages"} · {ifaceTotal} {lang === "ko" ? "핵심 인터페이스" : "critical interfaces"}</dd>
              <dt>{t("scLastEval")}</dt><dd className="mono">#{scan.scanId} · {evaluatedAt} KST</dd>
            </dl>
            <div className={`iso-line${reachability.verifiedNotReachable > 0 ? "" : " neutral"}`}>
              <span>
                {reachability.verifiedNotReachable > 0
                  ? (lang === "ko"
                    ? `격리 ${reachability.verifiedNotReachable}건 검증(미도달) → Impact 감점 완화 · 도달 ${reachability.reachable} / 증거 부족 ${reachability.evidenceMissing}`
                    : `${reachability.verifiedNotReachable} isolated (verified not reachable) → Impact deduction relief · ${reachability.reachable} reachable / ${reachability.evidenceMissing} evidence missing`)
                  : (lang === "ko"
                    ? `격리 검증 0건 → 감점 완화 없음 · 도달 ${reachability.reachable} / 증거 부족 ${reachability.evidenceMissing}`
                    : `0 isolated → no deduction relief · ${reachability.reachable} reachable / ${reachability.evidenceMissing} evidence missing`)}
              </span>
            </div>
          </div>
        </section>

        {/* Tool comparison: existing tools vs SWUBOM, mentor-requested bar/matrix */}
        <div className="card span-12">
          <div className="card-head">
            <h2>{t("scCmpT")}</h2>
            <span className="hint">{t("scCmpH")}</span>
          </div>
          <div className="matrix" style={{ "--cols": 3 } as React.CSSProperties}>
            <span className="mx-h">{t("scCmpCapLab")}</span>
            <span className="mx-h">Syft</span>
            <span className="mx-h">Trivy</span>
            <span className="mx-h ours">SWUBOM</span>

            <span className="mx-l">{t("scCmpCap1")}</span>
            <span className="mx-c y">✓</span>
            <span className="mx-c y">✓</span>
            <span className="mx-c ours y">✓</span>

            <span className="mx-l">{t("scCmpCap2")}</span>
            <span className="mx-c n">✕</span>
            <span className="mx-c n">✕</span>
            <span className="mx-c ours y">✓</span>

            <span className="mx-l">{t("scCmpCap3")}</span>
            <span className="mx-c n">✕</span>
            <span className="mx-c n">✕</span>
            <span className="mx-c ours y">✓</span>

            <span className="mx-l">{t("scCmpCap4")}</span>
            <span className="mx-c p" style={{ fontSize: 11 }}>{t("scCmpCountOnly")}</span>
            <span className="mx-c p" style={{ fontSize: 11 }}>{t("scCmpCountOnly")}</span>
            <span className="mx-c ours y" style={{ fontSize: 12 }}>{t("scCmpScore")}</span>
          </div>

          <div className="cmp-row" style={{ marginTop: 18 }}>
            <div className="cmp-lab">{t("scCmpRosT")}</div>
            <div className="cmp-bars">
              <div className="cmp-line">
                <span className="cmp-tool">Syft</span>
                <div className="cmp-track"><i style={{ width: "0%", background: "var(--ink-3)" }} /></div>
                <span className="cmp-val dim">0%</span>
              </div>
              <div className="cmp-line">
                <span className="cmp-tool">Trivy</span>
                <div className="cmp-track"><i style={{ width: "0%", background: "var(--ink-3)" }} /></div>
                <span className="cmp-val dim">0%</span>
              </div>
              <div className="cmp-line ours">
                <span className="cmp-tool">SWUBOM</span>
                <div className="cmp-track"><i className="grow-x" style={{ width: "100%", background: "var(--accent)" }} /></div>
                <span className="cmp-val">100%</span>
              </div>
            </div>
          </div>
          <p className="cmp-foot">{t("scCmpFoot")}</p>
        </div>

        {/* Evidence coverage */}
        <div className="card span-6">
          <div className="card-head">
            <h2>{t("scCovT")}</h2>
            <span className="hint">{t("scCovH")}</span>
          </div>
          <div className="cov-list">
            {coverage.map((c, i) => (
              <div className="cov-row" key={c.key} style={{ "--i": i } as React.CSSProperties}>
                <span className="cov-lab">{c.label}</span>
                <span className="cov-track"><i className="grow-x" style={{ width: `${c.ratio * 100}%`, background: c.color, animationDelay: `${i * 70}ms` }} /></span>
                <b className="cov-val">{c.value}</b>
              </div>
            ))}
          </div>
          <div className="sec-lab" style={{ marginTop: 16 }}>{t("scCovSurface")}</div>
          <div className="hero-sub" style={{ gap: 22 }}>
            <div><b style={{ fontSize: 24 }}><Num value={runtimeSurface.executables} /></b><span>{t("rtExe")}</span></div>
            <div><b style={{ fontSize: 24 }}><Num value={runtimeSurface.launchFiles} /></b><span>{t("rtLaunch")}</span></div>
            <div><b style={{ fontSize: 24 }}><Num value={runtimeSurface.pluginLibs} /></b><span>{t("rtPlugin")}</span></div>
            <div><b style={{ fontSize: 24 }}><Num value={runtimeSurface.msgInterfaces} /></b><span>{t("rtMsg")}</span></div>
          </div>
        </div>

        {/* Trend */}
        <div className="card span-6">
          <div className="card-head">
            <h2>{t("scTrendT")}</h2>
            <span className="hint">{trendHint(t, trend.labels, trend.labels.length, "scTrendH")}</span>
          </div>
          <LineChart
            label="SCTS trend"
            labels={scanAxis(trend.labels, scan.scanId).labels}
            max={1.05}
            height={270}
            fmt={(v) => v.toFixed(2)}
            series={[
              { name: "SCTS", data: trend.scts, color: "var(--accent)", area: true },
              { name: "Behavior", data: trend.behavior, color: "var(--c-apt)" },
              { name: "Impact", data: trend.impact, color: "var(--c-ros)" },
            ]}
          />
          <div className="legend">
            <span><i style={{ background: "var(--accent)" }} />SCTS</span>
            <span><i style={{ background: "var(--c-apt)" }} />{t("behavior")}</span>
            <span><i style={{ background: "var(--c-ros)" }} />{t("impactT")}</span>
          </div>
        </div>
      </div>
    </>
  );
}
