#!/usr/bin/env bash
# 기존 SBOM 도구(Syft·Trivy)의 ROS 2 패키지 인식률 비교 — 대시보드 SCTS 화면 "기존 SBOM 도구와 비교" 출처.
# 사용: bash experiments/tool_comparison/scripts/run_comparison.sh [워크스페이스=~/ros2_ws]
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
WS="${1:-$HOME/ros2_ws}"
OUT="$ROOT/experiments/tool_comparison/results"
mkdir -p "$OUT"
syft version  | grep -E '^Version' > "$OUT/tool_versions.txt"
trivy --version | head -1 >> "$OUT/tool_versions.txt"
# 같은 입력(워크스페이스 src/ + install/)을 두 도구에 그대로 준다
syft  "dir:$WS" -o cyclonedx-json="$OUT/syft.cdx.json" -q
trivy fs --quiet --format cyclonedx --output "$OUT/trivy.cdx.json" "$WS"
python3 "$ROOT/experiments/tool_comparison/scripts/score.py" \
  --swubom "$ROOT/dashboard/public/data/ws/nav2/sbom.json" \
  --syft "$OUT/syft.cdx.json" --trivy "$OUT/trivy.cdx.json" --out "$OUT/summary.json"
