#!/bin/bash
# 원상복구 — 재빌드로 install 트리를 되돌린다
set -e
WS="${PICAR_WS:-$HOME/picar_ros2_ws}"
cd "$WS"
rm -rf build install log
source /opt/ros/humble/setup.bash
colcon build
echo "복구 완료. Stage 1을 다시 돌리면 matched 로 돌아옵니다."
