#!/usr/bin/env bash
# PDF 리포트 의존성 설치 (인터넷 연결된 상태에서 1회).
# 프로젝트 .venv 에 weasyprint·fastapi·uvicorn 을 설치한다. 파이프라인이 쓰는 시스템 패키지는 그대로 보이게 둔다.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
if [[ ! -x .venv/bin/python ]]; then
  echo "[1/3] .venv 생성 (--system-site-packages)"
  python3 -m venv --system-site-packages .venv
else
  echo "[1/3] 기존 .venv 사용"
fi
echo "[2/3] 패키지 설치"
.venv/bin/python -m pip install -q -r requirements-pdf.txt
echo "[3/3] 렌더링 확인"
.venv/bin/python - <<'PY'
import sys
sys.path.insert(0, "scripts")
import weasyprint, fastapi, uvicorn
print(f"  weasyprint {weasyprint.__version__} · fastapi {fastapi.__version__} · uvicorn {uvicorn.__version__}")
from weasyprint import HTML
pdf = HTML(string="<p>SWUBOM 한글 PDF 확인</p>").write_pdf()
assert pdf[:4] == b"%PDF", "PDF 렌더링 실패"
print(f"  한글 PDF 렌더링 OK ({len(pdf)} bytes)")
PY
echo "완료. 분석(demo/analyze.sh) 때 PDF 가 함께 생성되고, demo/start_api.sh 로 실시간 생성 API 를 띄울 수 있습니다."
