# PiCar-B 동적 생성 PDF 리포트 실물 (12/3)

세연 VM 에서 `demo/analyze.sh` 를 실행해 **자동으로 만들어진 PDF 그대로**다. 손으로 고친 것 없음.
코드 기준: `main` (PDF 생성 보장 커밋 `d8d139b` 이후).

| 폴더 | 상태 | 진단 | Critical | SCTS | SBOM ID |
|---|---|---:|---:|---:|---|
| `1_normal/` | `restore_fast.sh` 후 정상 | 1 | 0 | 0.713 | SWUBOM-20261203-000004 |
| `2_tampered/` | `tamper.sh` 후 변조 (bridge.py 시한식 가속) | 3 | 1 | 0.471 | SWUBOM-20261203-000005 |

각 폴더:
- `*_NIS-SBOM.pdf` (7쪽): 국정원 가이드 형식 SBOM
- `*_Security-Report.pdf` (5쪽): 보안 진단·SCTS·VEX
- `*_License-Notices.pdf` (3쪽): 라이선스 고지문
- `reports.json`: 대시보드가 읽는 PDF 목록 (이 파일이 있어야 버튼이 켜짐)
- `scts_scores.json`: PDF·대시보드가 쓰는 SCTS 원값
- `2_tampered/scan_history.json`: 스캔 이력 (보안 보고서의 "이전 스캔 0.713 → 0.471" 근거)

화면 캡처:
- `dashboard_overview_tampered.png`: 변조 후 종합 현황 (SCTS 0.47, 진단 3, Critical 1)
- `dashboard_reports_live_generated.png`: 리포트 화면에서 PDF 생성 → "실시간 생성 완료 · 3p · 16ms"
- `cover_security_tampered.png`, `cover_nis_sbom_tampered.png`: 변조 후 PDF 첫 장

SCTS 값은 노트북의 PiCar 워크스페이스 구성에 따라 다르다. 이 VM 에는 위장 패키지 `nav2_amc1` 이 함께 있어 정상 상태가 0.713 이다.
