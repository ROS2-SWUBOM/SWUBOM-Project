#!/usr/bin/env python3
"""
SWUBOM 대시보드 API 서버 (FastAPI)

대시보드의 정적 JSON(public/data/…)은 그대로 두고, 요청 시점에 계산이 필요한 것만 API 로 제공한다.
  GET  /api/health
  GET  /api/workspaces                         output/<id>/workspace_meta.json 기준 워크스페이스 목록
  GET  /api/reports/{ws}/{kind}.pdf            PDF 를 요청 시점에 실시간 렌더링 (kind: nis-sbom | security | license)
        ?detail=1|2|3&appendix=1&recs=1&paths=1&lictext=0
  POST /api/export/{ws}                        output/<ws>/ → dashboard/public/data/ws/<ws>/ 재생성 (화면 데이터 갱신)

실행:
  .venv/bin/python -m uvicorn --app-dir scripts dashboard_api:app --port 8000 --reload
  (dashboard: npm run dev — vite 가 /api 를 8000 으로 프록시)
"""
from __future__ import annotations

import sys
import time
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse, Response

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import render_pdf_reports as rpr  # noqa: E402

OUTPUT = ROOT / "output"
app = FastAPI(title="SWUBOM Dashboard API", version="0.1.0")

# ── 렌더 캐시 ──────────────────────────────────────────────────────────
# 키 = (ws, kind, opts, 산출물 지문). 파이프라인 산출물이 바뀌면 지문이 바뀌어 자동 무효화되므로
# 캐시 히트여도 "최신 산출물 기준"이 보장된다. 서버 시작 시 기본 옵션을 백그라운드로 미리 렌더링한다.
import hashlib
import json
import threading
from collections import OrderedDict

_CACHE: "OrderedDict[str, tuple[bytes, dict]]" = OrderedDict()
_CACHE_MAX = 64
_LOCK = threading.Lock()
_INFLIGHT: dict[str, threading.Event] = {}
_FP_FILES = ("ros2_sbom.nis.cdx.json", "nis_compliance_report.json", "scts_scores.json", "stage4_findings.json",
             "stage5_impact.json", "cve_findings.json", "stage2_metadata.enriched.json", "scan_history.json",
             "workspace_meta.json")


_CODE_FILES = (ROOT / "scripts" / "render_pdf_reports.py",)


def _fingerprint(src: Path) -> str:
    h = hashlib.sha1()
    for f in _CODE_FILES:               # 렌더러 코드가 바뀌어도 캐시 무효화
        if f.exists():
            h.update(f"code:{f.stat().st_mtime_ns};".encode())
    for name in _FP_FILES:
        f = src / name
        if f.exists():
            st = f.stat()
            h.update(f"{name}:{st.st_mtime_ns}:{st.st_size};".encode())
    return h.hexdigest()[:16]


def _cache_key(ws: str, kind: str, opts: dict, fp: str) -> str:
    return f"{ws}|{kind}|{json.dumps(opts, sort_keys=True)}|{fp}"


def _render_cached(ws: str, kind: str, opts: dict) -> tuple[bytes, dict, bool]:
    src = _ws_dir(ws)
    key = _cache_key(ws, kind, opts, _fingerprint(src))
    with _LOCK:
        hit = _CACHE.get(key)
        if hit:
            _CACHE.move_to_end(key)
            return hit[0], hit[1], True
        ev = _INFLIGHT.get(key)
        if ev is None:
            ev = threading.Event()
            _INFLIGHT[key] = ev
            owner = True
        else:
            owner = False
    if not owner:                      # 같은 문서를 다른 요청이 렌더링 중 → 완료 대기
        ev.wait(timeout=120)
        with _LOCK:
            hit = _CACHE.get(key)
        if hit:
            return hit[0], hit[1], True
    try:
        pdf, meta = rpr.render_pdf(kind, src, opts)
        with _LOCK:
            _CACHE[key] = (pdf, meta)
            while len(_CACHE) > _CACHE_MAX:
                _CACHE.popitem(last=False)
        return pdf, meta, False
    finally:
        with _LOCK:
            _INFLIGHT.pop(key, None)
        ev.set()


