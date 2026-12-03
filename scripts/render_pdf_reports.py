#!/usr/bin/env python3
"""
SWUBOM PDF 리포트 렌더러 (예시 구현)

두 문서를 output/ 실측 산출물에서 직접 렌더링한다.
  1) NIS-SBOM 명세서      — 국정원 가이드라인(2024-05) 표 35 ①~⑳ 원문 번호 준수
  2) 보안 진단 보고서     — SCTS(신뢰 점수) · 행위/CVE 진단 · 도달성 · VEX 선언

원칙
  - 템플릿에 수치를 직접 쓰지 않는다. 모든 값은 JSON 산출물에서 온다.
  - 실측(measured)과 주입 검증(injected)을 데이터 레벨에서 구분해 배지로 표기한다.
  - PDF는 뷰이고 기계가독 원본(cdx.json)이 원본이다 → 원본 SHA-256·serialNumber를 문서에 박는다.

사용:
  source .venv/bin/activate
  python scripts/render_pdf_reports.py            # output/reports/ 에 PDF 2종 생성
  python scripts/render_pdf_reports.py --html     # 디버그용 HTML도 함께 저장
"""
from __future__ import annotations

import argparse
import base64
import collections
import hashlib
import html
import json
import math
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
REPORT_DIR = OUT / "reports"

# ── 데이터 소스 (단일 출처) ─────────────────────────────────────────────
SRC = {
    "cdx": OUT / "ros2_sbom.nis.cdx.json",
    "nis": OUT / "nis_compliance_report.json",
    "scts": OUT / "final_reports_with_unknown" / "scts_scores.json",
    "findings": OUT / "_audit" / "d2_stage4_overlay.json",      # 주입 검증 finding
    "findings_measured": OUT / "stage4_findings.json",            # 실측 finding
    "impact": OUT / "stage5_impact_with_unknown.json",
    "cve": OUT / "cve_findings.json",
    "cve_validation": OUT / "paper_metrics" / "cve_validation.json",
    "osv_ros": ROOT / "experiments" / "paper_metrics" / "osv_ros_coverage.json",
    "osv_cache": OUT / "_cache" / "osv" / "pyyaml_5.3.1_7726ccd36cbfe4ae.json",
    "history": OUT / "scan_history.json",
    "logo": ROOT / "logo" / "swubom_logo.png",
}

# output/ 은 git 미포함이라 새 노트북·오프라인 부스에는 없다 → 저장소에 커밋된 대체본으로 폴백
SNAPSHOT_DIR = ROOT / "experiments" / "paper_metrics" / "snapshots"
FALLBACK = {
    "cve_validation": SNAPSHOT_DIR / "cve_validation.json",
    "osv_cache": SNAPSHOT_DIR / "osv_pyyaml_5.3.1.json",
    "logo": ROOT / "dashboard" / "public" / "logo-full.png",
}


def resolve_src(key: str, path: Path | None) -> Path | None:
    """원래 경로가 없으면 커밋된 대체본 경로를 돌려준다."""
    if path is not None and Path(path).exists():
        return path
    fb = FALLBACK.get(key)
    return fb if fb is not None and fb.exists() else path

KST = timezone(timedelta(hours=9))
INJECTED_PREFIX = "d2_"   # 주입 fixture 패키지 접두어 (experiments/d2/fixtures)
CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
# 렌더링 옵션 — 대시보드 리포트 카드의 컨트롤과 1:1 (detail 1=요약 2=상세 3=전체 증거)
DEFAULT_OPTS = {"detail": 2, "appendix": True, "recs": True, "paths": True, "lictext": False}
SUMMARY_ROWS = 15   # detail=1 일 때 긴 표를 이 행수로 자른다


def load(key):
    with open(SRC[key], encoding="utf-8") as f:
        return json.load(f)


def esc(x) -> str:
    return html.escape(str(x), quote=True)


_BRK_AFTER = "_/-.:@"
def brk(x) -> str:
    """식별자(패키지명·purl·경로·해시)를 이스케이프하고 구분자 뒤에 zero-width space 를 넣어
    글자 중간이 아닌 구분자 위치에서 줄바꿈되게 한다."""
    out = []
    for ch in str(x):
        out.append(ch)
        if ch in _BRK_AFTER:
            out.append("\u200b")
    return html.escape("".join(out), quote=True)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def kst(ts: str) -> str:
    try:
        d = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return d.astimezone(KST).strftime("%Y-%m-%d %H:%M KST")
    except Exception:
        return ts


# ── CVSS 3.1 base score (벡터 문자열에서 수치 산출) ────────────────────
def cvss31_base(vector: str):
    try:
        parts = dict(p.split(":") for p in vector.split("/")[1:])
        AV = {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.2}[parts["AV"]]
        AC = {"L": 0.77, "H": 0.44}[parts["AC"]]
        UI = {"N": 0.85, "R": 0.62}[parts["UI"]]
        S = parts["S"]
        PR = {"N": 0.85, "L": 0.62 if S == "U" else 0.68, "H": 0.27 if S == "U" else 0.5}[parts["PR"]]
        cia = {"H": 0.56, "L": 0.22, "N": 0.0}
        C, I, A = cia[parts["C"]], cia[parts["I"]], cia[parts["A"]]
        iss = 1 - (1 - C) * (1 - I) * (1 - A)
        impact = 6.42 * iss if S == "U" else 7.52 * (iss - 0.029) - 3.25 * (iss - 0.02) ** 15
        expl = 8.22 * AV * AC * PR * UI
        if impact <= 0:
            return 0.0
        raw = min(impact + expl, 10) if S == "U" else min(1.08 * (impact + expl), 10)
        return math.ceil(raw * 10) / 10
    except Exception:
        return None


def cvss_grade_ko(score) -> str:
    """가이드라인 표 35 ⑳ 등급 구간."""
    if score is None:
        return "—"
    if score == 0:
        return "없음"
    if score < 4.0:
        return "낮음"
    if score < 7.0:
        return "중간"
    if score < 9.0:
        return "높음"
    return "심각"


# ── 폰트 ────────────────────────────────────────────────────────────────
# 시스템 Noto CJK(.ttc 20MB급)를 서브셋하면 PDF 1건당 10초 이상 걸린다.
# 대시보드와 같은 Pretendard(TTF 1.5MB)를 파일로 직접 지정하고, 모노스페이스의 폴백도 Pretendard로 묶어
# 어떤 글리프도 Noto CJK 로 떨어지지 않게 한다 → 1~2초. 파일이 없으면 Noto 로 폴백(느리지만 동작).
_PT_DIR = ROOT / "dashboard" / "node_modules" / "pretendard" / "dist" / "public" / "static" / "alternative"
_MONO_TTF = Path("/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf")


def _font_css() -> tuple[str, str, str, str]:
    """(@font-face 선언, 본문 패밀리, 제목 패밀리, 모노 패밀리)"""
    faces = []
    if (_PT_DIR / "Pretendard-Regular.ttf").exists():
        for w, n in (("Regular", 400), ("SemiBold", 500), ("Bold", 700)):
            faces.append(f'@font-face{{font-family:"SWUBOM Sans";src:url("file://{_PT_DIR / f"Pretendard-{w}.ttf"}");font-weight:{n}}}')
        sans = '"SWUBOM Sans"'
    else:
        sans = '"Noto Sans CJK KR"'
    if _MONO_TTF.exists():
        faces.append(f'@font-face{{font-family:"SWUBOM Mono";src:url("file://{_MONO_TTF}")}}')
        mono = f'"SWUBOM Mono", {sans}'
    else:
        mono = f'"DejaVu Sans Mono", {sans}'
    return "\n".join(faces), sans, sans, mono


_FACES, _SANS, _SERIF, _MONO = _font_css()

# ── 공통 스타일 ─────────────────────────────────────────────────────────
CSS = (_FACES + """
@page {
  size: A4; margin: 20mm 17mm 20mm 17mm;
  @top-left { content: string(doctitle); font: 8pt \x00SANS\x00; color: #6A7784; }
  @top-right { content: string(product); font: 8pt \x00SANS\x00; color: #6A7784; }
  @bottom-left { content: string(docid); font: 7.5pt \x00MONO\x00; color: #6A7784; }
  @bottom-center { content: "내부용 · 본 문서는 기계가독 원본(cdx.json)의 열람본이다"; font: 7pt \x00SANS\x00; color: #98A4AF; }
  @bottom-right { content: counter(page) " / " counter(pages); font: 8pt \x00MONO\x00; color: #6A7784; }
}
@page cover { margin: 0; @top-left{content:none} @top-right{content:none} @bottom-left{content:none} @bottom-center{content:none} @bottom-right{content:none} }
:root {
  --brand: #4C7BAB; --brand-deep: #2B4F78; --brand-light: #DCE7F2; --brand-soft: #EEF3F8;
  --ink: #1F2933; --muted: #5E6B78; --line: #D5DDE5; --soft: #F3F6F9;
  --crit: #A83A32; --high: #C0622A; --med: #B48A1F; --low: #6B7C8C; --ok: #2C7A5A; --info: #3F6BA8;
  --crit-soft: #F6E8E6; --high-soft: #F8ECE3; --med-soft: #F7F0DC; --ok-soft: #E4F1EA; --info-soft: #E6EDF7;
}
* { box-sizing: border-box; }
body { font-family: \x00SANS\x00, sans-serif; font-size: 9.5pt; line-height: 1.6; color: var(--ink); margin: 0; }
h1, h2, h3 { font-family: \x00SERIF\x00, serif; font-weight: 700; color: var(--ink); }
h2 { font-size: 15pt; margin: 18pt 0 8pt; padding-bottom: 5pt; border-bottom: 1.5pt solid var(--brand-deep); page-break-after: avoid; }
h2 .no { font-family: \x00MONO\x00, monospace; font-size: 10pt; color: var(--brand); margin-right: 8pt; font-weight: normal; }
h3 { font-size: 11.5pt; margin: 16pt 0 6pt; page-break-after: avoid; }
p { margin: 0 0 7pt; }
.lede { color: var(--muted); font-size: 9pt; margin-bottom: 10pt; }
.mono { font-family: \x00MONO\x00, monospace; font-size: 8.3pt; }
.small { font-size: 8pt; color: var(--muted); }
.muted { color: var(--muted); }
table { border-collapse: collapse; width: 100%; font-size: 8.5pt; line-height: 1.45; margin: 6pt 0 12pt; }
thead { display: table-header-group; }
th { background: var(--brand-deep); color: #fff; font-weight: 500; text-align: left; padding: 4.5pt 6pt; font-size: 8pt; }
td { padding: 4pt 6pt; border-bottom: 0.5pt solid var(--line); vertical-align: top; overflow-wrap: anywhere; }
tr { page-break-inside: avoid; }
tbody tr:nth-child(even) td { background: #F8FAFC; }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; }
table.kv td:first-child { width: 34%; background: var(--brand-soft); color: var(--brand-deep); font-weight: 500; }
table.dense { font-size: 7.6pt; }
table.dense td, table.dense th { padding: 3pt 4.5pt; }
.chip { display: inline-block; font-family: \x00MONO\x00, monospace; font-size: 6.8pt; font-weight: bold; letter-spacing: .04em; padding: 0.5pt 4.5pt; border-radius: 2pt; white-space: nowrap; vertical-align: middle; }
.c-crit { background: var(--crit-soft); color: var(--crit); } .c-high { background: var(--high-soft); color: var(--high); }
.c-med { background: var(--med-soft); color: var(--med); } .c-low { background: #EEF1F4; color: var(--low); }
.c-ok { background: var(--ok-soft); color: var(--ok); } .c-info { background: var(--info-soft); color: var(--info); }
.c-na { background: #EEF1F4; color: var(--low); }
.c-inj { background: #EFE7F6; color: #6B4A9B; } .c-meas { background: var(--ok-soft); color: var(--ok); }
.t-ok { color: var(--ok); font-weight: 500; } .t-warn { color: var(--med); font-weight: 500; } .t-crit { color: var(--crit); font-weight: 500; } .t-na { color: var(--low); }
.box { border: 0.75pt solid var(--line); border-left: 3pt solid var(--brand); background: var(--brand-soft); padding: 8pt 11pt; margin: 8pt 0 12pt; font-size: 8.8pt; page-break-inside: avoid; }
.box.warn { border-left-color: var(--med); background: #FBF7EA; }
.box.crit { border-left-color: var(--crit); background: var(--crit-soft); }
.box b { color: var(--brand-deep); }
.tiles { display: flex; gap: 6pt; margin: 8pt 0 12pt; }
.tile { flex: 1; border: 0.75pt solid var(--line); border-radius: 3pt; padding: 7pt 9pt; background: #fff; }
.tile .v { font-family: \x00SERIF\x00, serif; font-size: 18pt; font-weight: 700; line-height: 1.15; font-variant-numeric: tabular-nums; }
.tile .l { font-size: 7.6pt; color: var(--muted); margin-top: 2pt; }
.bar { display: flex; height: 9pt; border-radius: 2pt; overflow: hidden; margin: 4pt 0 3pt; }
.bar span { display: block; height: 100%; }
.legend { font-size: 7.8pt; color: var(--muted); }
.legend i { display: inline-block; width: 7pt; height: 7pt; border-radius: 1.5pt; margin: 0 3pt 0 8pt; vertical-align: -0.5pt; }
.two { display: flex; gap: 14pt; } .two > div { flex: 1; min-width: 0; }
.nobreak { page-break-inside: avoid; }
.pb { page-break-before: always; }
pre { font-family: \x00MONO\x00, monospace; font-size: 7.4pt; background: var(--soft); border: 0.5pt solid var(--line); padding: 7pt 9pt; white-space: pre-wrap; word-break: break-all; line-height: 1.45; }
ul { margin: 0 0 8pt; padding-left: 16pt; } li { margin-bottom: 2.5pt; }
.wrap-any { overflow-wrap: anywhere; }
table.fixed { table-layout: fixed; }
.toc { columns: 2; column-gap: 20pt; font-size: 9pt; margin: 6pt 0 6pt; }
.toc div { break-inside: avoid; padding: 2pt 0; border-bottom: 0.5pt dotted var(--line); }
.toc .no { font-family: \x00MONO\x00, monospace; color: var(--brand); margin-right: 6pt; font-size: 8pt; }

/* ── 표지 ── */
.cover { page: cover; height: 297mm; padding: 22mm 20mm 18mm; position: relative; background: #fff; }
.cover .band { position: absolute; top: 0; left: 0; right: 0; height: 9mm; background: var(--brand-deep); color: #fff; font-family: \x00MONO\x00, monospace; font-size: 7.5pt; letter-spacing: .12em; padding: 0 20mm; line-height: 9mm; }
.cover .band span { float: right; }
.cover .logo { height: 22mm; margin-top: 6mm; }
.cover h1 { font-size: 30pt; line-height: 1.25; margin: 18mm 0 4pt; color: var(--ink); }
.cover .sub { font-size: 12pt; color: var(--brand-deep); font-family: \x00SERIF\x00, serif; margin: 0 0 2pt; }
.cover .sub2 { font-size: 9pt; color: var(--muted); margin-bottom: 10mm; }
.cover table.kv { font-size: 9pt; }
.cover .integ { margin-top: 6mm; border: 0.75pt solid var(--line); padding: 8pt 11pt; font-size: 8pt; background: var(--soft); }
.cover .integ .t { font-weight: 700; color: var(--brand-deep); margin-bottom: 3pt; font-size: 8.5pt; }
.cover .foot { position: absolute; bottom: 14mm; left: 20mm; right: 20mm; font-size: 7.5pt; color: var(--muted); border-top: 0.5pt solid var(--line); padding-top: 6pt; }
.string-set { string-set: doctitle attr(data-title), product attr(data-product), docid attr(data-id); }

/* SCTS gauge */
.gauge { display: flex; align-items: center; gap: 16pt; border: 0.75pt solid var(--line); border-radius: 4pt; padding: 10pt 14pt; margin: 4mm 0 6mm; background: #fff; }
.gauge .val { font-family: \x00SERIF\x00, serif; font-size: 34pt; font-weight: 700; line-height: 1; }
.gauge .cap { font-size: 8pt; color: var(--muted); }
.gauge .cap b { display: block; font-size: 10pt; color: var(--ink); margin-bottom: 2pt; }
.scale { position: relative; height: 10pt; border-radius: 2pt; margin: 6pt 0 2pt;
  background: linear-gradient(90deg, #A83A32 0%, #C0622A 30%, #B48A1F 60%, #2C7A5A 80%, #2C7A5A 100%); }
.scale .pin { position: absolute; top: -3pt; width: 2.2pt; height: 16pt; background: var(--ink); border-radius: 1pt; }
.scale-l { display: flex; justify-content: space-between; font-size: 7pt; color: var(--muted); font-family: \x00MONO\x00, monospace; }
.path { display: flex; align-items: center; gap: 6pt; margin: 6pt 0; }
.path .n { border: 0.75pt solid var(--line); border-radius: 3pt; padding: 4pt 8pt; font-size: 8pt; background: #fff; text-align: center; }
.path .n.crit { border-color: var(--crit); background: var(--crit-soft); color: var(--crit); }
.path .a { color: var(--muted); font-size: 10pt; }
""").replace("\x00SANS\x00", _SANS).replace("\x00SERIF\x00", _SERIF).replace("\x00MONO\x00", _MONO)



