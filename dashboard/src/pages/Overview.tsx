import { useState } from "react";
import { Link } from "react-router-dom";
import { useWsApi } from "../api/WorkspaceContext";
import { getImpact, getSummary } from "../api/client";
import { useI18n } from "../i18n/I18nContext";
import { PageHead } from "../components/PageHead";
import { PageError, PageLoading } from "../components/DataState";
import { Sparkline } from "../components/charts/Sparkline";
import { Gauge } from "../components/charts/Gauge";
import { LineChart } from "../components/charts/LineChart";
import { Drawer } from "../components/Drawer";
import { Tap } from "../components/Tap";
import { useCountUp } from "../hooks/useCountUp";
import { Num } from "../components/Num";
import { IconCheck, IconCheckCircle, IconCube, IconGauge, IconWarn } from "../components/icons";
import { scanAxis, niceMax, trendHint } from "../utils/time";
import { sctsGrade } from "../utils/sctsGrade";
import { SctsPending } from "../components/SctsPending";
import { SctsFactors } from "../components/SctsFactors";
import type { DictKey } from "../i18n/dict";

interface DemoAction {
  stripe: string;
  titleKey: DictKey; descKey: DictKey; effectKey: DictKey; effect2Key: DictKey;
  to: string;
  meta: string;
}

/* 화면에 그리는 통합 행 모델 — 실측(summary.actions)과 데모(i18n)를 하나로 정규화 */
interface ActionRow {
  key: string;
  stripe: string;
  title: string;
  meta: string;
  effect: string;
  effect2: string;
  desc: string;
  to: string;
}

const SEV_STRIPE = {
  crit: "var(--crit)", high: "var(--high)", med: "var(--med)", low: "var(--low)",
} as const;

const ACTIONS: DemoAction[] = [
  { stripe: "var(--crit)", titleKey: "ac1T", descKey: "ac1D", effectKey: "ac1E", effect2Key: "ac1E2", to: "/assistant", meta: "CVE-2020-14343 · nav2_bt_navigator · /cmd_vel" },
  { stripe: "var(--high)", titleKey: "ac2T", descKey: "ac2D", effectKey: "ac2E", effect2Key: "ac2E2", to: "/findings", meta: "CVE-2021-34141 · nav2_controller" },
  { stripe: "var(--med)", titleKey: "ac3T", descKey: "ac3D", effectKey: "ac3E", effect2Key: "ac3E2", to: "/sbom", meta: "vendor_slam_driver · provenance" },
];

/* 주 단위 스캔 데이터이므로 7d≈최근 2회, 30d≈최근 5회, 90d≈12회 스캔으로 매핑 */
const RANGE_POINTS = { "7d": 2, "30d": 5, "90d": 12 } as const;
type Range = keyof typeof RANGE_POINTS;

const sparkDelta = (spark: number[]): number =>
  spark.length >= 2 ? spark[spark.length - 1] - spark[spark.length - 2] : 0;

function timeAgo(iso: string, lang: "ko" | "en"): string {
  const mins = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000));
  if (mins < 60) return lang === "ko" ? `마지막 스캔 ${mins}분 전` : `last scan ${mins} min ago`;
  const hours = Math.round(mins / 60);
  if (hours < 48) return lang === "ko" ? `마지막 스캔 ${hours}시간 전` : `last scan ${hours} h ago`;
  const days = Math.round(hours / 24);
  return lang === "ko" ? `마지막 스캔 ${days}일 전` : `last scan ${days} d ago`;
}

