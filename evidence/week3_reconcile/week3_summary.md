| 완료 기준 | frozen (2주차) | 소스 추출 graph_src | 최종 graph_final (D8+D11+D9) |
| --- | --- | --- | --- |
| 1. behavior_server → /cmd_vel 정적에서 잡힘 | 없음 | 패키지 단위 | 노드 단위 |
|    대조 결과 | RUNTIME_ONLY (out_of_static_scope) | static_confirmed (exact) | static_confirmed (exact) |
|    collision_monitor → /cmd_vel_safe | RUNTIME_ONLY (out_of_static_scope) · 설정 의존 | RUNTIME_ONLY (missed_by_static) · 설정 의존 | RUNTIME_ONLY (missed_by_static) · 설정 의존 |
| 2. 인터페이스 엣지 | 10 | 15 | 5 |
|    source_call 엣지 | 0 | 7 | 5 |
|    pkg: 비율 | 9/10 | 14/15 | 3/5 |
| 3. mapping 미해결 | 0 | 3 | 1 |
|    설계상 노드 없음 | 6 | 6 | 0 |
| 4. 판정 가능 n | 4 | 6 | 4 |
|    CONFIRMED | 2 | 4 | 4 |
|    일치율 strict | 0.5 | 0.6667 | 1.0 |
|    95% 구간 | [0.15, 0.85] | [0.3, 0.903] | [0.51, 1.0] |
|    대조 가능 비율 | 0.4 | 0.4 | 0.8 |
| RUNTIME_ONLY 정적이 놓침 | 90 | 109 | 109 |
| RUNTIME_ONLY 빌드 조건 차이 | 39 | 18 | 18 |