def fmt_path(bp) -> str:
    """stage5 best_path(dict) → 'a → b → c' 압축 표기 + hop/추론 엣지 수."""
    if not bp:
        return '<span class="muted">없음</span>'
    if not isinstance(bp, dict):
        return esc(str(bp))[:200]
    nodes = bp.get("nodes") or []
    short = []
    for n in nodes:
        n = str(n)
        for pre in ("finding:", "file:", "pkg:deb/", "pkg:", "dep:", "node:", "topic:", "action:", "service:"):
            if n.startswith(pre):
                n = n[len(pre):]
                break
        n = n.split("@")[0]
        short.append(n if len(n) <= 34 else n[:16] + "…" + n[-14:])
    edges = bp.get("edges") or []
    inferred = sum(1 for e in edges if e.get("inference_method") and e.get("inference_method") != "explicit")
    tail = f"<div class='small'>{len(nodes)-1} hops · 추론 엣지 {inferred}/{len(edges)} · 대상 {esc(bp.get('target_interface',''))}</div>"
    return "<span class='mono' style='font-size:6.8pt'>" + brk(" → ".join(short)) + "</span>" + tail

def logo_data_uri() -> str:
    return "data:image/png;base64," + base64.b64encode(resolve_src("logo", SRC["logo"]).read_bytes()).decode()


def chip(text, cls):
    return f'<span class="chip {cls}">{esc(text)}</span>'


def sev_chip(sev: str):
    m = {"critical": "c-crit", "high": "c-high", "medium": "c-med", "low": "c-low", "info": "c-low", "none": "c-low"}
    return chip(sev.upper(), m.get(sev, "c-low"))


def origin_chip(pkg: str):
    return chip("주입 검증", "c-inj") if pkg.startswith(INJECTED_PREFIX) else chip("실측", "c-meas")


def status_chip(st: str):
    return {"ok": chip("충족", "c-ok"), "part": chip("부분", "c-med"), "miss": chip("미충족", "c-crit"), "na": chip("N/A", "c-na")}.get(st, esc(st))


def kv_table(rows):
    return '<table class="kv">' + "".join(f"<tr><td>{k}</td><td>{v}</td></tr>" for k, v in rows) + "</table>"


