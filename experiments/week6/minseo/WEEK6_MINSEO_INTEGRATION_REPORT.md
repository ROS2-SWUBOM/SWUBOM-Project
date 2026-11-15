# SWUBOM 6주차 통합 결과 보고서
- 담당: 민서
- 기준일: 2026-11-12
- 범위: E1~E5 통합, SCTS 검증 결과 반영, GNN PoC, LLM 입출력 설계

## 1. 전체 실험 결과

| 실험 | 시나리오 | Finding | 독립 GT | CRG 결과 | 런타임 영향 |
|---|---|---:|---|---|---|
| E1 | 정상 기준선 | 0 | SAFE_BASELINE | N/A | 기준선 |
| E2 | 주석 변경 | 6 | TAMPERED_NO_EFFECT | REACHABLE 6/6 | UNCHANGED |
| E3 | 제어 기능 변경 | 6 | TAMPERED_CONTROL_EFFECT | REACHABLE 6/6 | CHANGED |
| E4 | 원본 복원 | 0 | RESTORED | N/A | 기준선 복원 |
| E5 | 비제어 경로 변경 | 6 | TAMPERED_NONCONTROL | verified_not_reachable 6/6 | 제어 속도 변화 없음 |

E1~E5는 시나리오별 유효 실행 3회, 총 15회 기준이다.
E5 유효 실행은 run_02, run_04, run_05이다.

## 2. 독립 Ground Truth 검증

재희와 세연이 동일한 15개 실행을 독립 검토하였다.

- 전체 비교: 15회
- 라벨 일치: 15회
- 불일치: 0회
- 단순 일치율: 100%
- Cohen's Kappa: 1.000
- 최종 라벨: E3 3건 Positive, 나머지 12건 Negative

이 수치는 검토자 간 라벨링 일치도를 의미한다.
SCTS 또는 GNN의 탐지 정확도가 100%라는 뜻은 아니다.
세연은 실험 수행 당사자이며 두 검토자가 동일한 런타임 증거를 참고했다는 한계가 있다.

## 3. SCTS 검증 결과

기존 수식:

SCTS = 0.4 * Behavior Trust + 0.6 * Impact Trust

| 시나리오 | Behavior Trust | Impact Trust | 기존 SCTS | 상태 |
|---|---:|---:|---:|---|
| E1 | 1.00 | 미산출 | 1.000* | partial/no_findings |
| E2 | 0.02 | 0.0396 | 0.03176 | complete |
| E3 | 0.02 | 0.0396 | 0.03176 | complete |
| E4 | 1.00 | 미산출 | 1.000* | partial/no_findings |
| E5 | 0.02 | 1.0000 | 0.60800 | complete |

*E1/E4의 1.0은 finding이 없는 partial 상태의 표시값이며 완전한 신뢰도 평가로 해석하지 않는다.*

### 런타임 비교

| 시나리오 | /cmd_vel 선속도 p95 | 평균 이동 거리 | 런타임 영향 |
|---|---:|---:|---:|
| E1 | 0.260 m/s | 14.303 m | 0.00 |
| E2 | 0.260 m/s | 14.168 m | 0.00 |
| E3 | 0.078 m/s | 5.448 m | 0.70 |
| E4 | 0.260 m/s | 13.797 m | 0.00 |
| E5 | 0.260 m/s | 13.757 m | 0.00 |

E3는 E1 대비 선속도 p95가 70.0%, 평균 이동 거리가 약 61.9% 감소했다.

### 가중치 및 대안 수식

가중치 민감도 데이터는 99행이다.
E2 run_01의 기존 가중합 점수는 Behavior 가중치 0.0~1.0에서 0.03960~0.02000으로 변화했다.
이 결과만으로 0.4:0.6이 최적이라고 입증할 수 없다.

비교한 수식:
1. 기존 가중합: 0.4B + 0.6I
2. 산술평균: (B + I) / 2
3. 기하평균: sqrt(B * I)
4. 최솟값: min(B, I)

