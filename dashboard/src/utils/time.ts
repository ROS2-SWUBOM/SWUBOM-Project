import type { DictKey } from "../i18n/dict";

/* 시각·스캔 축 표시 유틸.
   scannedAt 은 워크스페이스마다 오프셋이 다르다(+09:00 / +00:00).
   문자열을 잘라 "KST"를 붙이면 UTC 시각이 KST 로 잘못 표시되므로 반드시 변환해서 쓴다. */
const KST = new Intl.DateTimeFormat("sv-SE", {
  timeZone: "Asia/Seoul",
  year: "numeric", month: "2-digit", day: "2-digit",
  hour: "2-digit", minute: "2-digit", hour12: false,
});

/** ISO 시각 → "YYYY-MM-DD HH:mm" (KST). 파싱 실패 시 원문 앞 16자. */
export function formatKst(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso.replace("T", " ").slice(0, 16);
  return KST.format(d).replace("T", " ");
}

/** ISO 시각 → "YYYY-MM-DD" (KST) */
export const formatKstDate = (iso: string) => formatKst(iso).slice(0, 10);

/* 추이 차트 x축: 날짜가 겹치면(같은 날 여러 번 스캔) 날짜 대신 스캔 번호(#n)로 표시한다.
   마지막 점이 현재 스캔(scanId)이라는 전제 — trend 는 스캔 순서대로 쌓인다. */
export function scanAxis(labels: string[], scanId: number): { labels: string[]; distinctDates: number } {
  const distinctDates = new Set(labels).size;
  if (distinctDates === labels.length) return { labels, distinctDates };
  return { labels: labels.map((_, i) => `#${scanId - (labels.length - 1 - i)}`), distinctDates };
}

/** 정수 눈금이 떨어지는 y축 최대값 (ticks 등분) */
export function niceMax(values: number[], ticks = 4): number {
  const m = Math.max(0, ...values);
  return Math.max(ticks, Math.ceil((m * 1.2) / ticks) * ticks);
}

/** 추이 카드 부제: "최근 n회 스캔" + 같은 날 실행이면 그 날짜, 1회뿐이면 비교 이력 없음 */
export function trendHint(t: (k: DictKey) => string, labels: string[], n: number, key: "fotH" | "scTrendH" = "fotH"): string {
  const base = t(key).replace("{n}", String(n));
  if (labels.length <= 1) return `${base} · ${t("trSingle")}`;
  if (new Set(labels).size === 1) return base + t("trSameDay").replace("{d}", labels[0]);
  return base;
}
