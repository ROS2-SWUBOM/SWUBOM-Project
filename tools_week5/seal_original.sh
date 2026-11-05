#!/usr/bin/env bash
# 사용: bash seal_original.sh <파일...>  → E1 원본을 _sealed/E1_original 에 읽기전용 봉인 + SHA256SUMS
set -euo pipefail
ROOT="${SWUBOM_ROOT:-$HOME/ros2_sbom_project}"
S="$ROOT/experiments/week5/_sealed/E1_original"
mkdir -p "$S"
for f in "$@"; do
  b=$(basename "$f")
  [ -e "$S/$b" ] && { echo "[SKIP] 이미 봉인됨: $b"; continue; }
  cp "$f" "$S/$b"; chmod a-w "$S/$b"
  echo "$(readlink -f "$f")" >> "$S/ORIGIN_PATHS.txt"
done
( cd "$S" && sha256sum $(ls | grep -v -e SHA256SUMS -e ORIGIN_PATHS.txt) > SHA256SUMS )
echo "[OK] 봉인 완료"; cat "$S/SHA256SUMS"
