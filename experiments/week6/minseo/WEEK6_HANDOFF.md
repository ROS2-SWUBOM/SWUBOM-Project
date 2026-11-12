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


## PyTorch GNN 후속 실험 결과

기존 NumPy 기반 탐색적 PoC 이후 PyTorch 기반 Edge-aware GNN을 추가 구현하고 Logistic Regression 및 MLP와 비교하였다.

- GNN Accuracy: 0.5556
- GNN F1: 0.5333
- Logistic Regression F1: 0.0000
- MLP F1: 0.8000

현재 GNN은 Fold별 예측 편향이 확인되었으며, 그래프 실행 단위 분할로 인해 시나리오 일반화 성능을 입증하지 못한다. 따라서 성능 검증은 NO-GO로 판단하고 독립적인 시나리오 데이터 확보 후 재평가한다.

상세 평가: `experiments/week6/minseo/GNN_WEEK6_FINAL_ASSESSMENT.md`

## 2026-11-12 추가 통합 결과

### 1. PyTorch GNN 실험
- CPU PyTorch 기반 Edge-aware message passing GNN을 구현하고 Logistic Regression, MLP와 비교했다.
- 라벨이 있는 그래프 9개, finding node 18개(양성 12개, 음성 6개)를 사용했다.
- 전체 그래프 15개는 노드 1,035개, 엣지 1,746개로 구성된다.
- GNN 평균 성능: Accuracy 0.5556, Precision 0.4444, Recall 0.6667, F1 0.5333.
- 비교 모델 MLP의 평균 F1은 0.8로 GNN보다 높았다.
- 현재 데이터만으로 일반화 성능을 입증하기 어려우므로 GNN은 실험적 PoC로 유지하고 성능 검증은 NO-GO로 판단한다.
- 학습 시 impact_status, impact_score, risk_band, best_path, experiment_id, run_id 등 결과 누수 가능 필드는 제외해야 한다.

### 2. LLM 입력 및 프롬프트 배치 준비
- E1~E5의 15개 실행 입력 JSON을 생성했다.
- 실제 그래프 스키마를 반영해 노드 1,035개, 엣지 1,746개를 재검증했다.
- prepare_llm_batch.py로 15개 실행별 프롬프트를 생성하고 manifest.json에 기록했다.
- 출력 JSON 검증 테스트에서 정상 샘플 PASS, 필수 키 누락 및 자료형 오류 탐지 PASS를 확인했다.
- 프로젝트 기준 모델은 qwen3.5:4b로 유지한다.
- 현재 PC의 메모리 부족으로 Ollama 추론 요청은 HTTP 500으로 실패했다. 프롬프트 준비와 출력 검증은 완료했으나 실제 LLM 설명 생성은 미완료다.

### 3. 다음 작업
- 메모리가 충분한 PC 또는 서버에서 qwen3.5:4b로 15개 프롬프트 추론을 실행한다.
- 생성 결과의 JSON 형식과 근거 일치 여부를 검증한다.
- GNN은 라벨 추가 확보 전까지 검증된 탐지 성능으로 발표하지 않는다.

