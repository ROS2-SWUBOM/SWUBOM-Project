/* SCTS 등급 — ros2_sbom/report/scts_calculator.py 의 RISK_BAND 와 동일 경계.
   risk = 1 − SCTS:  none·low (< 0.20) → Good · medium (0.20–0.39) → Fair ·
   high (0.40–0.69) → Poor · critical (≥ 0.70) → Critical */
export type SctsGradeKey = "good" | "fair" | "poor" | "critical";

export interface SctsGrade {
  key: SctsGradeKey;
  label: string;        // 표시 라벨 (양 언어 공통)
  color: string;        // CSS 색 토큰
  badge: string;        // .badge 변형 클래스
}

const GRADES: Record<SctsGradeKey, Omit<SctsGrade, "key">> = {
  good: { label: "Good", color: "var(--good)", badge: "ok" },
  fair: { label: "Fair", color: "var(--med)", badge: "med" },
  poor: { label: "Poor", color: "var(--high)", badge: "high" },
  critical: { label: "Critical", color: "var(--crit)", badge: "crit" },
};

export function sctsGrade(scts: number): SctsGrade {
  const risk = 1 - scts;
  const key: SctsGradeKey =
    risk >= 0.70 ? "critical" : risk >= 0.40 ? "poor" : risk >= 0.20 ? "fair" : "good";
  return { key, ...GRADES[key] };
}
