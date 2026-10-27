# Week 4 — Nav2 graph v2 결과

## 입력·산출물

| 항목 | SHA-256 |
| --- | --- |
| enriched Stage 2 | `b272976917e9803aa63e83c5c509c2df9fd4f984a569ffafcf31ae0bcc12f677` |
| Stage 4 findings | `2acf107c1e8abf6a7a2bcf7524a32c605e0f1b8a8912e31d6a73703424ca0d58` |
| node-package map | `21ec51c327425cece83dbdbaa46731b256b601595c05f57b6bc2af6eeae4666c` |
| effective remappings | `513370a2fd4bef842bcecfc7d03bf12cf6cd1d63606b267b36fa83884dc8f008` |
| reconciliation scope | `c69f6569aeb0675776c83177823b2e86e7f6b6de4c2f4bb84a8d7d50aaa0d4f3` |
| `graph_final_v2.json` | `4bfa0e5710ab7f537f50e79b3d0325911fb87bc6806f498afa75bfee244f6911` |
| `stage5_final_v2.json` | `62fc0f97cdd7753284b1b82c40e181b6a69d4baf3c2affe6721ee39f95491a3e` |

enriched Stage 2는 frozen Stage 2와 보존된
`evidence/week3/static_interface_graph_d11.json`을 당시 병합 규칙으로
재구성했고, 목표 해시가 일치할 때만 v2 입력으로 사용했다.

## 결과

- 그래프: 노드 249개, 엣지 1,076개
- 승인 노드 매핑: 관측된 21개만 사용
- 기존 노드 귀속 검토 집합: 범위 내 `pkg: 0/4`
- 리매핑 복구 후 v2 총계: 범위 내 `pkg: 0/5`
- RViz: 1개를 `out_of_scenario_scope`로 별도 표기
- 도달 finding: 범위 내 5개 + 범위 밖 RViz 1개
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

RViz의 `rviz2` / `navigation_dialog_action_client` 정보는
`config/nav2_reconciliation_scope.json`에 소스 기반 후보로만 기록했으며,
승인 노드 매핑에는 포함하지 않았다.
