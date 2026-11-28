#!/usr/bin/env bash
# 시연 당일 (오프라인 가능): 빌드된 대시보드를 띄우고 초기화 주소를 안내한다.
# 먼저 demo/booth_setup.sh 를 한 번 실행해 두어야 한다 (dashboard/dist, node_modules 필요).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PORT="${PORT:-4173}"
cd "$ROOT/dashboard"
[[ -f dist/index.html ]] || { echo "dashboard/dist 가 없습니다 — demo/booth_setup.sh 를 먼저 실행하세요" >&2; exit 1; }
[[ -d node_modules ]] || { echo "dashboard/node_modules 가 없습니다 — demo/booth_setup.sh 를 먼저 실행하세요" >&2; exit 1; }

cat <<MSG
대시보드: http://localhost:${PORT}
시연 시작 주소 (이전 선택 초기화 + 재검증 워크스페이스로 시작):
  http://localhost:${PORT}/?reset&ws=nav2-e3
기본(Nav2) 화면으로 초기화:
  http://localhost:${PORT}/?reset
종료: Ctrl+C
MSG
exec npx vite preview --port "$PORT" --strictPort --host 127.0.0.1
