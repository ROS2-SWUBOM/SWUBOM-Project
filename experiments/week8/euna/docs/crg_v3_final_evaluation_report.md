# CRG v3 독립 검증 및 최종 평가 보고서

- 담당: 은아
- 평가일: 2026-11-26
- 평가 대상: CRG v3 최종 수정본
- 최종 Batch: final_week8_v2
- GT Freeze: week8-gt-v1
- Input Freeze: week8-input-v2

## 1. 평가 목적

CRG v3의 Evidence 기반 확장이 기존 CRG의
제어 도달성 판정, 영향도 점수 및 경로 분석 결과를
변경하지 않으면서 근거 추적성과 검증 상태 표현을
제공하는지 독립적으로 평가하였다.

본 평가는 다음 항목을 중심으로 수행하였다.

- 기존 분석 결과 보존
- Evidence 기록 완전성
- Evidence 출처 추적 가능성
- 원본 데이터와 관계 정보의 일치 여부
- Edge, Path, Finding 상태의 일관성
- Ground Truth 기반 제어 도달성 평가

## 2. 평가 모델 및 버전

| 모델 | Git Commit |
|---|---|
| B2: Pre-v3 CRG | 8d5c7813758356acbf7174430986e57ef031518d |
| B3: Initial CRG v3 | c2ba672a434a5a466109e05eebd830b19ba34fca |
| B3: First Fix | 6a1d240264845f2517682f2e554c7fac1c5a5049 |
| B3: Final | 4974eae02fcc3262eac1390f836a533f440aefa1 |

최종 비교는 B2와 B3 Final을 대상으로 수행하였다.

## 3. 평가 데이터 구성

| 데이터셋 | Run | Finding |
|---|---:|---:|
| Week 5 | 15 | 18 |
| Week 7 | 18 | 24 |
| 합계 | 33 | 42 |

- Static Mode: 12 Runs
- Hybrid Mode: 21 Runs
- Finding 미발생 대조군: 12 Runs
- 모델 실행 횟수: 66회

Finding 미발생 대조군은 실행 및 그래프 검증에는
포함하였으나 Finding 단위 이진 분류의 TN으로
계산하지 않았다.

## 4. 독립 Ground Truth 검토

CRG v3의 예측 결과를 사용하지 않고 기존 변조 기록,
런타임 관측 자료 및 독립 검토 자료를 기반으로
Ground Truth를 구성하였다.

### 4.1 Run 단위 GT

| GT | Run |
|---|---:|
| REACHABLE | 15 |
| NOT_REACHABLE | 3 |
| UNKNOWN | 3 |
| NOT_APPLICABLE | 12 |

### 4.2 Finding 단위 GT

| GT | Finding |
|---|---:|
| REACHABLE | 30 |
| NOT_REACHABLE | 6 |
| UNKNOWN | 6 |

### 4.3 원본 자료 검토

| 검토 결과 | 건수 |
|---|---:|
| VERIFIED | 146 |
| UNKNOWN | 22 |
| INVALID | 0 |
| 합계 | 168 |

위 수치는 서로 다른 유형의 원본 자료 검토 건수이며,
독립적인 Edge 정확도 표본 수를 의미하지 않는다.

GT Freeze 대상 31개 파일의 SHA256 무결성을
검증하였다.

## 5. 입력 및 평가 환경 통제

- 동일한 분석 입력을 B2와 B3에 제공하였다.
- 동일한 Critical Interface 설정을 사용하였다.
- 동일한 분석 모드 및 경로 탐색 설정을 적용하였다.
- max_depth: 8
- top_k: 3
- 최종 Input Freeze: 153개 파일
- 기존 Input Freeze: 141개 파일
- 추가 원본 및 Provenance 파일: 4개

최종 수정본의 평가 과정에서 기존 분석 입력이
변경되지 않았음을 확인하였다.

추가된 원본 자료는 E5 run_04 및 run_05의
Recorded IMU Graph와 각 Run의 Provenance Manifest이다.

## 6. 회귀 테스트 및 전체 실행

| 항목 | 결과 |
|---|---:|
| 독립 회귀 테스트 | 55/55 PASS |
| B2 실행 | 33/33 PASS |
| B3 실행 | 33/33 PASS |
| 전체 실행 | 66/66 PASS |
| 누락 실행 | 0 |
| 중복 실행 | 0 |
| 실패 실행 | 0 |
| 누락 출력 파일 | 0 |

## 7. 기존 분석 결과 보존

| 평가 항목 | 결과 | 보존율 |
|---|---:|---:|
| Graph Nodes | 33/33 | 100% |
| Legacy Edges | 33/33 | 100% |
| Impact Status | 42/42 | 100% |
| Impact Score | 42/42 | 100% |
| Best Path | 42/42 | 100% |
| Alternative Paths | 42/42 | 100% |
| Legacy Result | 42/42 | 100% |

