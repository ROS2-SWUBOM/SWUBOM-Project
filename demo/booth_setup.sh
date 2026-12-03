#!/usr/bin/env bash
# 부스 노트북 준비 (인터넷 연결된 상태에서 1회): 의존성 설치 → 빌드 → 스모크 테스트 → PDF 의존성.
# 이후 시연 당일에는 오프라인으로 demo/start_dashboard.sh 만 실행하면 된다.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT/dashboard"

need_major=20
have=$(node -v 2>/dev/null | sed 's/^v//; s/\..*//' || echo 0)
if [[ "$have" -lt "$need_major" ]]; then
  echo "Node.js ${need_major} 이상이 필요합니다 (현재: $(node -v 2>/dev/null || echo 없음))" >&2
  exit 1
fi

echo "[1/5] npm ci"
npm ci --no-audit --no-fund
echo "[2/5] 스모크 테스트용 브라우저 (없으면 설치, 실패해도 시연에는 영향 없음)"
npx playwright install chromium >/dev/null 2>&1 || echo "  playwright 브라우저 설치 생략 — 스모크 테스트만 못 돌림"
echo "[3/5] 빌드"
npm run build
echo "[4/5] 스모크 테스트"
npm run test:smoke || { echo "스모크 테스트 실패 — 위 ✗ 항목 확인" >&2; exit 1; }
echo "[5/5] PDF 리포트 의존성 (.venv)"
bash "$ROOT/demo/setup_pdf.sh"

echo
echo "준비 완료. 시연 당일: bash demo/start_dashboard.sh"
