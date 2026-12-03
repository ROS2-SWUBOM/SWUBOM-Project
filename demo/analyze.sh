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
fi
python3 scripts/export_dashboard.py --ws picar
python3 scripts/export_picar_crg.py

echo "완료: 대시보드를 새로고침한 뒤 PiCar-B Attack Demo를 선택하세요."