CRG v3의 Evidence 확장은 본 평가 범위에서
기존 CRG의 그래프 구조 및 분석 결과를 변경하지 않았다.

## 8. Evidence 품질 평가

| 평가 항목 | 결과 | 비율 |
|---|---:|---:|
| Edge Evidence Completeness | 21365/21365 | 100% |
| Locator Resolution | 21836/21836 | 100% |
| Manifest Binding | 21836/21836 | 100% |
| Source Hash Match | 21836/21836 | 100% |
| VERIFIED Relation Audit Coverage | 6342/6342 | 100% |
| VERIFIED Relation Source Match | 6342/6342 | 100% |
| Runtime Relation Match | 6294/6294 | 100% |
| Stage4 Relation Match | 48/48 | 100% |
| Best Path Edge Evidence Completeness | 54/54 | 100% |

Evidence Completeness는 전체 Edge 중 하나 이상의
Evidence Record를 보유한 Edge의 비율로 정의한다.

Locator Resolution은 Evidence가 참조하는 원본 데이터
내의 위치를 실제로 해석할 수 있는지를 의미한다.

Manifest Binding은 Evidence 원본이 해당 Run의
고정된 입력 자료에 포함되는지를 의미한다.

Source Match는 원본 자료와 관계 정보의 일치를
의미하며, 실제 공격 가능성 또는 인과관계 검증을
의미하지 않는다.

## 9. Evidence 상태 분포

### 9.1 Edge Verification Status

| 상태 | 개수 |
|---|---:|
| CONFIRMED | 5924 |
| POSSIBLE | 15441 |
| UNRESOLVED | 0 |
| 합계 | 21365 |

### 9.2 Edge Observation Status

| 상태 | 개수 |
|---|---:|
| STATIC_ONLY | 14937 |
| RUNTIME_ONLY | 5879 |
| NOT_ASSESSED | 549 |
| BOTH | 0 |
| 합계 | 21365 |

### 9.3 Evidence Validation

| 상태 | 개수 |
|---|---:|
| VERIFIED | 6342 |
| UNVERIFIED | 15494 |
| 합계 | 21836 |

전체 Evidence의 출처 참조가 가능하더라도
모든 Evidence가 VERIFIED인 것은 아니다.

## 10. 상태 및 경로 일관성 평가

| 검증 항목 | 결과 |
|---|---:|
| Edge Status Invariants | 21365/21365 |
| Path Status Aggregation | 54/54 |
| Finding Status Aggregation | 42/42 |
| Graph-Path Evidence Match | 234/234 |
| Failed Checks | 0 |

전체 42개 Finding 중 18개 Finding에서 경로가
생성되었으며, 24개 Finding에서는 경로가 생성되지 않았다.

18개 Finding의 Best Path 및 Alternative Paths를
포함한 전체 54개 경로의 Evidence Status는
POSSIBLE이었다.

CONFIRMED 경로는 관측되지 않았다.

## 11. Ground Truth 기반 도달성 평가

### 11.1 판정 행렬

B2와 B3의 판정 결과는 동일하였다.

| GT / Prediction | REACHABLE | NOT_REACHABLE | UNKNOWN |
|---|---:|---:|---:|
| REACHABLE | 18 | 0 | 12 |
| NOT_REACHABLE | 0 | 6 | 0 |
| UNKNOWN | 0 | 0 | 6 |

### 11.2 평가 지표

| 지표 | B2 | B3 |
|---|---:|---:|
| Precision | 100% | 100% |
| Recall including positive abstention | 60% | 60% |
| F1-score including positive abstention | 75% | 75% |
| Selective Accuracy | 100% | 100% |
| Decision Coverage | 66.67% | 66.67% |
| Unknown Rate | 42.86% | 42.86% |

Precision = 18/18

Recall = 18/30

F1-score = 75%

Selective Accuracy = 24/24

Decision Coverage = 24/36

Unknown Rate = 18/42

GT가 REACHABLE인 Finding 중 12개는
런타임 그래프 근거 부족으로 UNKNOWN 판정되었다.

UNKNOWN GT는 이진 분류 평가에서 제외하였다.

### 11.3 CONFIRMED 도달성 평가

- CONFIRMED Reachable Finding Coverage: 0/18
- CONFIRMED Precision: N/A

CONFIRMED Finding이 존재하지 않으므로
CONFIRMED Precision을 계산할 수 없다.

## 12. 수정 전후 비교

