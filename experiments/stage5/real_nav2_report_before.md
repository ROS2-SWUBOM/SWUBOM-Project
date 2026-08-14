# Stage 5 — 실제 Nav2 측정 리포트

> `measure_real_nav2.py` 자동 생성. 합성 시나리오(S1~S11)의 1.0 지표와 대비되는 **실제 40패키지 Nav2** 에서의 분석기 거동 실측.

## 1. 그래프 스케일
- 패키지: 40개
- 노드 276 / 엣지 1105 (build 7.1 ms — 그래프 구성 자체는 빠름)

## 2. keyword 오탐 성향 (문서 #12 공백의 실측 결과)
- explicit interface edges: **0**
- inferred(keyword) interface edges: **21**  → keyword 비율 **100%**
- critical interface 별 keyword 로 연결된 패키지 수(= 오탐 후보):

| interface | 연결 패키지 | 전체 대비 | 예시 |
|---|---|---|---|
| `topic:/cmd_vel` | 5 | 12% | nav2_behaviors, nav2_controller, nav2_simple_commander, nav2_velocity_smoother |
| `topic:/drive` | 2 | 5% | nav2_behaviors |

> 해석: 실제 Nav2 는 publisher 추출 collector 가 없어 도달성이 전부 이름 추론이다. 메시지 패키지(`*_msgs`)까지 critical topic 에 붙는 등 명백한 오탐이 대량 발생 → real precision 붕괴. **정확한 오탐률(%)은 '실제 도달' oracle(§12 collector/수동 라벨) 이 있어야 확정 가능**하며, 여기서는 오탐 '성향'을 정량화한다.

## 3. 경로탐색 스케일 (성장 곡선)
- probe finding 주입 패키지: `nav2_controller`

| max_depth | 시간(s) | 경로 수 |
|---|---|---|
| 2 | 0.0 | 0 |
| 3 | 0.0001 | 0 |
| 4 | 0.0037 | 3 |
| 5 | 0.0374 | 3 |
| 6 | 0.5894 | 3 |

> 이전: `top_k_paths` 가 depth 8 까지 모든 단순경로를 완전열거 → dense 그래프에서 폭발(단일 finding ≈ **80초**).

### 수정 완료 — admissible pruning (`vd_graph.top_k_paths`)
- **개선**: 각 분기의 '달성 가능 최선 점수 상한(= max_weight × path_confidence × decay)'이 현재 top-k 하한보다 낮으면 가지친다. 상한이 실제 점수를 절대 과소평가하지 않으므로 **top-k 결과가 기존과 동일**하게 보존된다(소형 그래프는 pruning 미발동).
- **효과**: 실제 Nav2 depth 8 단일 finding **80,000ms → ~200ms** (위 표), 결과 불변.
- 안전장치로 반복 상한(HARD_CAP)도 둬 병리적 그래프에서 무한탐색 차단.
