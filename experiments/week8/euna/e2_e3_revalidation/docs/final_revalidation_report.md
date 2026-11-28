# E2/E3 Runtime Evidence Revalidation Report

## 1. 연구 목적

본 재검증은 기존 CRG v3 평가에서 E2 및 E3의
제어 도달성 판정이 graph_evidence_missing으로
반환된 원인을 분석하고, 런타임 관측 자료와
artifact-consumer mapping 보완에 따른
도달성 판정 복원 여부를 검증하는 것을 목적으로 한다.

또한 CRG v3의 증거 수준 구분 및 근거 추적 기능이
기존 CRG 모델의 도달성 판정과 점수를 변경하지
않으면서 동작하는지 검증한다.

기존 평가 결과는 변경하지 않으며, 재검증 결과는
별도의 추가 평가로 관리한다.

## 2. 실험 환경 및 버전

- OS: Ubuntu 22.04.5 LTS
- ROS: ROS 2 Humble
- Nav2: 1.1.20
- Simulator: Gazebo 11.10.2
- Robot: TurtleBot3
- Navigation duration: 90 seconds
- E2: 주석 변경
- E3: velocity_smoother.max_velocity[0] 변경
- Valid runs: E2 3회, E3 3회
- Findings: 12건

### 2.1 고정 모델 버전

- B2 (Pre-v3):
  8d5c7813758356acbf7174430986e57ef031518d
- B3 (Final CRG v3):
  4974eae02fcc3262eac1390f836a533f440aefa1
- Source data:
  a9bdd4250f138c877debbd0c49873374a0b6e4ac

두 모델에 동일한 Stage 2, Stage 4, runtime graph,
consumer map, critical interface configuration을
제공하였다.

모델 소스 코드는 재검증 과정에서 변경하지 않았다.

## 3. 원본 데이터 무결성 검증

| 검증 항목 | 결과 |
|---|---:|
| Git blob 원본 일치 | 1540/1540 |
| SHA256SUMS 등록 항목 검증 | 1098/1098 |
| Source manifest 파일 검증 | 156/156 |
| Source manifest 디렉터리 검증 | 18/18 |
| 유효 Run 검증 | 6/6 |

실패 및 superseded run은 원본 자료에 보존하였다.
최종 성능 평가에는 VALID run 6개만 사용하였다.

원본 복원 여부는 수집된 복원 해시와 기록을 통해
검증하였으며, 복원 과정 자체를 새로 관측하지 않았다.

근거:
- docs/source_manifest_verification.json
- source/

## 4. 기존 실험과 재검증 비교

기존 5주차 E2/E3에는 runtime graph가 존재하지
않았으나, 8주차 재검증에서는 모든 유효 Run에서
runtime graph를 확보하였다.

| 검증 항목 | 결과 |
|---|---:|
| 비교 Run | 6/6 |
| 실험 조건 및 기록 비교 | 102/102 |
| 기존 Runtime Graph | 0/6 |
| 재검증 Runtime Graph | 6/6 |

### 4.1 로봇 동작 비교

| 지표 | E2 기존 | E2 재검증 | E3 기존 | E3 재검증 |
|---|---:|---:|---:|---:|
| cmd_vel p95 (m/s) | 0.260 | 0.260 | 0.078 | 0.078 |
| 첫 목표 도달 시간 (s) | 16.819 | 14.261 | 52.663 | 45.626 |
| 평균 이동 거리 (m) | 14.168 | 16.256 | 5.448 | 6.524 |

E3의 p95 선속도는 E2 대비 기존 실험과
재검증 모두에서 70% 감소하였다.

E2는 주석 변경에 따른 YAML 의미 변화가 없으며,
E3는 max_velocity[0] 값이 0.26에서 0.078로
변경되었다.

목표 도달 시간과 이동 거리에는 차이가 존재한다.
따라서 두 실험의 전체 실행 환경이 완전히
동일하거나 모든 동작이 재현되었다고 주장하지 않는다.

Run 번호의 대응은 비교를 위한 논리적 대응이며,
동일한 물리적 실행을 의미하지 않는다.

근거:
- docs/week5_week8_comparison.csv
- docs/week5_week8_comparison.json

## 5. Ground Truth 구성 및 동결

