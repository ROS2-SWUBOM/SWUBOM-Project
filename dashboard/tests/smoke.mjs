/* SWUBOM 대시보드 스모크 테스트
 *
 * 검사 항목:
 *  1. 8개 라우트 렌더 + 콘솔/페이지 에러 0
 *  2. 핵심 인터랙션: SBOM 정렬·검색·슬라이드오버, Impact 경로 전환, ⌘K 팔레트, 테마 토글
 *  3. 반응형: 1440/1100/700px에서 가로 오버플로 없음
 *
 * 실행: npm run build && npm run test:smoke
 */
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { chromium } from "playwright";

const PORT = 4373;
const BASE = `http://localhost:${PORT}`;
const ROUTES = ["/", "/sbom", "/findings", "/impact", "/scts", "/reports", "/assistant", "/settings"];
const VIEWPORTS = [
  { width: 1440, height: 1050 },
  { width: 1100, height: 900 },
  { width: 700, height: 900 },
];

if (!existsSync(new URL("../dist/index.html", import.meta.url))) {
  console.error("dist/ 가 없습니다 — 먼저 `npm run build` 를 실행하세요.");
  process.exit(1);
}

const server = spawn("npx", ["vite", "preview", "--port", String(PORT), "--strictPort"], {
  cwd: new URL("..", import.meta.url).pathname,
  stdio: "ignore",
});

async function waitForServer() {
  for (let i = 0; i < 40; i++) {
    try {
      const res = await fetch(BASE);
      if (res.ok) return;
    } catch { /* not up yet */ }
    await new Promise((r) => setTimeout(r, 250));
  }
  throw new Error("preview 서버가 시작되지 않았습니다");
}

const failures = [];
const check = (ok, label) => {
  console.log(`${ok ? "  ✓" : "  ✗"} ${label}`);
  if (!ok) failures.push(label);
};

