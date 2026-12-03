#!/usr/bin/env bash
# PiCar-B 변조 후 분석 결과를 대시보드의 독립 워크스페이스(picar)로 export한다.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WS="${PICAR_WS:-$HOME/picar_ros2_ws}"

if [[ ! -d "$WS/src" || ! -d "$WS/install" ]]; then
  echo "PiCar 워크스페이스의 src/ 또는 install/ 경로가 없습니다: $WS" >&2
  echo "먼저 PICAR_WS를 설정하고 colcon build를 완료하세요." >&2
  exit 1
fi

cd "$ROOT"
python3 scripts/run_workspace_pipeline.py \
  --ws-id picar \
  --workspace "$WS" \
  --product-name "PiCar-B Attack Demo"
if [[ -f output/picar/runtime_graph.json ]]; then
  echo "[analyze] 런타임 그래프 발견 -> stage5 재실행 (CONFIRMED)"
  python3 scripts/run_stage5.py --stage2 output/picar/stage2_metadata.enriched.json --findings output/picar/stage4_findings.json --output output/picar/stage5_impact.json --mode hybrid --runtime-graph output/picar/runtime_graph.json
  python3 scripts/run_stage4_5.py --stage2 output/picar/stage2_metadata.enriched.json --impact output/picar/stage5_impact.json --output output/picar/scts_report.json
  # 대시보드·PDF 가 읽는 최종 SCTS(scts_scores.json)도 갱신된 stage5 로 다시 계산
  python3 scripts/generate_pdf_report.py --stage2 output/picar/stage2_metadata.enriched.json --findings output/picar/stage4_findings.json --impact output/picar/stage5_impact.json --output-dir output/picar --no-pdf
fi

# 대시보드 export + PDF 3종 (이전 PDF 는 지워서, 실패 시 지난 분석의 PDF 가 남지 않게 한다)
source "$ROOT/demo/lib_pdf.sh"
rm -f dashboard/public/reports/picar/*.pdf dashboard/public/reports/picar/index.json dashboard/public/data/ws/picar/reports.json
if PDFPY="$(pdf_python "$ROOT")"; then
  "$PDFPY" scripts/export_dashboard.py --ws picar --pdf
else
  echo "[analyze] ⚠ weasyprint 없음 — PDF 생략 (bash demo/setup_pdf.sh 를 먼저 실행)" >&2
  python3 scripts/export_dashboard.py --ws picar
fi
python3 scripts/export_picar_crg.py

if python3 - <<'PY'
import json, pathlib, sys
m = pathlib.Path("dashboard/public/data/ws/picar/reports.json")
if not m.exists():
    sys.exit(1)
d = json.loads(m.read_text())
files = [pathlib.Path("dashboard/public/reports/picar") / r["file"] for r in d["reports"]]
if len(files) != 3 or not all(f.exists() and f.stat().st_size > 0 for f in files):
    sys.exit(1)
print("[analyze] PDF 3종 생성 확인:", ", ".join(f"{r['file']} ({r['pages']}p)" for r in d["reports"]))
PY
then :; else
  echo "==================================================================" >&2
  echo "[analyze] ⚠ PDF 리포트가 생성되지 않았습니다. 대시보드 PDF 버튼이 비활성입니다." >&2
  echo "          bash demo/setup_pdf.sh 실행 후 analyze.sh 를 다시 실행하세요." >&2
  echo "==================================================================" >&2
fi

echo "완료: 대시보드를 새로고침한 뒤 PiCar-B Attack Demo를 선택하세요."
