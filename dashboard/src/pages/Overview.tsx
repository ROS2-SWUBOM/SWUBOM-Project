import { useState } from "react";
import { Link } from "react-router-dom";
import { useApi } from "../api/useApi";
import { getSummary } from "../api/client";
import { useI18n } from "../i18n/I18nContext";
import { PageHead } from "../components/PageHead";
import { PageError, PageLoading } from "../components/DataState";
import { Ticker } from "../components/Ticker";
import { Sparkline } from "../components/charts/Sparkline";
import { Gauge } from "../components/charts/Gauge";
import { Donut } from "../components/charts/Donut";
import { LineChart } from "../components/charts/LineChart";
import {
  IconArrowRight, IconCheck, IconCheckCircle, IconCube, IconGauge, IconInfo, IconWarn,
} from "../components/icons";
import type { DictKey } from "../i18n/dict";

const ACTIONS: {
  stripe: string;
  titleKey: DictKey; descKey: DictKey; effectKey: DictKey; effect2Key: DictKey;
  to: string;
}[] = [
  { stripe: "var(--crit)", titleKey: "ac1T", descKey: "ac1D", effectKey: "ac1E", effect2Key: "ac1E2", to: "/assistant" },
  { stripe: "var(--high)", titleKey: "ac2T", descKey: "ac2D", effectKey: "ac2E", effect2Key: "ac2E2", to: "/findings" },
  { stripe: "var(--med)", titleKey: "ac3T", descKey: "ac3D", effectKey: "ac3E", effect2Key: "ac3E2", to: "/sbom" },
];

const SEV_STRIPE = {
  crit: "var(--crit)", high: "var(--high)", med: "var(--med)", low: "var(--low)",
} as const;

/* 주 단위 스캔 데이터이므로 7d≈최근 2회, 30d≈최근 5회, 90d≈12회 스캔으로 매핑 */
const RANGE_POINTS = { "7d": 2, "30d": 5, "90d": 12 } as const;
type Range = keyof typeof RANGE_POINTS;