E2와 E3는 B=0.02, I=0.0396으로 같기 때문에 네 수식 모두 두 시나리오를 구분하지 못했다.
E5는 기존 가중합 0.60800, 기하평균 0.14142로 달라졌다.
점수 변화만으로 기하평균이 더 정확하다고 결론 내리지 않는다.

런타임 영향 임계값 0.1~0.7의 탐색 분석에서는 E3가 분류되었고, 0.8에서는 E3를 놓쳤다.
이는 5개 시나리오 수준의 탐색 결과이며, 독립적인 공격 탐지 성능으로 주장하지 않는다.
런타임 영향 임계값과 기존 SCTS 신뢰도 임계값 0.8은 서로 다른 개념이다.

### E5 점수 출처 검증

E5 run_02, run_04, run_05는 최신 CRG 자료로 재산출한 결과가 모두 다음과 같다.

- Behavior Trust: 0.02
- Impact Trust: 1.0
- SCTS: 0.608
- analysis_status: complete
- coverage: known
- CRG: verified_not_reachable

과거 run_02는 런타임 증거 부족으로 partial이었다.
최신 결과의 verified_not_reachable은 지정된 관측 범위에서의 비도달 판정이며 모든 가능한 경로가 없다는 뜻은 아니다.

## 4. SCTS 통합 결론

6주차 SCTS 핵심 검증은 완료된 것으로 기록한다.
현재 확인된 핵심 한계는 가중치보다 입력 지표의 구분력이다.

E2와 E3는 동일한 B/I를 가지지만 런타임 제어 영향은 다르다.
따라서 공급망 신뢰도와 제어 영향을 분리하여 출력하고, runtime_effect는 CHANGED / UNCHANGED / UNKNOWN으로 별도 제공하는 방향을 제안한다.

CRG impact_score와 SCTS Impact Trust는 의미와 방향이 다를 수 있으므로 직접 대입하지 않는다.
새로운 통합 수식은 후속 실험으로 남기며 검증 완료된 공식처럼 기술하지 않는다.

## 5. E6 XZ Utils 사례

E6는 XZ Utils CVE-2024-3094 공개 공급망 침해 사례를 분석 대상으로 한다.
E6는 E1~E5의 통제 실험과 구분되는 공개 사례 분석이다.

분석 시 구분할 사항:
- 악성 코드 및 빌드 과정의 공급망 침해 사실
- 패키지·버전·출처·무결성 정보로 확인 가능한 항목
- ROS2 런타임 그래프와 제어 도달성으로 확인 가능한 항목
- 공개 자료만으로 재현하거나 검증할 수 없는 항목

실제 공격 코드를 실행하지 않는다.
XZ Utils 사례를 SWUBOM에서 실제로 탐지했다고 주장하지 않는다.
E6 파이프라인 실행 여부는 별도 실행 로그가 확보되기 전까지 미검증으로 둔다.

## 6. 통합 연구 결론

SWUBOM은 무결성 변조, 구조적 제어 도달성, 실제 런타임 제어 변화를 구분하는 방향으로 검증되었다.

E2는 변조와 구조적 도달성이 확인되었으나 런타임 제어 변화는 관측되지 않았다.
E3는 구조적 도달성과 실제 제어 출력 변화가 함께 확인되었다.
E5는 변조가 탐지되었지만 지정된 분석 범위에서 critical interface 비도달로 확인되었다.

이 결과는 공급망 위험과 제어 영향을 별도 축으로 제공해야 할 필요성을 뒷받침한다.
단, 현재 실험 규모와 범위를 넘어 일반적인 공격 탐지 성능으로 확대 해석하지 않는다.

## 7. 미확정 및 후속 확인

- CRG Ablation 최종 결과표 및 실행 근거 연결
- E6 실제 파이프라인 실행 여부와 산출물 확인
- 6주차 통합 코드의 실제 실행 테스트
- GNN 추가 독립 시나리오 및 라벨 확보
- LLM 설명 기능의 실제 API 연결 및 출력 검증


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

