# PiCar 동적 PDF 리포트 — 최종 발표 시연 정리

> 작성 12/3 · 세연 · 기준 GitHub `main`
> 한 줄 요약: **PiCar 를 분석하면 그 결과로 PDF 보고서 3종이 몇 초 안에 자동으로 만들어지고, 대시보드 화면과 같은 값이 들어간다.**

---

## 1. 무엇을 보여주나

PiCar-B 의 ROS 2 패키지 파일이 바뀌면 (이름·버전은 그대로), SWUBOM 이 이를 탐지하고 **그 자리에서 감사용 보고서를 새로 만든다.**

| 보고서 | 쪽수 | 내용 |
|---|---:|---|
| NIS-SBOM | 7 | 국정원 가이드 형식 소프트웨어 자재명세서 |
| 보안 진단 보고서 | 4~5 | 진단 결과, SCTS(공급망 신뢰 점수)와 등급, 이전 스캔 대비 변화, 도달 경로, VEX |
| 라이선스 고지문 | 3 | 구성요소별 라이선스 |

- 표지: 대상 **PiCar-B Attack Demo**, 워크스페이스 **~/picar_ros2_ws**
- 보안 보고서 첫 장: SCTS, 등급, **"이전 스캔 → 현재"** 변화 (예: 민서 시연 화면 기준 1.00 → 0.14 · Critical)
- PDF 의 SCTS·진단 수·스캔 이력은 **대시보드가 읽는 파일과 같은 파일**에서 나온다 → 화면과 항상 같은 값

---

## 2. 시연 흐름 속 위치

| 순서 | 실행 | 화면 |
|---|---|---|
| 1 | `bash demo/restore_fast.sh` → 브리지 재시작 → `bash demo/analyze.sh` | 정상 (SCTS 1.00) |
| 2 | `bash demo/tamper.sh` → 브리지 재시작 | 실물 폭주 → 비상정지 (민서) |
| 3 | `bash demo/analyze.sh` | 대시보드 새로고침 → Critical, SCTS 하락, `/cmd_vel` 도달 경로 |
| 4 | 대시보드 **리포트 → PDF 생성** | "실시간 생성 완료 · 5p" → PDF 다운로드 |
| 5 | `bash demo/restore_fast.sh` → 브리지 재시작 → `bash demo/analyze.sh` | 다음 회차 준비 |

말할 것 (4번):
> "방금 분석한 결과로 감사용 보고서를 바로 만듭니다. 화면의 점수와 진단이 그대로 들어가고, 이전 스캔 대비 변화도 함께 기록됩니다."

---

## 3. 어떻게 보장되나

| 경로 | 언제 | 화면 문구 |
|---|---|---|
| ① 실시간 생성 | 대시보드와 함께 PDF API 가 떠 있을 때 | 실시간 생성 완료 · Np · ms |
| ② 분석 때 만든 PDF | API 가 꺼져 있어도 `analyze.sh` 가 분석할 때마다 PDF 3종을 만들어 둠 | 미리 만든 PDF를 제공했습니다 (… 생성) |
| ③ 지금 화면 그대로 | `bash demo/pdf_now.sh` — 분석을 다시 돌리지 않고 현재 결과로 PDF 3종 + 보관본 | 터미널에 화면 값·PDF 값 나란히 출력 |

세 경로 모두 **같은 분석 결과 파일**(`output/picar/`)로 만든다. 어느 쪽이 나와도 화면과 같다.

---

## 4. 시연 PC 준비 (민서 PC 기준, 1회)

```bash
git switch main && git pull      # workspaces.json 충돌이 나면: git checkout dashboard/public/data/workspaces.json 후 다시
bash demo/setup_pdf.sh           # PDF 엔진 설치 (인터넷 필요, 1회)
bash demo/pdf_now.sh             # 지금 떠 있는 결과(예: SCAN #24, SCTS 0.14) 그대로 PDF 생성 → 화면과 대조
```

대시보드 띄우기 (둘 중 하나):
- `bash demo/start_dashboard.sh --host` — 대시보드 + PDF API 한 번에
- 기존처럼 `cd dashboard && npm run dev -- --host` → 옆 터미널에서 `bash demo/start_api.sh`

확인:
- `analyze.sh` 마지막 줄 `[analyze] PDF 3종 생성 확인: …`
- `pdf_now.sh` 의 "화면 값"과 "PDF 입력" SCTS 가 같은지

`main` 으로 바꾸면 상단 표시가 "SCAN #24 LIVE" → "SCAN #24" 로 바뀐다 (표시만 다름, 값 동일).

