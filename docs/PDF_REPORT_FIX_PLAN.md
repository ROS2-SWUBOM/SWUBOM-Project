# 대시보드 PDF 리포트 동적 생성 개선 개발계획서

작성 2026-12-03 19:15 · 세연 · 기준 `main` `c7a8519` + `origin/feature/picar-attack-demo` `82f1b2b`
목표 시한: **12/3 부스 설치 전** (평가 12/4 10:30)

---

## 0. 진행 결과 (12/3 저녁, 세연 VM)

**P0 A1~A5 완료 + 민서 브랜치 병합(B2) + 문서 갱신(B3).** PiCar PDF 는 이중으로 보장된다.

| # | 결과 | 실제 값 |
|---|---|---|
| V1 | 통과 | unit 172 passed |
| V2 | 통과 | 정상 분석 후 PDF 3종(7p·5p·3p) + `reports.json`, `[analyze] PDF 3종 생성 확인` (약 6초) |
| V3 | 통과 | 변조 후 재생성, 진단 1 → 3건(Critical 1), SCTS 0.713 → 0.471 = 대시보드 값 |
| V4 | 통과 | 표지 `PiCar-B Attack Demo · ROS 2 Humble`, 워크스페이스 `~/picar_ros2_ws`, 보안 보고서 "이전 스캔 0.713 → 0.471". `Nav2`·`~/ros2_ws` 문구 없음 |
| V5 | 통과 | 브라우저에서 리포트 → PiCar → PDF 생성: "실시간 생성 완료 · 7p", 파일 다운로드. API 직접 요청 3종 HTTP 200 |
| V6 | 통과 | API 종료 후: "미리 만든 PDF를 제공했습니다 (… 생성) · 실시간 생성 API 미실행", 파일 다운로드 |
| V7 | **부스에서 확인** | 와이파이 차단 상태 시험은 이 VM 에서 못 함. 렌더러 공통 파일은 저장소 스냅샷으로 대체해 둠 |
| V8 | 통과 | `npm run build` + `npm run test:smoke` 전체 통과 |
| V9 | 통과 | `nav2-e3` 버튼 비활성 + 사유 문구 그대로 |

- B1(매니페스트 없이 API 만으로 버튼 활성)은 하지 않음: A4 로 매니페스트가 항상 생기므로 불필요.
- 마지막 상태: PiCar 정상(`restore_fast.sh` → `analyze.sh`), PDF `SWUBOM-20261203-000003_*`.

### 0-1. 재검토 (12/3 19:30, 민서 발표 화면 SCAN #24 · SCTS 0.14 기준)

| 발견 | 조치 |
|---|---|
| 세연이 넣은 `analyze.sh` SCTS 재계산 줄이 런타임 그래프 모드에서 민서 화면 값과 다른 SCTS 를 만듦 (VM 재현: 0.03) | **삭제.** 민서 원본과 같은 계산 경로 + PDF 생성만 추가. PDF 는 대시보드와 같은 `scts_scores.json`·`scan_history.json` 을 읽으므로 화면과 같은 값 |
| PDF 등급: 위험 밴드가 구간 사이 값(0.19~0.20, 0.39~0.40, 0.69~0.70)이면 "양호 · none" | 대시보드 `sctsGrade.ts` 와 같은 하한 기준으로 수정 (`render_pdf_reports.py`) |
| PiCar 보고서에 Nav2 기준 OSV 실측("40개 purl")이 이 제품 값처럼 표기 | 워크스페이스 보고서에 "[참고: Nav2 SBOM 기준 실측 — 이 제품 조회 아님]" 명시 |
| 화면에 떠 있는 결과 그대로 PDF 를 만들 방법 없음 (analyze 재실행 시 스캔 번호 증가) | `demo/pdf_now.sh` 추가 — 재분석 없이 렌더링, 화면 값·PDF 입력 값 나란히 출력, 보관본 저장 |
| 민서 화면 수치(0.14)는 세연 VM 에서 재현 불가 (위장 패키지 유무·런타임 그래프 차이, VM 그래프 14N/19E vs 화면 14N/17E) | 값을 맞추지 않음. 발표 화면 대응 PDF 는 민서 PC 에서 `pdf_now.sh` 로 생성 |
| 참고: `ros2_sbom/report/scts_calculator.py` `RISK_BAND` 에도 같은 구간 사이 틈이 있음 | 파이프라인 공통 코드라 발표 전 변경 안 함 (P2) |

