/* 시연용 URL 파라미터 — React 렌더 전에 한 번 적용한다.
 *   ?reset            저장된 워크스페이스·언어·테마 선택을 지우고 기본값(nav2 · 한국어 · 다크)으로 시작
 *   ?ws=nav2-e3       워크스페이스 선택      ?lang=ko|en   ?theme=dark|light
 * 적용 후 주소창에서 파라미터를 지운다(새로고침해도 다시 초기화되지 않게).
 * 예) http://localhost:4173/impact?reset&ws=nav2-e3
 */
const KEYS = { ws: "swubom.ws", lang: "swubom-lang", theme: "swubom-theme" } as const;

export function applyDemoParams(): void {
  let q: URLSearchParams;
  try { q = new URLSearchParams(window.location.search); } catch { return; }
  if (![...q.keys()].some((k) => k === "reset" || k in KEYS)) return;
  try {
    if (q.has("reset")) Object.values(KEYS).forEach((k) => localStorage.removeItem(k));
    const ws = q.get("ws");
    if (ws && /^[\w.-]+$/.test(ws)) localStorage.setItem(KEYS.ws, ws);
    const lang = q.get("lang");
    if (lang === "ko" || lang === "en") localStorage.setItem(KEYS.lang, lang);
    const theme = q.get("theme");
    if (theme === "dark" || theme === "light") localStorage.setItem(KEYS.theme, theme);
  } catch { /* 저장소 차단 시 무시 */ }
  ["reset", ...Object.keys(KEYS)].forEach((k) => q.delete(k));
  const rest = q.toString();
  window.history.replaceState(null, "", window.location.pathname + (rest ? `?${rest}` : "") + window.location.hash);
}
