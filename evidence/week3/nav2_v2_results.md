# Week 4 — Nav2 graph v2 결과

## 입력·산출물

| 항목 | SHA-256 |
| --- | --- |
| enriched Stage 2 | `b272976917e9803aa63e83c5c509c2df9fd4f984a569ffafcf31ae0bcc12f677` |
| Stage 4 findings | `2acf107c1e8abf6a7a2bcf7524a32c605e0f1b8a8912e31d6a73703424ca0d58` |
| node-package map | `21ec51c327425cece83dbdbaa46731b256b601595c05f57b6bc2af6eeae4666c` |
| effective remappings | `513370a2fd4bef842bcecfc7d03bf12cf6cd1d63606b267b36fa83884dc8f008` |
| reconciliation scope | `c69f6569aeb0675776c83177823b2e86e7f6b6de4c2f4bb84a8d7d50aaa0d4f3` |
| `graph_final_v2.json` | `8c7edc76a5d98069a8e9265e616b8d03b40b8c0eac8153eba266ddaf75965878` |
| `stage5_final_v2.json` | `9a565ad8271c546214db3e2c35e0eb0bcc9e3edbdeaf9e30a534675a95e2fcd3` |

enriched Stage 2는 frozen Stage 2와 보존된
`evidence/week3/static_interface_graph_d11.json`을 당시 병합 규칙으로
재구성했고, 목표 해시가 일치할 때만 v2 입력으로 사용했다.

## 결과

- 그래프: 노드 249개, 엣지 1,075개
- 승인 노드 매핑: 관측된 21개만 사용
- 기존 노드 귀속 검토 집합: 범위 내 `pkg: 0/4`
- 리매핑 복구 후 v2 총계: 범위 내 `pkg: 0/5`
- RViz: 1개를 `out_of_scenario_scope`로 별도 표기
- 도달 finding: 범위 내 5개 + 범위 밖 RViz 1개
- 최종 보고 경로: 범위 내 9개 + 범위 밖 RViz 1개
- critical interface keyword 엣지: 0개
- 회귀 테스트: 184 passed

## critical interface 근거

| 패키지/노드 | 선언 인터페이스 | 유효 인터페이스 | 결과 |
| --- | --- | --- | --- |
| `behavior_server` | publish `/cmd_vel` | `/cmd_vel` | 노드 단위 |
| `controller_server` | publish `/cmd_vel` | `/cmd_vel_nav` | 노드 단위 리매핑 |
| `velocity_smoother` | subscribe `/cmd_vel` | `/cmd_vel_nav` | 노드 단위 리매핑 |
| `velocity_smoother` | publish `/cmd_vel_smoothed` | `/cmd_vel` | 노드 단위 리매핑으로 복구 |
| `waypoint_follower` | call `/navigate_to_pose` | 동일 | 노드 단위 |
| `nav2_rviz_plugins` | call `/navigate_to_pose` | 동일 | 패키지 단위 소스 근거, 범위 밖 |

`controller_server → /cmd_vel`의 keyword 추론 엣지는 동일한 선언
인터페이스에 대한 `source_call` 및 리매핑 근거가 이미 존재하므로 제거했다.
이에 따라 그래프 엣지는 1,076개에서 1,075개로, keyword 엣지는 1개에서
0개로 변경됐다. 도달 finding 및 SCTS 결과에는 영향이 없다.

RViz의 `rviz2` / `navigation_dialog_action_client` 정보는
`config/nav2_reconciliation_scope.json`에 소스 기반 후보로만 기록했으며,
승인 노드 매핑에는 포함하지 않았다.