## 1. 결론 (작업 전 진단)

- **현재 이 부스 노트북에서는 어떤 워크스페이스도 PDF 를 새로 만들 수 없다.** 화면에서 PDF 를 받을 수 있는 것은 8~9월에 다른 컴퓨터에서 미리 만든 정적 PDF 뿐이다.
- PiCar 는 더 나쁘다. 라이브 결과(`picar`)에는 PDF 가 없어 버튼이 비활성이다. 정적 `picar-b` PDF(9/5)는 예전 시나리오 값이고, 민서 브랜치를 병합하면 이마저 삭제된다.
- **원인 4개를 고치면 PiCar PDF 는 확실히 생성된다.** 임시 환경에서 실제로 검증했다: PiCar 산출물로 PDF 3종 렌더링 성공(1~2초), API 경유 요청 3종 모두 HTTP 200.

---

## 2. 확인한 원인

| # | 원인 | 증상 | 근거 |
|---|---|---|---|
| R1 | PDF 엔진·API 패키지 미설치 (`weasyprint`, `fastapi`, `uvicorn`), 프로젝트 `.venv` 없음 | 실시간 생성 API 를 띄울 수 없고, `export_dashboard.py --pdf` 도 실패 | `import weasyprint` → ModuleNotFoundError |
| R2 | 부스 실행 스크립트가 API 를 띄우지 않음 | 버튼을 누르면 항상 "실시간 생성 API 미실행" → 정적 PDF 로 폴백 | `demo/start_dashboard.sh` 는 `vite preview` 만 실행. 프록시(`/api → :8000`)는 이미 설정돼 있음 (`dashboard/vite.config.ts`) |
| R3 | 렌더러가 워크스페이스와 무관한 **로컬 전용 파일 3개**를 필수로 읽음 | 렌더링 즉시 FileNotFoundError | `scripts/render_pdf_reports.py` `SRC`: `output/paper_metrics/cve_validation.json`(없음), `output/_cache/osv/pyyaml_5.3.1_….json`(없음), `logo/swubom_logo.png`(**저장소에 커밋된 적 없음**) |
| R4 | PiCar 분석 후 PDF 목록(`reports.json`)을 만들지 않음 | PiCar 워크스페이스에서 **PDF 버튼 비활성** | `demo/analyze.sh` 가 `export_dashboard.py --ws picar` 를 `--pdf` 없이 호출. `Reports.tsx` 는 목록이 없으면 버튼을 막음 (`noManifest`) |
| R5 | PiCar PDF 에 **대상 이름이 "Nav2 Navigation Stack · ~/ros2_ws"** 로 찍힘 | 심사위원이 PiCar 보고서를 열면 다른 제품 이름이 보임 | ① `run_stage3.py` 가 제품 이름을 넘기지 않아 `NISEnricher` 기본값이 SBOM 에 들어감 (`output/picar/ros2_sbom.nis.cdx.json` component = "Nav2 Navigation Stack") ② 렌더러 478·733행에 `~/ros2_ws` 고정 |

- 검증 환경: 임시 가상환경(`weasyprint 70.0`, `fastapi 0.162.5`, `uvicorn 0.54.0`), 한글 폰트·pango 라이브러리는 이미 설치돼 있음.
- R3 의 `cve_validation.json` 과 OSV 캐시는 `experiments/paper_metrics/cve_validation_metrics.py` 로 재생성 가능 (**인터넷 필요**, 확인 완료).

