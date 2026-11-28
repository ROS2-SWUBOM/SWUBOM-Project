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
  check(await page.evaluate(() => [...document.querySelectorAll(".im-tbl-wrap")].every((e) => e.scrollWidth <= e.clientWidth + 1)), "D1 동작·지표 표가 카드 안에서 잘리지 않음");
  check((await page.locator(".content").innerText()).includes("60%"), "기존 Recall 60% 함께 표시");
  await page.click(".path-chips .btn");
  check((await page.locator(".drawer .im-ev").count()) >= 3, "증거 체인에 엣지별 근거 표시");
  await page.keyboard.press("Escape");
  // 3: 엣지 클릭 → 그 엣지 하나의 근거 서랍 (POSSIBLE 엣지 = "?" 표시가 있는 엣지)
  await page.locator(".g-edge-btn:has(.g-vmark)").first().click({ force: true });
  {
    const dr = page.locator(".drawer.open, .drawer[aria-hidden='false'], .drawer").filter({ hasText: /엣지 근거|Edge evidence/ });
    check(await dr.isVisible(), "엣지 클릭 → 엣지 근거 서랍");
    check((await dr.innerText()).includes("POSSIBLE") && (await dr.locator(".im-ev").count()) >= 1, "엣지 근거 서랍에 상태·근거 표시");
  }
  await page.keyboard.press("Escape");
  // 5: 주행 영상 (펼침 → 파일 실제 제공)
  await page.locator(".im-video summary").click();
  {
    const src = await page.locator(".im-video video").getAttribute("src");
    const res = await page.request.get(BASE + src);
    check(res.ok() && (res.headers()["content-type"] ?? "").includes("video"), `주행 영상 제공 (${src})`);
  }
  await page.goto(BASE + "/scts", { waitUntil: "networkidle" });
  check(await page.locator(".scts-pending").isVisible(), "SCTS 미산출 표시 (다른 워크스페이스 값 없음)");
  // 4: 민서 SCTS v2.1(6요소) 회신이 들어온 경우를 가정해 summary 를 가로채 화면을 확인 (실데이터는 pending 유지)
  await page.route("**/data/ws/nav2-e3/summary.json", async (route) => {
    const res = await route.fetch(); const j = await res.json();
    j.trust = { scts: 0.5, behavior: 0, impact: 0, behaviorWeight: 0, impactWeight: 0, delta: 0, status: "measured", model: "v2.1", source: "smoke-fixture",
      factors: [{ key: "a", label: { ko: "요소A", en: "Factor A" }, value: 0.3, weight: 0.5 }, { key: "b", label: { ko: "요소B", en: "Factor B" }, value: 0.7, weight: 0.5 }] };
    await route.fulfill({ response: res, json: j });
  });
  await page.goto(BASE + "/scts", { waitUntil: "networkidle" });
  check((await page.locator(".scts-factors .tm-row").count()) === 2, "SCTS v2.1 회신 시 6요소 막대 화면 (fixture)");
  await page.goto(BASE + "/", { waitUntil: "networkidle" });
  check(await page.locator(".hero .scts-factors").isVisible() && !(await page.locator(".hero").first().innerText()).includes("Behavior Trust"), "SCTS v2.1 회신 시 종합 현황에 2요소 막대 대신 요소 막대");
  await page.unroute("**/data/ws/nav2-e3/summary.json");
  await page.goto(BASE + "/assistant", { waitUntil: "networkidle" });
  check(await page.locator(".im-llm-text").isVisible(), "P1 LLM 설명 카드 (라벨 포함)");
  check(await page.locator(".im-llm-label").isVisible(), "LLM 생성 문장 라벨");
  check(!(await page.locator(".content").innerText()).includes("0.65"), "Nav2 SCTS 값(0.65) 미노출");
  await page.goto(BASE + "/sbom", { waitUntil: "networkidle" });
  check(await page.locator(".nis-pending").isVisible(), "A4 NIS 미산출 표시 (설계 기준값 대체 없음)");
  check(!(await page.locator(".hero-sub").first().isVisible().catch(() => false)) || (await page.locator(".hero-sub").count()) === 0, "D3 실행 표면은 '범위 밖' 안내 (0 표시 없음)");
  check(!(await page.locator(".content").innerText()).includes("국정원 규제 충족"), "A4 규제 충족 배지 미노출");
  await page.goto(BASE + "/reports", { waitUntil: "networkidle" });
  {
    const txt = await page.locator(".paper").innerText();
    check(!txt.includes("검증된 도달") && !txt.includes("감점 완화가 적용"), "A3 리포트 요약에 '검증된'·'완화 적용' 없음");
    check(txt.includes("POSSIBLE"), "A3 리포트 요약에 경로 근거 수준(POSSIBLE)");
  }
  await page.goto(BASE + "/impact", { waitUntil: "networkidle" });
  check(!(await page.locator(".path-chips").innerText()).includes("도달 가능"), "A5 경로 칩 '구조적 도달' 라벨");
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
  check(await page.locator(".im-demo").isVisible(), "A1 기본(nav2) 예시 그래프 안내 배너");
  await page.waitForTimeout(1500); // Num 카운트업 애니메이션 대기
  check((await page.locator(".inline-stats").innerText()).includes("478"), "A1 노드 수는 실제 스캔 값(478)");
  await page.goto(BASE + "/assistant", { waitUntil: "networkidle" });
  check(await page.locator(".chat-demo-note").isVisible(), "A2 어시스턴트 예시 대본 안내");
  check(!(await page.locator(".chat-shell").innerText()).includes("#52"), "A2 가짜 스캔 번호(#52) 미노출");
  await page.goto(BASE + "/", { waitUntil: "networkidle" });
  check(!(await page.locator(".content").innerText()).includes("검증된 경로"), "A3 종합 현황 '검증된 경로' 문구 없음");
  check((await page.locator(".iso-line").count()) === 0, "A3 격리 0건이면 감점 완화 박스 숨김");
  check(!(await page.locator(".live-chip").innerText()).includes("LIVE"), "B8 스캔 칩에 LIVE 없음");
  check(!(await page.locator(".card", { hasText: /진단 추이|Findings over time/ }).innerText()).includes("12주"), "B7 추이 부제에 '12주' 없음");
  check((await page.locator(".card", { hasText: /진단 추이|Findings over time/ }).innerText()).includes("#7"), "B7 같은 날 스캔은 x축 스캔 번호(#7)");
  await page.goto(BASE + "/settings", { waitUntil: "networkidle" });
  check(!(await page.locator(".content").innerText()).includes("scan-52"), "B4 설정에 가짜 스냅샷(scan-52) 없음");
  check((await page.locator(".content button:disabled").count()) >= 4, "C4 연결 안 된 설정 컨트롤 비활성");
  await page.evaluate(() => localStorage.setItem("swubom.ws", "nav2-e3"));
  await page.goto(BASE + "/scts", { waitUntil: "networkidle" });
  await page.goto(BASE + "/reports", { waitUntil: "networkidle" });
  check((await page.locator(".paper").innerText()).includes("12:59"), "B6 nav2-e3 스캔 시각 KST 변환 (03:59Z → 12:59)");
  check(await page.locator(".rp-actions .btn.primary").isDisabled(), "C2 PDF 없는 워크스페이스는 생성 버튼 비활성 + 이유 표시");
  {
    const [dl] = await Promise.all([page.waitForEvent("download"), page.click(".rp-actions .btn:not(.primary)")]);
    const body = await (await dl.createReadStream()).toArray().then((c) => Buffer.concat(c).toString("utf8"));
    let bom = null; try { bom = JSON.parse(body); } catch { /* HTML */ }
    check(bom?.bomFormat === "CycloneDX", "C1 SBOM 내보내기가 HTML 이 아닌 CycloneDX JSON");
  }
  await page.evaluate(() => localStorage.removeItem("swubom.ws"));

  console.log("[5] 시연 초기화 URL (?reset)");
  await page.evaluate(() => { localStorage.setItem("swubom.ws", "picar-b"); localStorage.setItem("swubom-lang", "en"); localStorage.setItem("swubom-theme", "light"); });
  await page.goto(BASE + "/impact?reset&ws=nav2-e3", { waitUntil: "networkidle" });
  {
    const st = await page.evaluate(() => [localStorage.getItem("swubom.ws"), localStorage.getItem("swubom-lang"), localStorage.getItem("swubom-theme"), location.search]);
    check(st[0] === "nav2-e3" && st[1] === "ko" && st[2] === "dark" && st[3] === "", `?reset&ws= 적용 후 주소 정리 (${JSON.stringify(st)})`);
    check(await page.locator(".im-limit").isVisible() && (await page.evaluate(() => document.documentElement.getAttribute("data-theme"))) === "dark", "초기화 후 nav2-e3 · 다크 · 한국어로 시작");
  }
  await page.goto(BASE + "/?reset", { waitUntil: "networkidle" });
  check((await page.evaluate(() => localStorage.getItem("swubom.ws"))) === null, "?reset 만 주면 기본 워크스페이스(nav2)");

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
