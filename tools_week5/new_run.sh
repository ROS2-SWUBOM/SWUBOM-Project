#!/usr/bin/env bash
# 사용: bash new_run.sh E3 04   → run 폴더 + record.json 사전 입력
set -euo pipefail
[ $# -eq 2 ] || { echo "사용: new_run.sh <E1~E6> <run번호 2자리>"; exit 1; }
ROOT="${SWUBOM_ROOT:-$HOME/ros2_sbom_project}"
D="$ROOT/experiments/week5/$1/run_$2"
mkdir -p "$D"/{raw,integrity,crg,runtime,gt}
if [ -e "$D/record.json" ]; then echo "[SKIP] 이미 있음: $D/record.json"; exit 0; fi
COMMIT=$(git -C "$ROOT" rev-parse --short HEAD 2>/dev/null || echo UNKNOWN)
NOW=$(date -Iseconds)
sed -e "s/\"experiment_id\": \"E?\"/\"experiment_id\": \"$1\"/" \
    -e "s/\"run_id\": \"run_??\"/\"run_id\": \"run_$2\"/" \
    -e "s/\"SWUBOM_commit\": \"\"/\"SWUBOM_commit\": \"$COMMIT\"/" \
    -e "s/\"recorded_at\": \"\"/\"recorded_at\": \"$NOW\"/" \
    "$ROOT/experiments/week5/_templates/record_template.json" > "$D/record.json"
echo "[OK] $D/record.json (SWUBOM_commit=$COMMIT)"