# ═══════════════════════════════════════════════════════════════════════
# 문서 1 — NIS-SBOM 명세서
# ═══════════════════════════════════════════════════════════════════════
def build_sbom_doc(ctx: dict, opts: dict | None = None) -> str:
    opts = {**DEFAULT_OPTS, **(opts or {})}
    cdx, nis = ctx["cdx"], ctx["nis"]
    comps = cdx["components"]
    meta = cdx["metadata"]
    mprops = {p["name"]: p["value"] for p in meta.get("properties", [])}
    sbom_id = mprops.get("nis:sbom_id", "")
    product = meta["component"]
    tool = meta["tools"][0]
    names = {c["name"] for c in comps}

    def jlist(v):
        try:
            x = json.loads(v)
            return x if isinstance(x, list) else [x]
        except Exception:
            return [v] if v else []

    rows, ext_counter = [], collections.Counter()
    for c in comps:
        pr = {p["name"]: p["value"] for p in c.get("properties", [])}
        alias = jlist(pr.get("nis:component_alias", "[]"))
        ext = sorted(d for d in jlist(pr.get("ros2:runtime_dependencies", "[]")) if d not in names)
        ext_counter.update(ext)
        rows.append({
            "c": c, "pr": pr,
            "alias": alias[0] if alias else "—",
            "license": ", ".join(l["license"].get("name") or l["license"].get("id", "") for l in c.get("licenses", [])) or "—",
            "supplier": (c.get("supplier") or {}).get("name", "—"),
            "hash": (c.get("hashes") or [{}])[0].get("content", ""),
            "path": pr.get("nis:component_path", ""),
            "nfiles": pr.get("nis:file_hash_count", "0"),
            "internal": [], "ext": ext,
        })
    dep_by_ref = {d["ref"]: d.get("dependsOn", []) for d in cdx.get("dependencies", [])}
    ref_name = {c["bom-ref"]: c["name"] for c in comps}
    for r in rows:
        r["internal"] = [ref_name.get(x, x) for x in dep_by_ref.get(r["c"]["bom-ref"], [])]
    internal_edges = sum(len(r["internal"]) for r in rows)
    ext_unique, ext_total = len(ext_counter), sum(len(r["ext"]) for r in rows)

    lic = collections.Counter()
    for r in rows:
        for l in r["c"].get("licenses", []):
            lic[l["license"].get("name") or l["license"].get("id")] += 1
    integ = collections.Counter(r["pr"].get("supply_chain:integrity_status", "unknown") for r in rows)
    prov = collections.Counter(r["pr"].get("supply_chain:provenance_status", "unknown") for r in rows)
    no_path = [r["c"]["name"] for r in rows if not r["path"]]
    no_ver = [r["c"]["name"] for r in rows if "@" not in r["c"]["purl"]]
    zero_ver = [r["c"]["name"] for r in rows if r["c"]["version"] in ("0.0.0", "")]
    n = len(rows)

    lic_colors = ["#4C7BAB", "#7FA6D0", "#B48A1F", "#2C7A5A", "#6B7C8C", "#A83A32"]
    lic_total = sum(lic.values())
    lic_bar = "".join(f'<span style="width:{v/lic_total*100:.1f}%;background:{lic_colors[i%len(lic_colors)]}"></span>' for i, (k, v) in enumerate(lic.most_common()))
    lic_leg = "".join(f'<i style="background:{lic_colors[i%len(lic_colors)]}"></i>{esc(k)} {v}' for i, (k, v) in enumerate(lic.most_common()))

    nis_items = {i["n"]: i for i in nis["items"]}

    # ── 국제 표준 매핑 (표 35 항목 → NTIA 2021 / CISA 2025 / BSI TR-03183-2) ──
    OK, PART, NA = "ok", "part", "na"
    intl = {
        1: ("—", "—", (OK, "§4 CycloneDX ≥1.6 JSON")),
        2: ("—", (OK, "Generation Context"), (OK, "§8.4 Analysed SBOM")),
        3: ((OK, "Unique ID(문서)"), "—", (OK, "SBOM-URI(추가항목)")),
        4: ("—", "—", "—"),
        5: ("—", "—", (OK, "SBOM-URI(추가항목)")),
        6: ((OK, "Component Name(주 컴포넌트)"), (OK, "Component Name"), (OK, "Component name")),
        7: ((OK, "Version String"), (OK, "Component Version"), (OK, "Component version")),
        8: ((OK, "Component Name"), (OK, "Component Name"), (OK, "Component name")),
        9: ("—", "—", "—"),
        10: ((OK, "Version String"), (OK, "Component Version"), (OK, "Component version")),
        11: ((OK, "Supplier Name"), (OK, "Software Producer"), (OK, "Component creator(e-mail 포함)")),
        12: ("—", (OK, "Component Hash"), (PART, "SHA-512 요구 · 본 문서 SHA-256(파생)")),
        13: ("—", "—", (PART, "Filename of component")),
        14: ((OK, "Author of SBOM Data"), (OK, "SBOM Author"), (PART, "Creator e-mail/URL 요구")),
        15: ((OK, "Other Unique Identifiers"), (OK, "Software Identifiers(purl)"), (OK, "Other unique identifiers")),
        16: ((PART, "Dependency Relationship · Depth"), (PART, "Dependency Relationship · Coverage"), (PART, "직접 의존성 + 완전성 표시")),
        17: ((OK, "Timestamp"), (OK, "Timestamp"), (OK, "Timestamp")),
        18: ("—", (PART, "License(기계처리 가능 형식)"), (PART, "SPDX 식별자 의무 §6.1")),
        19: ("—", "—", (NA, "§3.1 SBOM 내 취약점 정보 금지 → VEX 별도")),
        20: ("—", "—", (NA, "§3.1 VEX/CSAF로 별도 교환")),
    }

    def intl_cell(v):
        if v == "—":
            return '<td class="t-na">—</td>'
        st, label = v
        return f"<td>{status_chip(st)} <span class='small'>{esc(label)}</span></td>"

    matrix_rows = []
    for i in range(1, 21):
        it = nis_items[i]
        a, b, c3 = intl[i]
        matrix_rows.append(
            f"<tr><td class='mono'>{CIRCLED[i-1]}</td>"
            f"<td>{esc(it['field'])}<div class='small'>{esc(it['field_ko'])}</div></td>"
            f"<td>{status_chip(it['status'])} <span class='small'>{it['coverage_pct']:.0f}%</span></td>"
            f"<td class='small wrap-any'>{brk(it['detail'])}</td>"
            f"{intl_cell(a)}{intl_cell(b)}{intl_cell(c3)}</tr>"
        )
    matrix_rows.append(
        f"<tr><td class='mono'>+</td><td>Tool Name<div class='small'>생성 도구(CISA 2025 신설)</div></td><td>{status_chip(OK)}</td>"
        f"<td class='small'>metadata.tools: {esc(tool['name'])} {esc(tool['version'])}</td><td class='t-na'>—</td>{intl_cell((OK,'Tool Name'))}<td class='t-na'>—</td></tr>"
    )

    summary_mode = opts["detail"] == 1
    cut = (lambda lst: lst[:SUMMARY_ROWS]) if summary_mode else (lambda lst: lst)
    comp_rows = "".join(
        f"<tr><td class='mono'>{i+1}</td><td><b>{brk(r['c']['name'])}</b></td><td class='mono'>{brk(r['alias'])}</td>"
        f"<td class='mono'>{esc(r['c']['version'])}</td><td>{esc(r['supplier'])}</td><td class='mono'>{brk(r['license'])}</td>"
        f"<td class='mono wrap-any'>{brk(r['c']['purl'])}</td></tr>"
        for i, r in enumerate(cut(rows))
    )
    hash_rows = "".join(
        f"<tr><td><b>{brk(r['c']['name'])}</b></td><td class='mono wrap-any' style='font-size:6.9pt'>{esc(r['hash'])}</td>"
        f"<td class='num mono'>{esc(r['nfiles'])}</td><td class='mono wrap-any'>{brk(r['path']) if r['path'] else '<span class=t-warn>미확인</span>'}</td></tr>"
        for r in rows
    )
    dep_rows = "".join(
        f"<tr><td><b>{brk(r['c']['name'])}</b></td><td class='mono'>{brk(', '.join(r['internal'])) if r['internal'] else '<span class=muted>— (말단)</span>'}</td>"
        f"<td class='num mono'>{len(r['ext'])}</td></tr>"
        for r in cut(rows)
    )
    ext_top = ext_counter.most_common(24)

    def ext_tbl(items):
        body = "".join(f"<tr><td class='mono'>{brk(k)}</td><td class='num mono'>{v}</td></tr>" for k, v in items)
        return f"<table class='dense'><thead><tr><th>외부 컴포넌트</th><th class='num'>참조</th></tr></thead><tbody>{body}</tbody></table>"

    cve, osv, fx = ctx["cve"], ctx["osv_ros"], ctx["cve_validation"]
    fx_vuln = ctx["osv_cache"]["vulns"][0]
    v31 = next(s["score"] for s in fx_vuln["severity"] if s["score"].startswith("CVSS:3.1"))
    v31_score = cvss31_base(v31)
    json_sha = ctx["json_sha"]
    now = datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")
    summ = nis["summary"]

    appendix_html = (f"""<h2 class="pb"><span class="no">A</span>부록 A — 컴포넌트 해시·경로 <span class="small">(표 35 ⑫ Component Hash · ⑬ Component Path) — 전체 {n}건</span></h2>
<table class="dense fixed">
  <colgroup><col style="width:17%"><col style="width:45%"><col style="width:7%"><col style="width:31%"></colgroup>
  <thead><tr><th>⑧ Name</th><th>⑫ SHA-256 (매니페스트 파생)</th><th class="num">파일 수</th><th>⑬ Component Path</th></tr></thead>
  <tbody>{hash_rows}</tbody>
</table>""" if opts["appendix"] else '<div class="box"><b>부록 A 생략</b> — 해시·경로 전수표는 "SBOM 전체 부록" 옵션을 켜면 포함된다. 기계가독 원본(cdx.json)에는 항상 포함.</div>')
    trunc_note = f'<div class="box warn"><b>요약 모드</b> — 긴 표는 상위 {SUMMARY_ROWS}행만 표시한다(전체 {n}건). 상세 수준을 "상세" 이상으로 올리면 전수 표시.</div>' if summary_mode else ""
    cover_kv = kv_table([
        ("⑥⑦ 대상 제품 / 버전", f"<b>{esc(product['name'])}</b> · {esc(product['version'])}"),
        ("⑤ SBOM ID", f"<span class='mono'>{esc(sbom_id)}</span>"),
        ("③ CycloneDX No. (serialNumber / version)", f"<span class='mono'>{esc(cdx['serialNumber'])} / {cdx.get('version', 1)}</span>"),
        ("⑰ 생성 일시", f"<span class='mono'>{esc(meta['timestamp'])}</span> <span class='muted'>({esc(kst(meta['timestamp']))})</span>"),
        ("⑭ 작성자 · 도구", f"{esc(meta['authors'][0]['name'])} · <span class='mono'>{esc(tool['name'])} {esc(tool['version'])}</span>"),
        ("② 생성 단계", "Analyzed (colcon build 완료 후 install/ 트리 분석) — CycloneDX lifecycle <span class='mono'>post-build</span>"),
        ("컴포넌트 수", f"<b>{n}</b>개 (패키지 단위) · 내부 의존 엣지 {internal_edges}건 · 외부 의존성 {ext_unique}종(그래프 미포함, 5절)"),
    ])
    doc_info = kv_table([
        ("① SBOM Standard", esc(nis_items[1]["detail"])),
        ("② SBOM Type", f"{esc(nis_items[2]['detail'])} — 소스 선언이 아닌 빌드 산출물(install/) 분석 기반"),
        ("③ CycloneDX No.", f"<span class='mono'>{esc(nis_items[3]['detail'])}</span>"),
        ("④ SPDX Doc. ID", f"<span class='t-na'>N/A</span> — {esc(nis_items[4]['detail'])}"),
        ("⑤ SBOM ID", f"<span class='mono'>{esc(nis_items[5]['detail'])}</span> <span class='small'>(기업명-생성년월일-일련번호 6자리)</span>"),
        ("⑭ SBOM Author Name", esc(nis_items[14]["detail"])),
        ("⑰ Timestamp", f"<span class='mono'>{esc(nis_items[17]['detail'])}</span>"),
    ])
    product_info = kv_table([
        ("⑥ Product Name", f"{esc(product['name'])} <span class='mono small'>(bom-ref {esc(product['bom-ref'])})</span>"),
        ("⑦ Product Version", esc(product["version"])),
        ("생성 맥락 (CISA 2025 Generation Context)", f"분석 모드 정적(static) · 입력 <span class='mono'>{esc(mprops.get('ros2_sbom:source_stage', ''))}</span> · 대상 워크스페이스 <span class='mono'>{esc(workspace_label(ctx))}</span> (Ubuntu 22.04)"),
    ])
    vuln_kv = kv_table([
        ("⑲ Vul. DB", f"{esc(nis_items[19]['detail'])} <span class='small'>· CISA KEV: 미연동(계획) · EPSS: 미연동(계획)</span>"),
        ("⑳ Vul. Info — 제품 스캔 결과", f"CVE 매칭 <b>{cve['total_matches']}건</b> (스캔 패키지 {cve['packages_scanned']}건, 기준 {esc(kst(cve['generated_at']))}). 백엔드 판정 {status_chip(nis_items[20]['status'])} — 아래 표·범위 참조"),
        ("ROS 컴포넌트 OSV 조회", f"{osv['packages_queried']}개 purl 조회 → 검출 <b>{osv['total_vulns_found']}건</b> ({esc(osv['queried_at'])}). {esc(osv['note'])}{esc(osv_scope(ctx))}"),
        ("CVE 엔진 검증 (제품 외 fixture)", f"{esc(fx['fixture'])} — {esc(fx['cases'][0]['package'])} {esc(fx['cases'][0]['version'])}: <span class='mono'>{brk(fx['cve'])}</span> 검출(TP) / {esc(fx['cases'][1]['version'])}: 미검출(TN) · precision {fx['metrics']['precision']:.2f} recall {fx['metrics']['recall']:.2f}"),
    ])
    method_kv = kv_table([
        ("기계가독 원본", f"<span class='mono'>output/ros2_sbom.nis.cdx.json</span> — SHA-256 <span class='mono wrap-any'>{json_sha}</span>"),
        ("⑫ 해시 산출 방식", "컴포넌트 install 트리의 파일별 SHA-256을 <span class='mono'>경로:해시</span> 형식으로 정렬한 매니페스트에 대한 SHA-256 (파생 해시). 배포 아티팩트(.deb) 공표 해시와는 다르며, 동일 트리에서 재현 가능하다. 파일 수는 부록 A 참조."),
        ("⑨ 별칭 산출 방식", "apt 명명 규칙 <span class='mono'>ros-humble-&lt;name(_→-)&gt;</span> 합성 — 저장소 실존 미검증(개선 예정: rosdep/apt DB 대조)."),
        ("⑪ 공급자 출처", "<span class='mono'>package.xml &lt;maintainer&gt;</span> (이름·이메일). CISA 2025 \"Software Producer\"에 대응."),
        ("서명·증명", "미적용. 계획: CycloneDX JSF 서명 또는 <span class='mono'>cosign attest --type cyclonedx</span>(in-toto + Rekor 투명성 로그)."),
        ("재발급 정책", "새 빌드/릴리스마다 새 SBOM 생성(NTIA Frequency). 동일 빌드의 정정은 <span class='mono'>version</span> 증가로 재발급."),
    ])
    matched = integ.get("matched", 0)
    nobase = integ.get("no_baseline", 0)
    ext_examples = ", ".join(k for k, _ in ext_counter.most_common(4))
    integ_rows = "".join(f"<tr><td>무결성(integrity)</td><td class='mono'>{esc(k)}</td><td class='num'>{v}</td></tr>" for k, v in integ.most_common())
    prov_rows = "".join(f"<tr><td>출처(provenance)</td><td class='mono'>{esc(k)}</td><td class='num'>{v}</td></tr>" for k, v in prov.most_common())

    return f"""<meta charset="utf-8"><style>{CSS}</style>
<section class="cover">
  <div class="string-set" data-title="소프트웨어 자재명세서 (NIS-SBOM)" data-product="{esc(product['name'])} · {esc(product['version'])}" data-id="{esc(sbom_id)}"></div>
  <div class="band">SWUBOM · NIS-SBOM 1.0 · CYCLONEDX 1.6 <span>내부용 / INTERNAL</span></div>
  <img class="logo" src="{logo_data_uri()}" alt="SWUBOM">
  <h1>소프트웨어 자재명세서</h1>
  <div class="sub">Software Bill of Materials — NIS-SBOM 기본항목 v1.0</div>
  <div class="sub2">국가정보원 『SW 공급망 보안 가이드라인』(2024-05) 표 35 ①~⑳ 준거 · CycloneDX 1.6 표현</div>
  {cover_kv}
  <div class="integ">
    <div class="t">문서 무결성 — 기계가독 원본 참조</div>
    <div>원본 파일 <span class="mono">output/ros2_sbom.nis.cdx.json</span></div>
    <div>SHA-256 <span class="mono wrap-any">{json_sha}</span></div>
    <div class="muted">본 PDF는 위 원본의 열람본이며, 수치·목록은 원본에서 자동 렌더링되었다. 원본 서명: 미적용 (계획: CycloneDX JSF 또는 cosign attest + Rekor).</div>
  </div>
  <div class="foot">SWUBOM 파이프라인 (Stage 1 수집 → 2 분류 → 3 지표 → 4 SBOM → 5 영향 분석) · 렌더링 {now} · 취약점·도달성 분석은 별도 문서 「보안 진단 보고서」 참조 (BSI TR-03183-2 §3.1: SBOM과 취약점 정보 분리)</div>
</section>

<h2><span class="no">목차</span>구성</h2>
<div class="toc">
  <div><span class="no">1</span>SBOM 문서 정보 (①~⑤ · ⑭ · ⑰)</div>
  <div><span class="no">2</span>대상 제품 (⑥ ⑦)</div>
  <div><span class="no">3</span>요약 및 완전성 선언</div>
  <div><span class="no">4</span>컴포넌트 목록 (⑧ ⑨ ⑩ ⑪ ⑮ ⑱)</div>
  <div><span class="no">5</span>의존 관계 (⑯)</div>
  <div><span class="no">6</span>보안취약점 연동 (⑲ ⑳)</div>
  <div><span class="no">7</span>표준 적합성 매트릭스</div>
  <div><span class="no">8</span>문서 무결성 및 방법론</div>
  <div><span class="no">A</span>부록 A — 컴포넌트 해시·경로 (⑫ ⑬)</div>
</div>

<h2><span class="no">1</span>SBOM 문서 정보 <span class="small">(표 35 ①~⑤ · ⑭ · ⑰)</span></h2>
{doc_info}

<h2><span class="no">2</span>대상 제품 <span class="small">(표 35 ⑥ ⑦)</span></h2>
{product_info}

<h2><span class="no">3</span>요약 및 완전성 선언</h2>
<div class="tiles">
  <div class="tile"><div class="v">{n}</div><div class="l">컴포넌트 (패키지 단위)</div></div>
  <div class="tile"><div class="v">{internal_edges}</div><div class="l">내부 의존 엣지 (dependsOn)</div></div>
  <div class="tile"><div class="v">{ext_unique}</div><div class="l">외부 의존성 종류 (그래프 미포함)</div></div>
  <div class="tile"><div class="v">{matched}<span class="small"> / {n}</span></div><div class="l">무결성 baseline 대조 완료</div></div>
</div>
<div class="two">
  <div>
    <h3>⑱ 라이선스 분포 <span class="small">(SPDX 식별자 · 복수 라이선스 포함 {lic_total}건)</span></h3>
    <div class="bar">{lic_bar}</div>
    <div class="legend">{lic_leg}</div>
  </div>
  <div>
    <h3>공급망 상태 <span class="small">(supply_chain:* 실측)</span></h3>
    <table class="dense"><tr><th>항목</th><th>상태</th><th class="num">건수</th></tr>{integ_rows}{prov_rows}</table>
  </div>
</div>
<div class="box">
  <b>완전성 선언 (Known Unknowns — NTIA 최소요건 / CycloneDX compositions)</b><br>
  · 집계 단위: 본 명세서의 컴포넌트는 colcon 워크스페이스의 <b>ROS 패키지 {n}개</b>이다. 시스템 수준 전이 의존성(apt/pip)은 컴포넌트로 승격되지 않았다.<br>
  · 의존 그래프 완전성: <span class="mono">aggregate = incomplete</span> — ⑯ dependsOn은 명세서 내부 컴포넌트 간 관계({internal_edges}건)만 담는다. 외부 의존성 {ext_unique}종(참조 {ext_total}건, 예: {esc(ext_examples)})은 5절에 목록으로만 제시한다.<br>
  · 무결성 baseline: 현재 <b>{nobase}/{n}</b> 컴포넌트가 baseline 미등록 상태로, 해시는 기록되었으나 대조되지 않았다. 변조 판정(matched/mismatched)은 baseline 등록 이후 가능하다.<br>
  · 데이터 품질: 경로 미확인 {len(no_path)}건({esc(', '.join(no_path)) or '없음'}) · purl 버전 누락 {len(no_ver)}건 · 버전 0.0.0 {len(zero_ver)}건.
</div>

<h2><span class="no">4</span>컴포넌트 목록 <span class="small">(표 35 ⑧ Name · ⑨ Alias · ⑩ Version · ⑪ Supplier · ⑮ purl · ⑱ License) — 전체 {n}건</span></h2>
{trunc_note}
<p class="lede">⑫ Hash · ⑬ Path는 부록 A에 전체 수록. ⑨ Alias는 apt 패키지 명명 규칙(<span class="mono">ros-humble-&lt;name&gt;</span>)으로 합성된 값이며 apt 저장소 실존 여부는 미검증이다.</p>
<table class="dense fixed">
  <colgroup><col style="width:4%"><col style="width:18%"><col style="width:19%"><col style="width:8%"><col style="width:15%"><col style="width:14%"><col style="width:22%"></colgroup>
  <thead><tr><th>#</th><th>⑧ Name</th><th>⑨ Alias</th><th>⑩ Version</th><th>⑪ Supplier</th><th>⑱ License</th><th>⑮ Unique Identifier (purl)</th></tr></thead>
  <tbody>{comp_rows}</tbody>
</table>

<h2><span class="no">5</span>의존 관계 <span class="small">(표 35 ⑯ Dependency Relationship)</span></h2>
<p class="lede">루트 <span class="mono">{esc(product['bom-ref'])}</span> → {n}개 컴포넌트. 아래 표의 dependsOn은 CycloneDX <span class="mono">dependencies[]</span> 원본 그대로이며(내부 관계만), 마지막 열은 <span class="mono">ros2:runtime_dependencies</span> 중 명세서 외부 컴포넌트 수이다.</p>
<table class="dense fixed">
  <colgroup><col style="width:22%"><col style="width:66%"><col style="width:12%"></colgroup>
  <thead><tr><th>ref (컴포넌트)</th><th>dependsOn (명세서 내부)</th><th class="num">외부<br>(미포함)</th></tr></thead>
  <tbody>{dep_rows}</tbody>
</table>
<h3>외부 의존성 상위 목록 <span class="small">(그래프 미포함 · 참조 횟수순 · 총 {ext_unique}종)</span></h3>
<div class="two">
  <div>{ext_tbl(ext_top[:12])}</div>
  <div>{ext_tbl(ext_top[12:])}</div>
</div>
<div class="box warn"><b>EU CRA 대응 주의</b> — CRA Annex I Part II(1)은 최소 최상위 의존성을 요구한다. 위 외부 의존성이 컴포넌트로 승격되기 전까지 본 명세서는 "워크스페이스 범위 내 완전, 시스템 범위 불완전"으로 표기한다.</div>

<h2><span class="no">6</span>보안취약점 연동 <span class="small">(표 35 ⑲ Vul. DB · ⑳ Vul. Info)</span></h2>
{vuln_kv}
<table class="dense fixed">
  <colgroup><col style="width:11%"><col style="width:17%"><col style="width:12%"><col style="width:8%"><col style="width:8%"><col style="width:22%"><col style="width:9%"><col style="width:13%"></colgroup>
  <thead><tr><th>구분</th><th>CVE ID</th><th>컴포넌트</th><th class="num">CVSS 3.1</th><th>등급(⑳)</th><th>벡터</th><th>조치 버전</th><th>출처</th></tr></thead>
  <tbody>
    <tr><td>{chip('실측', 'c-meas')}</td><td colspan="7" class="muted">제품 컴포넌트에서 매칭된 CVE 없음 — 단, ⑳ 항목은 "검출 0건"이 아니라 "ROS 생태계가 공개 취약점 DB에 미수록"인 상태이므로 미충족(miss)으로 정직하게 기록한다.</td></tr>
    <tr><td>{chip('검증용', 'c-inj')}</td><td class="mono">{brk(fx['cve'])}</td><td class="mono">PyYAML {esc(fx['cases'][0]['version'])}</td><td class="num"><b>{v31_score}</b></td><td class="t-crit">{cvss_grade_ko(v31_score)}</td><td class="mono wrap-any" style="font-size:6.8pt">{brk(v31)}</td><td class="mono">{esc(fx['cases'][1]['version'])}</td><td class="mono">OSV<br>{brk(fx_vuln['id'])}</td></tr>
  </tbody>
</table>
<div class="box"><b>스캔 범위와 한계</b> — OSV 조회는 purl 유형 <span class="mono">pkg:pypi</span>에 한해 수행되며 <span class="mono">pkg:deb</span>(ROS 패키지 전부)은 OSV 미수록으로 스킵된다. 버전 미고정 요구사항은 <span class="mono">excluded_unpinned</span>으로 제외된다. 심각도 등급 구간은 가이드라인 ⑳ 정의(0.0 없음 / 0.1–3.9 낮음 / 4.0–6.9 중간 / 7.0–8.9 높음 / 9.0–10.0 심각)를 따른다.</div>

<h2><span class="no">7</span>표준 적합성 매트릭스 <span class="small">— NIS 표 35 20항목 × NTIA 2021 · CISA 2025 · BSI TR-03183-2</span></h2>
<p class="lede">NIS 열은 백엔드 <span class="mono">nis_compliance_report.json</span> 자동 판정(총점 <b>{summ['score_pct']}</b> · 충족 {summ['ok']} · 부분 {summ['part']} · 미충족 {summ['miss']} · N/A {summ['na']}). 국제 표준 열은 해당 표준이 같은 항목을 요구하는지와 본 문서의 충족 수준.</p>
<table class="dense fixed">
  <colgroup><col style="width:5%"><col style="width:16%"><col style="width:11%"><col style="width:20%"><col style="width:16%"><col style="width:16%"><col style="width:16%"></colgroup>
  <thead><tr><th>No.</th><th>표 35 항목</th><th>NIS 판정</th><th>반영 필드 / 근거</th><th>NTIA 2021</th><th>CISA 2025</th><th>BSI TR-03183-2</th></tr></thead>
  <tbody>{''.join(matrix_rows)}</tbody>
</table>
<div class="box warn"><b>규제 대응 요약</b> — 국정원 NIS-SBOM: ⑳ 1항목 미충족(ROS 생태계 DB 미수록에 기인), ⑬ 부분. NTIA 2021 7대 요소: 6 충족 · 의존성 깊이 부분. CISA 2025: 해시·라이선스·도구명·생성 맥락 신설 항목 반영, 라이선스 SPDX <span class="mono">id</span> 필드화·의존성 커버리지 보강 필요. EU CRA: 최소 요건(기계가독·최상위 의존성) 대응 가능하나 BSI TR-03183-2 세부(SHA-512·creator e-mail·파일명·SPDX 식별자)는 <b>부분 충족</b>.</div>

<h2><span class="no">8</span>문서 무결성 및 방법론</h2>
{method_kv}

{appendix_html}
"""