CRG 재검증 결과를 생성하기 전에 원본 설정,
mutation diff, 실행 프로세스, ROS CLI 관측,
parameter dump 및 Stage 4 finding을 검토하였다.

| 검증 항목 | 결과 |
|---|---:|
| Raw evidence audit | 150/150 |
| Run GT | 6 |
| Finding GT | 12 |
| GT 동결 파일 | 1789 |
| CRG 재검증 예측 사용 | No |

### 5.1 GT 판정

| Scenario | Runs | Findings | Reachability | Behavior |
|---|---:|---:|---|---|
| E2 | 3 | 6 | REACHABLE | UNCHANGED |
| E3 | 3 | 6 | REACHABLE | CHANGED |

Reachability는 변조된 artifact에서 제어 인터페이스로
이어지는 구조적 도달성을 의미한다.

E2의 주석 자체가 로봇 제어에 영향을 미친다는
의미는 아니다.

본 평가는 ARTIFACT_LEVEL 평가이며,
주석 또는 변경된 개별 코드 영역에 대한
독립적인 인과적 도달성 판정이 아니다.

Finding 단위 GT는 해당 intervention의 GT를
상속한다. 동일 Run에서 생성된 두 finding을
독립적인 변조 실험으로 간주하지 않는다.

GT 검토와 입력 매핑은 일부 동일한 원본 근거를
사용한다. 기존 실험 결과 및 수집자 라벨이
존재하므로 완전한 blind evaluation은 아니다.

근거:
- ground_truth/revalidation_run_gt.csv
- ground_truth/revalidation_finding_gt.csv
- docs/raw_evidence_audit.json
- docs/gt_freeze_manifest.json

## 6. Runtime Graph 전처리

실험 측정을 위해 추가된
/official_nav2_capture_probe 노드를 제거하였다.

| 항목 | 전처리 전 | 전처리 후 |
|---|---:|---:|
| Runtime nodes (6 runs) | 162 | 156 |
| Runtime relations (6 runs) | 1566 | 1512 |

제거된 항목은 probe 노드 6개 및 관련 관계
54개이다.

원본 runtime graph는 보존하였으며, 별도의
filtered graph와 원본 locator 대응표를 생성하였다.

유지된 노드의 관계, source metadata, remapping,
coverage는 변경하지 않았다.

모든 runtime graph의 coverage는 partial이다.

근거:
- docs/runtime_preprocessing.json
- inputs/*/run_*/runtime_graph_filtered.json
- inputs/*/run_*/runtime_graph_locator_map.json

## 7. Artifact Consumer Mapping

Stage 4 finding의 affected artifact인
nav2_params.yaml과 실제 실행된
/velocity_smoother 사이의 관계를 구성하였다.

- Consumer package: nav2_velocity_smoother
- Consumer node: /velocity_smoother
- Relationship: configuration_consumed_by_node
- Mapping origin: EVALUATOR_SUPPLIED
- Evaluation scope: ARTIFACT_LEVEL

원본 설정이 ROS launch에 전달되었으며,
실행 노드는 launch 과정에서 생성된 임시
parameter file을 사용하였다.

원본 설정과 실제 적용된 parameter 값의
일치 여부를 검증하였다.

그러나 실행 노드가 원본 nav2_params.yaml을
직접 읽었다는 증거는 확보하지 않았다.

따라서 observed artifact binding을 추가하지
않았으며, 해당 consumer edge의 증거 수준은
POSSIBLE로 유지하였다.

Region mapping은 사용하지 않았다.

### 7.1 입력 스키마 보완

초기 pilot에서 consumer map의 basename 필드
누락으로 입력 계약 검증 오류가 발생하였다.

6개 consumer map에 basename 필드만 추가하고
별도의 v2 입력 manifest를 생성하였다.

기존 입력, pilot 결과 및 오류 기록을 보존하였다.

GT, 모델 코드, Stage 2, Stage 4 및 runtime graph는
수정하지 않았다.

일부 pilot 예측은 수정 전에 이미 생성되었다.
수정은 예측 성능에 따른 조정이 아니라 명시적인
입력 계약 오류에 대한 대응이었다.

basename 추가에 따른 fallback matching 가능성은
존재하나, 본 평가 대상 affected path는 명시적으로
지정되어 있다.

