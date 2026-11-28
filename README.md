# ROS2 로봇 소프트웨어 공급망 보안을 위한 이종 의존성 기반 SBOM 통합 관리 플랫폼

[PBL SWUBOM Team] ROS2 워크스페이스의 이종 의존성(ROS/apt/pip)을 자동 분류해 CycloneDX SBOM 을 만들고,
무결성 검증·CVE 매핑에서 찾은 위협이 로봇 핵심 제어 인터페이스(`/cmd_vel` 등)까지 닿는지를 **관계별 근거와 함께** 판정하는 공급망 보안 파이프라인.

## Members

| 김민서 | 문은아 | 한재희 | 방세연 |
|---|---|---|---|
| SCTS 통합 · PiCar-B 연동 · LLM 입력 최적화 | CRG v3 독립 평가 · E2/E3 재검증 · 외부 도구 검증 | CRG v3 결과·GT · LLM 설명 | Gazebo 실행 · 대시보드 · 다이어그램 · 문서 |

## 차별점

| | 기존 SBOM 도구 | SWUBOM | 어떻게 확인했나 |
|---|---|---|---|
| ① ROS 2 패키지를 SBOM 에 올린다 | Syft·Trivy: ROS 패키지로 식별 0/40 | 40/40 (`rosdep → {ros \| apt \| pip}`) | [`experiments/tool_comparison/`](experiments/tool_comparison/) |
| ② 이름·버전이 같아도 변조를 찾는다 | 이름·버전 기반 | 설치 파일 해시를 baseline 과 대조 (`hash_mismatch`, `modified_known_package`) | PiCar-B·Nav2 변조 시연, [`demo/`](demo/) |
| ③ 위협이 제어까지 닿는지, 그 근거가 무엇인지 보여준다 | CVE 개수 | **CRG v3**: finding → 파일 → 노드 → 토픽 → critical interface, 관계마다 출처·관측 여부·검증 상태 | 아래 "주요 결과" |

## Overview

![Pipeline](image/pipeline.png)

그림 원본(편집 가능): [`image/pipeline.svg`](image/pipeline.svg) · 생성기 [`image/src/build_pipeline_svg.py`](image/src/build_pipeline_svg.py)

### CRG v3 — Evidence-Aware Control Reachability Graph

Stage 5 는 SBOM·런타임 ROS 그래프·설정 소비 매핑으로 그래프를 만들고, 위협에서 critical interface 까지의 경로를 찾는다.
경로의 **각 관계(엣지)** 에 근거 기록(출처 파일, 위치, 관측 여부, 검증 상태)을 붙이고, 근거 수준을 구분해 표시한다.

| 근거 수준 | 뜻 |
|---|---|
| `CONFIRMED` | 관측된 근거로 확인된 관계 |
| `POSSIBLE` | 구조적으로 가능하지만 직접 관측 근거가 없는 관계 (예: 평가자가 제공한 설정 소비 매핑) |
| `UNRESOLVED` | 판단할 근거가 부족한 관계 |

경로의 근거 수준은 가장 약한 관계를 따른다. **POSSIBLE 경로는 공격 성공이나 인과적 제어 영향의 증명이 아니다.**

## 주요 결과

모든 숫자는 저장소 안 출처가 있다.

| 내용 | 결과 | 출처 |
|---|---|---|
| 기존 분석 결과 보존 (CRG v3 근거 확장 후) | 상태·점수·최선/대안 경로 **42/42** | [`crg_v3_final_evaluation_report.md`](experiments/week8/euna/docs/crg_v3_final_evaluation_report.md) §7 |
| 엣지 근거 완전성 | 21365/21365 | 같은 보고서 §8 |
| 근거 감사 (E2/E3 재검증) | locator·원본 해시 6324/6324, 그래프-경로 일관성 312/312 | [`final_revalidation_report.md`](experiments/week8/euna/e2_e3_revalidation/docs/final_revalidation_report.md) §11 |
| 도달성 Recall | 기존 평가 **60%** 유지 · 입력 근거(런타임 그래프 + consumer map) 보완 시 100% — **알고리즘 성능 향상이 아니라 입력 보완에 따른 판정 복원** | 같은 보고서 §12 |
| 실제 로봇 동작 (Gazebo) | E3 `/cmd_vel` p95 0.260 → 0.078 (−70%), E2 변화 없음 · 각 3회 VALID | [`experiments/week8/seyeon/e2_e3_runtime_revalidation/REPORT.md`](experiments/week8/seyeon/e2_e3_runtime_revalidation/REPORT.md) |
| CRG 판정 vs 동작 | CRG 는 E2·E3 모두 구조적 도달 가능(POSSIBLE)으로 판정 — **동작 차이를 구분하지 않는다** | 위 두 보고서 |
| LLM 설명 근거 연결 | 후처리 검증 통과 5/6 run, 최상위 경로 35/35 · 대안 경로 20/20 | [`docs/week8_seyeon_prep/llm_r4/`](docs/week8_seyeon_prep/llm_r4/) |
| 외부 도구 대조 | APT 메타데이터 56/56(범위 정렬), dpkg 통제 조건 4/4, ROS CLI-수집기 관계 6/6 (독립 탐지 정확도 벤치마크 아님) | [`experiments/week8/euna/external_comparison/`](experiments/week8/euna/external_comparison/) |

## 빠른 실행

