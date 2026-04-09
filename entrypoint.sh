#!/bin/bash
set -e
source /opt/ros/humble/setup.bash
source /ros2_ws/install/setup.bash
source /app/.venv/bin/activate
exec "$@"
