# demo/*.sh 에서 source 하는 PDF 도우미.
# pdf_python: weasyprint 를 import 할 수 있는 파이썬 경로를 출력 (.venv 우선). 없으면 실패.
pdf_python() {
  local root="$1" c
  for c in "$root/.venv/bin/python" python3; do
    if "$c" -c "import weasyprint" >/dev/null 2>&1; then echo "$c"; return 0; fi
  done
  return 1
}