근거:
- docs/consumer_map_summary.json
- docs/consumer_map_repair_v2.json
- docs/input_freeze_manifest.json
- docs/input_freeze_manifest_v2.json

## 8. Process Binding

실행 프로세스의 executable, 명시적 node-name
argument, parameter file 및 ROS CLI 관측을
이용하여 /velocity_smoother의 package binding을
구성하였다.

| 검증 항목 | 결과 |
|---|---:|
| Process binding 생성 | 6/6 |
| Process binding 독립 재검증 | 6/6 |
| 세부 검증 항목 | 240/240 |

Package binding 추가 이외의 runtime graph 내용은
변경하지 않았다.

실행 바이너리의 해시는 수집 당시 기록된 값을
사용하였다. 바이너리를 새로 해싱하지 않았으며,
DDS endpoint와 PID의 동일성을 독립적으로
확인하지 않았다.

근거:
- docs/package_binding_summary.json
- results/model_comparison_v2/revalidation_process_binding_audit.json

## 9. 평가 설계

| Condition | Runtime | Consumer Map | Process Binding | Mode |
|---|---|---|---|---|
| R0 | No | No | No | static |
| R1 | Yes | No | No | hybrid |
| R2 | No | Yes | No | static |
| R3 | Yes | Yes | No | hybrid |
| R4 | Yes | Yes | Yes | hybrid |

모든 조건에서 동일한 고정 모델 버전,
critical interface configuration, max_depth=8,
top_k=3을 사용하였다.

- 6 runs
- 5 conditions
- 2 models
- Total executions: 60
- Total predictions: 120

Runtime 유무에 따라 static/hybrid mode가
함께 변경된다. 따라서 Runtime 관련 비교는
mode 변화가 포함된 입력 구성 비교이며,
runtime graph만의 독립적인 인과 효과를
추정하는 실험은 아니다.

## 10. 실행 및 결과 보존 검증

| 검증 항목 | 결과 |
|---|---:|
| Final model executions | 60/60 |
| B2/B3 graph structure preservation | 30/30 |
| B2/B3 prediction preservation | 60/60 |
| GT freeze integrity | 1789/1789 |
| Input v2 freeze integrity | 117/117 |

B2와 B3의 impact status, impact score,
risk band, factor, best path 및 alternative
paths의 기존 의미 필드는 동일하게 유지되었다.

CRG v3의 증거 메타데이터 추가는 기존 도달성
판정 및 점수 계산을 변경하지 않았다.

## 11. Evidence Audit

| 검증 항목 | 결과 |
|---|---:|
| Edge evidence completeness | 6288/6288 |
| Evidence locator resolution | 6324/6324 |
| Manifest binding | 6324/6324 |
| Source hash match | 6324/6324 |
| Evidence semantic match | 6324/6324 |
| Original runtime graph match | 6174/6174 |
| Process binding audit | 6/6 |
| Process binding checks | 240/240 |
| Edge status invariants | 6288/6288 |
| Graph-path evidence consistency | 312/312 |
| Path status aggregation | 72/72 |
| Finding status aggregation | 60/60 |

총 6324개 evidence record 중 모델의 validation
상태는 VERIFIED 5772개, UNVERIFIED 552개이다.

Original graph 검증 대상이 아닌 evidence는
144개이며, 별도 process audit이 필요한
6개 binding evidence는 후속 검증을 완료하였다.

Locator 및 semantic audit의 PASS는
참조된 근거와 관계 표현의 일치를 의미한다.
UNVERIFIED evidence를 VERIFIED로 변경하거나
모든 관계의 실제 인과성을 증명하지 않는다.

### 11.1 R3/R4 증거 수준 비교

| Evidence status | R3 | R4 |
|---|---:|---:|
| CONFIRMED edges | 1914 | 1920 |
| POSSIBLE edges | 168 | 162 |
| UNRESOLVED edges | 0 | 0 |
| RUNTIME_ONLY edges | 1902 | 1908 |
| STATIC_ONLY edges | 6 | 6 |
| NOT_ASSESSED edges | 174 | 168 |

6개 Run 모두에서 nav2_velocity_smoother와
/velocity_smoother 사이의 package_runs_node
edge가 POSSIBLE에서 CONFIRMED로 변경되었다.

