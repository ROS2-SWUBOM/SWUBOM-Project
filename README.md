# ROS2 로봇의 소프트웨어 공급망 보안을 위한 근거 기반 제어 도달성 분석 플랫폼(SWUBOM) 개발

PBL SWUBOM 팀 프로젝트

SWUBOM은 소프트웨어 변경 및 취약점 탐지 결과만으로는 로봇의 제어 영향을 판단하기 어렵다는 문제에서 출발한 ROS 2 공급망 보안 플랫폼이다.
ROS 2의 파일, 패키지, 실행 노드, 플러그인 및 제어 인터페이스 간 관계를 분석하는 근거 기반 제어 도달성 그래프(Evidence-Aware CRG)를 통해 발견된 보안 위협의 구조적 제어 도달성을 판정한다.
이종 의존성 분류, CycloneDX SBOM 생성, 무결성 검증, 취약점 및 악성 행위 분석, 제어 도달성 분석, SCTS 평가를 통합하여 보안 위협의 검토 우선순위와 판정 근거를 제공한다.

## 주요 연구 성과 (Key Research Results)

SWUBOM은 소프트웨어 변경 사실만으로는 로봇의 제어 영향을 판단하기 어렵다는 문제에서 출발하여, ROS 2 실행 관계와 분석 근거를 반영한 제어 도달성 분석 기술을 개발하고 그 유효성을 검증하였다.

| 검증 항목 | 주요 결과 | 연구적 의미 |
|---|---|---|
| 통제 변조 실험 | 제어 기능 변경 시 p95 속도 지표 **70% 감소** (0.260 → 0.078 m/s) | 동일한 무결성 불일치에도 변경 유형에 따라 제어 영향이 달라질 수 있음을 확인 |
| Baseline 비교 | 제어 영향 검토 후보 **33.3% 감소** (18 → 12건) | 단순 패키지 의존성 기반 분석 대비 제어 위험 검토 범위 정교화 |
| CRG 분석 구조 개선 | 그래프 노드 229 → 236개, 엣지 1,047 → 1,056개, 보고 경로 **120 → 8개** | 실행 관계 정보 보완 및 과도한 제어 도달성 전파 제한 |
| 공식 Nav2 실행 관계 검증 | Plugin-Host 매핑 **7/7건**, 리매핑 **3/3건** 일치 | 실제 ROS 2 실행 구조를 반영한 분석 관계 검증 |
| 외부 악성 패키지 평가 | BKC 기반 PyPI 악성 패키지 25종, **Recall 76%** | 자체 제작 사례를 넘어 외부 공급망 위협에 대한 탐지 가능성 확인 |
| 다중 환경 적용 | **7종 ROS 2 워크스페이스** 파이프라인 적용 | 다양한 ROS 2 소프트웨어 구성에 대한 플랫폼 적용 가능성 확인 |

### 핵심 연구 기여 (Research Contributions)

- **ROS 2 특화 제어 도달성 그래프(CRG)**: 파일, 패키지, 실행 노드, 플러그인 및 제어 인터페이스 간 관계를 기반으로 공급망 위협의 구조적 제어 도달성을 분석한다.
- **근거 기반 분석(Evidence-Aware Analysis)**: 관계별 분석 근거와 검증 상태를 관리하고, 근거가 부족한 경우 UNKNOWN으로 판단을 유보한다.
- **제어 위험 중심의 보안 평가**: 보안 위협 탐지 결과와 제어 도달성 분석 결과를 결합하여 위험 검토 우선순위를 제공한다.
- **End-to-End 통합 플랫폼**: 소프트웨어 구성요소 수집부터 SBOM 생성, 무결성 검증, 위협 탐지, 제어 도달성 분석, 대시보드 및 진단 보고서 제공까지 통합하였다.

> 본 연구의 제어 도달성은 분석 범위 내 구조적 도달 가능성을 의미하며, 실제 공격 성공 여부 또는 물리적 피해의 크기를 보장하거나 예측하지 않는다. 각 평가 결과는 해당 실험 환경과 데이터셋 범위에 한정된다.

상세 실험 결과 및 재현 절차는 다음 문서를 참고한다.

- [실험 및 검증 결과](docs/RESULTS.md)
- [시스템 아키텍처](docs/ARCHITECTURE.md)
- [실행 및 재현 가이드](docs/RUNBOOK.md)

![Pipeline](image/SWUBOM-pipeline-titled.png)

## 목차