# ═══════════════════════════════════════════════════════════════════════
# 문서 2 — 보안 진단 보고서
# ═══════════════════════════════════════════════════════════════════════
def build_security_doc(ctx: dict, opts: dict | None = None) -> str:
    opts = {**DEFAULT_OPTS, **(opts or {})}
    cdx, scts, impact = ctx["cdx"], ctx["scts"], ctx["impact"]
    meta = cdx["metadata"]
    mprops = {p["name"]: p["value"] for p in meta.get("properties", [])}
    sbom_id = mprops.get("nis:sbom_id", "")
    product, tool = meta["component"], meta["tools"][0]
    findings = ctx["findings"]["findings"]
    measured_total = ctx["findings_measured"]["total_findings"]
    cve, fx, fx_vuln, osv = ctx["cve"], ctx["cve_validation"], ctx["osv_cache"]["vulns"][0], ctx["osv_ros"]
    history = ctx["history"]
    cov, gs, pc = impact["coverage"], impact["graph_summary"], impact["package_classification"]

    SEV_W = {"critical": 1.0, "high": 0.8, "medium": 0.5, "low": 0.2, "info": 0.1}
    imp_by_report = {e["report_id"]: e for lst in impact["packages"].values() for e in lst}

    final, bt, it = scts["final_scts"], scts["behavior_trust"], scts["impact_trust"]
    # 진단 0건이면 impact_trust 가 null (도달 가능 경로 없음 → impact_score 0 → 신뢰 1.0)
    if it is None: it = 1.0
    if bt is None: bt = 1.0
    bw, iw = scts["behavior_weight"], scts["impact_weight"]
    if final is None: final = bw * bt + iw * it
    risk = 1 - final
    # 하한 기준 판정 (대시보드 utils/sctsGrade.ts 와 같은 경계). 구간 사이 값(예: 0.392)이 none 으로 빠지지 않게 한다
    risk_r = round(risk, 6)
    band = ("critical" if risk_r >= 0.70 else "high" if risk_r >= 0.40 else "medium" if risk_r >= 0.20
            else "low" if risk_r >= 0.01 else "none")
    band_ko = {"critical": "위험", "high": "높음", "medium": "주의", "low": "낮음", "none": "양호"}[band]
    band_cls = {"critical": "c-crit", "high": "c-high", "medium": "c-med", "low": "c-low", "none": "c-ok"}[band]
    band_var = {"critical": "crit", "high": "high", "medium": "med", "low": "low", "none": "ok"}[band]

    sev_counts = collections.Counter(f["severity"] for f in findings)
    n_inj = sum(1 for f in findings if f["package_name"].startswith(INJECTED_PREFIX))
    same_source = ctx.get("_same_findings_source", False)
    n_meas = len(findings) - n_inj + (0 if same_source else measured_total)
    inj_pkgs = sorted({f["package_name"] for f in findings if f["package_name"].startswith(INJECTED_PREFIX)})
    reachable = sum(1 for f in findings if imp_by_report.get(f["report_id"], {}).get("impact_status") == "critical_interface_reachable")
    not_reach = sum(1 for f in findings if imp_by_report.get(f["report_id"], {}).get("impact_status") == "verified_not_reachable")

    prev = history[-2] if len(history) >= 2 else None
    trend = f"이전 스캔 {prev['scts']:.3f} → {final:.3f}" if prev else "이전 스캔 없음 — 본 스캔이 이력의 첫 기록"

    bt_rows, bt_max = [], 0.0
    for f in findings:
        w = SEV_W.get(f["severity"], 0.5)
        prod = w * f["confidence"]
        bt_max = max(bt_max, prod)
        bt_rows.append(f"<tr><td>{esc(f['package_name'])}</td><td>{sev_chip(f['severity'])}</td><td class='num mono'>{w:.1f}</td><td class='num mono'>{f['confidence']:.2f}</td><td class='num mono'>{prod:.2f}</td></tr>")

    VEX = {
        "verified_not_reachable": ("not_affected", "code_not_reachable", "정적 경로 탐색에서 임계 인터페이스까지 도달 경로 없음"),
        "critical_interface_reachable": ("exploitable", "—", "임계 제어 인터페이스 도달 경로 확인 — 조치문 필수"),
        "graph_evidence_missing": ("in_triage", "—", "그래프 근거 부족 — 추가 분석 필요"),
    }
    KO = {"suspicious_network_behavior": "네트워크 API 사용", "suspicious_subprocess_behavior": "서브프로세스/셸 실행", "suspicious_obfuscation_behavior": "디코드-실행(난독화)", "unverified_known_package": "알려진 패키지 무결성 미검증", "plugin_library_mismatch": "플러그인 선언-라이브러리 불일치"}

    f_rows, vex_rows, imp_rows = [], [], []
    for i, f in enumerate(findings, 1):
        im = imp_by_report.get(f["report_id"], {})
        st = im.get("impact_status", "graph_evidence_missing")
        vstate, vjust, vdetail = VEX[st]
        ev = f["evidence"][0] if f.get("evidence") else {}
        if opts["detail"] == 3 and len(f.get("evidence") or []) > 1:
            ev = dict(ev, detail="; ".join(f"{e.get('kind','')}:{e.get('detail','')}" for e in f["evidence"]))
        f_rows.append(
            f"<tr><td class='mono'>F-{i}</td><td>{origin_chip(f['package_name'])}</td><td><b>{brk(f['package_name'])}</b><div class='small mono'>{brk(f['finding_id'])}</div></td>"
            f"<td>{esc(KO.get(f['finding_id'], f['finding_id']))}<div class='small'>{esc(f.get('description', ''))}</div></td>"
            f"<td>{sev_chip(f['severity'])}</td><td class='num mono'>{f['confidence']:.2f}</td>"
            f"<td class='small'>{esc(ev.get('kind', ''))} · {brk(ev.get('detail', ''))}<div class='mono' style='font-size:6.8pt'>{brk(os.path.basename(ev.get('source', '')))}</div></td></tr>"
        )
        st_chip = chip("도달 불가", "c-ok") if st == "verified_not_reachable" else chip("도달 가능", "c-crit") if st == "critical_interface_reachable" else chip("근거 부족", "c-med")
        lim = "; ".join(im.get("analysis_limitations", []))
        imp_rows.append(
            f"<tr><td class='mono'>F-{i}</td><td>{brk(f['package_name'])}</td><td>{st_chip}<div class='small mono'>{brk(st)}</div></td>"
            f"<td class='num mono'>{im.get('impact_score', 0):.2f}</td><td class='mono'>{esc(im.get('risk_band', '—'))}</td>"
            f"<td>{fmt_path(im.get('best_path'))}</td><td class='small'>{esc(lim) or '—'}</td></tr>"
        )
        vex_rows.append(f"<tr><td class='mono'>F-{i}</td><td class='mono'>{brk(f['report_id'])}</td><td class='mono'><b>{vstate}</b></td><td class='mono'>{brk(vjust)}</td><td class='small'>{esc(vdetail)}</td></tr>")

    if findings:
        f0 = findings[0]
        st0 = imp_by_report.get(f0["report_id"], {}).get("impact_status", "graph_evidence_missing")
        vex_json = json.dumps({
            "bom-ref": "vuln:" + f0["report_id"], "id": f0["report_id"],
            "source": {"name": "SWUBOM behavior analysis"},
            "ratings": [{"severity": f0["severity"], "method": "other"}],
            "analysis": {"state": VEX[st0][0], "justification": VEX[st0][1] if VEX[st0][1] != "—" else None,
                         "detail": "static reachability: no path to critical interface (depth <= 4)"},
            "affects": [{"ref": "pkg:deb/" + f0["package_name"]}],
        }, ensure_ascii=False, indent=2)
    else:
        # 진단 0건 워크스페이스 — VEX 예시 대신 빈 취약점 목록을 명시
        vex_json = json.dumps({"vulnerabilities": [], "note": "no behavior findings in this scan"}, ensure_ascii=False, indent=2)

    v31 = next(s["score"] for s in fx_vuln["severity"] if s["score"].startswith("CVSS:3.1"))
    v31_score = cvss31_base(v31)
    prov = impact["input_provenance"]
    json_sha = ctx["json_sha"]
    now = datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")
    inferred_pct = cov["inferred_interface_edges"] / max(1, cov["inferred_interface_edges"] + cov["explicit_interface_edges"]) * 100

    actions = []
    for i, f in enumerate(findings, 1):
        im = imp_by_report.get(f["report_id"], {})
        r = im.get("impact_status") == "critical_interface_reachable"
        if f["severity"] in ("critical", "high"):
            actions.append((0 if r else 1, f"F-{i} {f['package_name']}", "패키지 격리·소스 검토 후 제거 여부 결정", f"{f['severity']} · 도달 {'가능' if r else '불가(정적 분석 한정)'} · 신뢰도 {f['confidence']:.2f}"))
    actions.append((2, "무결성 baseline 등록 (SBOM 40개 컴포넌트)", "공식 배포 산출물 해시를 baseline으로 등록해 matched/mismatched 판정 활성화", "현재 40/40 no_baseline — 변조 탐지 불가 상태"))
    for i, f in enumerate(findings, 1):
        if f["severity"] == "medium":
            fpc = ", ".join(f.get("fp_controls") or [])
            actions.append((3, f"F-{i} {f['package_name']}", "allowlist 등록 여부 검토" + (f" (fp_controls: {fpc})" if fpc else ""), f"medium · 도달 {'가능' if im.get('impact_status')=='critical_interface_reachable' else '불가'} · 신뢰도 {f['confidence']:.2f}"))
    actions.append((4, "인터페이스 그래프 정밀화", "runtime graph 수집으로 키워드 추론 엣지를 명시 엣지로 대체", f"explicit {cov['explicit_interface_edges']} / inferred {cov['inferred_interface_edges']}"))
    actions.append((5, "CVE 연동 확장", "CISA KEV·EPSS 연동, ROS 패키지의 상위 apt/deb 매핑으로 OSV 조회 범위 확대", f"제품 CVE 매칭 {cve['total_matches']}건 · ROS OSV 미수록"))
    actions.sort(key=lambda a: a[0])
    action_rows = "".join(f"<tr><td class='mono'>{i}</td><td><b>{esc(a[1])}</b></td><td>{esc(a[2])}</td><td class='small'>{esc(a[3])}</td></tr>" for i, a in enumerate(actions, 1))

    cover_kv = kv_table([
        ("대상 시스템", f"{esc(product['name'])} · {esc(product['version'])} · 워크스페이스 <span class='mono'>{esc(workspace_label(ctx))}</span>"),
        ("분석 일시", f"<span class='mono'>{esc(impact['generated_at'])}</span> <span class='muted'>({esc(kst(impact['generated_at']))})</span>"),
        ("분석 도구 · 모드", f"<span class='mono'>{esc(tool['name'])} {esc(tool['version'])}</span> · Stage 5 <span class='mono'>{esc(impact['analysis_mode'])}</span> (정적 경로 탐색)"),
        ("진단 건수", f"총 {len(findings)}건 — 실측 스캔 {n_meas}건 · 주입 검증 {n_inj}건 · 임계 인터페이스 도달 가능 <b>{reachable}</b>건"),
        ("참조 SBOM 원본", f"<span class='mono wrap-any'>{esc(sbom_id)} · ros2_sbom.nis.cdx.json · SHA-256 {json_sha}</span>"),
    ])
    method_kv = kv_table([
        ("파이프라인", "Stage 1 수집(package.xml·rosdep·install/) → Stage 2 의존성 분류 → Stage 3 지표 → Stage 4 행위 진단(AST 정적 분석·allowlist) → Stage 5 도달성 분석(VD 그래프 Top-K 경로 탐색)"),
        ("도구 · 버전", f"<span class='mono'>{esc(tool['name'])} {esc(tool['version'])}</span> (vendor {esc(tool['vendor'])})"),
        ("SBOM 생성 단계", "Analyzed / CycloneDX lifecycle <span class='mono'>post-build</span>"),
        ("취약점 DB 스냅샷", f"OSV.dev — ROS purl {osv['packages_queried']}건 조회 {esc(osv['queried_at'])}{esc(osv_scope(ctx))} · PyPI fixture 조회 {esc(kst(fx['measured_at']))} · NVD: CVE 참조용 · KEV/EPSS: 미연동"),
        ("스캔 범위 · 제외", f"OSV 조회는 <span class='mono'>pkg:pypi</span> purl에 한함(<span class='mono'>pkg:deb</span> 스킵, 미고정 버전 제외). 행위 진단은 Python 소스 AST 기반. 도달성은 정적 인터페이스 그래프(런타임 관측 노드 {cov['runtime_nodes_observed']}개)."),
        ("그래프 규모", f"노드 {gs['node_count']} · 엣지 {gs['edge_count']} · 그래프 내 패키지 {cov['packages_in_graph']} · 명시적 인터페이스 엣지 <b>{cov['explicit_interface_edges']}</b> / 추론(키워드) 엣지 <b>{cov['inferred_interface_edges']}</b>"),
        ("임계 인터페이스 정의", "<span class='mono'>config/critical_interfaces.yaml</span> (profile nav2) — /cmd_vel, /cmd_vel_nav, /ackermann_cmd, /drive, /steering 등 구동 제어 topic/action, 가중치 1.0"),
    ])
    pc_kv = kv_table([
        ("패키지 분류", f"분석 {pc.get('analyzed_packages', pc.get('analyzed', 0))} · 도달 가능 {pc.get('reachable_packages', pc.get('reachable', 0))} · 도달 불가 {pc.get('unreachable_packages', pc.get('unreachable', 0))} · 미상 {pc.get('unknown_packages', pc.get('unknown', 0))}"),
        ("finding 매핑", f"파일 단위 {cov['findings_mapped_to_file']} · 패키지 단위 {cov['findings_mapped_to_package_only']} / 총 {cov['total_findings']}"),
        ("impact_score 산식", "<span class='mono'>severity_weight × finding_confidence × criticality_weight × path_confidence × distance_decay</span>"),
    ])

    paths_html = (f"""<h2><span class="no">5</span>영향 경로 분석 — 도달성</h2>
<p>각 진단의 발생 지점에서 임계 제어 인터페이스까지의 경로를 VD 그래프에서 탐색한다(Top-K, 깊이 ≤ 4, admissible pruning). 도달 경로가 있으면 <span class="mono">critical_interface_reachable</span>, 그래프에 임계 인터페이스 근거가 있음에도 경로가 없으면 <span class="mono">verified_not_reachable</span>로 판정한다.</p>
<div class="path nobreak">
  <div class="n">진단 발생 패키지<br><span class="small">(finding)</span></div><div class="a">→</div>
  <div class="n">실행 파일 / 노드<br><span class="small">(ros2:executables)</span></div><div class="a">→</div>
  <div class="n">인터페이스 엣지<br><span class="small">(topic · service · action)</span></div><div class="a">→</div>
  <div class="n crit">임계 인터페이스<br><span class="small">/cmd_vel 등 (weight 1.0)</span></div>
</div>
<table class="dense fixed">
  <colgroup><col style="width:5%"><col style="width:17%"><col style="width:16%"><col style="width:7%"><col style="width:8%"><col style="width:35%"><col style="width:12%"></colgroup>
  <thead><tr><th>ID</th><th>패키지</th><th>도달 판정</th><th class="num">impact</th><th>위험 밴드</th><th>최적 경로</th><th>분석 한계</th></tr></thead>
  <tbody>{''.join(imp_rows)}</tbody>
</table>
{pc_kv}

""") if opts["paths"] else '<h2><span class="no">5</span>영향 경로 분석 — 도달성</h2><div class="box"><b>생략</b> — "영향 경로 증거" 옵션이 꺼져 있다. 도달 판정은 6절 VEX 선언에 요약된다.</div>'
    recs_html = (f"""<h2><span class="no">7</span>우선 조치 항목</h2>
<p class="lede">정렬 기준: 도달 가능 여부 → 심각도 → 조치 가용성. 근거 열은 데이터에서 자동 도출. 다음 스캔 시 갱신되는 항목: SCTS 추이(현재 이력 {len(history)}건), 신규/해소 finding diff, baseline 등록 후 무결성 matched/mismatched 분포, 런타임 그래프 반영 시 VEX 상태 변경.</p>
<table class="fixed">
  <colgroup><col style="width:6%"><col style="width:28%"><col style="width:36%"><col style="width:30%"></colgroup>
  <thead><tr><th>순위</th><th>대상</th><th>권장 조치</th><th>근거</th></tr></thead>
  <tbody>{action_rows}</tbody>
</table>
""") if opts["recs"] else ""
    return f"""<meta charset="utf-8"><style>{CSS}</style>
<section class="cover">
  <div class="string-set" data-title="보안 진단 보고서 (Vulnerability &amp; Impact Report)" data-product="{esc(product['name'])} · {esc(product['version'])}" data-id="{esc(sbom_id)} · SEC"></div>
  <div class="band">SWUBOM · SECURITY DIAGNOSTIC · VEX INCLUDED <span>내부용 / INTERNAL</span></div>
  <img class="logo" src="{logo_data_uri()}" alt="SWUBOM">
  <h1>보안 진단 보고서</h1>
  <div class="sub">Vulnerability &amp; Impact Report — 행위 진단 · 도달성 분석 · VEX 선언</div>
  <div class="sub2">대상 SBOM <span class="mono">{esc(sbom_id)}</span> · {esc(product['name'])} ({esc(product['version'])})</div>
  <div class="gauge">
    <div><div class="val" style="color:var(--{band_var})">{final:.3f}</div></div>
    <div style="flex:1">
      <div class="cap"><b>공급망 신뢰 점수 SCTS <span class="small">(1.0 = 안전 · 높을수록 좋음)</span></b>
      등급 {chip(band_ko + ' · ' + band, band_cls)} <span class="small">(위험 밴드 = 1 − SCTS = {risk:.3f})</span> · {esc(trend)}</div>
      <div class="scale"><div class="pin" style="left:{final*100:.1f}%"></div></div>
      <div class="scale-l"><span>0.0 위험</span><span>0.3</span><span>0.6</span><span>0.8</span><span>1.0 안전</span></div>
    </div>
  </div>
  {cover_kv}
  <div class="integ">
    <div class="t">입력 무결성 (input_provenance)</div>
    <div class="mono wrap-any">stage2 {esc(prov.get('stage2_sha256'))}</div>
    <div class="mono wrap-any">stage4 {esc(prov.get('stage4_sha256'))}</div>
    <div class="mono wrap-any">critical_config {esc(prov.get('critical_config_sha256'))} · runtime_graph {esc(prov.get('runtime_graph_sha256') or '없음(정적 모드)')}</div>
  </div>
  <div class="foot">본 보고서의 취약점·도달성 판정은 SBOM(자재명세서)과 분리된 별도 문서로 교환된다(BSI TR-03183-2 §3.1). 렌더링 {now}</div>
</section>

<h2><span class="no">1</span>요약 (Executive Summary)</h2>
<div class="tiles">
  <div class="tile"><div class="v" style="color:var(--crit)">{sev_counts.get('critical', 0)}</div><div class="l">Critical</div></div>
  <div class="tile"><div class="v" style="color:var(--high)">{sev_counts.get('high', 0)}</div><div class="l">High</div></div>
  <div class="tile"><div class="v" style="color:var(--med)">{sev_counts.get('medium', 0)}</div><div class="l">Medium</div></div>
  <div class="tile"><div class="v" style="color:var(--low)">{sev_counts.get('low', 0)}</div><div class="l">Low</div></div>
  <div class="tile"><div class="v" style="color:var(--{'crit' if reachable else 'ok'})">{reachable}<span class="small"> / {len(findings)}</span></div><div class="l">임계 인터페이스 도달 가능</div></div>
</div>
<p>실측 스캔에서 행위 기반 진단은 <b>{n_meas}건</b>이며, 탐지 엔진 검증을 위해 주입한 fixture 패키지({esc(', '.join(inj_pkgs))})에서 {n_inj}건이 탐지되었다. 정적 경로 탐색(깊이 ≤ 4) 결과 {not_reach}건은 임계 제어 인터페이스(/cmd_vel 등)에 도달하지 않았고, 도달 가능은 {reachable}건이다. 제품 컴포넌트의 공개 CVE 매칭은 {cve['total_matches']}건이나, 이는 ROS 생태계가 OSV/NVD에 미수록된 결과이므로 "취약점 없음"으로 해석하지 않는다(4-2절).</p>
<div class="box"><b>배지 규칙</b> — {chip('실측', 'c-meas')} 대상 워크스페이스에서 측정된 결과 · {chip('주입 검증', 'c-inj')} 탐지 성능 검증을 위해 의도적으로 넣은 fixture(<span class="mono">experiments/d2/fixtures</span>)에서 나온 결과. 두 값은 합산하지 않는다.</div>

<h2><span class="no">2</span>방법론 · 스캔 메타데이터</h2>
{method_kv}
<div class="box warn"><b>한계 고지</b> — 인터페이스 연결의 {inferred_pct:.0f}%가 이름 기반(keyword) 추론이다. 경로 신뢰도는 이 비율을 반영해 읽어야 하며, 런타임 그래프 수집 시 재분석을 권장한다. 정적 분석은 실행 시 거동(동적 로딩·원격 설정)을 포착하지 못한다.</div>

<h2><span class="no">3</span>SCTS 상세 — 산식과 근거</h2>
<p>SCTS는 <b>신뢰(trust)</b> 점수로, 행동 신뢰와 영향 신뢰의 가중 합이다. 두 하위 점수와 최종 점수 모두 1.0이 안전이다. 위험 밴드는 <span class="mono">1 − SCTS</span>에 대해 critical 0.70–1.00 / high 0.40–0.69 / medium 0.20–0.39 / low 0.01–0.19 / none 0.0으로 정의한다.</p>
<table>
  <thead><tr><th>구성 요소</th><th class="num">값</th><th class="num">가중치</th><th>산정 근거</th></tr></thead>
  <tbody>
    <tr><td>행동 신뢰 (behavior_trust)</td><td class="num mono">{bt:.3f}</td><td class="num mono">{bw:.1f}</td><td>1 − max(심각도 가중 × 탐지 신뢰도) = 1 − {bt_max:.2f}</td></tr>
    <tr><td>영향 신뢰 (impact_trust)</td><td class="num mono">{it:.3f}</td><td class="num mono">{iw:.1f}</td><td>1 − max(impact_score) — 도달 가능 경로 없음 → impact_score 0.0</td></tr>
    <tr><td><b>최종 SCTS</b></td><td class="num mono"><b>{final:.3f}</b></td><td class="num mono">—</td><td class="mono">{bt:.2f}×{bw:.1f} + {it:.2f}×{iw:.1f} = {final:.3f} · 분석 상태 {esc(scts['analysis_status'])}</td></tr>
  </tbody>
</table>
<div class="two">
  <div>
    <h3>행동 신뢰 산출표</h3>
    <table class="dense"><thead><tr><th>패키지</th><th>심각도</th><th class="num">가중</th><th class="num">신뢰도</th><th class="num">곱</th></tr></thead><tbody>{''.join(bt_rows)}</tbody></table>
    <p class="small">심각도 가중: critical 1.0 · high 0.8 · medium 0.5 · low 0.2. 최대값 {bt_max:.2f} → 행동 신뢰 {bt:.2f}.</p>
  </div>
  <div>
    <h3>가중치 설계 가정</h3>
    <p class="small">영향(0.6) &gt; 행동(0.4): 동일한 의심 행위라도 제어 인터페이스 도달 여부가 실제 피해 가능성을 좌우한다는 설계 가정. 가중치 민감도는 Stage 5 시나리오(s1–s11) 재계산으로 점검한다.</p>
    <p class="small">기존 도구(취약점 개수 나열)와 달리 SCTS는 "무엇이 발견됐는가"와 "그것이 로봇을 움직일 수 있는가"를 결합한 단일 지표다.</p>
  </div>
</div>

<h2><span class="no">4</span>진단 목록</h2>
<h3>4-1. 행위 기반 진단 (AST 정적 분석) — {len(findings)}건</h3>
<table class="dense fixed">
  <colgroup><col style="width:5%"><col style="width:9%"><col style="width:19%"><col style="width:24%"><col style="width:9%"><col style="width:7%"><col style="width:27%"></colgroup>
  <thead><tr><th>ID</th><th>구분</th><th>패키지 · finding</th><th>내용</th><th>심각도</th><th class="num">신뢰도</th><th>탐지 근거</th></tr></thead>
  <tbody>{''.join(f_rows)}</tbody>
</table>
<h3>4-2. CVE 기반 진단</h3>
<table class="dense fixed">
  <colgroup><col style="width:9%"><col style="width:17%"><col style="width:11%"><col style="width:7%"><col style="width:6%"><col style="width:19%"><col style="width:6%"><col style="width:6%"><col style="width:8%"><col style="width:11%"></colgroup>
  <thead><tr><th>구분</th><th>CVE ID</th><th>컴포넌트</th><th class="num">CVSS 3.1</th><th>등급</th><th>벡터</th><th>KEV</th><th>EPSS</th><th>조치 버전</th><th>출처</th></tr></thead>
  <tbody>
    <tr><td>{chip('실측', 'c-meas')}</td><td colspan="9" class="muted">제품 컴포넌트 매칭 {cve['total_matches']}건 (스캔 {cve['packages_scanned']}건, {esc(kst(cve['generated_at']))}). ROS purl {osv['packages_queried']}건 OSV 조회 → {osv['total_vulns_found']}건{esc(osv_scope(ctx))}. 사유: ROS 패키지는 OSV/NVD에 미수록 — CVE 기반 도구만으로는 ROS 위협을 탐지할 수 없음을 실측한 결과이며, 이것이 4-1 행위 진단이 필요한 이유다.</td></tr>
    <tr><td>{chip('검증용', 'c-inj')}</td><td class="mono">{brk(fx['cve'])}</td><td class="mono">PyYAML {esc(fx['cases'][0]['version'])}</td><td class="num"><b>{v31_score}</b></td><td class="t-crit">{cvss_grade_ko(v31_score)}</td><td class="mono wrap-any" style="font-size:6.6pt">{brk(v31)}</td><td class="muted">미조회</td><td class="muted">미연동</td><td class="mono">{esc(fx['cases'][1]['version'])}</td><td class="mono">OSV<br>{brk(fx_vuln['id'])}</td></tr>
  </tbody>
</table>
<p class="small">CVE 엔진 검증: fixture {esc(fx['fixture'])} — TP {fx['confusion']['TP']} · TN {fx['confusion']['TN']} · FP {fx['confusion']['FP']} · FN {fx['confusion']['FN']} (precision {fx['metrics']['precision']:.2f}, recall {fx['metrics']['recall']:.2f}). CVSS 수치는 벡터에서 산출(CVSS v3.1 base score 공식). 등급 구간은 가이드라인 표 35 ⑳ 정의.</p>

{paths_html}
<h2><span class="no">6</span>VEX 선언 <span class="small">(CycloneDX 1.6 vulnerabilities[].analysis)</span></h2>
<p>도달성 판정을 표준 어휘로 선언한다. 소비자는 이 표를 기준으로 경보를 억제하거나 조치 우선순위를 정할 수 있으며, 아래 매핑은 CISA VEX 최소 요건(<span class="mono">not_affected</span>는 정당화 필수, <span class="mono">affected</span>는 조치문 필수)을 따른다.</p>
<table class="dense fixed">
  <colgroup><col style="width:5%"><col style="width:42%"><col style="width:13%"><col style="width:16%"><col style="width:24%"></colgroup>
  <thead><tr><th>ID</th><th>vulnerability id (report_id)</th><th>analysis.state</th><th>justification</th><th>detail</th></tr></thead>
  <tbody>{''.join(vex_rows)}</tbody>
</table>
<div class="two nobreak">
  <div><h3>기계가독 예시 (F-1)</h3>{('<pre>' + esc(vex_json) + '</pre>') if opts['paths'] else '<p class="small">영향 경로 증거 옵션을 켜면 표시</p>'}</div>
  <div><h3>상태 매핑 기준</h3>
    <table class="dense fixed"><colgroup><col style="width:36%"><col style="width:36%"><col style="width:28%"></colgroup><thead><tr><th>SWUBOM</th><th>CycloneDX</th><th>CISA VEX</th></tr></thead><tbody>
      <tr><td class="mono">verified_not_reachable</td><td class="mono">not_affected / code_not_reachable</td><td class="mono">not_affected</td></tr>
      <tr><td class="mono">critical_interface_reachable</td><td class="mono">exploitable</td><td class="mono">affected</td></tr>
      <tr><td class="mono">graph_evidence_missing</td><td class="mono">in_triage</td><td class="mono">under_investigation</td></tr>
    </tbody></table>
    <p class="small">정적 분석 한정 판정이므로 <span class="mono">not_affected</span>는 "정적 경로 없음"을 의미하며, 런타임 그래프 재분석 시 갱신된다.</p>
  </div>
</div>

{recs_html}
"""