try {
  await waitForServer();
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: VIEWPORTS[0] });

  const errors = [];
  page.on("console", (m) => { if (m.type() === "error") errors.push(`console: ${m.text()}`); });
  page.on("pageerror", (e) => errors.push(`pageerror: ${e}`));

  console.log("[1] 라우트 렌더");
  for (const route of ROUTES) {
    await page.goto(BASE + route, { waitUntil: "networkidle" });
    const hasContent = await page.locator(".content, .chat-shell").first().isVisible();
    check(hasContent, `${route} 렌더`);
  }
  check(errors.length === 0, `콘솔·페이지 에러 0건${errors.length ? ` — ${errors[0]}` : ""}`);

  console.log("[2] 인터랙션");
  await page.goto(BASE + "/sbom", { waitUntil: "networkidle" });
  const firstName = await page.locator("tbody tr td").first().innerText();
  await page.click("th.sortable"); // name 정렬 방향 반전
  const afterSort = await page.locator("tbody tr td").first().innerText();
  check(firstName !== afterSort, "SBOM 테이블 정렬 반전");

  await page.fill(".tbl-search input", "amcl");
  const rows = await page.locator("tbody tr").count();
  check(rows >= 1 && rows <= 5, `SBOM 검색 필터 (amcl → ${rows}행)`);
  await page.fill(".tbl-search input", "");

  await page.click("tbody tr");
  check(await page.locator(".slideover.open").isVisible(), "슬라이드오버 열림");
  await page.keyboard.press("Escape");

  await page.goto(BASE + "/impact", { waitUntil: "networkidle" });
  await page.click(".path-item:nth-child(3)");
  check(
    (await page.locator(".path-item:nth-child(3)").getAttribute("aria-pressed")) === "true",
    "Impact 경로 전환",
  );

  await page.keyboard.press("Control+k");
  check(await page.locator(".cmdk").isVisible(), "⌘K 팔레트 열림");
  await page.fill(".cmdk input", "bt_navigator");
  // 팔레트 첫 오픈 시 데이터 소스(fetch)가 비동기 로딩되므로 결과 렌더를 대기
  const items = await page
    .waitForSelector(".cmdk-item", { timeout: 3000 })
    .then(() => page.locator(".cmdk-item").count())
    .catch(() => 0);
  check(items >= 1, `팔레트 검색 결과 (${items}건)`);
  await page.keyboard.press("Escape");

  await page.click('button[aria-label="Toggle theme"]');
  const theme = await page.evaluate(() => document.documentElement.getAttribute("data-theme"));
  check(theme === "light", "테마 토글 (dark → light)");
  await page.click('button[aria-label="Toggle theme"]');

  console.log("[3] 반응형 — 가로 오버플로");
  for (const vp of VIEWPORTS) {
    await page.setViewportSize(vp);
    for (const route of ["/", "/sbom", "/impact"]) {
      await page.goto(BASE + route, { waitUntil: "networkidle" });
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      );
      check(overflow <= 1, `${vp.width}px ${route} (overflow ${overflow}px)`);
    }
  }
  console.log("[4] CRG v3 워크스페이스 (nav2-e3)");
  await page.setViewportSize(VIEWPORTS[0]);
  await page.evaluate(() => localStorage.setItem("swubom.ws", "nav2-e3"));
  for (const route of ROUTES) {
    await page.goto(BASE + route, { waitUntil: "networkidle" });
    check(await page.locator(".content, .chat-shell").first().isVisible(), `nav2-e3 ${route} 렌더`);
  }
  await page.goto(BASE + "/impact", { waitUntil: "networkidle" });
  check(await page.locator(".im-limit").isVisible(), "한계 배너 표시");
  check((await page.locator(".g-vmark.v-possible").count()) >= 1, "POSSIBLE 엣지 표시(?)");
  check((await page.locator(".im-finding").count()) === 2, "finding 카드 2개");
  check((await page.locator(".hero-lab .badge.neutral").count()) === 0, "실측 데이터에 예시 배지 없음");
  check((await page.locator(".im-tbl").count()) === 3, "P1 동작·지표 패널 (표 3개)");
  check((await page.locator(".content").innerText()).includes("60%"), "기존 Recall 60% 함께 표시");
  await page.click(".path-chips .btn");
  check((await page.locator(".drawer .im-ev").count()) >= 3, "증거 체인에 엣지별 근거 표시");
  await page.keyboard.press("Escape");
  await page.goto(BASE + "/scts", { waitUntil: "networkidle" });
  check(await page.locator(".scts-pending").isVisible(), "SCTS 미산출 표시 (다른 워크스페이스 값 없음)");
  await page.goto(BASE + "/assistant", { waitUntil: "networkidle" });
  check(await page.locator(".im-llm-text").isVisible(), "P1 LLM 설명 카드 (라벨 포함)");
  check(await page.locator(".im-llm-label").isVisible(), "LLM 생성 문장 라벨");
  check(!(await page.locator(".content").innerText()).includes("0.65"), "Nav2 SCTS 값(0.65) 미노출");
  for (const vp of VIEWPORTS) {
    await page.setViewportSize(vp);
    await page.goto(BASE + "/impact", { waitUntil: "networkidle" });
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    check(overflow <= 1, `nav2-e3 ${vp.width}px /impact (overflow ${overflow}px)`);
  }
  await page.evaluate(() => localStorage.removeItem("swubom.ws"));
  await page.setViewportSize(VIEWPORTS[0]);
  await page.goto(BASE + "/impact", { waitUntil: "networkidle" });
  check((await page.locator(".hero-lab .badge.neutral").count()) === 1, "기본(nav2) 워크스페이스: 예시 데이터 배지");

  check(errors.length === 0, `전체 세션 에러 0건${errors.length ? ` — ${errors[0]}` : ""}`);

  await browser.close();
} finally {
  server.kill();
}

if (failures.length) {
  console.error(`\n실패 ${failures.length}건`);
  process.exit(1);
}
console.log("\n스모크 테스트 전체 통과");
