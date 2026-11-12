# Week 6 PyTorch GNN 최종 평가

## 1. 실험 목적
CRG 그래프의 Finding Node를 대상으로 `/cmd_vel`까지의 구조적 도달성을 분류하기 위해 PyTorch 기반 Edge-aware GNN을 구현하고 비교 평가하였다.

## 2. 실험 구성
- 입력 데이터: CRG 그래프 15개
- 전체 노드: 1,035개
- 전체 엣지: 1,746개
- Node Feature: 15차원
- Edge Feature: 16차원
- 라벨이 있는 그래프: 9개
- Finding Node: 18개
- Positive: 12개
- Negative: 6개
- 평가 대상: 구조적 `/cmd_vel` 도달성

## 3. 모델 비교 결과

| 모델 | Accuracy | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| Edge-aware GNN | 0.5556 | 0.4444 | 0.6667 | 0.5333 |
| Logistic Regression | 0.3333 | 0.0000 | 0.0000 | 0.0000 |
| MLP | 0.6667 | 0.6667 | 1.0000 | 0.8000 |

GNN은 Fold별 예측이 일관되지 않았다. 첫 번째 Fold에서는 모든 샘플을 Negative로 예측했고, 나머지 Fold에서는 모든 샘플을 Positive로 예측했다.

따라서 현재 결과는 GNN의 성능 우수성을 입증하지 못한다.

## 4. 평가 한계
현재 데이터 분할은 그래프 실행 단위이다. 동일 시나리오의 반복 실행이 서로 다른 Fold에 포함될 수 있으므로 미관측 시나리오에 대한 일반화 성능을 입증하지 못한다.

또한 라벨이 있는 시나리오는 E2/E3 Positive, E5 Negative에 편중되어 있다. 시나리오 단위 교차 검증을 위한 독립적인 데이터 확보가 필요하다.

## 5. 데이터 누수 방지
학습 입력에서 다음 결과 관련 필드는 제외 대상으로 관리한다.

- impact_status
- impact_score
- risk_band
- best_path
- experiment_id
- run_id

## 6. 최종 판단
**구현 및 탐색적 비교 완료 / 성능 검증 NO-GO**

현재 결과는 초기 GNN 구현 가능성을 확인한 탐색적 PoC로만 활용한다. 추가 시나리오 확보와 독립 평가 이후 성능을 다시 판단한다.

## 7. 후속 작업
1. 독립적인 ROS2 시나리오 및 라벨 확보
2. 시나리오 단위 데이터 분할
3. 클래스 불균형 및 데이터 중복 검토
4. 동일 조건에서 GNN, LR, MLP 재평가
5. Fold별 예측 및 혼동 행렬 검토

## 8. 재현 파일
- 학습 코드: gnn_poc/train_gnn_torch.py
- 평가 결과: gnn_poc/results/torch_gnn_comparison.json