export function Overview() {
  const { t, lang } = useI18n();
  const { data, error, loading, refetch } = useWsApi(getSummary);
  const impactApi = useWsApi(getImpact);
  const [range, setRange] = useState<Range>("30d");
  const [detail, setDetail] = useState<ActionRow | null>(null);
  const sctsAnim = useCountUp(data?.trust.scts ?? 0, 1100, 2);

  if (loading) return <PageLoading />;
  if (error || !data) return <PageError error={error} onRetry={refetch} />;

  const { kpi, trust, trend, scan, reachability } = data;
  /* 같은 날 여러 번 스캔한 이력은 날짜가 겹치므로 x축을 스캔 번호로, 날짜 범위 토글(7d/30d/90d)은 숨긴다 */
  const axis = scanAxis(trend.labels, scan.scanId);
  const showRange = axis.distinctDates > 1;
  const nPts = showRange ? RANGE_POINTS[range] : trend.labels.length;
  const trOpen = trend.openFindings.slice(-nPts), trCrit = trend.criticalFindings.slice(-nPts);
  const trHint = trendHint(t, trend.labels, Math.min(nPts, trend.labels.length));
  const grade = sctsGrade(trust.scts);
  const pending = trust.status === "pending";
  const v21 = trust.model === "v2.1";
  const im = impactApi.data;
  const v3 = im?.kind === "crg_v3" && im.findings
    ? {
        total: im.findings.length,
        reach: im.findings.filter((f) => f.impactStatus === "critical_interface_reachable").length,
        targets: [...new Set(im.paths.map((p) => p.target).filter(Boolean))].join(", "),
        levels: [...new Set(im.findings.map((f) => f.evidenceStatus))].join(" / "),
      }
    : null;
  /* 실측 Action Center(summary.actions — export_dashboard --findings 산출)가 있으면 우선,
     없으면 i18n 데모 카드로 폴백 */
  const actionRows: ActionRow[] = data.actions
    ? data.actions.map((a, i) => ({
        key: `m-${i}`,
        stripe: SEV_STRIPE[a.severity],
        title: a.title[lang],
        meta: a.effect2[lang],
        effect: a.effect[lang],
        effect2: "",
        desc: a.desc[lang],
        to: a.to,
      }))
    : ACTIONS.map((a) => ({
        key: a.titleKey,
        stripe: a.stripe,
        title: t(a.titleKey),
        meta: a.meta,
        effect: t(a.effectKey),
        effect2: t(a.effect2Key),
        desc: t(a.descKey),
        to: a.to,
      }));
  const pkgDelta = sparkDelta(kpi.packagesSpark);
  const findDelta = sparkDelta(kpi.findingsSpark);
  const sctsDelta = trust.delta;
  const arrow = (d: number) => (d > 0 ? "▲" : d < 0 ? "▼" : "·");

  return (
    <>
      <PageHead
        code="OV·01"
        title={t("ovTitle")}
        sub={<><span>{scan.workspace} · <span className="mono">{scan.workspacePath}</span> · </span>{timeAgo(scan.scannedAt, lang)}</>}
        actions={showRange ? (
          <div className="pill-time" role="group" aria-label="Time range">
            {(Object.keys(RANGE_POINTS) as Range[]).map((r) => (
              <button key={r} aria-pressed={range === r} onClick={() => setRange(r)}>{r}</button>
            ))}
          </div>
        ) : undefined}
      />

      {v3 ? (
        /* CRG v3: finding 단위로 세고, 경로 근거 수준(POSSIBLE 등)을 그대로 밝힌다 — "검증된 경로"라고 단정하지 않음 */
        <div className="ov-concl">
          <span className="lab">{t("ovConclLab")}</span>
          <span>
            {lang === "ko"
              ? <>Finding <b>{v3.total}</b>건 중 <b>{v3.reach}</b>건이 핵심 제어 인터페이스 <span className="mono">{v3.targets}</span>까지 구조적 도달 경로가 있습니다 · 경로 근거 수준 <b>{v3.levels}</b> (확정 아님, 영향 경로 분석에서 근거 확인)</>
              : <><b>{v3.reach}</b> of <b>{v3.total}</b> findings have a structural path to <span className="mono">{v3.targets}</span> · path evidence <b>{v3.levels}</b> (not confirmed; see Impact Analysis for evidence)</>}
          </span>
        </div>
      ) : reachability.reachable > 0 ? (
        <div className="ov-concl">
          <span className="lab">{t("ovConclLab")}</span>
          <span>
            {lang === "ko"
              ? <>진단 <b>{kpi.openFindings}</b>건 중 <b>{reachability.reachable}</b>{t("ovConclRisk")} · {reachability.interfaces[0]} 등 핵심 제어까지 도달 가능한 경로가 있어 우선 조치가 필요합니다.</>
              : <><b>{reachability.reachable}</b> of <b>{kpi.openFindings}</b> open findings {t("ovConclRisk")}. A reachable path leads to {reachability.interfaces[0]} and others. Prioritize these first.</>}
          </span>
        </div>
      ) : (
        <div className="ov-concl safe">
          <span className="lab">{t("ovConclLab")}</span>
          <span>
            {lang === "ko"
              ? <>핵심 제어 인터페이스 <b>{reachability.interfaces.length}</b>개 중 실제 도달 가능한 위협 <b>0</b>건 · 격리 검증 <b>{reachability.verifiedNotReachable}</b>{t("ovConclSafe")}.</>
              : <>Of <b>{reachability.interfaces.length}</b> critical control interfaces, <b>0</b> have a reachable threat. <b>{reachability.verifiedNotReachable}</b> {t("ovConclSafe")}.</>}
          </span>
        </div>
      )}

      <div className="grid">
        {/* HERO — action required + SCTS */}
        <section className="hero">
          <div className="hero-col">
            <div className="hero-lab">
              {t("ovActionsT")} · {actionRows.length}
              <span style={{ color: "var(--ink-3)", fontWeight: 500, letterSpacing: 0, textTransform: "none" }}>{t("acH")}</span>
              <Link className="more" to="/findings">{t("allFind")}</Link>
            </div>
            {actionRows.length === 0 && (
              <div className="iso-line" style={{ marginTop: 8 }}>
                <IconCheck />
                <span>{lang === "ko" ? "이번 스캔에서 조치가 필요한 진단이 없습니다" : "No findings require action in this scan"}</span>
              </div>
            )}
            {actionRows.map((a, i) => (
              <Tap key={a.key} className="act-row" style={{ borderLeftColor: a.stripe, "--i": i } as React.CSSProperties} onClick={() => setDetail(a)} hint={t("ovDetail")} label={a.title}>
                <span className="a-n" style={{ color: a.stripe }}>{String(i + 1).padStart(2, "0")}</span>
                <span className="a-t">
                  {a.title}
                  <small>{a.meta}</small>
                </span>
                <span className="a-eff">
                  <b>{a.effect}</b>
                  {a.effect2 && <span>{a.effect2}</span>}
                </span>
              </Tap>
            ))}
          </div>

          <div className="hero-col split">
            <div className="hero-lab">
              SCTS · Supply-Chain Trust Score
              <Link className="more" to="/scts">{t("ovSctsMore")}</Link>
            </div>
            {pending ? <SctsPending /> : (<>
            <div style={{ display: "flex", alignItems: "center", gap: 22 }}>
              <div className="hero-gauge">
                <Gauge value={trust.scts} size={220} thick={16} />
                <div className="scts-final-num">
                  <b>{sctsAnim.toFixed(2)}</b>
                  <span>SCTS · <span style={{ color: grade.color, fontWeight: 750 }}>{grade.label}</span></span>
                </div>
              </div>
              <div style={{ flex: 1, minWidth: 0, display: "flex", flexDirection: "column", gap: 12 }}>
                <span className={`kpi-delta ${sctsDelta > 0 ? "up" : sctsDelta < 0 ? "down" : "flat"}`} style={{ fontSize: 14 }}>
                  {lang === "ko"
                    ? `${arrow(sctsDelta)} 직전 스캔 대비 ${sctsDelta > 0 ? "+" : ""}${sctsDelta.toFixed(2)}`
                    : `${arrow(sctsDelta)} ${sctsDelta > 0 ? "+" : ""}${sctsDelta.toFixed(2)} vs last scan`}
                </span>
                <p className="hero-note" style={{ margin: 0 }}>
                  {v21 ? t("scV21Short")
                    : lang === "ko"
                    ? <>{t("behavior")} × {trust.behaviorWeight} + {t("impactT")} × {trust.impactWeight} · 마지막 평가 스캔 <span className="mono">#{scan.scanId}</span></>
                    : <>{t("behavior")} × {trust.behaviorWeight} + {t("impactT")} × {trust.impactWeight} · last evaluated at scan <span className="mono">#{scan.scanId}</span></>}
                </p>
                {/* 격리 검증이 0건이면 완화가 적용되지 않으므로 표시하지 않는다 (v2.1 은 Impact 감점 개념이 달라 생략) */}
                {!v21 && reachability.verifiedNotReachable > 0 && (
                  <div className="iso-line">
                    <IconCheck />
                    <span>
                      {lang === "ko"
                        ? `격리 ${reachability.verifiedNotReachable}건 검증 → Impact 감점 완화`
                        : `${reachability.verifiedNotReachable} isolated verified → Impact relief`}
                    </span>
                  </div>
                )}
              </div>
            </div>
            {v21 ? <SctsFactors trust={trust} compact /> : (<>
            <div className="tm-row">
              <span>{t("behavior")}<small>weight × {trust.behaviorWeight}</small></span>
              <div className="tm-track" style={{ height: 14 }}><i className="grow-x" style={{ width: `${trust.behavior * 100}%`, background: "var(--c-apt)" }} /></div>
              <b><Num value={trust.behavior} decimals={2} /></b>
            </div>
            <div className="tm-row">
              <span>{t("impactT")}<small>weight × {trust.impactWeight}</small></span>
              <div className="tm-track" style={{ height: 14 }}><i className="grow-x" style={{ width: `${trust.impact * 100}%`, background: "var(--accent)", animationDelay: "120ms" }} /></div>
              <b><Num value={trust.impact} decimals={2} /></b>
            </div>
            </>)}
            </>)}
          </div>
        </section>

        {/* KPI row */}
        <div className="kpi-row-grid">
          <div className="card kpi">
            <div className="kpi-top"><div className="kpi-ic"><IconCube size={16} /></div><span className="kpi-lab">{t("kPkgs")}</span></div>
            <div className="kpi-row"><span className="kpi-val"><Num value={kpi.packages} /></span><Sparkline data={kpi.packagesSpark} /></div>
            <span className={`kpi-delta ${pkgDelta > 0 ? "up" : pkgDelta < 0 ? "down" : "flat"}`}>
              {lang === "ko" ? `${arrow(pkgDelta)} 직전 스캔 대비 ${pkgDelta > 0 ? "+" : ""}${pkgDelta || "±0"}` : `${arrow(pkgDelta)} ${pkgDelta > 0 ? "+" : ""}${pkgDelta || "±0"} vs last scan`}
            </span>
          </div>
          <div className="card kpi">
            <div className="kpi-top"><div className="kpi-ic"><IconCheckCircle /></div><span className="kpi-lab">{t("kComp")}</span></div>
            <div className="kpi-row"><span className="kpi-val"><Num value={kpi.components} format={(v) => Math.round(v).toLocaleString()} /></span><Sparkline data={kpi.componentsSpark} color="var(--accent-2)" /></div>
            <span className="kpi-delta flat">
              {lang === "ko" ? `증거 커버리지 ${(scan.evidenceCoverage * 100).toFixed(1)}%` : `${(scan.evidenceCoverage * 100).toFixed(1)}% evidence coverage`}
            </span>
          </div>
          <div className="card kpi warn">
            <div className="kpi-top"><div className="kpi-ic"><IconWarn size={16} /></div><span className="kpi-lab">{t("kFind")}</span></div>
            <div className="kpi-row">
              <span className="kpi-val"><Num value={kpi.openFindings} /> <small><span className="badge crit" style={{ verticalAlign: 3 }}>Critical {kpi.criticalFindings}</span></small></span>
              <Sparkline data={kpi.findingsSpark} color="var(--crit)" />
            </div>
            <span className={`kpi-delta ${findDelta < 0 ? "down" : findDelta > 0 ? "up" : "flat"}`}>
              {lang === "ko"
                ? findDelta < 0 ? `▼ 직전 스캔 대비 ${-findDelta}건 해결` : findDelta > 0 ? `▲ 직전 스캔 대비 +${findDelta}건` : "· 직전 스캔과 동일"
                : findDelta < 0 ? `▼ ${-findDelta} resolved vs last scan` : findDelta > 0 ? `▲ +${findDelta} vs last scan` : "· unchanged vs last scan"}
            </span>
          </div>
          <div className="card kpi">
            <div className="kpi-top"><div className="kpi-ic"><IconGauge size={16} /></div><span className="kpi-lab">{t("kScts")}</span></div>
            {pending ? <SctsPending compact /> : (<>
            <div className="kpi-row">
              <span className="kpi-val"><Num value={trust.scts} decimals={2} duration={1100} /></span>
              <span className="kpi-gauge"><Gauge value={trust.scts} size={56} thick={6} /></span>
            </div>
            <span className={`kpi-delta ${sctsDelta > 0 ? "up" : sctsDelta < 0 ? "down" : "flat"}`}>
              {lang === "ko" ? `${arrow(sctsDelta)} 직전 스캔 대비 ${sctsDelta > 0 ? "+" : ""}${sctsDelta.toFixed(2)}` : `${arrow(sctsDelta)} ${sctsDelta > 0 ? "+" : ""}${sctsDelta.toFixed(2)} vs last scan`}
            </span>
            </>)}
          </div>
        </div>

        {/* Findings over time */}
        <div className="card span-12">
          <div className="card-head">
            <h2>{t("fotT")}</h2>
            <span className="hint">{trHint}</span>
            <Link className="more" to="/findings">{t("allFind")}</Link>
          </div>
          <LineChart
            label="Findings over time"
            labels={axis.labels.slice(-nPts)}
            max={niceMax([...trOpen, ...trCrit])}
            height={215}
            xEvery={nPts > 8 ? 2 : 1}
            fmt={(v) => String(Math.round(v))}
            series={[
              { name: "Open", data: trOpen, color: "var(--accent)", area: true },
              { name: "Critical", data: trCrit, color: "var(--crit)" },
            ]}
          />
          <div className="legend">
            <span><i style={{ background: "var(--accent)" }} />Open</span>
            <span><i style={{ background: "var(--crit)" }} />Critical</span>
          </div>
        </div>
      </div>

      <Drawer open={detail != null} onClose={() => setDetail(null)} eyebrow={t("ovActionsT")} title={detail?.title ?? ""}>
        {detail && (
          <>
            <div className="hero-sub" style={{ marginBottom: 16 }}>
              <div><b style={{ color: "var(--accent-ink)", fontSize: 26 }}>{detail.effect}</b><span>{t("effect")}</span></div>
              {detail.effect2 && <div><b style={{ fontSize: 26 }}>{detail.effect2}</b><span>&nbsp;</span></div>}
            </div>
            <p>{detail.desc}</p>
            <div className="sec-lab">{lang === "ko" ? "관련 항목" : "Related"}</div>
            <div className="link-item"><span className="mono">{detail.meta}</span></div>
            <div className="sec-lab">{lang === "ko" ? "바로가기" : "Go to"}</div>
            <Link className="btn primary block" to={detail.to} onClick={() => setDetail(null)}>{t("acBtn")}</Link>
          </>
        )}
      </Drawer>
    </>
  );
}