| 평가 항목 | First Fix | Final |
|---|---:|---:|
| Total Edges | 21365 | 21365 |
| Evidence Edges | 21347 | 21365 |
| Missing Evidence Edges | 18 | 0 |
| Evidence Completeness | 99.9158% | 100% |
| Evidence Records | 21800 | 21836 |
| VERIFIED Records | 6306 | 6342 |
| UNVERIFIED Records | 15494 | 15494 |
| CONFIRMED Edges | 5906 | 5924 |
| POSSIBLE Edges | 15441 | 15441 |
| UNRESOLVED Edges | 18 | 0 |

1차 수정본의 전체 평가에서 E5 run_04 및 run_05의
Recorded IMU Graph 기반 Edge 18개에 대한
Evidence 누락을 확인하였다.

최종 수정본에서는 원본 IMU Graph와 파생 Runtime
Graph의 관계 정보를 함께 참조하도록 개선되었다.

사후 보충 검증을 통해 기존 누락 Edge 18개와
신규 Evidence Record 36개의 출처 관계 일치를
확인하였다.

- run_04: 9개 Edge
- run_05: 9개 Edge
- 신규 원본 Evidence: 18개
- 신규 파생 Evidence: 18개

기존 분석 결과 및 UNVERIFIED Record 수는
수정 전후 동일하게 유지되었다.

## 13. 평가 한계

1. Evidence 기록률 100%는 전체 관계의 의미적
   정확성 100%를 의미하지 않는다.

2. VERIFIED Evidence의 원본 관계 일치는
   실제 공격 가능성이나 인과관계 검증과 구분된다.

3. 전체 Evidence 중 15494개는 UNVERIFIED이다.

4. 전체 54개 경로는 POSSIBLE 상태이며,
   CONFIRMED 경로는 관측되지 않았다.

5. E2 및 E3는 런타임 그래프 근거 부족으로
   12개 양성 Finding이 미판정되었다.

6. E5의 비도달성 GT는 변조된 영역에 한정된다.

7. E5 run_04와 run_05의 원본 IMU Graph는
   동일한 SHA256을 가지므로 독립적인 런타임
   캡처 두 건으로 해석하지 않는다.

8. Consumer 및 Region Mapping은 공급된 입력이다.
   완전 자동화된 관계 발견 성능을 평가한 것이 아니다.

9. 반복 Run과 동일 변조에서 발생한 복수 Finding은
   독립적인 통계 표본으로 해석하지 않는다.

10. BOTH Observation Status에 대한 실제 사례는
    본 평가 데이터에서 관측되지 않았다.

11. CLI 실행 시간은 순수 Graph Build Time이 아니다.

12. 누락 Edge 18개에 대한 개별 검증은
    평가 스크립트 Freeze 이후의 사후 보충 검증이다.

13. 본 평가 범위는 B2와 B3 비교이며,
    B1 및 Ablation 전체 평가와 구분된다.

14. GT 검토와 공급된 Mapping은 일부 원본 자료를
    공유하므로 완전히 독립적인 End-to-End 발견
    성능 검증으로 해석하지 않는다.

## 14. 재현성 및 결과 보존

| 보존 항목 | 검증 결과 |
|---|---:|
| GT Freeze | 31/31 PASS |
| Final Input Freeze | 153/153 PASS |
| Evaluation Freeze | 10/10 PASS |
| Previous Batch | 280/280 PASS |
| Final Batch | 279/279 PASS |

### 주요 산출물

- docs/gt_freeze_manifest.json
- docs/input_freeze_manifest_v2.json
- docs/model_versions_final.txt
- docs/final_evaluation_scripts_sha256.txt
- docs/final_week8_v1_sha256.txt
- docs/final_week8_v2_sha256.txt
- results/model_comparison/final_week8_v2/final_metrics.csv
- results/model_comparison/final_week8_v2/final_metrics.json
- results/model_comparison/final_week8_v2/graph_comparison.csv
- results/model_comparison/final_week8_v2/finding_comparison.csv
- results/model_comparison/final_week8_v2/full_locator_audit.csv
- results/model_comparison/final_week8_v2/repaired_edge_audit.csv

## 15. 결론

총 33개 Run 및 42개 Finding을 대상으로 CRG v3
최종 수정본의 독립 평가를 수행하였다.

기존 CRG의 그래프 구조, 제어 도달성 판정,
영향도 점수 및 경로 분석 결과가 모두 보존되었다.

전체 21365개 Edge의 Evidence 기록률 100%,
21836개 Evidence Record의 출처 추적 성공률 100%,
6342개 VERIFIED Evidence Record의 원본 관계
일치율 100%를 확인하였다.

CRG v3의 주요 기여는 기존 도달성 판정 정확도의
향상이 아니라 기존 분석 결과를 보존하면서
Evidence 기반 추적성 및 불확실성 표현을 확장한
것으로 평가한다.

최종 독립 검증 결과: PASS