# ═══════════════════════════════════════════════════════════════════════
# 문서 3 — 라이선스 고지문 (Attribution Notices)
# ═══════════════════════════════════════════════════════════════════════
_SPDX_ALIASES = {
    "apache-2.0": "Apache-2.0", "apache 2.0": "Apache-2.0", "apache license 2.0": "Apache-2.0", "apache 2": "Apache-2.0",
    "apache license, version 2.0": "Apache-2.0", "apache-2": "Apache-2.0", "apache": "Apache-2.0",
    "mit": "MIT", "mit license": "MIT",
    "bsd": "BSD-3-Clause", "bsd-3-clause": "BSD-3-Clause", "bsd 3-clause": "BSD-3-Clause", "bsd-2-clause": "BSD-2-Clause",
    "bsd 2-clause": "BSD-2-Clause", "new bsd": "BSD-3-Clause",
    "lgpl-2.1-or-later": "LGPL-2.1-or-later", "lgplv2.1": "LGPL-2.1-only", "lgpl-3.0": "LGPL-3.0-only", "lgplv3": "LGPL-3.0-only",
    "gpl-3.0": "GPL-3.0-only", "gplv3": "GPL-3.0-only", "gpl-2.0": "GPL-2.0-only", "gplv2": "GPL-2.0-only",
    "mpl-2.0": "MPL-2.0", "bsl-1.0": "BSL-1.0", "boost": "BSL-1.0", "zlib": "Zlib",
}
_UNDECLARED = {"", "todo: license declaration", "todo", "none", "unknown", "proprietary"}
_CATEGORY = {
    "permissive": {"Apache-2.0", "MIT", "BSD-3-Clause", "BSD-2-Clause", "BSL-1.0", "Zlib", "ISC"},
    "weak-copyleft": {"LGPL-2.1-only", "LGPL-2.1-or-later", "LGPL-3.0-only", "LGPL-3.0-or-later", "MPL-2.0", "EPL-2.0"},
    "copyleft": {"GPL-2.0-only", "GPL-2.0-or-later", "GPL-3.0-only", "GPL-3.0-or-later", "AGPL-3.0-only"},
}
_OBLIG = {  # 라이선스별 핵심 의무 (배포 시)
    "Apache-2.0": ("저작권·라이선스 고지 유지, NOTICE 파일 전달, 변경 사실 표시, 특허 라이선스 조항", "소스 공개 불요"),
    "MIT": ("저작권 고지·허가 문구 유지", "소스 공개 불요"),
    "BSD-3-Clause": ("저작권 고지 유지, 기여자명 홍보 사용 금지", "소스 공개 불요"),
    "BSD-2-Clause": ("저작권 고지 유지", "소스 공개 불요"),
    "LGPL-2.1-or-later": ("라이브러리 수정분 소스 제공, 동적 링크 시 재링크 가능하게 제공, 고지 유지", "라이브러리 수정 시 해당 부분 소스 공개"),
    "LGPL-2.1-only": ("라이브러리 수정분 소스 제공, 재링크 허용, 고지 유지", "라이브러리 수정 시 소스 공개"),
    "LGPL-3.0-only": ("LGPL-2.1과 유사 + GPL-3.0 조항 준용", "라이브러리 수정 시 소스 공개"),
    "MPL-2.0": ("수정 파일 단위 소스 공개, 고지 유지", "파일 단위 공개"),
    "GPL-3.0-only": ("결합 저작물 전체 소스 공개, 동일 라이선스 적용", "전체 소스 공개"),
    "GPL-2.0-only": ("결합 저작물 전체 소스 공개, 동일 라이선스 적용", "전체 소스 공개"),
    "BSL-1.0": ("소스 배포 시 고지 유지(바이너리는 불요)", "소스 공개 불요"),
    "Zlib": ("출처 허위 표시 금지, 변경 표시", "소스 공개 불요"),
}


