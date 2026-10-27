# Week 4 — Nav2 v2 노드 귀속·시나리오 범위 결정

## 결정

- 승인 노드 매핑은 공식 apt 런타임 캡처에서 관측된 21개만 사용한다.
- `nav2_rviz_plugins`는 RViz를 캡처에서 실행하지 않았으므로 승인 매핑을 추가하지 않는다.
- 런타임 대조에서는 `nav2_rviz_plugins → /navigate_to_pose`를
  `out_of_scenario_scope`로 분류하고 일치율 분모에서 제외한다.
- SCTS/CRG에는 소스 호출 근거를 유지한다. 범위 분류는 대조 보고에만 적용하며
  그래프 도달성이나 점수는 바꾸지 않는다.

## 완료 기준과 v2 총계

| 구분 | 목표 |
| --- | ---: |
| 기존 노드 귀속 검토 집합 — 시나리오 범위 내 critical edge | 4 |
| 기존 검토 집합의 패키지 단위(`pkg:`) 시작 | 0/4 |
| 범위 밖 RViz edge | 1 |
| 리매핑 반영으로 새로 복구되는 범위 내 edge | 1 |
| v2 범위 내 critical edge 총계 | 5 |
| v2 범위 내 패키지 단위(`pkg:`) 시작 | 0/5 |

기존 4개 귀속 검토 집합과 별도로, 리매핑 필터가
`nav2_velocity_smoother: /cmd_vel_smoothed → /cmd_vel` 발행 엣지를 복구한다.
그 결과 v2의 도달 finding은 시나리오 범위 내 5개
(`dwb_core`, `nav2_behaviors`, `nav2_controller`,
`nav2_velocity_smoother`, `nav2_waypoint_follower`)이고,
`nav2_rviz_plugins` 1개는 범위 밖으로 별도 병기한다.

## RViz 소스 기반 후보 — 승인 매핑 아님

| 항목 | 값 |
| --- | --- |
| host process | `rviz2` |
| host package | `rviz2` |
| launch | `nav2_bringup/launch/rviz_launch.py` |
| action client node | `navigation_dialog_action_client` |
| source | `nav2_rviz_plugins/src/nav2_panel.cpp` |
| 상태 | `not_runtime_verified` — 참고용 소스 후보 |

기계 판독용 동일 결정은
`config/nav2_reconciliation_scope.json`에 기록한다.
