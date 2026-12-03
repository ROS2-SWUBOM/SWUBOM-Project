#!/usr/bin/env bash
# 지금 대시보드에 떠 있는 PiCar 분석 결과(output/picar/) 그대로 PDF 3종을 만든다.
#   · 분석을 다시 돌리지 않는다 → 스캔 번호·SCTS·진단 수가 화면과 같다
#   · dashboard/public/reports/picar/ 와 reports.json 갱신 + 보관용 복사본(output/picar_pdf/<시각>_scan<N>/)
# 사용: bash demo/pdf_now.sh
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
source "$ROOT/demo/lib_pdf.sh"
SRC=output/picar
[[ -f "$SRC/ros2_sbom.nis.cdx.json" ]] || { echo "분석 결과가 없습니다. 먼저 bash demo/analyze.sh" >&2; exit 1; }
PDFPY="$(pdf_python "$ROOT")" || { echo "weasyprint 없음 — bash demo/setup_pdf.sh 먼저" >&2; exit 1; }

PDF_DIR=dashboard/public/reports/picar
rm -f "$PDF_DIR"/*.pdf "$PDF_DIR"/index.json
"$PDFPY" scripts/render_pdf_reports.py --source-dir "$SRC" --out "$PDF_DIR" >/dev/null
cp "$PDF_DIR/index.json" dashboard/public/data/ws/picar/reports.json

SCAN="$(python3 - <<'PY'
import json
s = json.load(open("dashboard/public/data/ws/picar/summary.json"))
sc = json.load(open("output/picar/scts_scores.json"))
t = s["trust"]
print(s["scan"]["scanId"])
import sys
print(f"화면 값  SCAN #{s['scan']['scanId']} · SCTS {t['scts']:.2f} (Behavior {t['behavior']:.2f} · Impact {t['impact']:.2f}) · 진단 {s['kpi']['openFindings']} · Critical {s['kpi']['criticalFindings']}", file=sys.stderr)
print(f"PDF 입력 SCTS {sc['final_scts']:.2f} (Behavior {sc['behavior_trust']:.2f} · Impact {(sc['impact_trust'] if sc['impact_trust'] is not None else 1.0):.2f})", file=sys.stderr)
PY
)"
KEEP="output/picar_pdf/$(date +%Y%m%d_%H%M%S)_scan${SCAN}"
mkdir -p "$KEEP"
cp "$PDF_DIR"/*.pdf "$PDF_DIR/index.json" "$SRC/scts_scores.json" "$SRC/scan_history.json" dashboard/public/data/ws/picar/summary.json "$KEEP/"
python3 - "$PDF_DIR" <<'PY'
import json, pathlib, sys
d = pathlib.Path(sys.argv[1]); m = json.loads((d / "index.json").read_text())
assert len(m["reports"]) == 3 and all((d / r["file"]).stat().st_size > 0 for r in m["reports"]), "PDF 생성 실패"
print("PDF 3종:", ", ".join(f"{r['file']} ({r['pages']}p)" for r in m["reports"]))
PY
echo "보관: $KEEP"