자세한 절차: [`docs/RUNBOOK.md`](docs/RUNBOOK.md) (파이프라인) · [`dashboard/README.md`](dashboard/README.md) (대시보드) · [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md) (시연)

```bash
# 1) 파이프라인 — 워크스페이스 하나를 분석해 대시보드 데이터까지
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && pip install -e .
python3 scripts/run_workspace_pipeline.py --ws-id <id> --workspace <ROS2 ws> --product-name "<이름>"
python3 scripts/export_dashboard.py --ws <id>

# 2) 대시보드 (Node 20+)
cd dashboard && npm ci && npm run dev            # 개발 서버
npm run build && npm run test:smoke              # 빌드 + 스모크 테스트

# 3) CRG v3 재검증 결과 → 대시보드 "Nav2 · E3 변조 재검증" 워크스페이스
python3 scripts/export_crg_v3_dashboard.py       # --scts-json <파일> 로 SCTS 회신 반영

# 4) Gazebo E2/E3 재실행 (ROS 2 Humble · Gazebo 설치 필요)
source /opt/ros/humble/setup.bash
python3 tools_week5/run_nav2_experiment.py E3 01 --out-root <출력 폴더>

# 5) PiCar-B 변조 시연
bash demo/baseline.sh && bash demo/tamper.sh && bash demo/analyze.sh   # 끝나면 bash demo/restore.sh
```

## Structure

```text
SWUBOM-Project/
├── ros2_sbom/          # 코어: collectors(Stage 1·2) · resolver · sbom(Stage 3) · analyzer/vulns(Stage 4) · impact(Stage 5, CRG) · report
├── scripts/            # 파이프라인 실행·export (run_workspace_pipeline, run_stage5, export_dashboard, export_crg_v3_dashboard)
├── dashboard/          # React + TypeScript + Vite 대시보드 (정적 JSON 계약: dashboard/src/api/types.ts)
├── demo/               # PiCar-B 변조 시연 · 부스 설치/실행 스크립트
├── config/             # critical interface 목록 등 파이프라인 설정
├── data/               # baseline 해시 · GT
├── experiments/        # 주차별 실험 산출물 (week5~8, tool_comparison, workspaces)
├── tools_week5/        # Gazebo Nav2 실험 실행기 (run_nav2_experiment.py)
├── image/              # 파이프라인 그림 (pipeline.svg 원본 · pipeline.png)
├── docs/               # ARCHITECTURE · RUNBOOK · DEMO_SCRIPT · 주차 준비 자료
├── tests/              # unit / integration / api
├── api/ · frontend/ · viz/   # 초기 스캐폴딩 — 실제 UI 는 dashboard/, 대시보드 API 는 scripts/dashboard_api.py
└── output/             # 실행 산출물 (.gitignore)
```

| Stage | 위치 | 내용 |
|---|---|---|
| 1 | `ros2_sbom/collectors/` | 이종 메타데이터 수집 (package.xml · rosdep · colcon install), 설치 파일 해시 |
| 2 | `collectors/` + `resolver/` | Algorithm 1 의존성 분류, purl |
| 3 | `ros2_sbom/sbom/` | CycloneDX SBOM, NIS-SBOM 기본항목 |
| 3.5 | `report/`, `analyzer/scts.py` | SCTS |
| 4 | `analyzer/` + `vulns/` | 무결성·행동 기반 finding, OSV CVE 매칭 |
| 5 | `ros2_sbom/impact/` (`vd_graph.py`), `models/impact.py`, `scripts/run_stage5.py` | CRG v3 도달성·근거 |

## 한계

[`final_revalidation_report.md`](experiments/week8/euna/e2_e3_revalidation/docs/final_revalidation_report.md) §14 의 핵심:

1. 런타임 그래프는 부분 관측(partial)이다. 관측되지 않은 경로는 판단할 수 없다.
2. consumer map 은 평가자가 제공한 입력이며, 자동 consumer 발견은 검증하지 않았다.
3. 전체 도달 경로의 근거 수준은 POSSIBLE 이며, 실제 공격 성공이나 인과적 제어 영향의 증명으로 해석하지 않는다.
4. E2/E3 재검증은 양성 GT 만 포함하고, finding·반복 run 은 독립된 변조 유형이 아니다. 다른 배포판·로봇·실제 공격 환경으로 일반화하지 않는다.

## Environment

| Item | Version |
|---|---|
| OS | Ubuntu 22.04 LTS |
| ROS2 | Humble |
| Python | 3.10 |
| Node.js | 20 (대시보드) |
| Grype / Syft / Trivy | 0.110.0 / 1.42.4 / 0.69.3 |

## Test

```bash
pytest -q                                   # Python (unit · integration · api)
cd dashboard && npm run build && npm run test:smoke
```

## Documentation

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — 파이프라인 흐름, 모듈 지도, 데이터 모델
- [`docs/RUNBOOK.md`](docs/RUNBOOK.md) — 처음부터 재현하는 절차
- [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md) — 시연 대본·체크리스트
- [`docs/BRANCHES.md`](docs/BRANCHES.md) — 브랜치 정리 현황·계획
- [`dashboard/README.md`](dashboard/README.md) — 대시보드 구조·데이터 계약·실행
- [`docs/week8_seyeon_prep/DASHBOARD_CRG_V3_PLAN.md`](docs/week8_seyeon_prep/DASHBOARD_CRG_V3_PLAN.md) — 대시보드 CRG v3 연결 결정 기록
