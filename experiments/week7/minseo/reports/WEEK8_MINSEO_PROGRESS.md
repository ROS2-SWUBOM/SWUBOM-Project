# Week8 Minseo Progress Report

## 1. 진행 요약

이번 주차에는 기존 분석 결과 정리, E7 Ablation 결과 확인,
Stage 5 및 SCTS 관련 테스트 결과 취합, LLM 설명 생성 실험 보완,
제출 문서 및 결과 파일 정리를 진행했다.

## 2. E7 Ablation 분석

A1-A4 조건을 비교해 소비자(consumer) 존재 여부에 따른
runtime graph 및 영향 도달성 결과를 확인했다.

- run_01 및 A1: consumer가 없는 조건에서 `graph_evidence_missing` 확인
- run_01_with_consumer 및 A2/A3/A4: `hash_mismatch`와
  `modified_known_package`의 critical interface reachability 확인
- hash_mismatch: `impact_score 0.722`, `/cmd_vel` 도달성
- modified_known_package: `impact_score 0.9604`, `/cmd_vel` 도달성

위 결과는 해당 E7 실험 조건에 대한 관측이며, 모든 환경에 대한
일반화된 결론으로 확대하지 않는다.

## 3. Baseline 및 CRG 비교 자료

- Dependency Baseline과 기존 CRG v2 결과를 비교하는 자료를 정리했다.
- 비교 범위와 결과 해석을 구분해 문서화했다.
- 최종 B1-B3 비교 및 CRG v3 결과 통합은 추가 확인이 필요하다.

## 4. Stage 5 및 SCTS 관련 검증

- Stage 5 및 SCTS 관련 테스트 실행 결과로 49회, 16회, 15회가
  각각 보고되었으며, 합계 80회 실행 결과를 취합했다.
- 이 수치는 보고된 실행 횟수의 합이며, 고유 테스트 80개라는 의미는 아니다.
- SCTS PDF 보고서 생성 경로와 Behavior Trust 0.4,
  Impact Trust 0.6 가중치 적용 내용을 확인했다.
- `services/pipeline.py`에서 직접 SCTS 계산을 수행하는 구현은
  확인되지 않아 실제 계산 경로와 보고서 생성 경로를 구분해 기록했다.

## 5. LLM 설명 생성 실험

### 5.1 추론 결과 확보

- E1-E5 준비 입력: 15개
- 생성 결과 JSON: 15개
- E2/E3 추가 확보 결과: 6개
- E2/E3 JSON 필수 키 및 자료형 검증: 6/6 PASS
- 전체 수동 품질 평가: 15건
- 총점: 125/150
- 평균: 8.33/10

E1/E4/E5와 E2/E3는 출력 JSON 스키마가 다르므로
각 형식에 맞춰 별도로 확인했다.

### 5.2 Evidence 대조

E2/E3 출력의 Evidence 48개를 준비 입력과 대조했다.

- 정확히 일치한 경로 및 값: 40개
- 누락 또는 잘못된 필드 경로: 8개
- 값 불일치: 0개

주요 문제:
- E2run02: 분석 모드 필드 경로 오타 1건
- E2run03: `SCTS.coverage.total_findings` 경로 오류 1건
- E3run02: package 배열 인덱스 누락 등 경로 오류 5건
- E3run03: 분석 모드 필드 경로 오타 1건

E3run02에서는 두 번째 finding의 대안 경로가 첫 번째 finding의
경로 참조를 재사용하는 문제도 확인했다. 따라서 Evidence 값 자체의
불일치와 경로 추적 오류를 구분해 관리해야 한다.

### 5.3 입력 최적화 관측

E2run01 단일 사례에서 Prepared, Dedup, Compact 입력을 비교했다.

| Variant | Input tokens | Wall time |
|---|---:|---:|
| Prepared | 9,905 | 274.47 s |
| Dedup | 6,255 | 172.11 s |
| Compact | 5,085 | 132.42 s |

Dedup과 Compact는 Prepared보다 입력 토큰 및 실행 시간이 낮게
관측되었다. 단일 사례 비교이므로 일반적인 성능 개선으로 단정하지 않는다.

## 6. CRG v3 독립 검증 결과 공유 및 이슈 정리

은아의 독립 검증 결과를 전달받아 확인했다.

- 회귀 테스트: 49/49 PASS
- Graph Node 및 기존 Edge 보존: 33/33
- Impact Status/Score/Best Path/Alternative Paths 보존: 42/42
- Evidence completeness: 21,347/21,365 (99.92%)
- Pilot Locator Resolution: 1,298/1,298
- Pilot Runtime Relation Consistency: 417/417
- Pilot Graph-Path Evidence Consistency: 26/26
- Pilot Path Status Consistency: 6/6

