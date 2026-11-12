# 6주차 통합 및 7주차 인계
작성: 민서
기준일: 2026-11-12

## 완료된 통합 항목
- E1~E5 통합 결과 및 GT 요약
- 은아의 SCTS 가중치·임계값·대안 수식 검증 결과 반영
- 재희·세연 GT 15건 일치 결과 반영
- E5 최신 Stage 5 기반 SCTS 재산출 결과 반영
- GNN PoC의 현재 한계 및 Go/No-Go 판단 기록
- LLM 입출력 JSON 규격 초안 작성

## 7주차 인계 항목
1. 재희: CRG 그래프 및 구조적 특징 정의, Ablation 근거 전달
2. 은아: GT 독립성, 학습/평가 데이터 분할 검토
3. 세연: 누락 런타임 증거와 데모 재현성 보완
4. 민서: GNN PoC 개선, CRG/MLP 비교, LLM 설명 기능 연결

## 아직 완료로 표시하지 않을 항목
- E6 실제 파이프라인 실행 검증
- CRG Ablation 최종 수치의 원본 증거 대조
- GNN 유효 학습 및 일반화 성능 검증
- LLM 실제 API 연결 테스트

## 인계 원칙
실험 결과, 분석 해석, 후속 가설을 구분한다.
미실행 항목은 완료로 표시하지 않는다.
반복 실행을 독립적인 시나리오 수로 과장하지 않는다.


## 2026-11-12 원본 근거 재검증 정정

상세 근거와 표는 `WEEK6_EVIDENCE_RECONCILIATION.md`를 기준으로 한다.

- SCTS 원본 9개 기록: complete 8건, partial 1건. 통합 15회 집계에서는 NOT_AVAILABLE 6건이 별도로 기록되어 있다.
- E5 run_02는 partial이며, run_04와 run_05만 complete SCTS 0.608이다.
- E2/E3 SCTS는 각각 0.03176으로 동일하므로 런타임 제어 영향의 차이를 구분하지 못한다.
- CRG 패치 후 Ablation은 Consumer Binding 제거 시 E2/E3 12건, SDF Region Binding 및 Scoped Completeness 제거 시 E5 각각 6건의 GRAPH_EVIDENCE_MISSING 결과를 보였으며 원본 판정은 PASS다.
- E6 Stage 3/4는 최소 메타데이터로 실행되어 PASS였으나 Finding 0건이다. 실제 XZ 백도어 탐지 성공이 아니다.
- Euna 독립 SCTS 검토는 통합 요약 기준 PENDING이다.
- GNN은 탐색적 PoC이며 분류 성능 주장은 NO-GO다.


## 최종 통합 테스트 및 마감 상태

- 실행 명령: `python3 -m pytest -q`
- 테스트 결과: 186 passed
- 실패: 0
- 실행 시간: 6.86초
- 확인일: 2026-11-12

### 잔여 확인 사항
- Euna 독립 SCTS 검토: PENDING
- E6 실제 악성 바이너리 탐지 검증: 미수행
- GNN 성능 검증: NO-GO, 탐색적 PoC만 완료

기존 테스트 결과는 통합 코드의 회귀 테스트 통과를 의미하며,
위 잔여 항목의 완료를 의미하지 않는다.
