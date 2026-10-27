| 항목 | 3주차 final | 4주차 v2 |
| --- | --- | --- |
| 인터페이스 엣지 | 5 | 7 |
| pkg: 비율 | 3/5 | 1/7 |
| velocity_smoother → /cmd_vel 발행 (정적) | 없음 | 없음 |
| velocity_smoother → /cmd_vel 대조 | RUNTIME_ONLY (missed_by_static) | RUNTIME_ONLY (missed_by_static) |
| behavior_server → /cmd_vel 대조 | static_confirmed (exact) | static_confirmed (exact) |
| 판정 가능 n | 4 | 6 |
| CONFIRMED | 4 | 3 |
| 시나리오 내 관측 일치율 | 1.0 [0.51, 1.0] | 0.5 [0.188, 0.812] |
| 대조 가능 비율 | 1.0 | 1.0 |
| 시나리오 범위 밖 (RViz) | 1 | 1 |
| mapping 미해결 | 0 | 0 |
| 도달 finding | 5 | 6 |
| SCTS | 0.69814 | 0.69814 |

D8 제거 31건: no_runtime_node 19, restored_by_source_evidence 4, runtime_no_critical_use 6, possible_false_removal 1, config_dependent 1