Observation status는 NOT_ASSESSED에서
RUNTIME_ONLY로 변경되었다.

기존 graph edge key와 legacy edge field는
보존되었다.

### 11.2 전체 경로 증거 수준

R3 및 R4의 reachable finding은 모두
POSSIBLE 상태이다.

Artifact-consumer 관계가 evaluator-supplied
mapping에 의존하기 때문이다.

Package binding의 CONFIRMED 상태를 전체
제어 경로의 CONFIRMED 상태로 해석하지 않는다.

Alternative path에는 구조적으로 연결된 관계가
포함될 수 있으나 실제 제어 명령의 인과적 전달
경로로 간주하지 않는다.

## 12. 정량적 평가

### 12.1 조건별 Reachability Recall

B2와 B3의 결과는 동일하다.

| Condition | TP | Positive Abstention | Recall |
|---|---:|---:|---:|
| R0 | 0 | 12 | 0% |
| R1 | 0 | 12 | 0% |
| R2 | 0 | 12 | 0% |
| R3 | 12 | 0 | 100% |
| R4 | 12 | 0 | 100% |

Runtime graph 또는 consumer map을 단독으로
제공한 조건에서는 제어 도달성을 판정하지
못하였다.

두 입력을 함께 제공한 R3와 R4에서는
12개 finding 모두의 구조적 제어 도달성을
판정하였다.

R4의 process binding은 도달성 recall을
추가로 향상시키지 않았으며, 특정 package-node
관계의 증거 수준을 향상시켰다.

### 12.2 기존 평가 및 재검증 비교

- Evaluation A: 기존 33 runs, 42 findings.
- Evaluation B: 신규 E2/E3 R4, 6 runs, 12 findings.
- Evaluation C: A의 기존 E2/E3 결과 12건을
  B의 대응 결과로 대체한 보완 평가.

Evaluation C는 새로운 독립적인 전체 실험이
아니며, 기존 30개 finding 결과를 유지하고
재검증 결과 12개를 대체한 합성 평가이다.

B2와 B3의 결과는 동일하다.

| Metric | A Historical | B Revalidation | C Supplemented |
|---|---:|---:|---:|
| Runs | 33 | 6 | 33 |
| Findings | 42 | 12 | 42 |
| TP | 18 | 12 | 30 |
| TN | 6 | 0 | 6 |
| FP | 0 | 0 | 0 |
| Explicit FN | 0 | 0 | 0 |
| Positive Abstention | 12 | 0 | 0 |
| Precision | 100% | 100% | 100% |
| Recall | 60% | 100% | 100% |
| F1 | 75% | 100% | 100% |
| Selective Accuracy | 100% | 100% | 100% |
| Decision Coverage | 66.67% | 100% | 100% |
| Unknown Rate | 42.86% | 0% | 14.29% |
| Specificity | 100% | N/A | 100% |

Recall 계산 시 positive abstention을
분모에 포함하였다.

UNKNOWN GT는 binary accuracy 지표에서 제외하였다.

Evaluation B에는 음성 GT가 없으므로
specificity 및 일반적인 오탐 성능을 평가할
수 없다.

Evaluation C의 100% decision coverage는
known GT 36건에 대한 값이며, UNKNOWN GT
6건은 계속 UNKNOWN으로 유지된다.

기존 Evaluation A의 recall 60%는 변경하지 않는다.

근거:
- results/final_metrics/condition_metrics.csv
- results/final_metrics/scenario_metrics.csv
- results/final_metrics/historical_vs_revalidation.csv
- results/final_metrics/supplemented_finding_comparison.csv
- results/final_metrics/final_revalidation_metrics.json

## 13. 연구 기여 및 결론

첫째, 기존 E2/E3의 도달성 미판정 사례에 대해
runtime graph와 artifact-consumer mapping을
보완하여 구조적 제어 도달성 판정을 복원하였다.

둘째, B2와 B3의 동일 입력 비교를 통해
CRG v3의 증거 메타데이터 추가가 기존 도달성
판정, 점수 및 경로를 보존함을 확인하였다.

셋째, process binding 근거를 추가함으로써
6개 Run에서 특정 package-node 관계의
증거 수준을 POSSIBLE에서 CONFIRMED로
변경할 수 있음을 확인하였다.

