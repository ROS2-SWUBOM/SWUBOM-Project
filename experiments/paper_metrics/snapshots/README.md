# PDF 리포트 공통 입력 스냅샷

`scripts/render_pdf_reports.py` 가 모든 워크스페이스 보안 리포트에 넣는 "CVE 엔진 검증(제품 외 fixture)" 행의 입력이다.
원래 위치(`output/paper_metrics/cve_validation.json`, `output/_cache/osv/…`)는 git 에 포함되지 않아,
새 노트북·오프라인 부스에서 PDF 렌더링이 실패했다. 렌더러는 원래 위치를 먼저 읽고, 없으면 이 스냅샷을 쓴다.

| 파일 | 생성 | 내용 |
|---|---|---|
| `cve_validation.json` | `python3 experiments/paper_metrics/cve_validation_metrics.py` (2026-12-03, OSV.dev 조회) | PyYAML fixture 5.3.1 → CVE-2020-14343 검출(TP), 5.4 → 미검출(TN) |
| `osv_pyyaml_5.3.1.json` | 위 실행 시 OSV 클라이언트 캐시 (`output/_cache/osv/pyyaml_5.3.1_7726ccd36cbfe4ae.json`) | PyYAML 5.3.1 OSV 응답 (vulns 2건) |

갱신: 위 명령을 다시 실행한 뒤 두 파일을 복사한다.
