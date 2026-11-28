# SWUBOM CRG — E5 Evidence 복원 및 CRG v2 Baseline / Ablation 결과

## E5 Evidence 복원
- run_04와 run_05에서 누락 관계 각각 9개, 총 18개 복원
- 기존 Node 13개 및 Edge 16개를 각 실행에서 모두 보존
- 복원 관계 3종 모두 Runtime Evidence로 확인
- 9개 관계/실행 모두 CONFIRMED · RUNTIME_ONLY

## Dependency Baseline 비교 (CRG v2 자료)
- 18건(E2 6, E3 6, E5 6)
- Dependency Baseline: 18건 모두 ASSOCIATED_WITH_CONTROL_PACKAGE
- CRG: critical_interface_reachable 12건, verified_not_reachable 6건
- CRG 기존 기록 상태·점수 일치: 각각 18/18

## Ablation (CRG v2 자료)
- 24건 모두 구성요소 제거 후 graph_evidence_missing
- Consumer Binding 제거: 12건
- SDF Region Binding 제거: 6건
- Scoped Completeness 제거: 6건

## 결론
해당 CRG v2 비교 자료에서는 단순 의존성 연관 결과와 CRG 판정이 구분되며,
Evidence 연결에 필요한 구성요소를 제거하면 판정이 graph_evidence_missing으로 낮아졌다.

## 제한사항
- E5 run_04/run_05의 IMU 원본 그래프 해시가 동일하여 독립 캡처 여부는 입증되지 않음.
- Ablation 결과는 구성요소 제거에 따른 판정 변화를 보여주며 독립적인 인과 효과를 단정하지 않음.
- B1/B2/B3 명칭별 정의는 확인되지 않아 임의 대응하지 않음.


## Stage 4.5 SCTS 실제 집계 — E7 run_01_with_consumer
- Stage2 원본은 Stage5 입력 provenance의 SHA256과 일치하는 파일을 사용하였다.
- 대상 패키지: nav2_bringup
- 통합 SCTS 점수: 0.4520 (가중 합산 원값 0.45198)
- 세부 점수: provenance 0.0000, integrity 0.0000, runtime_surface 1.0000, behavior_evidence 1.0000, dependency_completeness 1.0000, impact_exposure 0.0396.
- 가중치: provenance 0.25, integrity 0.25, runtime_surface 0.20, behavior_evidence 0.15, dependency_completeness 0.10, impact_exposure 0.05.
- 결과 파일: experiments/week7/minseo/crg_v3_integration/E7/run_01_with_consumer/scts_report.json
- 본 점수는 E7 단일 실행의 결과이며 전체 시나리오 성능으로 일반화하지 않는다.
