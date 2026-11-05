#!/usr/bin/env bash
# 5주차 실험 폴더 구조 생성 (여러 번 실행해도 안전)
set -euo pipefail
ROOT="${SWUBOM_ROOT:-$HOME/ros2_sbom_project}"
EXP="$ROOT/experiments/week5"
mkdir -p "$EXP"/{_sealed,_templates,_integrated}
for e in E1 E2 E3 E4 E5; do
  for r in 01 02 03; do
    mkdir -p "$EXP/$e/run_$r"/{raw,integrity,crg,runtime,gt}
  done
  mkdir -p "$EXP/$e/mutated"
done
mkdir -p "$EXP"/E6/{sources,analysis,gt}
cp -n "$ROOT/tools_week5/templates/"* "$EXP/_templates/"
echo "[OK] $EXP 생성 완료"
ls "$EXP"
