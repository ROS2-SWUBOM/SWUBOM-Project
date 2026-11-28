/* SVG → PNG 렌더 (다이어그램 원본 image/pipeline.svg → image/pipeline.png)
 * 실행: node tests/render_svg.mjs <in.svg> <out.png> [scale=1]
 */
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { chromium } from "playwright";

const [, , inp, out, scale = "1"] = process.argv;
if (!inp || !out) { console.error("usage: node tests/render_svg.mjs <in.svg> <out.png> [scale]"); process.exit(1); }
const svg = readFileSync(resolve(inp), "utf8");
const m = /viewBox="0 0 (\d+) (\d+)"/.exec(svg);
const [w, h] = m ? [Number(m[1]), Number(m[2])] : [1680, 1110];
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: Number(scale) });
await page.setContent(`<html><body style="margin:0">${svg}</body></html>`, { waitUntil: "load" });
await page.evaluate(() => document.fonts.ready);
await page.locator("svg").first().screenshot({ path: resolve(out) });
await browser.close();
console.log(`rendered ${out} (${w}×${h} × ${scale})`);
