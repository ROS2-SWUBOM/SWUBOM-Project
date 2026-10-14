# 3주차 재분류 — `nav2_navigating`

| 근거 | 정적 엣지 | 판정 가능 | 대조 가능 비율 | CONFIRMED | 일치율 (95% 구간) | 설계상 노드 없음 | mapping 미해결 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `keyword` | 8 | 2 | 0.25 | 0 | 0.00 [0.00, 0.66] | 6 | 0 |
| `source_call` | 7 | 4 | 0.57 | 4 | 1.00 [0.51, 1.00] | 0 | 3 |
| **계** | 15 | 6 | 0.40 | 4 | 0.67 [0.30, 0.90] | 6 | 3 |

| RUNTIME_ONLY | 건수 |
| --- | --- |
| 정적이 놓침 (`missed_by_static`) | 109 |
| 빌드 조건 차이 (`out_of_static_scope`) | 18 |

정적 빌드 패키지 기준: 40 packages

## 제어 경로

| 관계 | 상태 | 근거 |
| --- | --- | --- |
| `/controller_server` → `/cmd_vel_nav` | static_confirmed | remapping |
| `/velocity_smoother` → `/cmd_vel` | RUNTIME_ONLY | missed_by_static |
| `/behavior_server` → `/cmd_vel` | static_confirmed | exact |
| `/collision_monitor` ← 구독 `/cmd_vel` | RUNTIME_ONLY | missed_by_static — 설정 의존 인터페이스: cmd_vel_in_topic / cmd_vel_out_topic 파라미터 |
| `/collision_monitor` → `/cmd_vel_safe` | RUNTIME_ONLY | missed_by_static — 설정 의존 인터페이스: cmd_vel_in_topic / cmd_vel_out_topic 파라미터 |

## 정적이 놓친 endpoint — 노드별

`/global_costmap/global_costmap` 14, `/local_costmap/local_costmap` 12, `/amcl` 9, `/behavior_server` 9, `/controller_server` 9, `/bt_navigator_navigate_through_poses_rclcpp_node` 8, `/bt_navigator_navigate_to_pose_rclcpp_node` 8, `/bt_navigator` 7, `/collision_monitor` 4, `/planner_server` 4, `/smoother_server` 4, `/keepout_filter_mask_server` 3, `/lifecycle_manager_collision_monitor` 3, `/lifecycle_manager_costmap_filters` 3, `/lifecycle_manager_localization` 3, `/lifecycle_manager_navigation` 3, `/map_server` 3, `/keepout_costmap_filter_info_server` 1, `/velocity_smoother` 1, `/waypoint_follower` 1

```
node_activation_coverage 1.00 / assessment partial / observation_window_seconds 120.03769085600106
```
