# PiCar 동적 PDF 리포트 — 최종 발표 시연 정리

> 작성 12/3 · 세연 · 기준 GitHub `main`
> 한 줄 요약: **PiCar 를 분석하면 그 결과로 PDF 보고서 3종이 몇 초 안에 자동으로 만들어지고, 대시보드에서 버튼 한 번으로 받을 수 있다.**

---

## 1. 무엇을 보여주나

PiCar-B 의 ROS 2 패키지 파일이 바뀌면 (이름·버전은 그대로), SWUBOM 이 이를 탐지하고 **그 자리에서 감사용 보고서를 새로 만든다.**

| 보고서 | 쪽수 | 내용 |
|---|---:|---|
| NIS-SBOM | 7 | 국정원 가이드 형식 소프트웨어 자재명세서 |
| 보안 진단 보고서 | 5 | 진단 결과, SCTS(공급망 신뢰 점수), 이전 스캔 대비 변화, VEX |
| 라이선스 고지문 | 3 | 구성요소별 라이선스 |

- 표지에 대상 이름 **PiCar-B Attack Demo**, 워크스페이스 **~/picar_ros2_ws** 가 찍힌다.
- 보안 보고서 첫 장에 **"이전 스캔 0.713 → 0.471"** 처럼 변조 전후 변화가 바로 보인다.

---

## 2. 시연 흐름 속 위치

| 순서 | 실행 | 화면 |
|---|---|---|
| 1 | `bash demo/restore_fast.sh` → 브리지 재시작 → `bash demo/analyze.sh` | 정상 상태 |
| 2 | `bash demo/tamper.sh` → 브리지 재시작 (로봇 폭주 → 비상정지) | 실물 시연 (민서) |
| 3 | `bash demo/analyze.sh` | 대시보드 새로고침 → 진단 증가, SCTS 하락 |
| 4 | 대시보드 **리포트 → PDF 생성** | "실시간 생성 완료 · 5p" → PDF 다운로드 |
| 5 | `bash demo/restore_fast.sh` → 브리지 재시작 → `bash demo/analyze.sh` | 다음 회차 준비 |

말할 것 (4번):
> "방금 분석한 결과로 감사용 보고서를 바로 만듭니다. 표지에 대상 시스템과 점수, 이전 스캔 대비 변화가 함께 들어갑니다."

---

## 3. 어떻게 보장되나 (이중 경로)

| 경로 | 언제 | 화면 문구 |
|---|---|---|
| ① 실시간 생성 | 대시보드와 함께 PDF API 가 떠 있을 때 (기본) | 실시간 생성 완료 · Np · ms |
| ② 미리 만든 PDF | API 가 꺼져 있어도, `analyze.sh` 가 분석할 때마다 PDF 3종을 만들어 둠 | 미리 만든 PDF를 제공했습니다 (… 생성) |

두 경로 모두 **같은 분석 결과**로 만든 PDF 다. 어느 쪽이 나와도 정상이다.

---

## 4. 부스 준비 (노트북마다 1회)

```bash
bash demo/setup_pdf.sh        # PDF 엔진 설치 (인터넷 필요, 1회). booth_setup.sh 에도 포함
bash demo/start_dashboard.sh  # 대시보드 + PDF API 같이 기동 (다른 기기에서 볼 땐 --host)
```

확인 두 가지:
- `start_dashboard.sh` 첫 줄에 `PDF API: 시작 (:8000 …)`
- `analyze.sh` 마지막에 `[analyze] PDF 3종 생성 확인: …`

민서 런북처럼 `npm run dev -- --host` 로 띄우는 경우 → 옆 터미널에서 `bash demo/start_api.sh` 를 같이 실행.

---

## 5. 문제가 생기면

| 증상 | 조치 |
|---|---|
| "미리 만든 PDF를 제공했습니다" | 정상. 실시간으로 바꾸려면 `bash demo/start_api.sh` |
| PDF 버튼이 회색 (PiCar) | `bash demo/setup_pdf.sh` → `bash demo/analyze.sh` 다시 |
| 워크스페이스 목록에 PiCar 없음 | `bash demo/analyze.sh` 한 번 실행 |
| `restore_fast.sh` 가 "원본 백업이 없습니다" | 아직 변조 전이라 이미 정상. 그대로 `analyze.sh` |

---

## 6. 12/3 검증 결과

| 확인 | 결과 |
|---|---|
| 정상 분석 → PDF 3종 생성 | 통과 (약 6초) |
| 변조 분석 → PDF 3종 재생성, 대시보드와 같은 값 | 통과 (진단 1 → 3건, Critical 1, SCTS 0.713 → 0.471) |
| PDF 표지 대상·경로 | 통과 (PiCar-B Attack Demo · ~/picar_ros2_ws) |
| 대시보드 버튼 → 실시간 생성 | 통과 (3종 모두 "실시간 생성 완료") |
| API 끈 상태 → 미리 만든 PDF | 통과 |
| 다른 화면 영향 | 없음 (단위 테스트 172, 빌드, 스모크 테스트 전체 통과) |
| 와이파이 끈 상태 | 부스에서 확인 예정 |

- SCTS 값은 노트북의 PiCar 워크스페이스 구성에 따라 달라진다. **발표에서는 그날 화면 값을 말한다.**

---

## 7. 실제 생성물

GitHub: [experiments/week8/seyeon/picar_pdf_reports](https://github.com/ROS2-SWUBOM/SWUBOM-Project/tree/main/experiments/week8/seyeon/picar_pdf_reports)

| 폴더 | 상태 | SCTS |
|---|---|---:|
| `1_normal/` | 정상 | 0.713 |
| `2_tampered/` | 변조 후 | 0.471 |

노션에 붙일 이미지 (위 폴더에서 끌어다 넣기):
- `dashboard_overview_tampered.png`: 변조 후 종합 현황
- `dashboard_reports_live_generated.png`: 리포트 화면 실시간 생성
- `cover_security_tampered.png`: 보안 진단 보고서 첫 장
- `cover_nis_sbom_tampered.png`: NIS-SBOM 첫 장

---

## 8. 관련 문서

- [시연 대본 (DEMO_SCRIPT.md)](https://github.com/ROS2-SWUBOM/SWUBOM-Project/blob/main/docs/DEMO_SCRIPT.md): 2장 PiCar, 5장 장애 대응
- [개선 계획서·검증 기록 (PDF_REPORT_FIX_PLAN.md)](https://github.com/ROS2-SWUBOM/SWUBOM-Project/blob/main/docs/PDF_REPORT_FIX_PLAN.md): 원인 분석과 수정 내역
- [은아 인계 문서 7장](https://github.com/ROS2-SWUBOM/SWUBOM-Project/blob/main/docs/handoff/SEYEON_TO_EUNA_GAZEBO_DEMO.md): PiCar 연동 범위
