#!/usr/bin/env bash
# PiCar-B 정상 상태를 baseline으로 기록하고 대시보드에 정상 결과를 표시한다.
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
  --product-name "PiCar-B Attack Demo" \
  --write-baseline
python3 scripts/export_dashboard.py --ws picar

echo "정상 baseline 완료: 대시보드에서 PiCar-B Attack Demo를 선택할 수 있습니다."