### 워크스페이스별 현재 상태

| 워크스페이스 | 정적 PDF | 실시간 생성 가능? | 비고 |
|---|:-:|:-:|---|
| `nav2-e3` (주 시연) | 없음 | 불가 | 파이프라인 산출물(`output/nav2-e3/`) 자체가 없음. CRG v3 결과만 변환해 넣은 화면 → 이번 범위 밖, 사유 표시 유지 |
| `picar` (라이브) | 없음 | 불가 → **이번 목표** | `analyze.sh` 가 매번 새로 만듦 |
| `picar-b` | 9/5 | 불가 | 예전 시나리오(SCTS 0.515). 민서 브랜치에서 삭제됨 |
| 나머지 6개 | 8~9월 | 불가 | 정적 PDF 폴백으로 동작 (유지) |

---

## 3. 개선 작업 (우선순위)

### P0: 오늘 반드시 (PiCar PDF 생성 보장)

| ID | 작업 | 파일 | 예상 |
|---|---|---|---|
| A1 | 프로젝트 가상환경 생성 + PDF 의존성 설치: `python3 -m venv --system-site-packages .venv && .venv/bin/pip install weasyprint fastapi uvicorn` (`--system-site-packages` 로 파이프라인 기존 패키지 유지). `requirements-dashboard-api.txt` 로 버전 고정 | 신규 requirements 파일 | 10분 (**인터넷 연결 상태에서**) |
| A2 | 렌더러 공통 파일을 저장소에 고정: 로고 → `dashboard/public/logo-full.png` 사용, `cve_validation.json`·OSV 캐시는 오늘 재생성한 값을 `experiments/paper_metrics/` 에 스냅샷으로 커밋하고 그 경로를 읽게 변경. 파일이 없어도 해당 행만 "미측정"으로 표시하고 렌더링은 계속 (오프라인 부스 대비) | `scripts/render_pdf_reports.py`, `experiments/paper_metrics/*.json` | 30분 |
| A3 | 제품 이름·워크스페이스 경로 전달: `run_stage3.py` 에 `--product-name/--product-version` 추가 → `run_workspace_pipeline.py` 가 전달. 렌더러의 `~/ros2_ws` 를 `workspace_meta.json` 의 `workspace` 로 교체 | `scripts/run_stage3.py`, `scripts/run_workspace_pipeline.py`, `scripts/render_pdf_reports.py` | 20분 |
| A4 | `baseline.sh`·`analyze.sh` 마지막 export 를 `.venv/bin/python scripts/export_dashboard.py --ws picar --pdf` 로 → 정적 PDF + `reports.json` 생성 → **API 가 꺼져 있어도 버튼 활성·PDF 제공** | `demo/baseline.sh`, `demo/analyze.sh` | 10분 |
| A5 | `start_dashboard.sh` 가 `.venv` 에 uvicorn 이 있으면 API(:8000)를 함께 띄우고 종료 시 같이 끔 → 실시간 생성 경로 활성 | `demo/start_dashboard.sh` | 15분 |

P0 만으로 PiCar 는 **이중 보장**된다: API 가 살아 있으면 실시간 생성, 죽어 있으면 방금 만든 정적 PDF.

### P1: 오늘 가능하면

| ID | 작업 | 이유 |
|---|---|---|
| B1 | `Reports.tsx`: 목록이 없어도 API 상태(`/api/health`)가 정상이면 버튼 활성 | P0-A4 가 실패해도 실시간 생성으로 받을 수 있게 |
| B2 | **민서 브랜치(`feature/picar-attack-demo`) 병합** — 충돌은 자동 생성 파일 `workspaces.json` 1개 (시험 병합으로 확인). 병합 후 `export_dashboard.py` 로 재생성하면 해소 | 부스 PiCar 시나리오가 이 브랜치 기준(실물 폭주 공격 + CRG 런타임 검증). **민서 확인 후** 진행 |
| B3 | 인계 문서 7장·`DEMO_SCRIPT.md` 2장 PiCar 설명을 새 시나리오로 갱신 | 현재 문서의 "부스 시연은 로봇을 움직이지 않는다"는 민서 브랜치 기준으로 **더 이상 맞지 않음**. SCTS 도 민서 문서(1.00 → 0.14)와 11/28 값(0.713 → 0.471)이 달라 새로 실행한 값으로 통일 필요 |