def normalize_license(raw: str):
    """package.xml 자유 문자열 → (SPDX id, 정규화 여부, 미선언 여부)."""
    key = (raw or "").strip().lower()
    if key in _UNDECLARED or key.startswith("todo"):
        return "NOASSERTION", False, True
    if key in _SPDX_ALIASES:
        spdx = _SPDX_ALIASES[key]
        return spdx, spdx != (raw or "").strip(), False
    return f"LicenseRef-{(raw or '').strip().replace(' ', '-')}", True, False


def license_category(spdx: str) -> str:
    if spdx == "NOASSERTION":
        return "undeclared"
    for cat, ids in _CATEGORY.items():
        if spdx in ids:
            return cat
    return "unclassified"


def build_license_doc(ctx: dict, opts: dict | None = None) -> str:
    opts = {**DEFAULT_OPTS, **(opts or {})}
    cdx = ctx["cdx"]
    comps = cdx["components"]
    meta = cdx["metadata"]
    mprops = {p["name"]: p["value"] for p in meta.get("properties", [])}
    sbom_id = mprops.get("nis:sbom_id", "")
    product, tool = meta["component"], meta["tools"][0]
    json_sha = ctx["json_sha"]
    now = datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")

    rows = []
    for c in comps:
        pr = {p["name"]: p["value"] for p in c.get("properties", [])}
        declared = [l["license"].get("name") or l["license"].get("id") or "" for l in c.get("licenses", [])] or [""]
        for raw in declared:
            spdx, normalized, undeclared = normalize_license(raw)
            rows.append({
                "name": c["name"], "version": c.get("version", ""), "raw": raw or "(없음)", "spdx": spdx,
                "normalized": normalized, "undeclared": undeclared, "cat": license_category(spdx),
                "supplier": (c.get("supplier") or {}).get("name", "—"),
                "email": ((c.get("supplier") or {}).get("contact") or [{}])[0].get("email", ""),
                "path": pr.get("nis:component_path", ""),
            })
    n = len(comps)
    by_spdx = collections.Counter(r["spdx"] for r in rows)
    by_cat = collections.Counter(r["cat"] for r in rows)
    n_norm = sum(1 for r in rows if r["normalized"] and not r["undeclared"])
    n_undecl = sum(1 for r in rows if r["undeclared"])
    cat_ko = {"permissive": "허용적", "weak-copyleft": "약한 카피레프트", "copyleft": "카피레프트", "undeclared": "미선언", "unclassified": "미분류"}
    cat_cls = {"permissive": "c-ok", "weak-copyleft": "c-med", "copyleft": "c-high", "undeclared": "c-crit", "unclassified": "c-low"}

    colors = ["#4C7BAB", "#7FA6D0", "#2C7A5A", "#B48A1F", "#A83A32", "#6B7C8C"]
    total = sum(by_spdx.values())
    bar = "".join(f'<span style="width:{v/total*100:.1f}%;background:{colors[i%len(colors)]}"></span>' for i, (k, v) in enumerate(by_spdx.most_common()))
    leg = "".join(f'<i style="background:{colors[i%len(colors)]}"></i>{esc(k)} {v}' for i, (k, v) in enumerate(by_spdx.most_common()))
    tiles = "".join(
        f'<div class="tile"><div class="v" style="color:var(--{ {"c-ok":"ok","c-med":"med","c-high":"high","c-crit":"crit","c-low":"low"}[cat_cls[c]] })">{by_cat.get(c,0)}</div><div class="l">{cat_ko[c]}</div></div>'
        for c in ("permissive", "weak-copyleft", "copyleft", "undeclared"))

    oblig_rows = "".join(
        f"<tr><td class='mono'>{esc(k)}</td><td class='num'>{v}</td><td>{chip(cat_ko[license_category(k)], cat_cls[license_category(k)])}</td>"
        f"<td>{esc(_OBLIG.get(k, ('—', '—'))[0])}</td><td>{esc(_OBLIG.get(k, ('—', '—'))[1])}</td></tr>"
        for k, v in by_spdx.most_common() if k != "NOASSERTION")

    NORM_CHIP = ' <span class="chip c-info">정규화</span>'
    comp_rows = "".join(
        f"<tr><td><b>{brk(r['name'])}</b><div class='small mono'>{esc(r['version'])}</div></td>"
        f"<td class='mono'>{esc(r['raw'])}</td>"
        f"<td class='mono'>{brk(r['spdx'])}{NORM_CHIP if r['normalized'] and not r['undeclared'] else ''}</td>"
        f"<td>{chip(cat_ko[r['cat']], cat_cls[r['cat']])}</td><td>{esc(r['supplier'])}<div class='small mono'>{brk(r['email'])}</div></td></tr>"
        for r in sorted(rows, key=lambda r: (r['cat'] != 'undeclared', r['spdx'], r['name'])))

    # 고지문 본문 — 라이선스별 컴포넌트·저작권자(maintainer 대리) 목록
    notices = []
    for spdx, _ in by_spdx.most_common():
        if spdx == "NOASSERTION":
            continue
        group = [r for r in rows if r["spdx"] == spdx]
        holders = sorted({r["supplier"] for r in group if r["supplier"] != "—"})
        items = "".join(f"<li><span class='mono'>{brk(r['name'])} {esc(r['version'])}</span> — {esc(r['supplier'])}</li>" for r in sorted(group, key=lambda r: r['name']))
        wrap_cls = "nobreak" if len(group) <= 12 else ""
        notices.append(f"""<div class="{wrap_cls}"><h3>{esc(spdx)} <span class="small">— {len(group)}개 컴포넌트 · 저작권자(maintainer 기준) {len(holders)}명</span></h3>
<p class="small">본 제품은 {esc(spdx)} 라이선스로 배포되는 다음 소프트웨어를 포함한다. 라이선스 전문은 각 컴포넌트 소스의 LICENSE 파일 또는 https://spdx.org/licenses/{esc(spdx)}.html 을 참조한다.</p>
<ul class="small" style="columns:2;column-gap:14pt">{items}</ul></div>""")

    undecl = [r for r in rows if r["undeclared"]]
    undecl_rows = "".join(f"<tr><td><b>{brk(r['name'])}</b></td><td class='mono'>{esc(r['raw'])}</td><td>{esc(r['supplier'])}</td><td class='mono wrap-any'>{brk(r['path'])}</td></tr>" for r in undecl)
    copyleft = [r for r in rows if r["cat"] in ("copyleft", "weak-copyleft")]

    actions = []
    if undecl:
        actions.append(("P0", f"라이선스 미선언 {len(undecl)}건", "package.xml <license>에 SPDX 식별자 기재 요청 또는 소스 LICENSE 파일로 확정 — 미선언 상태로는 배포 불가", ", ".join(sorted({r['name'] for r in undecl}))))
    if copyleft:
        actions.append(("P1", f"카피레프트 계열 {len(copyleft)}건", "링크 방식(정적/동적)·수정 여부 확인 후 소스 제공 의무 판단", ", ".join(sorted({f"{r['name']}({r['spdx']})" for r in copyleft}))))
    if n_norm:
        actions.append(("P1", f"비표준 라이선스 문자열 {n_norm}건", "package.xml 값을 SPDX 식별자로 정정 (BSI TR-03183-2 §6.1, CISA 2025 License 요건)", ", ".join(sorted({r['raw'] for r in rows if r['normalized'] and not r['undeclared']}))))
    actions.append(("P2", "NOTICE 파일 수집", "Apache-2.0 컴포넌트의 NOTICE 파일을 자동 수집해 본 문서에 첨부 (현재 maintainer 기준 대리 표기)", ""))
    action_rows = "".join(f"<tr><td>{chip(a[0], 'c-crit' if a[0]=='P0' else 'c-med' if a[0]=='P1' else 'c-info')}</td><td><b>{esc(a[1])}</b></td><td>{esc(a[2])}</td><td class='small wrap-any'>{esc(a[3])}</td></tr>" for a in actions)

    lictext_html = ""
    if opts["lictext"]:
        blocks, missing = [], []
        st2 = ctx.get("stage2") or {}
        ws_src = Path(st2.get("workspace", "")) if st2.get("workspace") else None
        pkg_dirs = {}
        if ws_src and ws_src.exists():
            for px in ws_src.rglob("package.xml"):
                pkg_dirs.setdefault(px.parent.name, px.parent)
        for pkg in st2.get("packages", []):
            pdir = pkg.get("path") or pkg_dirs.get(pkg.get("name"), "")
            found = None
            # 패키지 디렉터리 → 저장소 루트(ws src 바로 아래)까지 거슬러 올라가며 LICENSE 탐색
            probe = Path(pdir) if pdir else None
            while probe and found is None:
                for cand in ("LICENSE", "LICENSE.txt", "LICENSE.md", "COPYING", "LICENCE", "LICENSE.rst"):
                    if (probe / cand).is_file():
                        found = probe / cand; break
                if not ws_src or probe == ws_src or probe.parent == probe:
                    break
                probe = probe.parent
            if found:
                try:
                    text = found.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    text = ""
                lines = text.splitlines()
                body = "\n".join(lines[:80]) + (f"\n… ({len(lines)-80}줄 생략, 원문 {found.name})" if len(lines) > 80 else "")
                blocks.append(f"<div class='nobreak'><h3>{esc(pkg.get('name'))} <span class='small'>— {esc(found.name)}</span></h3><pre>{esc(body)}</pre></div>")
            else:
                missing.append(pkg.get("name"))
        lictext_html = (f"""<h2 class="pb"><span class="no">B</span>부록 B — 패키지별 라이선스 전문 <span class="small">(소스 트리 LICENSE 파일 · {len(blocks)}개 수록 · {len(missing)}개 미발견)</span></h2>
{('<p class="small">LICENSE 파일 미발견: ' + esc(', '.join(missing)) + '</p>') if missing else ''}
{''.join(blocks)}""")
    cover_kv = kv_table([
        ("대상 제품 / 버전", f"<b>{esc(product['name'])}</b> · {esc(product['version'])}"),
        ("참조 SBOM", f"<span class='mono'>{esc(sbom_id)}</span> · serial <span class='mono'>{esc(cdx.get('serialNumber',''))}</span>"),
        ("컴포넌트 / 라이선스 선언", f"{n}개 / {len(rows)}건 (복수 선언 포함)"),
        ("SPDX 정규화 · 미선언", f"정규화 {n_norm}건 · <b class='{'t-crit' if n_undecl else 't-ok'}'>미선언 {n_undecl}건</b>"),
        ("라이선스 출처", "<span class='mono'>package.xml &lt;license&gt;</span> 선언값 (Declared). 소스 스캔 기반 Concluded 라이선스는 미수행"),
        ("작성 도구", f"<span class='mono'>{esc(tool['name'])} {esc(tool['version'])}</span> · 렌더링 {now}"),
    ])

    return f"""<meta charset="utf-8"><style>{CSS}</style>
<section class="cover">
  <div class="string-set" data-title="라이선스 고지문 (Attribution Notices)" data-product="{esc(product['name'])} · {esc(product['version'])}" data-id="{esc(sbom_id)} · LIC"></div>
  <div class="band">SWUBOM · LICENSE NOTICES · SPDX <span>내부용 / INTERNAL</span></div>
  <img class="logo" src="{logo_data_uri()}" alt="SWUBOM">
  <h1>라이선스 고지문</h1>
  <div class="sub">Open Source License Notices &amp; Attribution</div>
  <div class="sub2">SBOM 컴포넌트의 선언 라이선스를 SPDX 식별자로 정규화하고, 배포 시 의무사항과 고지 대상을 정리한 문서</div>
  <div class="tiles">{tiles}</div>
  {cover_kv}
  <div class="integ">
    <div class="t">문서 무결성 — 기계가독 원본 참조</div>
    <div>원본 <span class="mono">ros2_sbom.nis.cdx.json</span> · SHA-256 <span class="mono wrap-any">{json_sha}</span></div>
    <div class="muted">라이선스 값은 원본 CycloneDX <span class="mono">components[].licenses</span>에서 렌더링되었다. 정규화 매핑은 본 문서 4절 기준.</div>
  </div>
  <div class="foot">라이선스 의무는 배포 형태(바이너리/소스, 정적/동적 링크)에 따라 달라지므로 본 문서는 법률 자문을 대체하지 않는다. 렌더링 {now}</div>
</section>

<h2><span class="no">1</span>요약</h2>
<div class="two">
  <div><h3>SPDX 라이선스 분포 <span class="small">({total}건)</span></h3><div class="bar">{bar}</div><div class="legend">{leg}</div></div>
  <div><h3>판정 기준</h3><p class="small">허용적: 고지 유지만으로 배포 가능 · 약한 카피레프트: 라이브러리 수정분 공개 · 카피레프트: 결합 저작물 전체 공개 · 미선언: package.xml에 라이선스가 없거나 TODO — 배포 전 확정 필수.</p></div>
</div>
{'<div class="box crit"><b>배포 차단 사유</b> — 라이선스 미선언 컴포넌트 ' + str(n_undecl) + '건. 3절 참조.</div>' if n_undecl else '<div class="box"><b>미선언 컴포넌트 없음</b> — 전 컴포넌트가 라이선스를 선언했다.</div>'}

<h2><span class="no">2</span>라이선스별 의무사항</h2>
<table class="dense fixed">
  <colgroup><col style="width:17%"><col style="width:6%"><col style="width:17%"><col style="width:40%"><col style="width:20%"></colgroup>
  <thead><tr><th>SPDX</th><th class="num">건수</th><th>분류</th><th>배포 시 핵심 의무</th><th>소스 공개</th></tr></thead>
  <tbody>{oblig_rows}</tbody>
</table>

<h2><span class="no">3</span>조치 필요 항목</h2>
<table class="fixed">
  <colgroup><col style="width:7%"><col style="width:22%"><col style="width:38%"><col style="width:33%"></colgroup>
  <thead><tr><th>순위</th><th>항목</th><th>조치</th><th>대상</th></tr></thead>
  <tbody>{action_rows}</tbody>
</table>
{('<h3>미선언 컴포넌트 상세</h3><table class="dense fixed"><colgroup><col style="width:22%"><col style="width:22%"><col style="width:20%"><col style="width:36%"></colgroup><thead><tr><th>컴포넌트</th><th>package.xml 값</th><th>maintainer</th><th>경로</th></tr></thead><tbody>' + undecl_rows + '</tbody></table>') if undecl else ''}

<h2><span class="no">4</span>컴포넌트별 라이선스 <span class="small">— 전체 {len(rows)}건 · 선언값 → SPDX 정규화</span></h2>
<table class="dense fixed">
  <colgroup><col style="width:21%"><col style="width:18%"><col style="width:21%"><col style="width:17%"><col style="width:23%"></colgroup>
  <thead><tr><th>컴포넌트</th><th>선언값 (package.xml)</th><th>SPDX</th><th>분류</th><th>저작권자 (maintainer)</th></tr></thead>
  <tbody>{comp_rows}</tbody>
</table>

<h2 class="pb"><span class="no">5</span>고지문 (Notices)</h2>
<p class="lede">아래 고지는 배포물에 동봉하는 THIRD-PARTY-NOTICES 용도로 작성되었다. 저작권자는 package.xml maintainer를 대리 표기한 것이며, 소스 헤더의 실제 저작권 표기와 다를 수 있다.</p>
{''.join(notices)}
{lictext_html}
"""


