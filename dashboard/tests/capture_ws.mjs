/* 워크스페이스 × 라우트 스크린샷 (회귀 비교용).
 * 실행: npm run build && node tests/capture_ws.mjs <출력 폴더> [ws,...]
 */
import { spawn } from "node:child_process";
import { mkdirSync, readFileSync } from "node:fs";
import { chromium } from "playwright";

const out = process.argv[2];
if (!out) { console.error("출력 폴더를 지정하세요"); process.exit(1); }
mkdirSync(out, { recursive: true });
const all = JSON.parse(readFileSync(new URL("../public/data/workspaces.json", import.meta.url))).filter((w) => w.hasDetail !== false).map((w) => w.id);
const wsList = process.argv[3] ? process.argv[3].split(",") : all;
const ROUTES = ["/", "/findings", "/impact", "/scts", "/reports", "/assistant"];
const PORT = 4374, BASE = `http://localhost:${PORT}`;
const server = spawn("npx", ["vite", "preview", "--port", String(PORT), "--strictPort"], { cwd: new URL("..", import.meta.url).pathname, stdio: "ignore" });
for (let i = 0; i < 40; i++) { try { if ((await fetch(BASE)).ok) break; } catch {} await new Promise((r) => setTimeout(r, 250)); }
const browser = await chromium.launch();
const errors = [];
try {
  for (const ws of wsList) {
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 1050 }, reducedMotion: "reduce" });
    await ctx.addInitScript((id) => localStorage.setItem("swubom.ws", id), ws);
    const page = await ctx.newPage();
    page.on("pageerror", (e) => errors.push(`${ws}: ${e.message}`));
    page.on("console", (m) => { if (m.type() === "error") errors.push(`${ws}: ${m.text()}`); });
    for (const r of ROUTES) {
      await page.goto(BASE + r, { waitUntil: "networkidle" });
      await page.waitForTimeout(1500);
      await page.screenshot({ path: `${out}/${ws}${r.replace(/\//g, "_") || "_"}.png`, fullPage: true });
    }
    await ctx.close();
  }
} finally { await browser.close(); server.kill(); }
console.log(`captured ${wsList.length} ws × ${ROUTES.length} routes → ${out}`);
if (errors.length) { console.log("errors:\n" + errors.join("\n")); process.exit(1); }
