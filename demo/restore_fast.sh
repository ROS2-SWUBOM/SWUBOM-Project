#!/bin/bash
# 빠른 복구 — colcon 재빌드 없이 원본 bridge.py 를 되돌린다 (수 초).
set -e
WS="${PICAR_WS:-$HOME/picar_ros2_ws}"
TARGET="$WS/install/picar_b_bridge/lib/python3.10/site-packages/picar_b_bridge/bridge.py"
if [ ! -f "$TARGET.pristine" ]; then
  echo "원본 백업이 없습니다. demo/restore.sh(전체 재빌드)를 쓰세요." >&2; exit 1
fi
cp "$TARGET.pristine" "$TARGET"
echo "복구 완료(재빌드 없음):"; sha256sum "$TARGET"
echo "브리지 재시작 후 demo/analyze.sh 로 대시보드 정상 복귀"