/* 스파크라인 마지막 두 점의 차 = 직전 스캔 대비 증감 */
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
  const { data, error, loading, refetch } = useApi(getSummary);
  const [range, setRange] = useState<Range>("30d");

  if (loading) return <PageLoading />;
  if (error || !data) return <PageError error={error} onRetry={refetch} />;

  const { kpi, trust, severity, topAffected, ecosystems, runtimeSurface, reachability, trend, scan } = data;
  const sevTotal = severity.critical + severity.high + severity.medium + severity.low;
  const ecoTotal = ecosystems.ros + ecosystems.apt + ecosystems.pip + ecosystems.unknown;
  const maxAffected = Math.max(...topAffected.map((p) => p.findings));
  /* KPI 서브텍스트 — 전부 스캔 데이터에서 파생 (DB 연동 시 자동 갱신) */
  const pkgDelta = sparkDelta(kpi.packagesSpark);
  const findDelta = sparkDelta(kpi.findingsSpark);
  const sctsDelta = trust.delta;
  const reachTotal = reachability.reachable + reachability.verifiedNotReachable + reachability.evidenceMissing;
  const arrow = (d: number) => (d > 0 ? "▲" : d < 0 ? "▼" : "·");

  return (
    <>
      <PageHead
        code="OV·01"
        title={t("ovTitle")}
        sub={<><span>{scan.workspace} · <span className="mono">{scan.workspacePath}</span> · </span>{timeAgo(scan.scannedAt, lang)}</>}
        actions={
          <div className="pill-time" role="group" aria-label="Time range">
            {(Object.keys(RANGE_POINTS) as Range[]).map((r) => (
              <button key={r} aria-pressed={range === r} onClick={() => setRange(r)}>{r}</button>
            ))}
          </div>
        }
      />

      <Ticker />

      <div className="grid">
        {/* KPI row */}
        <div className="card kpi">
          <div className="kpi-top">
            <div className="kpi-ic"><IconCube size={16} /></div>
            <span className="kpi-lab">{t("kPkgs")}</span>
          </div>
          <div className="kpi-row">
            <span className="kpi-val">{kpi.packages}</span>
            <Sparkline data={kpi.packagesSpark} />
          </div>
          <span className={`kpi-delta ${pkgDelta > 0 ? "up" : pkgDelta < 0 ? "down" : "flat"}`}>
            {lang === "ko"
              ? `${arrow(pkgDelta)} 직전 스캔 대비 ${pkgDelta > 0 ? "+" : ""}${pkgDelta || "±0"}`
              : `${arrow(pkgDelta)} ${pkgDelta > 0 ? "+" : ""}${pkgDelta || "±0"} vs last scan`}
          </span>
        </div>

        <div className="card kpi">
          <div className="kpi-top">
            <div className="kpi-ic"><IconCheckCircle /></div>
            <span className="kpi-lab">{t("kComp")}</span>
          </div>
          <div className="kpi-row">
            <span className="kpi-val">{kpi.components}</span>
            <Sparkline data={kpi.componentsSpark} color="var(--accent-2)" />
          </div>
          <span className="kpi-delta flat">
            {lang === "ko"
              ? `증거 커버리지 ${(scan.evidenceCoverage * 100).toFixed(1)}%`
              : `${(scan.evidenceCoverage * 100).toFixed(1)}% evidence coverage`}
          </span>
        </div>

        <div className="card kpi warn">
          <div className="kpi-top">
            <div className="kpi-ic"><IconWarn size={16} /></div>
            <span className="kpi-lab">{t("kFind")}</span>
          </div>
          <div className="kpi-row">
            <span className="kpi-val">
              {kpi.openFindings}{" "}
              <small><span className="badge crit" style={{ verticalAlign: 3 }}>Critical {kpi.criticalFindings}</span></small>
            </span>
            <Sparkline data={kpi.findingsSpark} color="var(--crit)" />
          </div>
          <span className={`kpi-delta ${findDelta < 0 ? "down" : findDelta > 0 ? "up" : "flat"}`}>
            {lang === "ko"
              ? findDelta < 0 ? `▼ 직전 스캔 대비 ${-findDelta}건 해결` : findDelta > 0 ? `▲ 직전 스캔 대비 +${findDelta}건` : "· 직전 스캔과 동일"
              : findDelta < 0 ? `▼ ${-findDelta} resolved vs last scan` : findDelta > 0 ? `▲ +${findDelta} vs last scan` : "· unchanged vs last scan"}
          </span>
        </div>

        <div className="card kpi">
          <div className="kpi-top">
            <div className="kpi-ic"><IconGauge size={16} /></div>
            <span className="kpi-lab">{t("kScts")}</span>
          </div>
          <div className="kpi-row">
            <span className="kpi-val">{trust.scts.toFixed(2)} <small>/ 1.00</small></span>
            <span className="kpi-gauge"><Gauge value={trust.scts} size={66} thick={7} showNum /></span>
          </div>
          <span className={`kpi-delta ${sctsDelta > 0 ? "up" : sctsDelta < 0 ? "down" : "flat"}`}>
            {lang === "ko"
              ? `${arrow(sctsDelta)} 직전 스캔 대비 ${sctsDelta > 0 ? "+" : ""}${sctsDelta.toFixed(2)}`
              : `${arrow(sctsDelta)} ${sctsDelta > 0 ? "+" : ""}${sctsDelta.toFixed(2)} vs last scan`}
          </span>
        </div>

        {/* Action center */}
        <div className="card scts-panel">
          <div className="card-head">
            <h2>{t("acT")}</h2>
            <span className="hint">{t("acH")}</span>
            <Link className="more" to="/findings">{t("allFind")}</Link>
          </div>
          {data.actions?.length
            ? data.actions.map((a) => (
                <div className="action" key={a.effect2[lang]} style={{ borderLeft: `3px solid ${SEV_STRIPE[a.severity]}` }}>
                  <div className="a-body">
                    <b>{a.title[lang]}</b>
                    <span>{a.desc[lang]}</span>
                  </div>
                  <div className="a-eff">
                    <i>{t("effect")}</i>
                    <b>{a.effect[lang]}</b>
                    <span>{a.effect2[lang]}</span>
                  </div>
                  <Link className="btn" to={a.to}>{t("acBtn")}</Link>
                </div>
              ))
            : ACTIONS.map((a) => (
                <div className="action" key={a.titleKey} style={{ borderLeft: `3px solid ${a.stripe}` }}>
                  <div className="a-body">
                    <b>{t(a.titleKey)}</b>
                    <span>{t(a.descKey)}</span>
                  </div>
                  <div className="a-eff">
                    <i>{t("effect")}</i>
                    <b>{t(a.effectKey)}</b>
                    <span>{t(a.effect2Key)}</span>
                  </div>
                  <Link className="btn" to={a.to}>{t("acBtn")}</Link>
                </div>
              ))}
          <div className="trust-strip">
            <div className="ts-gauge">
              <Gauge value={trust.scts} size={126} thick={12} />
              <div className="scts-final-num">
                <b>{trust.scts.toFixed(2)}</b>
                <span>SCTS · <span style={{ color: "var(--good)", fontWeight: 750 }}>{t("good")}</span></span>
              </div>
            </div>
            <div className="ts-meters">
              <div className="ts-row">
                <span>{t("behavior")}</span>
                <div className="trust-meter"><i style={{ width: `${trust.behavior * 100}%`, background: "var(--c-apt)" }} /></div>
                <b>{trust.behavior.toFixed(2)}</b>
              </div>
              <div className="ts-row">
                <span>{t("impactT")}</span>
                <div className="trust-meter"><i style={{ width: `${trust.impact * 100}%`, background: "var(--accent)" }} /></div>
                <b>{trust.impact.toFixed(2)}</b>
              </div>
              <div className="iso-line" style={{ marginBottom: 8 }}>
                <IconCheck />
                <span>
                  {lang === "ko"
                    ? `격리 ${reachability.verifiedNotReachable}건 검증(미도달) → Impact 감점 완화 적용`
                    : `${reachability.verifiedNotReachable} isolated (verified not reachable) → Impact deduction relief applied`}
                </span>
              </div>
              <p className="ts-foot">
                <span className="scale-hint">{t("scaleHint")}</span>
                <span className="mono">
                  SCTS = {trust.behaviorWeight} × Behavior + {trust.impactWeight} × Impact
                </span>
                <Link className="more" to="/scts">{t("tsCalc")}</Link>
              </p>
            </div>
          </div>
        </div>

        {/* Severity distribution */}
        <div className="card span-5">
          <div className="card-head">
            <h2>{t("sevDistT")}</h2>
            <Link className="more" to="/findings">{t("allFind")}</Link>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 20, flexWrap: "wrap" }}>
            <div style={{ flex: "0 0 220px" }}>
              <Donut
                segments={[
                  { name: t("sevC"), value: severity.critical, color: "var(--crit)" },
                  { name: t("sevH"), value: severity.high, color: "var(--high)" },
                  { name: t("sevM"), value: severity.medium, color: "var(--med)" },
                  { name: t("sevL"), value: severity.low, color: "var(--low)" },
                ]}
                total={sevTotal}
                size={210}
                subLabel={lang === "ko" ? "미해결 진단" : "open findings"}
              />
            </div>
            <div className="sev-summary" style={{ flex: 1, minWidth: 170 }}>
              {([
                ["sevC", severity.critical, "var(--crit)"],
                ["sevH", severity.high, "var(--high)"],
                ["sevM", severity.medium, "var(--med)"],
                ["sevL", severity.low, "var(--low)"],
              ] as [DictKey, number, string][]).map(([k, v, c]) => (
                <div className="sev-line" key={k}>
                  <i style={{ background: c }} />
                  <span>{t(k)}</span>
                  <span className="track"><i style={{ width: `${Math.round((v / sevTotal) * 100)}%`, background: c }} /></span>
                  <b>{v}</b>
                </div>
              ))}
            </div>
          </div>
          <div className="sec-lab">{t("topAffT")}</div>
          <div className="top-pkgs">
            {topAffected.map((p) => (
              <div className="top-pkg" key={p.name}>
                <span className="mono">{p.name}</span>
                <span className="track"><i style={{ width: `${Math.round((p.findings / maxAffected) * 100)}%` }} /></span>
                <b>{p.findings}</b>
              </div>
            ))}
          </div>
        </div>

        {/* Findings over time */}
        <div className="card span-7">
          <div className="card-head">
            <h2>{t("fotT")}</h2>
            <span className="hint">{t("fotH")}</span>
          </div>
          <LineChart
            label="Findings over time"
            labels={trend.labels.slice(-RANGE_POINTS[range])}
            max={190}
            xEvery={range === "90d" ? 2 : 1}
            series={[
              { name: "Open", data: trend.openFindings.slice(-RANGE_POINTS[range]), color: "var(--accent)", area: true },
              { name: "Critical", data: trend.criticalFindings.slice(-RANGE_POINTS[range]), color: "var(--crit)" },
            ]}
          />
        </div>

        {/* Ecosystem breakdown */}
        <div className="card span-5">
          <div className="card-head">
            <h2>{t("ecoT")}</h2>
            <span className="hint">{ecoTotal}{lang === "ko" ? "" : " "}{t("ecoH")}</span>
          </div>
          <div className="eco-bar" role="img" aria-label={`ROS ${ecosystems.ros}, apt ${ecosystems.apt}, pip ${ecosystems.pip}, unknown ${ecosystems.unknown}`}>
            <i style={{ width: `${(ecosystems.ros / ecoTotal) * 100}%`, background: "var(--c-ros)" }} />
            <i style={{ width: `${(ecosystems.apt / ecoTotal) * 100}%`, background: "var(--c-apt)" }} />
            <i style={{ width: `${(ecosystems.pip / ecoTotal) * 100}%`, background: "var(--c-pip)" }} />
            <i style={{ width: `${(ecosystems.unknown / ecoTotal) * 100}%`, background: "var(--c-unk)" }} />
          </div>
          <div className="legend">
            <span><i style={{ background: "var(--c-ros)" }} />ROS · {ecosystems.ros}</span>
            <span><i style={{ background: "var(--c-apt)" }} />apt · {ecosystems.apt}</span>
            <span><i style={{ background: "var(--c-pip)" }} />pip · {ecosystems.pip}</span>
            <span><i style={{ background: "var(--c-unk)" }} />{t("unknown")} · {ecosystems.unknown}</span>
          </div>
          <div className="sec-lab" style={{ marginTop: 18 }}>{t("rtT")}</div>
          <div className="rt-strip">
            <div className="rt-cell"><b>{runtimeSurface.executables}</b><span>{t("rtExe")}</span></div>
            <div className="rt-cell"><b>{runtimeSurface.libraries}</b><span>{t("rtLib")}</span></div>
            <div className="rt-cell"><b>{runtimeSurface.launchFiles}</b><span>{t("rtLaunch")}</span></div>
            <div className="rt-cell"><b>{runtimeSurface.pluginLibs}</b><span>{t("rtPlugin")}</span></div>
            <div className="rt-cell"><b>{runtimeSurface.msgInterfaces}</b><span>{t("rtMsg")}</span></div>
          </div>
        </div>

        {/* Reachability */}
        <div className="card span-12">
          <div className="card-head">
            <h2>{t("reachT")}</h2>
            <span className="hint">
              {lang === "ko" ? `등록된 제어 인터페이스 ${reachTotal}개` : `${reachTotal} registered control interfaces`}
              {" · "}<span className="mono">{reachability.interfaces.slice(0, 3).join(" · ")} …</span>
            </span>
            <Link className="more" to="/impact">{t("toImpact")}</Link>
          </div>
          <div className="reach-row">
            <div className="reach-card">
              <div className="reach-ic" style={{ background: "var(--crit-wash)", color: "var(--crit)" }}><IconArrowRight /></div>
              <div><b>{reachability.reachable}</b><span>{t("reach1")}</span></div>
              <span className="badge crit plain" style={{ marginLeft: "auto" }}>{t("reach1B")}</span>
            </div>
            <div className="reach-card">
              <div className="reach-ic" style={{ background: "var(--low-wash)", color: "var(--good)" }}><IconCheck /></div>
              <div><b>{reachability.verifiedNotReachable}</b><span>{t("reach2")}</span></div>
              <span className="badge ok plain" style={{ marginLeft: "auto" }}>{t("reach2B")}</span>
            </div>
            <div className="reach-card">
              <div className="reach-ic" style={{ background: "var(--med-wash)", color: "var(--med)" }}><IconInfo /></div>
              <div><b>{reachability.evidenceMissing}</b><span>{t("reach3")}</span></div>
              <span className="badge med plain" style={{ marginLeft: "auto" }}>{t("reach3B")}</span>
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
