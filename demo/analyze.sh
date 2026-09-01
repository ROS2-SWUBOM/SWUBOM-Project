#!/bin/bash
# 파이프라인 전체 실행 (브리지가 떠 있어야 런타임 그래프가 잡힌다)
set -e
cd "$HOME/ros2_sbom_project"
WS="${PICAR_WS:-$HOME/picar_ros2_ws}"

python3 scripts/run_stage1.py --workspace-src "$WS/src" --install-dir "$WS/install"
python3 scripts/run_stage4.py
python3 scripts/collect_runtime_graph.py \
  --package-map config/picar_node_package_map.json \
  --coverage partial --launch-profile picar_bridge \
  --output output/runtime_graph.json
python3 scripts/run_stage5.py --mode hybrid \
  --runtime-graph output/runtime_graph.json \
  --graph-output output/stage5_graph.json
python3 scripts/run_stage4_5.py --impact output/stage5_impact.json
python3 scripts/run_stage3.py
