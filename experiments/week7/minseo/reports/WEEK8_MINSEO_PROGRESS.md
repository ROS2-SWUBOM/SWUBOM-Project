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