넷째, evidence locator, source hash,
manifest binding 및 graph-path consistency
검증을 통해 결과의 근거 추적성을 평가하였다.

입력 보완 대체 평가에서 recall은 60%에서
100%로 증가하였으나, 이는 CRG v3 알고리즘
자체의 성능 향상이 아니라 입력 근거 보완에
따른 도달성 판정 복원이다.

CRG v3의 주요 기여는 기존 분석 결과의 보존,
근거 추적성 및 증거 수준의 명시적 구분이다.

## 14. 연구 한계

1. Runtime graph는 partial observation이며,
   전체 시스템의 완전한 관측을 보장하지 않는다.

2. ROS CLI 수집은 원자적 snapshot이 아니다.

3. Consumer map은 evaluator-supplied 입력이며,
   자동 consumer discovery를 검증하지 않았다.

4. GT와 입력 매핑이 일부 동일한 원본 근거를
   공유하므로 완전한 독립성을 주장하지 않는다.

5. E2의 artifact-level reachability는
   주석 자체의 제어 영향 또는 공격 가능성을
   의미하지 않는다.

6. E2/E3 재검증은 양성 GT만 포함한다.

7. Finding 및 반복 Run은 독립적인 변조 유형이
   아니다.

8. 원본 artifact 직접 접근, DDS endpoint-PID
   동일성 및 실행 바이너리의 신규 해시 검증은
   수행하지 않았다.

9. 전체 reachable path의 evidence status는
   POSSIBLE이며, 실제 공격 성공이나 인과적
   제어 영향의 증명으로 해석하지 않는다.

10. 기존 실험과 재검증의 수집기 버전 및
    실행 부하 차이가 존재한다.

11. Evaluation C는 기존 결과와 신규 결과를
    결합한 대체 평가이며, 전체 데이터셋을
    동일한 신규 조건으로 재실행한 결과가 아니다.

12. 모든 runtime 관계의 원본 CLI 텍스트에
    대한 독립적인 재파싱 검증은 수행하지 않았다.
    핵심 제어 관계는 별도 raw evidence audit에서
    확인하였다.

13. R0/R1/R2/R3 비교에는 실행 mode 변화가
    포함된다.

14. 본 결과를 다른 ROS 배포판, 로봇 또는
    실제 공격 환경으로 일반화할 수 없다.

## 15. 재현 및 산출물 관리

### 15.1 주요 디렉터리

- source/: 원본 수집 자료
- ground_truth/: 동결된 평가 GT
- inputs/: 전처리 및 근거 보완 입력
- scripts/: 평가 및 검증 스크립트
- docs/: 검증 기록 및 manifest
- results/model_comparison/: 초기 pilot 기록
- results/model_comparison_v2/: 최종 실행 및 감사
- results/final_metrics/: 최종 평가 지표

### 15.2 검증 순서

1. verify_source_manifest.py
2. compare_week5_week8.py
3. audit_raw_evidence.py
4. build_revalidation_gt.py
5. freeze_revalidation_gt.py
6. prepare_runtime_graphs.py
7. prepare_package_bindings.py
8. prepare_consumer_maps.py
9. freeze_revalidation_inputs.py
10. run_revalidation_batch.py
11. repair_consumer_maps_v2.py
12. freeze_revalidation_inputs_v2.py
13. run_revalidation_batch_v2.py
14. audit_revalidation_predictions.py
15. audit_revalidation_graphs.py
16. audit_revalidation_locators.py
17. audit_revalidation_process_bindings.py
18. audit_revalidation_status.py
19. calculate_final_revalidation_metrics.py

기존 산출물의 덮어쓰기를 방지하기 위해
일부 스크립트는 신규 출력 경로만 허용한다.

따라서 전체 재실행은 기존 결과를 보존한
별도의 평가 작업 공간에서 수행해야 한다.

고정 모델 worktree, Python 환경 및 일부
절대 경로는 재현 환경에 맞게 구성해야 한다.

현재 평가 자료의 무결성은 GT 및 input v2
manifest 검증 스크립트를 통해 확인할 수 있다.

별도 clean clone 환경에서의 전체 재실행은
수행하지 않았다.
