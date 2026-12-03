# PiCar-B 동적 생성 PDF 리포트 실물 (12/3, 세연 VM 동작 검증본)

> **발표 화면(민서 PC, SCTS 1.00 → 0.14) 과 수치가 다르다.** 이 폴더는 세연 VM 에서 PDF 자동 생성이 동작하는지 확인한 기록이다.
> 이 VM 의 PiCar 워크스페이스에는 위장 패키지 `nav2_amc1` 이 함께 있고 런타임 그래프를 수집하지 않아 값이 다르다.
> 발표 화면과 같은 PDF 는 **시연 PC 에서** `bash demo/pdf_now.sh` 로 만든다 (분석을 다시 돌리지 않고 화면의 결과 그대로 렌더링).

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

이 PDF 는 12/3 검토 수정(등급 경계 표기, Nav2 기준 OSV 조회 문구에 "참고" 표시) **이전** 렌더링이다. 수정 후 PDF 는 `pdf_now.sh`·`analyze.sh` 로 새로 만들면 반영된다.
