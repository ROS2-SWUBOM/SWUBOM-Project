#!/usr/bin/env bash
# 시연 당일 (오프라인 가능): 대시보드 + 실시간 PDF API 를 함께 띄운다.
#   - 대시보드는 dev 서버로 띄운다. demo/analyze.sh 가 갱신한 PiCar 데이터·PDF 가 새로고침만으로 반영된다
#     (vite preview 는 빌드 시점 dist/ 만 보여줘서 분석 결과가 반영되지 않는다).
#   - .venv 에 PDF 의존성이 있으면 PDF API(:8000)를 백그라운드로 띄우고, 종료 시 함께 끈다.
# 사용: bash demo/start_dashboard.sh            (이 PC 브라우저)
#       bash demo/start_dashboard.sh --host     (윈도우 등 다른 기기 브라우저에서 VM IP 로 접속)
# 먼저 demo/booth_setup.sh 를 한 번 실행해 두어야 한다 (node_modules, .venv).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PORT="${PORT:-4173}"
API_PORT="${API_PORT:-8000}"
cd "$ROOT/dashboard"
[[ -d node_modules ]] || { echo "dashboard/node_modules 가 없습니다 — demo/booth_setup.sh 를 먼저 실행하세요" >&2; exit 1; }

API_PID=""
if curl -s -m 2 "http://127.0.0.1:${API_PORT}/api/health" >/dev/null 2>&1; then
  echo "PDF API: 이미 실행 중 (:${API_PORT})"
elif "$ROOT/.venv/bin/python" -c "import uvicorn, fastapi, weasyprint" >/dev/null 2>&1; then
  "$ROOT/.venv/bin/python" -m uvicorn --app-dir "$ROOT/scripts" dashboard_api:app \
    --host 127.0.0.1 --port "$API_PORT" > "$ROOT/output/dashboard_api.log" 2>&1 &
  API_PID=$!
  trap '[[ -n "$API_PID" ]] && kill "$API_PID" 2>/dev/null || true' EXIT
  echo "PDF API: 시작 (:${API_PORT}, 로그 output/dashboard_api.log)"
else
  echo "PDF API: ⚠ 의존성 없음 — 실시간 생성 대신 분석 때 만든 PDF 를 제공합니다 (bash demo/setup_pdf.sh)" >&2
fi

cat <<MSG
대시보드: http://localhost:${PORT}
시연 시작 주소 (이전 선택 초기화 + 재검증 워크스페이스로 시작):
  http://localhost:${PORT}/?reset&ws=nav2-e3
기본(Nav2) 화면으로 초기화:
  http://localhost:${PORT}/?reset
종료: Ctrl+C (PDF API 도 함께 종료)
MSG
npx vite --port "$PORT" --strictPort "$@"