1. [배경](#1-배경)
2. [차별점](#2-차별점)
3. [파이프라인](#3-파이프라인)
4. [CRG v3](#4-crg-v3)
5. [평가](#5-평가)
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

| 번호 | 기능 | 기존 도구 | SWUBOM |
|---|---|---|---|
| 1 | ROS 패키지를 SBOM에 포함 | ROS 패키지를 식별하지 못함 | `rosdep → {ros, apt, pip}` 3단계 분류로 ROS 패키지를 구분해 기록 |
| 2 | 이름과 버전이 같은 변조 탐지 | 이름과 버전 기준 비교 | 설치 파일 해시를 기준선과 대조 (`hash_mismatch`, `modified_known_package`) |
| 3 | 위협이 제어까지 닿는지와 그 근거 | CVE 목록 | CRG v3가 finding에서 critical interface까지 경로를 찾고 관계마다 근거와 검증 상태를 기록 |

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

### 4.4 CRG 핵심 설계 원칙

기존 패키지 의존성 기반 분석에서 발생할 수 있는 과도한 전파 및 실행 관계 누락 문제를 해결하기 위해 다음과 같은 설계 원칙을 적용하였다.

| 분석 문제 | 해결 방법 |
|---|---|
| 단순 패키지 의존성에 의한 과도한 전파 | 관계별 제어 도달성 전파 제한 |
| 플러그인의 실제 실행 관계 누락 | Plugin-Host 관계 반영 |
| 테스트 코드에 의한 분석 오염 | 비운영 경로의 전파 제한 |
| 실제 Topic 이름과 정적 선언의 불일치 | 실행 환경의 리매핑 관계 반영 |
| 분석 근거 부족 | UNKNOWN 판정 및 근거 보완 |

이를 통해 단순한 패키지 연결 관계가 아닌 ROS 2 실행 구조와 분석 근거를 고려한 제어 도달성 분석을 수행한다.

## 5. 평가

세부 지표는 [`docs/RESULTS.md`](docs/RESULTS.md)에 모아 두었고 원본은 아래 보고서에 있음

| 평가 | 확인한 내용 | 보고서 |
|---|---|---|
| Gazebo 변조 실험 (E1 ~ E5) | 설정 파일과 센서 모델 변조의 탐지 여부와 실제 주행 변화 | [`experiments/week5/SEYEON_RESULT.md`](experiments/week5/SEYEON_RESULT.md) |
| E2, E3 런타임 재검증 | 런타임 근거를 다시 수집한 조건에서 동작 차이와 CRG 판정 비교 | [`experiments/week8/seyeon/e2_e3_runtime_revalidation/REPORT.md`](experiments/week8/seyeon/e2_e3_runtime_revalidation/REPORT.md) |
| CRG v3 독립 평가 | 근거 확장 후 기존 결과 보존, 근거 완전성, GT 기반 도달성 판정 | [`experiments/week8/euna/docs/crg_v3_final_evaluation_report.md`](experiments/week8/euna/docs/crg_v3_final_evaluation_report.md) |
| 입력 근거 보완 재검증 | 런타임 그래프, consumer map, process binding 유무에 따른 판정 변화와 근거 감사 | [`experiments/week8/euna/e2_e3_revalidation/docs/final_revalidation_report.md`](experiments/week8/euna/e2_e3_revalidation/docs/final_revalidation_report.md) |
| 외부 도구 대조 | APT, dpkg, ROS 2 CLI 결과와 수집기 결과 비교 | [`experiments/week8/euna/external_comparison/`](experiments/week8/euna/external_comparison/) |
| 기존 SBOM 도구 비교 | Syft, Trivy의 ROS 패키지 식별 여부 | [`experiments/tool_comparison/`](experiments/tool_comparison/) |
| 여러 워크스페이스 적용 | Nav2, ros2_control, TurtleBot4 등 7종에 파이프라인 적용 | [`experiments/workspaces/`](experiments/workspaces/) |
| LLM 설명 | 모델이 만든 설명과 CRG 근거의 연결 검증 | [`docs/week8_seyeon_prep/llm_r4/`](docs/week8_seyeon_prep/llm_r4/) |

평가에서 확인한 점

| 번호 | 내용 |
|---|---|
| 1 | 해시 불일치만으로는 동작 영향을 구분할 수 없어 도달성 분석이 필요함 |
| 2 | CRG v3의 근거 확장은 기존 분석 결과(상태, 점수, 경로)를 바꾸지 않음 |
| 3 | 판단 유보였던 사례는 런타임 그래프와 consumer map을 함께 넣어야 판정이 복원되며, 이는 알고리즘 변경이 아닌 입력 보완의 결과임 |
| 4 | CRG는 구조적 도달 여부를 판정하며 E2와 E3처럼 동작 영향이 다른 경우를 구분하지 않음 |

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
| [`docs/RESULTS.md`](docs/RESULTS.md) | 실험 결과와 평가 지표 |
| [`docs/RUNBOOK.md`](docs/RUNBOOK.md) | 처음부터 재현하는 절차 |
| [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md) | 시연 대본과 체크리스트 |
| [`docs/BRANCHES.md`](docs/BRANCHES.md) | 브랜치 정리 기록과 복구 방법 |
| [`dashboard/README.md`](dashboard/README.md) | 대시보드 구조, 데이터 계약, 실행 |
| [`docs/week8_seyeon_prep/DASHBOARD_CRG_V3_PLAN.md`](docs/week8_seyeon_prep/DASHBOARD_CRG_V3_PLAN.md) | 대시보드 CRG v3 연결 결정 기록 |
