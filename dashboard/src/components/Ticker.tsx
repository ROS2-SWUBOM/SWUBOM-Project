import { useEffect, useState } from "react";
import { useWsApi } from "../api/WorkspaceContext";
import { getSummary } from "../api/client";
import { useI18n } from "../i18n/I18nContext";
import type { Lang } from "../i18n/dict";
import type { Summary } from "../api/types";

/* Scan-log ticker entries, derived from the current scan's summary data
   so they stay correct when the backend/DB is swapped in.
   Also consumed by the topbar notification popover. */
export function buildTicks(s: Summary, lang: Lang): string[] {
  const cov = (s.scan.evidenceCoverage * 100).toFixed(1);
  const delta = `${s.trust.delta >= 0 ? "+" : ""}${s.trust.delta.toFixed(2)}`;
  const r = s.reachability;
  const pending = s.trust.status === "pending";
  if (lang === "ko") {
    return [
      `SCAN <b>#${s.scan.scanId}</b> 완료 · 구성요소 ${s.kpi.components}개 분석 · 미해결 진단 ${s.kpi.openFindings}건`,
      `증거 커버리지 <b>${cov}%</b> · 그래프 ${s.scan.graphNodes}N / ${s.scan.graphEdges}E`,
      `핵심 인터페이스 도달성 · 도달 <b>${r.reachable}</b> / 격리 <b>${r.verifiedNotReachable}</b> / 증거부족 <b>${r.evidenceMissing}</b>`,
      pending ? "SCTS <b>미산출</b>" : `SCTS <b>${s.trust.scts.toFixed(2)}</b> · 직전 스캔 대비 ${delta}`,
    ];
  }
  return [
    `SCAN <b>#${s.scan.scanId}</b> complete · ${s.kpi.components} components analyzed · ${s.kpi.openFindings} open findings`,
    `EVIDENCE COVERAGE <b>${cov}%</b> · graph ${s.scan.graphNodes}N / ${s.scan.graphEdges}E`,
    `REACHABILITY · <b>${r.reachable}</b> reachable / <b>${r.verifiedNotReachable}</b> isolated / <b>${r.evidenceMissing}</b> evidence missing`,
    pending ? "SCTS <b>not computed</b>" : `SCTS <b>${s.trust.scts.toFixed(2)}</b> · ${delta} vs previous scan`,
  ];
}

export function Ticker() {
  const { lang } = useI18n();
  const { data } = useWsApi(getSummary);
  const [idx, setIdx] = useState(0);
  const [visible, setVisible] = useState(true);
  const count = data ? buildTicks(data, lang).length : 0;

  useEffect(() => {
    setIdx(0);
    setVisible(true);
    if (!count || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const timer = setInterval(() => {
      setVisible(false);
      setTimeout(() => {
        setIdx((i) => (i + 1) % count);
        setVisible(true);
      }, 180);
    }, 3400);
    return () => clearInterval(timer);
  }, [lang, count]);

  if (!data) return null;
  const ticks = buildTicks(data, lang);

  return (
    <div className="ticker" role="log" aria-label="Scan activity">
      <span className="tk-dot" />
      <div
        className="tk-body"
        style={{ opacity: visible ? 1 : 0 }}
        dangerouslySetInnerHTML={{ __html: ticks[Math.min(idx, ticks.length - 1)] }}
      />
    </div>
  );
}
