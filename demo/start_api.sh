#!/usr/bin/env bash
# 실시간 PDF 생성 API (scripts/dashboard_api.py, :8000). 대시보드(dev·preview 모두)가 /api 를 여기로 프록시한다.
# 먼저 demo/setup_pdf.sh 를 한 번 실행해 두어야 한다.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="$ROOT/.venv/bin/python"
API_PORT="${API_PORT:-8000}"
if ! "$PY" -c "import uvicorn, fastapi, weasyprint" >/dev/null 2>&1; then
  echo "PDF API 의존성이 없습니다 — bash demo/setup_pdf.sh 를 먼저 실행하세요" >&2
  exit 1
fi
echo "PDF API: http://127.0.0.1:${API_PORT}/api/health   (종료: Ctrl+C)"
exec "$PY" -m uvicorn --app-dir "$ROOT/scripts" dashboard_api:app --host 127.0.0.1 --port "$API_PORT"