추가 확인이 필요한 사항:
- 누락 Evidence 18건은 Week5 E5 run_04/run_05에 집중되어 있다.
- 누락 관계 유형은 `node_publishes_topic`,
  `node_subscribes_topic`, `topic_subscribed_by_node`이다.
- 관측 source인 `week5_recorded_imu_graph`가
  `_is_observed_runtime_source()` 판정에 포함되지 않은 문제가 보고되었다.
- 원본 graph와 handoff manifest hash는 일치했지만,
  두 run의 graph hash가 동일해 독립 캡처 여부는 확인되지 않았다.
- Evidence 보완 후 기존 Graph 및 Impact 결과 보존 여부를 재검증해야 한다.

위 내용은 독립 검증 결과를 전달받아 정리한 것이며,
수정 및 재검증 완료를 의미하지 않는다.

## 7. 현재 남은 작업

1. E2/E3 Evidence 필드 경로 및 E3run02 대안 경로 참조 수정·재검증
2. E5 기존 평가의 직접 Evidence 대조 및 잠정 점수 재검토
3. CRG v3 Evidence 누락 18건 원인 및 수정 결과 확인
4. B1-B3 최종 비교 자료 통합
5. 제출 파일과 Git 변경 사항 검토 및 커밋/푸시
6. 최종 발표 자료와 제출 체크리스트 정리

## 8. 결과 해석 시 주의사항

- LLM 수동 점수는 모델 정확도나 취약점 탐지 성능 지표가 아니다.
- 구조적 도달성은 실제 공격 성공을 증명하지 않는다.
- 테스트 실행 횟수 합계는 고유 테스트 케이스 수와 구분한다.
- 단일 입력 최적화 비교 결과를 일반화하지 않는다.
- 독립 검증에서 확인된 수정 필요 사항은 실제 수정 및 재검증 전까지
  완료된 작업으로 표시하지 않는다.


## 9. E5 Evidence 복원 및 독립 재검증 (2026-11-26)

### E5 run_04 / run_05 재실행
- 재희 CRG v3 수정본을 반영한 Stage 5 재실행 완료.
- 입력 Stage 2, Stage 4, Runtime graph 해시 검증 통과.
- 두 실행 모두 기존 그래프 Node 13개와 Edge 16개 보존.
- 기존 누락 관계: run_04 9개, run_05 9개. 총 18개 복원 확인.
- 복원된 관계는 `node_publishes_topic`, `node_subscribes_topic`, `topic_subscribed_by_node` 각 3개씩.
- 두 실행 모두 Runtime Evidence 연결 관계 9개가 `CONFIRMED`, `RUNTIME_ONLY`로 판정됨.
- Stage 5 실행 중 `nav2_bringup`의 권장 `rosdep` 필드 누락 경고 1건이 있었으나 결과 파일 생성은 정상 완료.

### 검증 제한사항
- run_04와 run_05의 IMU 원본 그래프 SHA-256이 동일함. 따라서 두 실행의 독립적인 원본 캡처 여부는 입증되지 않음.
- Evidence 복원은 기록된 그래프와 입력 파일의 무결성 및 관계 연결을 기준으로 확인함.
- 서로 다른 시점의 독립적인 실측 결과라고 확대 해석하지 않음.

## 10. Baseline 및 Ablation 결과 통합

### Dependency Baseline vs CRG
- 총 18건: E2 6건, E3 6건, E5 6건.
- Dependency Baseline은 18건 모두 `ASSOCIATED_WITH_CONTROL_PACKAGE`로 분류.
- CRG는 `critical_interface_reachable` 12건, `verified_not_reachable` 6건으로 구분.
- CRG 상태 및 점수는 archived 결과와 각각 18/18 일치.
- Dependency Baseline은 인과적 도달성을 주장하지 않는 비교 기준임.

### CRG Ablation
- 총 24건: Consumer Binding 제거 12건, SDF Region Binding 제거 6건, Scoped Completeness 제거 6건.
- Full CRG의 판정 24건은 Ablation 적용 후 모두 `graph_evidence_missing`으로 변경.
- Consumer Binding 및 SDF Region Binding은 도달 가능 판정 사례에서, Scoped Completeness는 비도달 판정 사례에서 근거 기반 판정 유지에 기여함.
- Ablation 결과는 구성요소 제거 시 근거 부족 상태로 전환됨을 보여주며, 각 요소의 독립적인 인과 효과로 과장하지 않음.

