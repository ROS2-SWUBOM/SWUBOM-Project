# 정적↔런타임 대조 결과 — `picar_bridge_cmd_vel_estop`

## 주 표 — 시나리오 내 관측 일치율 (strict, 괄호는 lenient)

| 근거 | 정적 엣지 | 범위 내 | 판정 가능 | CONFIRMED | 미관측 | 일치율 |
| --- | --- | --- | --- | --- | --- | --- |
| `static_source_call+cpp` | 4 | 3 | 3 | 3 | 0 | 1.00 |
| **계** | 4 | 3 | 3 | 3 | 0 | 1.00 |

## 보조 표

|  | 건수 |
| --- | --- |
| `basename_fallback`으로만 확정된 엣지 | 0 |
| `RUNTIME_ONLY` (정적 그래프가 다룬 패키지) | 0 |
| (참고) RUNTIME_ONLY — 정적 그래프에 없는 패키지(시뮬레이터 등) | 0 |
| `mapping_unresolved` | 0 |
| `node_not_started` | 0 |
| `out_of_scenario_scope` | 1 |
| (참고) RUNTIME_ONLY 계산에서 제외한 ROS 인프라 endpoint | 0 |
| (참고) 정적 인터페이스 엣지 중 패키지 단위(pkg:) 엣지 | 0 |
| (주의) 인터페이스 엣지인데 출발 노드를 해석 못 해 뺀 것 | 0 |

match_method 분해: `exact` 3

## 병기 (반드시 표와 함께 인용)

```
시나리오: picar_bridge_cmd_vel_estop
node_activation_coverage 1.00 / interface_activation_coverage 1.00 / scenario_coverage 1.00 / assessment partial
observation_window_seconds: 59
unstarted_nodes: []
static_sha256: e191750e5736b7d5b4a974c70bb1f463a270122d9866c4d1b983beaa17377486
runtime_sha256: e344bd22d3ece7d7bd1389f8d68cd47463eb56d8067ddabe183606758d2c2dc7
mapping_sha256: 2b5b7bd8597f0d05ee5edf8a206719f7b4b1256e023bfd488fa47fa7bf4ab8e5
scenario_sha256: ec663efcb730e2994e2efec0ba95a841e2c979cfd6dbd9c829b91fc06462b37e
remappings_sha256: None
static_path: /home/swubom/ros2_sbom_project/output/picar-b/static_interface_graph.json
runtime_path: /home/swubom/ros2_sbom_project/output/picar_runtime_graph_cmd_vel_estop.json
```

표기 규칙: '정확도'가 아니라 '시나리오 내 관측 일치율'. 미관측은 REFUTED가 아니라 UNKNOWN(`not_observed_in_partial_capture`).