def _prewarm():
    """서버 시작 직후 모든 워크스페이스 × 3종을 기본 옵션으로 미리 렌더링 (백그라운드)."""
    for meta in sorted(OUTPUT.glob("*/workspace_meta.json")):
        ws = meta.parent.name
        for kind in rpr.KINDS:
            try:
                _render_cached(ws, kind, dict(rpr.DEFAULT_OPTS))
            except Exception as exc:  # noqa: BLE001
                print(f"[prewarm] {ws}/{kind} 실패: {exc}")
    print(f"[prewarm] 완료 — 캐시 {len(_CACHE)}건")


@app.on_event("startup")
def _startup():
    threading.Thread(target=_prewarm, name="pdf-prewarm", daemon=True).start()


def _ws_dir(ws: str) -> Path:
    if not ws or "/" in ws or ".." in ws:
        raise HTTPException(400, "invalid workspace id")
    d = OUTPUT / ws
    if not (d / "ros2_sbom.nis.cdx.json").exists():
        raise HTTPException(404, f"workspace '{ws}' has no pipeline output (run run_workspace_pipeline.py)")
    return d


@app.get("/api/health")
def health():
    return {"ok": True, "time": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "kinds": list(rpr.KINDS), "cache": len(_CACHE)}


@app.get("/api/workspaces")
def workspaces():
    import json
    rows = []
    for meta in sorted(OUTPUT.glob("*/workspace_meta.json")):
        m = json.loads(meta.read_text(encoding="utf-8"))
        rows.append({"id": meta.parent.name, "productName": m.get("product_name"), "generatedAt": m.get("generated_at"),
                     "hasSbom": (meta.parent / "ros2_sbom.nis.cdx.json").exists()})
    return rows


@app.get("/api/reports/{ws}/{kind}.pdf")
def report_pdf(
    ws: str, kind: str,
    detail: int = Query(2, ge=1, le=3),
    appendix: int = Query(1, ge=0, le=1),
    recs: int = Query(1, ge=0, le=1),
    paths: int = Query(1, ge=0, le=1),
    lictext: int = Query(0, ge=0, le=1),
):
    if kind not in rpr.KINDS:
        raise HTTPException(404, f"unknown report kind '{kind}' (nis-sbom | security | license)")
    src = _ws_dir(ws)
    opts = {"detail": detail, "appendix": bool(appendix), "recs": bool(recs), "paths": bool(paths), "lictext": bool(lictext)}
    t0 = time.perf_counter()
    try:
        pdf, meta, cached = _render_cached(ws, kind, opts)
    except FileNotFoundError as exc:
        raise HTTPException(409, f"missing pipeline artifact: {exc}") from exc
    ms = int((time.perf_counter() - t0) * 1000)
    fname = meta["file"]
    headers = {
        "Content-Disposition": f"attachment; filename=\"{fname}\"; filename*=UTF-8''{quote(fname)}",
        "X-Report-Pages": str(meta["pages"]),
        "X-Report-Render-Ms": str(ms),
        "X-Report-Cache": "hit" if cached else "miss",
        "X-Report-Fingerprint": _fingerprint(src),
        "X-Report-Sbom-Id": meta["sbom_id"],
        "X-Report-Source-Sha256": meta["source_sha256"],
        "Cache-Control": "no-store",
    }
    return Response(content=pdf, media_type="application/pdf", headers=headers)


@app.post("/api/export/{ws}")
def export_ws(ws: str):
    _ws_dir(ws)
    import export_dashboard as ed
    t0 = time.perf_counter()
    ok = ed.export_workspace(ws, pdf=False)
    if not ok:
        raise HTTPException(409, "export failed")
    rows = ed.build_workspaces()
    import json
    (ed.DATA_DIR / "workspaces.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return JSONResponse({"ok": True, "ws": ws, "ms": int((time.perf_counter() - t0) * 1000)})