### 해석상 제한
- Baseline/Ablation은 현재 확보된 CSV 18건 및 24건 기준.
- B1/B2/B3라는 명칭별 정의는 현재 확인된 자료에서 찾지 못했으므로 임의로 대응시키지 않음.

## 11. CRG v3 최종 독립 평가 결과 반영 (2026-11-26)

### 11.1 평가 환경 및 실행 결과
- 평가 보고서: `experiments/week8/euna/docs/crg_v3_final_evaluation_report.md`
- 평가 대상: B2(Pre-v3 CRG), B3(CRG v3 Final)
- B3 최종 코드: `4974eae`
- 독립 회귀 테스트: 55/55 PASS
- B2 실행: 33/33 PASS
- B3 실행: 33/33 PASS
- 전체 실행: 66/66 PASS

### 11.2 기존 분석 결과 및 Evidence 보존
| 평가 항목 | 결과 |
|---|---:|
| Node 보존 | 33/33 (100%) |
| 기존 Edge 보존 | 33/33 (100%) |
| Finding 상태 보존 | 42/42 (100%) |
| Finding 점수 보존 | 42/42 (100%) |
| Edge Evidence 완전성 | 21,365/21,365 (100%) |
| Locator 상태 | 21,836/21,836 (100%) |
| Verified Relation Source Match | 6,342/6,342 (100%) |
| Runtime Relation Match | 6,294/6,294 (100%) |
| Stage4 Relation Match | 48/48 (100%) |
| Best Path Evidence 완전성 | 54/54 (100%) |
| Graph-Path Evidence Match | 234/234 (100%) |

### 11.3 Ground Truth 기반 도달성 평가
| 지표 | B2 | B3 |
|---|---:|---:|
| Precision | 100% | 100% |
| Recall (positive abstention 포함) | 60% | 60% |
| F1-score | 75% | 75% |
| Selective Accuracy | 100% | 100% |
| Decision Coverage | 66.67% | 66.67% |

- B2와 B3의 도달성 판정 성능은 동일하게 측정되었다.
- 따라서 CRG v3의 기여를 도달성 정확도 향상으로 해석하지 않는다.
- 주요 기여는 기존 분석 결과 보존, Evidence 추적성 및 판정 근거의 일관성 확보에 있다.
- CONFIRMED 도달성 Finding은 0/18이다. 모든 경로가 POSSIBLE로 평가되었으므로 실제 도달성이 확정되었다고 주장하지 않는다.

### 11.4 민서 담당 통합 및 검증 사항
- Stage5 결과 `stage5_impact.json`이 Stage 4.5 SCTS 실행 시 `--impact` 인자로 전달되는 것을 확인하였다.
- 실제 SCTS 집계는 provenance 0.25, integrity 0.25, runtime_surface 0.20, behavior_evidence 0.15, dependency_completeness 0.10, impact_exposure 0.05의 가중치를 사용한다.
- 위 가중치 합계는 1.0이다.
- E7 run_01_with_consumer에서 Stage 4.5 SCTS 실제 집계를 실행하고 결과 파일을 생성하였다.
- Stage2 입력은 Stage5 input_provenance의 stage2_sha256과 SHA256이 일치하는 원본을 사용하였다.
- 대상 패키지 nav2_bringup의 통합 SCTS 점수는 0.4520이다.
- 세부 점수: provenance 0.0000, integrity 0.0000, runtime_surface 1.0000, behavior_evidence 1.0000, dependency_completeness 1.0000, impact_exposure 0.0396.
- 가중치: 0.25, 0.25, 0.20, 0.15, 0.10, 0.05이며 가중 합산 결과는 0.45198로, 표시 점수 0.4520과 일치한다.
- 결과 파일: experiments/week7/minseo/crg_v3_integration/E7/run_01_with_consumer/scts_report.json
- 이 결과는 E7 단일 실행의 패키지 점수이며, 전체 시나리오 평균이나 CRG v3 전체 성능으로 일반화하지 않는다.

### 11.5 평가 범위 및 해석상 주의
- 이번 독립 평가의 최종 비교 대상은 B2와 B3이다. 기존 Dependency Baseline 및 CRG v2 Ablation 자료를 B1 또는 CRG v3 Ablation 결과로 간주하지 않는다.
- Evidence 완전성 100%는 Evidence가 평가 대상 관계에 연결되었다는 의미이며, 도달성 판정의 정확도가 100%라는 의미는 아니다.
- LLM 설명 품질 점수와 CRG 도달성 평가지표는 서로 다른 평가 항목이므로 별도로 보고한다.
