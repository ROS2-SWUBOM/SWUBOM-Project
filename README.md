# ROS2 로봇 소프트웨어 공급망 보안을 위한 이종 의존성 기반 SBOM 통합 관리 플랫폼

PBL SWUBOM 팀 프로젝트

ROS 2 워크스페이스의 이종 의존성(ROS, apt, pip)을 분류해 CycloneDX SBOM을 만들고, 무결성 검증과 CVE 매핑에서 나온 위협이 로봇의 핵심 제어 인터페이스(`/cmd_vel` 등)까지 이어지는지를 관계별 근거와 함께 판정하는 공급망 보안 파이프라인

![Pipeline](image/pipeline.png)

## 목차

1. [배경](#1-배경)
2. [차별점](#2-차별점)
3. [파이프라인](#3-파이프라인)
4. [CRG v3](#4-crg-v3)
5. [실험과 결과](#5-실험과-결과)
6. [대시보드](#6-대시보드)
7. [시연](#7-시연)
8. [실행 방법](#8-실행-방법)
9. [저장소 구조](#9-저장소-구조)
10. [한계](#10-한계)
11. [팀](#11-팀)
12. [문서](#12-문서)

## 1. 배경

| 문제 | 내용 |
|---|---|
| ROS 패키지가 SBOM에 빠짐 | 범용 SBOM 도구는 pip, npm, 컨테이너 패키지를 기준으로 동작해 ROS 패키지를 ROS 패키지로 식별하지 못함 |
| 이름과 버전만으로는 변조를 못 찾음 | 설치된 파일 내용이 바뀌어도 패키지 이름과 버전은 그대로 남음 |
| 위험의 크기를 알 수 없음 | CVE 개수나 점수만으로는 그 위협이 로봇의 주행 제어까지 닿는지 판단할 수 없음 |
| 판정의 근거가 남지 않음 | 도달 가능하다는 결과만 있고 어떤 파일, 어떤 관측에서 나온 판단인지 확인할 방법이 없음 |

## 2. 차별점

| 번호 | 기능 | 기존 도구 | SWUBOM | 확인 자료 |
|---|---|---|---|---|
| 1 | ROS 패키지를 SBOM에 포함 | Syft, Trivy 모두 ROS 패키지 식별 0/40 | 40/40, `rosdep → {ros, apt, pip}` 3단계 분류 | [`experiments/tool_comparison/`](experiments/tool_comparison/) |
| 2 | 이름과 버전이 같은 변조 탐지 | 이름과 버전 기준 비교 | 설치 파일 해시를 기준선과 대조 (`hash_mismatch`, `modified_known_package`) | [`experiments/week5/SEYEON_RESULT.md`](experiments/week5/SEYEON_RESULT.md) |
| 3 | 위협이 제어까지 닿는지와 그 근거 | CVE 목록 | CRG v3가 finding에서 critical interface까지 경로를 찾고 관계마다 근거와 검증 상태를 기록 | [`experiments/week8/euna/`](experiments/week8/euna/) |

## 3. 파이프라인

| 단계 | 하는 일 | 입력 | 출력 | 코드 |
|---|---|---|---|---|
| Stage 1 | 이종 메타데이터 수집, 설치 파일 해시 | `package.xml`, rosdep DB, colcon `install/` | `stage1_metadata.json` | `ros2_sbom/collectors/` |
| Stage 2 | Algorithm 1 의존성 분류, purl 생성, 미등록 패키지 LLM 분류(Qwen, 서버가 없으면 미확인으로 유지) | Stage 1 결과 | `stage2_metadata.json` | `ros2_sbom/collectors/`, `ros2_sbom/resolver/` |
| Stage 3 | CycloneDX SBOM 생성, NIS-SBOM 기본항목 매핑 | Stage 2 결과 | `ros2_sbom.cdx.json` | `ros2_sbom/sbom/` |
| Stage 3.5 | SCTS (Supply-Chain Trust Score) 산출 | Stage 4, 5 결과 | `scts_scores.json` | `ros2_sbom/report/`, `ros2_sbom/analyzer/scts.py` |
| Stage 4 | 무결성 및 행동 기반 finding, OSV CVE 매칭 | SBOM, 기준선 해시 | `stage4_findings.json` | `ros2_sbom/analyzer/`, `ros2_sbom/vulns/` |
| Stage 5 | CRG v3 도달성 분석과 근거 기록 | Stage 2, 4 결과, 런타임 ROS 그래프, 설정 소비 매핑 | `stage5_impact.json` | `ros2_sbom/impact/vd_graph.py`, `ros2_sbom/models/impact.py`, `scripts/run_stage5.py` |
| 출력 | 리포트, SBOM, 대시보드 데이터 | 위 결과 전체 | PDF 리포트, `dashboard/public/data/` | `ros2_sbom/report/`, `scripts/export_dashboard.py` |

그림 원본은 [`image/pipeline.svg`](image/pipeline.svg)이며 [`image/src/build_pipeline_svg.py`](image/src/build_pipeline_svg.py)로 다시 생성할 수 있음

## 4. CRG v3

Evidence-Aware Control Reachability Graph

### 4.1 그래프 구성

| 노드 | 예시 |
|---|---|
| finding | `hash_mismatch`, `modified_known_package`, CVE |
| 파일 | `nav2_params.yaml` |
| 패키지 | `nav2_bringup` |
| ROS 노드 | `/velocity_smoother`, `/controller_server` |
| 토픽, 서비스 | `/bond` |
| critical interface | `/cmd_vel`, `/cmd_vel_nav` 등 `config/critical_interfaces.yaml`에 등록된 인터페이스 |

| 입력 경로 | 흐름 |
|---|---|
| CVE 경로 | 취약 패키지 → 노드 → 토픽 → critical interface |
| 무결성 경로 | 변조 파일 → 그 파일을 읽는 노드 → 토픽 → critical interface |

### 4.2 관계별 근거 기록

| 필드 | 내용 |
|---|---|
| type | 근거 종류 (Stage 4 finding, 런타임 ROS 그래프, 정적 launch 설정 등) |
| artifact | 근거 파일 경로 |
| locator | 파일 안 위치 (JSON 경로 등) |
| observed | 실행 중 관측했는지 여부 |
| validation | 원본 대조 결과 (VERIFIED, UNVERIFIED) |

### 4.3 근거 수준

| 수준 | 의미 |
|---|---|
| CONFIRMED | 관측된 근거로 확인한 관계 |
| POSSIBLE | 구조상 가능하지만 직접 관측한 근거가 없는 관계 (예: 평가자가 제공한 설정 소비 매핑) |
| UNRESOLVED | 판단할 근거가 부족한 관계 |

경로의 근거 수준은 경로 안에서 가장 약한 관계를 따름

POSSIBLE 경로는 공격 성공이나 실제 제어 영향을 증명하는 결과로 보지 않음

## 5. 실험과 결과

### 5.1 Gazebo 변조 실험 (E1 ~ E5)

공식 apt ROS 2 Humble, Nav2 1.1.20, Gazebo TurtleBot3 환경에서 실행마다 시뮬레이터를 새로 시작하고 90초 주행

| 조건 | 변경 | 무결성 | Stage 4 탐지 | /cmd_vel p95 (m/s) | 90초 주행 거리 평균 (m) |
|---|---|---|---|---|---|
| E1 원본 | 없음 | 3/3 MATCH | 0/3 | 0.260 | 14.303 |
| E2 주석 추가 | YAML 끝에 주석 한 줄 | 3/3 MISMATCH | 3/3 | 0.260 | 14.168 |
| E3 속도 상한 변경 | `velocity_smoother` `max_velocity[0]` 0.26 → 0.078 | 3/3 MISMATCH | 3/3 | 0.078 | 5.448 |
| E4 원본 복원 | E3 이후 원본으로 되돌림 | 3/3 MATCH | 0/3 | 0.260 | 13.797 |
| E5 센서 모델 변경 | IMU z축 noise 평균 0.0 → 0.2 | 3/3 MISMATCH | 3/3 | 0.260 | 13.757 |

| 관찰 | 내용 |
|---|---|
| 탐지 | 파일이 바뀐 E2, E3, E5는 모두 탐지, 원본인 E1, E4는 탐지 없음 |
| 동작 영향 | 실제 주행이 바뀐 조건은 E3뿐 |
| 의미 | 해시 불일치만으로는 동작 영향 여부를 알 수 없어 도달성 분석이 필요함 |

출처: [`experiments/week5/SEYEON_RESULT.md`](experiments/week5/SEYEON_RESULT.md)

### 5.2 E2, E3 런타임 재검증 (8주차)

런타임 그래프 수집 방식을 고친 수집기로 E2, E3를 각 3회 다시 실행

| 조건 | 유효 실행 | /cmd_vel p95 (m/s) | 목표 도달 시간 평균 (s) |
|---|---|---|---|
| E2 | 3/3 | 0.260 | 14.26 |
| E3 | 3/3 | 0.078 | 45.63 |

| 항목 | 결과 |
|---|---|
| E3 p95 감소율 | 70% |
| CRG 판정 | E2, E3 모두 구조적 도달 가능, 근거 수준 POSSIBLE |
| 해석 | 동작 차이는 Gazebo 측정 결과이며 CRG는 E2와 E3를 구분하지 않음 |

출처: [`experiments/week8/seyeon/e2_e3_runtime_revalidation/REPORT.md`](experiments/week8/seyeon/e2_e3_runtime_revalidation/REPORT.md)

### 5.3 CRG v3 독립 평가

| 데이터 | 실행 | finding |
|---|---|---|
| 5주차 | 15 | 18 |
| 7주차 | 18 | 24 |
| 합계 | 33 | 42 |

| 항목 | 결과 |
|---|---|
| 기존 분석 결과 보존 (상태, 점수, 최선 경로, 대안 경로) | 42/42 |
| 엣지 근거 완전성 | 21365/21365 |
| Precision | 100% (18/18) |
| Recall (판단 유보 포함) | 60% (18/30) |
| F1 | 75% |
| Decision Coverage | 66.67% |

GT 판정 행렬

| GT / 예측 | REACHABLE | NOT_REACHABLE | UNKNOWN |
|---|---|---|---|
| REACHABLE | 18 | 0 | 12 |
| NOT_REACHABLE | 0 | 6 | 0 |
| UNKNOWN | 0 | 0 | 6 |

출처: [`experiments/week8/euna/docs/crg_v3_final_evaluation_report.md`](experiments/week8/euna/docs/crg_v3_final_evaluation_report.md)

### 5.4 입력 근거 보완 재검증

판단 유보였던 E2, E3 finding 12건에 입력 근거를 단계별로 추가

| 조건 | 런타임 그래프 | consumer map | process binding | TP | 판단 유보 | Recall |
|---|---|---|---|---|---|---|
| R0 | 없음 | 없음 | 없음 | 0 | 12 | 0% |
| R1 | 있음 | 없음 | 없음 | 0 | 12 | 0% |
| R2 | 없음 | 있음 | 없음 | 0 | 12 | 0% |
| R3 | 있음 | 있음 | 없음 | 12 | 0 | 100% |
| R4 | 있음 | 있음 | 있음 | 12 | 0 | 100% |

| 평가 | 실행 | finding | Recall | F1 | Decision Coverage |
|---|---|---|---|---|---|
| A 기존 평가 | 33 | 42 | 60% | 75% | 66.7% |
| B 재검증 (R4) | 6 | 12 | 100% | 100% | 100% |
| C 보완 통합 | 33 | 42 | 100% | 100% | 100% |

| 항목 | 결과 |
|---|---|
| 판정 복원 조건 | 런타임 그래프와 consumer map이 둘 다 있어야 함 |
| process binding 효과 | 판정은 그대로이고 일부 관계의 근거 수준이 POSSIBLE에서 CONFIRMED로 올라감 |
| 해석 | 기존 평가 Recall 60%는 그대로 유지하며 100%는 입력 보완에 따른 판정 복원으로 봄 (알고리즘 변경 없음, CRG v2와 결과 동일) |

출처: [`experiments/week8/euna/e2_e3_revalidation/docs/final_revalidation_report.md`](experiments/week8/euna/e2_e3_revalidation/docs/final_revalidation_report.md) 12장

### 5.5 근거 감사

| 항목 | 결과 |
|---|---|
| 근거 위치(locator) 해석 | 6324/6324 |
| 원본 파일 해시 일치 | 6324/6324 |
| 그래프와 경로 근거 일관성 | 312/312 |

출처: 같은 보고서 11장

### 5.6 외부 도구 대조

| 항목 | 결과 |
|---|---|
| APT 메타데이터 일치 (범위 정렬 후) | 56/56 |
| dpkg 통제 조건 | 4/4 |
| ROS 2 CLI와 수집기 관계 일치 | 6/6 |
| CRG 런타임 엣지 | 7/7 |

독립적인 탐지 정확도 벤치마크가 아니라 구성 요소별 보완 검증 자료임

출처: [`experiments/week8/euna/external_comparison/`](experiments/week8/euna/external_comparison/)

### 5.7 기존 SBOM 도구 비교

Nav2 워크스페이스 (`src`, `build`, `install`), ROS 패키지 40개 기준

| 도구 | ROS 패키지 식별 | 비고 |
|---|---|---|
| Syft 1.42.4 | 0/40 | 빌드 산출물에서 5개를 pip 패키지로 검출 |
| Trivy 0.69.3 | 0/40 | 검출 컴포넌트 없음 |
| SWUBOM | 40/40 | |

출처: [`experiments/tool_comparison/`](experiments/tool_comparison/)

### 5.8 여러 워크스페이스 적용

| 워크스페이스 | 패키지 | 진단 | NIS-SBOM 기본항목 충족 | 그래프 노드 / 엣지 |
|---|---|---|---|---|
| Nav2 Navigation Stack | 40 | 6 | 99.1% | 478 / 2525 |
| ros2_control Demos | 18 | 2 | 99.4% | 250 / 1412 |
| SMART DiffBot | 15 | 6 | 99.6% | 215 / 598 |
| TurtleBot4 | 15 | 7 | 97.5% | 209 / 531 |
| TortoiseBot | 10 | 2 | 99.5% | 96 / 177 |
| Linorobot2 | 6 | 3 | 98.2% | 91 / 168 |
| PiCar-B | 2 | 3 | 100% | 25 / 38 |

출처: [`dashboard/public/data/workspaces.json`](dashboard/public/data/workspaces.json)

### 5.9 LLM 설명

| 항목 | 결과 |
|---|---|
| 모델 | qwen3.5:4b, temperature 0 |
| 후처리 검증 통과 | 5/6 실행 (1건 실패 기록) |
| 근거 연결 (통과한 실행 기준) | 최상위 경로 35/35, 대안 경로 20/20 |
| 표시 방식 | 대시보드에서 LLM 생성 문장으로 구분해 표시 |

출처: [`docs/week8_seyeon_prep/llm_r4/`](docs/week8_seyeon_prep/llm_r4/)

## 6. 대시보드

파이프라인 결과를 워크스페이스별로 보여주는 웹 화면 (React, TypeScript, Vite, 정적 JSON)

| 화면 | 내용 |
|---|---|
| 종합 현황 | 요약, 조치 항목, SCTS, 진단 추이 |
| SBOM 탐색기 | 생태계, 무결성 분포, NIS-SBOM 기본항목, 패키지 목록, CycloneDX 내보내기 |
| 진단 결과 | 심각도, 트리아지, CVE 및 구성 건전성 finding |
| 영향 경로 분석 | CRG 그래프, 후보 경로, 엣지별 근거, Gazebo 동작 비교, 재검증 지표 |
| SCTS 평가 | 점수 구성, 근거, 기존 도구 비교 |
| 리포트 | 보고서 미리보기, PDF, SBOM 내보내기 |
| 어시스턴트 | LLM 설명 카드 |

![영향 경로 분석](image/dashboard_impact.png)

POSSIBLE 엣지를 누르면 그 관계의 근거 파일, 위치, 검증 상태를 확인할 수 있음

![엣지 근거](image/dashboard_edge_evidence.png)

자세한 내용: [`dashboard/README.md`](dashboard/README.md)

## 7. 시연

| 시연 | 흐름 | 자료 |
|---|---|---|
| Nav2 변조 | 설정 파일 변조 탐지 → CRG 경로와 근거 확인 → Gazebo 주행 비교 | [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md) |
| PiCar-B | 기준선 기록 → 패키지 파일 변조 → 분석 → 대시보드 갱신 → 복구 | [`demo/`](demo/) |

부스 준비

```bash
bash demo/booth_setup.sh       # 설치, 빌드, 스모크 테스트 (최초 1회, 인터넷 필요)
bash demo/start_dashboard.sh   # 대시보드 실행 (오프라인 가능)
# 시작 주소: http://localhost:4173/?reset&ws=nav2-e3
```

## 8. 실행 방법

### 8.1 환경

| 항목 | 버전 |
|---|---|
| OS | Ubuntu 22.04 LTS |
| ROS 2 | Humble |
| Python | 3.10 |
| Node.js | 20 이상 (대시보드) |
| Grype, Syft, Trivy | 0.110.0, 1.42.4, 0.69.3 |

### 8.2 파이프라인

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && pip install -e .

# 워크스페이스 하나를 분석해 대시보드 데이터까지 생성
python3 scripts/run_workspace_pipeline.py --ws-id <id> --workspace <ROS 2 워크스페이스> --product-name "<표시 이름>"
python3 scripts/export_dashboard.py --ws <id>
```

단계별 실행과 Dev Container 사용법: [`docs/RUNBOOK.md`](docs/RUNBOOK.md)

### 8.3 대시보드

```bash
cd dashboard
npm ci
npm run dev                    # 개발 서버
npm run build && npm run test:smoke
```

CRG v3 재검증 결과 반영

```bash
python3 scripts/export_crg_v3_dashboard.py                      # 기본
python3 scripts/export_crg_v3_dashboard.py --scts-json <파일>   # SCTS 값 반영
```

### 8.4 실험 재현

```bash
# Gazebo 변조 실험 1회 (조건 E1 ~ E5, 실행 번호 01 ~ 09)
source /opt/ros/humble/setup.bash
python3 tools_week5/run_nav2_experiment.py E3 01 --out-root <출력 폴더>

# 기존 SBOM 도구 비교
bash experiments/tool_comparison/scripts/run_comparison.sh ~/ros2_ws
```

### 8.5 테스트

```bash
pytest -q                                            # Python 테스트
cd dashboard && npm run build && npm run test:smoke  # 대시보드
```

## 9. 저장소 구조

```text
SWUBOM-Project/
├── ros2_sbom/        파이프라인 코어
│   ├── collectors/   Stage 1, 2 수집
│   ├── resolver/     Stage 2 분류, purl
│   ├── sbom/         Stage 3 CycloneDX
│   ├── analyzer/     Stage 4 finding, SCTS
│   ├── vulns/        Stage 4 CVE 매칭
│   ├── impact/       Stage 5 CRG
│   ├── report/       리포트, SCTS 계산
│   └── models/       공통 데이터 모델
├── scripts/          단계별 실행, 대시보드 데이터 변환
├── dashboard/        웹 대시보드
├── demo/             PiCar-B 시연, 부스 설치 스크립트
├── config/           critical interface 목록 등 설정
├── data/             기준선 해시, GT
├── experiments/      주차별 실험 산출물
├── tools_week5/      Gazebo 실험 실행기
├── image/            파이프라인 그림, 대시보드 화면
├── docs/             설계, 실행, 시연 문서
├── tests/            Python 테스트
└── api/ frontend/ viz/   초기 스캐폴딩 (실제 화면은 dashboard/)
```

## 10. 한계

| 번호 | 내용 |
|---|---|
| 1 | 런타임 그래프는 부분 관측이라 관측되지 않은 경로는 판단할 수 없음 |
| 2 | consumer map은 평가자가 제공한 입력이며 자동 탐지는 검증하지 않음 |
| 3 | 전체 도달 경로의 근거 수준은 POSSIBLE이고 공격 성공이나 실제 제어 영향의 증명으로 보지 않음 |
| 4 | E2, E3 재검증은 양성 GT만 포함하고 finding과 반복 실행이 서로 독립된 변조 유형이 아님 |
| 5 | GT와 입력 매핑이 일부 같은 원본 근거를 공유해 완전한 독립성을 주장하지 않음 |
| 6 | 다른 ROS 배포판, 다른 로봇, 실제 공격 환경으로 일반화하지 않음 |

출처: [`final_revalidation_report.md`](experiments/week8/euna/e2_e3_revalidation/docs/final_revalidation_report.md) 14장

## 11. 팀

| 이름 | 담당 |
|---|---|
| 김민서 | SCTS 통합, PiCar-B 연동, LLM 입력 최적화 |
| 문은아 | CRG v3 독립 평가, E2/E3 재검증, 외부 도구 검증 |
| 한재희 | CRG v3 결과와 GT, LLM 설명 |
| 방세연 | Gazebo 실험 실행, 대시보드, 파이프라인 그림, 문서, 브랜치 정리 |

## 12. 문서

| 문서 | 내용 |
|---|---|
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | 파이프라인 흐름, 모듈 구조, 데이터 모델 |
| [`docs/RUNBOOK.md`](docs/RUNBOOK.md) | 처음부터 재현하는 절차 |
| [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md) | 시연 대본과 체크리스트 |
| [`docs/BRANCHES.md`](docs/BRANCHES.md) | 브랜치 정리 기록과 복구 방법 |
| [`dashboard/README.md`](dashboard/README.md) | 대시보드 구조, 데이터 계약, 실행 |
| [`docs/week8_seyeon_prep/DASHBOARD_CRG_V3_PLAN.md`](docs/week8_seyeon_prep/DASHBOARD_CRG_V3_PLAN.md) | 대시보드 CRG v3 연결 결정 기록 |
