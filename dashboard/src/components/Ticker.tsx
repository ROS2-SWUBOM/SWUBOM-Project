import { useEffect, useState } from "react";
import { useI18n } from "../i18n/I18nContext";
import type { Lang } from "../i18n/dict";

/* Scan-log ticker, ported from the mockup. Static demo entries with markup.
   Also consumed by the topbar notification popover. */
export const TICKS: Record<Lang, string[]> = {
  ko: [
    "<em>09:42:17</em>SCAN <b>#52</b> 완료 · 구성요소 486개 분석 · 진단 Δ −8",
    "<em>09:42:05</em>런타임 추적 · <b>/cmd_vel</b> 20 Hz 퍼블리셔 검증 (bt_navigator)",
    "<em>09:41:48</em>도달성 판정 · 경로 <b>P-1</b> 신뢰도 0.94 확정 → /cmd_vel",
    "<em>09:41:12</em>SBOM 변경 감지 · <b>transforms3d 0.4.1</b> 추가 (서명 없음)",
    "<em>09:40:56</em>CVE 피드 매칭 · <b>CVE-2020-14343</b> ↔ PyYAML 5.3.1 (CVSS 9.8)",
  ],
  en: [
    "<em>09:42:17</em>SCAN <b>#52</b> complete · 486 components analyzed · findings Δ −8",
    "<em>09:42:05</em>RUNTIME TRACE · <b>/cmd_vel</b> 20 Hz publisher verified (bt_navigator)",
    "<em>09:41:48</em>REACHABILITY · path <b>P-1</b> confidence 0.94 confirmed → /cmd_vel",
    "<em>09:41:12</em>SBOM DIFF · <b>transforms3d 0.4.1</b> added (unsigned)",
    "<em>09:40:56</em>CVE FEED · <b>CVE-2020-14343</b> matched PyYAML 5.3.1 (CVSS 9.8)",
  ],
};

export function Ticker() {
  const { lang } = useI18n();
  const [idx, setIdx] = useState(0);
  const [visible, setVisible] = useState(true);

  useEffect(() => {
    setIdx(0);
    setVisible(true);
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const timer = setInterval(() => {
      setVisible(false);
      setTimeout(() => {
        setIdx((i) => (i + 1) % TICKS[lang].length);
        setVisible(true);
      }, 180);
    }, 3400);
    return () => clearInterval(timer);
  }, [lang]);

  return (
    <div className="ticker" role="log" aria-label="Scan activity">
      <span className="tk-dot" />
      <div
        className="tk-body"
        style={{ opacity: visible ? 1 : 0 }}
        dangerouslySetInnerHTML={{ __html: TICKS[lang][idx] }}
      />
    </div>
  );
}