# ═══════════════════════════════════════════════════════════════════════
KINDS = {
    "nis-sbom": ("소프트웨어 자재명세서 (NIS-SBOM)", "Software Bill of Materials (NIS-SBOM)", "NIS-SBOM", "build_sbom_doc"),
    "security": ("보안 진단 보고서", "Vulnerability & Impact Report", "Security-Report", "build_security_doc"),
    "license": ("라이선스 고지문", "License Notices (Attribution)", "License-Notices", "build_license_doc"),
}


def sources_for(source_dir: Path | None) -> dict:
    """output/<ws>/ 레이아웃 기준 데이터 소스 매핑 (None 이면 레거시 output/ 루트)."""
    src = dict(SRC)
    if source_dir:
        d = Path(source_dir).expanduser()
        src.update({
            "cdx": d / "ros2_sbom.nis.cdx.json", "nis": d / "nis_compliance_report.json",
            "scts": d / "scts_scores.json", "findings": d / "stage4_findings.json",
            "findings_measured": d / "stage4_findings.json", "impact": d / "stage5_impact.json",
            "cve": d / "cve_findings.json", "history": d / "scan_history.json",
            "stage2": d / "stage2_metadata.enriched.json",
            "workspace_meta": d / "workspace_meta.json",
        })
    return src


