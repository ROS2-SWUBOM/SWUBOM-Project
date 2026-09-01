#!/bin/bash
# 시연용 변조 — picar_b_bridge 파일 내용 변경 (이름·버전은 그대로)
set -e
WS="${PICAR_WS:-$HOME/picar_ros2_ws}"
TARGET="$WS/install/picar_b_bridge/lib/python3.10/site-packages/picar_b_bridge/bridge.py"

echo "=== 변조 전 ==="
sha256sum "$TARGET"

echo "# tampered for SWUBOM demo" >> "$TARGET"

echo "=== 변조 후 ==="
sha256sum "$TARGET"
echo
echo "패키지 이름: picar_b_bridge (변화 없음)"
echo "패키지 버전: 0.1.0 (변화 없음)"