---

## 5. 문제가 생기면

| 증상 | 조치 |
|---|---|
| "미리 만든 PDF를 제공했습니다" | 정상 (같은 결과). 실시간으로 바꾸려면 `bash demo/start_api.sh` |
| PDF 버튼이 회색 | `bash demo/setup_pdf.sh` → `bash demo/pdf_now.sh` |
| 워크스페이스 목록에 PiCar 없음 | `bash demo/analyze.sh` 한 번 실행 |
| `restore_fast.sh` 가 "원본 백업이 없습니다" | 아직 변조 전이라 이미 정상. 그대로 `analyze.sh` |

---

## 6. 12/3 검토 결과

**확인 (세연 VM)**

| 항목 | 결과 |
|---|---|
| 분석할 때마다 PDF 3종 자동 생성 | 통과 (분석 포함 약 6초) |
| PDF 값 = 대시보드 값 (SCTS·Behavior·Impact·진단 수·스캔 번호·이전 스캔) | 통과 |
| `pdf_now.sh` 가 스캔 번호를 늘리지 않음 | 통과 (같은 #N 유지) |
| 대시보드 버튼 → 실시간 생성 / API 끈 상태 → 분석 때 만든 PDF | 통과 |
| 다른 화면 영향 | 없음 (단위 테스트 172, 빌드, 스모크 테스트 통과) |
| 와이파이 끈 상태 | 부스에서 확인 |

**검토 중 고친 것**

| 항목 | 내용 |
|---|---|
| SCTS 값 보존 | 세연이 `analyze.sh` 에 넣었던 SCTS 재계산 줄을 뺐다. 런타임 그래프가 있을 때 민서 화면 값(0.14)과 다른 값이 나올 수 있었음. 지금은 민서 원본과 **같은 계산 경로 + PDF 생성만 추가** |
| PDF 등급 표기 | 위험 밴드가 구간 경계 사이(예: 0.392)면 "양호 · none" 으로 잘못 찍히던 것 → 대시보드 등급과 같은 기준으로 수정 |
| ROS OSV 조회 문구 | PiCar 보고서에 Nav2 기준 실측("40개 purl 조회")이 이 제품 값처럼 보이던 것 → "[참고: Nav2 SBOM 기준 실측 — 이 제품 조회 아님]" 명시 |

**알아둘 점**
- SCTS 는 PC 의 PiCar 워크스페이스 구성(위장 패키지 포함 여부)과 런타임 그래프 수집 여부에 따라 달라진다. **발표에서는 그날 화면 값**을 말한다.
- 세연 VM 에서는 같은 절차로 해도 민서 화면 수치(0.14)가 재현되지 않는다 (워크스페이스·그래프 차이). 그래서 발표 화면과 같은 PDF 는 **민서 PC 에서 `pdf_now.sh`** 로 만든다. 값을 맞추려고 손대지 않았다.

---

## 7. 실제 생성물

- 세연 VM 동작 검증본: [experiments/week8/seyeon/picar_pdf_reports](https://github.com/ROS2-SWUBOM/SWUBOM-Project/tree/main/experiments/week8/seyeon/picar_pdf_reports) — 정상 0.713 / 변조 0.471 (**발표 화면 값 아님**)
- 발표 화면 대응본: 민서 PC `output/picar_pdf/<시각>_scan<N>/` (`pdf_now.sh` 보관본) → 받으면 같은 폴더에 추가

노션에 붙일 이미지 (위 폴더에서 끌어다 넣기):
- `dashboard_reports_live_generated.png`: 리포트 화면에서 실시간 생성 완료
- `cover_security_tampered.png`, `cover_nis_sbom_tampered.png`: PDF 첫 장 모양 (수치는 VM 값)

---

## 8. 관련 문서

- [시연 대본 (DEMO_SCRIPT.md)](https://github.com/ROS2-SWUBOM/SWUBOM-Project/blob/main/docs/DEMO_SCRIPT.md): 2장 PiCar, 5장 장애 대응
- [PiCar 공격 데모 (PICAR_ATTACK_DEMO.md, 민서)](https://github.com/ROS2-SWUBOM/SWUBOM-Project/blob/main/docs/PICAR_ATTACK_DEMO.md): 시나리오·런북
- [개선 계획서·검증 기록 (PDF_REPORT_FIX_PLAN.md)](https://github.com/ROS2-SWUBOM/SWUBOM-Project/blob/main/docs/PDF_REPORT_FIX_PLAN.md)