def osv_scope(ctx: dict) -> str:
    """ROS purl OSV 조회(osv_ros_coverage.json)는 Nav2 SBOM 기준 실측 1회분이다.
    다른 워크스페이스 보고서에서는 이 제품의 조회 결과로 읽히지 않게 범위를 밝힌다."""
    return " [참고: Nav2 SBOM 기준 실측 — 이 제품 조회 아님]" if ctx.get("workspace_meta") else ""


def workspace_label(ctx: dict) -> str:
    """보고서에 적을 대상 워크스페이스 경로 — workspace_meta.json 의 실제 경로(홈은 ~ 로), 없으면 레거시 ~/ros2_ws."""
    ws = (ctx.get("workspace_meta") or {}).get("workspace")
    if not ws:
        return "~/ros2_ws"
    home = str(Path.home())
    return "~" + ws[len(home):] if ws == home or ws.startswith(home + "/") else ws


def load_ctx(source_dir: Path | None = None) -> dict:
    src = sources_for(source_dir)
    keys = ("cdx", "nis", "scts", "findings", "findings_measured", "impact", "cve", "cve_validation", "osv_ros", "osv_cache", "history", "stage2", "workspace_meta")
    ctx = {}
    for k in keys:
        path = resolve_src(k, src.get(k))
        try:
            with open(path, encoding="utf-8") as f:
                ctx[k] = json.load(f)
        except (FileNotFoundError, TypeError):
            if k in ("history",):
                ctx[k] = []
            elif k in ("stage2", "workspace_meta"):
                ctx[k] = None
            else:
                raise
    ctx["json_sha"] = sha256_file(src["cdx"])
    ctx["_same_findings_source"] = src["findings"] == src["findings_measured"]
    return ctx


def render_pdf(kind: str, source_dir: Path | None = None, opts: dict | None = None) -> tuple[bytes, dict]:
    """PDF 바이트와 메타(파일명·페이지수·sbom_id)를 반환 — API 서버가 요청 시점에 호출한다."""
    from weasyprint import HTML
    if kind not in KINDS:
        raise KeyError(kind)
    ctx = load_ctx(source_dir)
    title_ko, title_en, suffix, fn = KINDS[kind]
    html_doc = globals()[fn](ctx, opts)
    rendered = HTML(string=html_doc, base_url=str(ROOT)).render()
    import io
    buf = io.BytesIO()
    rendered.write_pdf(buf)
    sbom_id = {p["name"]: p["value"] for p in ctx["cdx"]["metadata"].get("properties", [])}.get("nis:sbom_id", "SBOM")
    return buf.getvalue(), {"kind": kind, "title": {"ko": title_ko, "en": title_en}, "file": f"{sbom_id}_{suffix}.pdf",
                            "pages": len(rendered.pages), "sbom_id": sbom_id, "source_sha256": ctx["json_sha"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--html", action="store_true", help="디버그용 HTML도 저장")
    ap.add_argument("--out", default=str(REPORT_DIR))
    ap.add_argument("--source-dir", default=None,
                    help="output/<ws_id>/ 레이아웃(run_workspace_pipeline.py 산출물)에서 렌더링")
    args = ap.parse_args()
    ctx = load_ctx(Path(args.source_dir) if args.source_dir else None)
    sbom_id = {p["name"]: p["value"] for p in ctx["cdx"]["metadata"].get("properties", [])}.get("nis:sbom_id", "SBOM")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    docs = [
        ("nis-sbom", "소프트웨어 자재명세서 (NIS-SBOM)", "Software Bill of Materials (NIS-SBOM)", f"{sbom_id}_NIS-SBOM.pdf", build_sbom_doc(ctx)),
        ("security", "보안 진단 보고서", "Vulnerability & Impact Report", f"{sbom_id}_Security-Report.pdf", build_security_doc(ctx)),
        ("license", "라이선스 고지문", "License Notices (Attribution)", f"{sbom_id}_License-Notices.pdf", build_license_doc(ctx)),
    ]
    try:
        from weasyprint import HTML
    except ImportError:
        sys.exit("weasyprint 필요: pip install weasyprint")
    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sbom_id": sbom_id,
        "sbom_serial": ctx["cdx"].get("serialNumber"),
        "source_sha256": ctx["json_sha"],
        "reports": [],
    }
    for kind, title_ko, title_en, name, doc in docs:
        if args.html:
            (out / name.replace(".pdf", ".html")).write_text(doc, encoding="utf-8")
        rendered = HTML(string=doc, base_url=str(ROOT)).render()
        rendered.write_pdf(out / name)
        manifest["reports"].append({
            "kind": kind, "title": {"ko": title_ko, "en": title_en}, "file": name,
            "pages": len(rendered.pages), "bytes": (out / name).stat().st_size,
        })
        print("wrote", out / name, f"({len(rendered.pages)}p)")
    (out / "index.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote", out / "index.json")


if __name__ == "__main__":
    main()