### P2: 발표 후

- `nav2-e3` 도 파이프라인 산출물을 남겨 실시간 PDF 대상에 포함
- 나머지 6개 워크스페이스 정적 PDF 를 현재 코드로 재생성 (A3 반영된 이름으로)

---

## 4. 검증 절차 (부스 노트북에서, 순서대로)

| # | 확인 | 합격 기준 |
|---|---|---|
| V1 | `.venv/bin/python -m pytest -q tests/unit` | 기존 테스트 전부 통과 |
| V2 | `bash demo/restore.sh && bash demo/baseline.sh` | `dashboard/public/reports/picar/` 에 PDF 3종 + `data/ws/picar/reports.json` |
| V3 | `bash demo/tamper.sh && bash demo/analyze.sh` | PDF 3종 재생성, 진단·SCTS 가 대시보드 종합 현황과 같은 값 |
| V4 | PDF 첫 장 확인 | 대상 "**PiCar-B Attack Demo**", 워크스페이스 `~/picar_ros2_ws`, SCTS 가 화면과 일치 |
| V5 | `bash demo/start_dashboard.sh` → 리포트 화면 → PiCar → PDF 생성 | "실시간 생성 완료 · Np · ms" 표시, 파일 다운로드 |
| V6 | API 만 종료한 상태에서 다시 PDF 생성 | "미리 만든 PDF를 제공했습니다" + 같은 내용 PDF |
| V7 | **와이파이 끈 상태**로 V5 반복 | 동일하게 동작 (외부 조회 없음) |
| V8 | `npm run build && npm run test:smoke` | 전체 통과 |
| V9 | `nav2-e3` 리포트 화면 | 버튼 비활성 + 사유 문구 (기존과 동일, 깨지지 않음) |

---

## 5. 일정 (12/3)

| 시각 | 작업 |
|---|---|
| ~19:40 | A1 (인터넷 필요), A2 스냅샷 재생성 |
| ~20:30 | A2·A3·A4·A5 코드 수정 |
| ~21:00 | V1~V9 검증 |
| ~21:30 | 커밋·push (`main`), 민서와 B2 병합 여부 결정 |
| 21:30~ | B1·B3, 시간 남으면 리허설 |

---

## 6. 위험과 대응

| 위험 | 대응 |
|---|---|
| 부스에서 인터넷이 안 됨 | A1·A2 의 재생성·설치는 **지금(인터넷 되는 동안)** 끝낸다. 이후 렌더링은 외부 조회 없음 (V7) |
| 실시간 API 가 시연 중 죽음 | A4 정적 PDF 가 자동 폴백 (V6) |
| `pipeline` 공통 코드(`run_stage3.py`) 수정이 다른 결과에 영향 | 바뀌는 것은 SBOM 의 제품 이름 필드 하나. 인자를 안 주면 기존 기본값 그대로 → 기존 워크스페이스 결과 불변. V1 로 확인 |
| 민서 브랜치 병합 시 PiCar 흐름 변경 | B2 는 민서 확인 후. 병합 안 해도 P0 는 현재 `main` 의 PiCar 흐름에서 동작 |
| PDF 안 문구가 화면과 다름 | V4 에서 SCTS·진단 수를 화면과 대조 |

---

## 7. 담당·협의

- 실행: 세연 (대시보드 시연 마무리 범위)
- 협의 필요 (민서): A3 의 `run_stage3.py`·`run_workspace_pipeline.py` 수정, B2 병합, PiCar SCTS 기준값 통일
