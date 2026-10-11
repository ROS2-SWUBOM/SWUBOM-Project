#!/usr/bin/env bash
set -euo pipefail
TASK_ROOT="$(cd -- "$(dirname -- "$0")/.." && pwd)"
exec python3 "$TASK_ROOT/tools_week2/run_week2.py" finish "$@"
