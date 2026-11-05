#!/usr/bin/env bash
# 사용: bash verify_sha.sh <검사할 파일>  → 봉인된 E1 해시와 비교 (MATCH/MISMATCH)
set -euo pipefail
ROOT="${SWUBOM_ROOT:-$HOME/ros2_sbom_project}"
S="$ROOT/experiments/week5/_sealed/E1_original/SHA256SUMS"
f="$1"; b=$(basename "$f")
want=$(awk -v n="$b" '$2==n{print $1}' "$S")
[ -n "$want" ] || { echo "UNKNOWN  ($b 는 봉인 목록에 없음)"; exit 2; }
got=$(sha256sum "$f" | awk '{print $1}')
[ "$want" = "$got" ] && echo "MATCH     $b" || { echo "MISMATCH  $b"; echo " baseline=$want"; echo " observed=$got"; }
