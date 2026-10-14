# 정적↔런타임 대조 결과 — `nav2_navigating`

## 주 표 — 시나리오 내 관측 일치율 (strict, 괄호는 lenient)

| 근거 | 정적 엣지 | 범위 내 | 판정 가능 | CONFIRMED | 미관측 | 일치율 |
| --- | --- | --- | --- | --- | --- | --- |
| `keyword` | 10 | 10 | 4 | 2 | 2 | 0.50 |
| **계** | 10 | 10 | 4 | 2 | 2 | 0.50 |

## 보조 표

|  | 건수 |
| --- | --- |
| `basename_fallback`으로만 확정된 엣지 | 0 |
| `RUNTIME_ONLY` (정적 그래프가 다룬 패키지) | 111 |
| (참고) RUNTIME_ONLY — 정적 그래프에 없는 패키지(시뮬레이터 등) | 18 |
| `mapping_unresolved` | 6 |
| `node_not_started` | 0 |
| `out_of_scenario_scope` | 0 |
| (참고) RUNTIME_ONLY 계산에서 제외한 ROS 인프라 endpoint | 167 |
| (참고) 정적 인터페이스 엣지 중 패키지 단위(pkg:) 엣지 | 9 |
| (주의) 인터페이스 엣지인데 출발 노드를 해석 못 해 뺀 것 | 0 |

match_method 분해: `exact` 1, `remapping` 1

### RUNTIME_ONLY 목록 (정적 분석이 놓친 endpoint)

- `/amcl` node_publishes_topic `/amcl_pose`
- `/amcl` node_publishes_topic `/particle_cloud`
- `/amcl` node_publishes_topic `/tf`
- `/amcl` node_subscribes_topic `/initialpose`
- `/amcl` node_subscribes_topic `/map`
- `/amcl` node_subscribes_topic `/scan`
- `/amcl` node_provides_service `/reinitialize_global_localization`
- `/amcl` node_provides_service `/request_nomotion_update`
- `/amcl` node_provides_service `/set_initial_pose`
- `/behavior_server` node_publishes_topic `/cmd_vel`
- `/behavior_server` node_subscribes_topic `/cmd_vel_teleop`
- `/behavior_server` node_subscribes_topic `/local_costmap/costmap_raw`
- `/behavior_server` node_subscribes_topic `/local_costmap/published_footprint`
- `/behavior_server` node_subscribes_topic `/preempt_teleop`
- `/behavior_server` node_provides_action `/assisted_teleop`
- `/behavior_server` node_provides_action `/backup`
- `/behavior_server` node_provides_action `/drive_on_heading`
- `/behavior_server` node_provides_action `/spin`
- `/behavior_server` node_provides_action `/wait`
- `/bt_navigator` node_subscribes_topic `/goal_pose`
- `/bt_navigator` node_subscribes_topic `/odom`
- `/bt_navigator` node_subscribes_topic `/tf`
- `/bt_navigator` node_subscribes_topic `/tf_static`
- `/bt_navigator` node_provides_action `/navigate_through_poses`
- `/bt_navigator` node_provides_action `/navigate_to_pose`
- `/bt_navigator` node_calls_action `/navigate_to_pose`
- `/bt_navigator_navigate_through_poses_rclcpp_node` node_publishes_topic `/behavior_tree_log`
- `/bt_navigator_navigate_through_poses_rclcpp_node` node_calls_service `/global_costmap/clear_entirely_global_costmap`
- `/bt_navigator_navigate_through_poses_rclcpp_node` node_calls_service `/local_costmap/clear_entirely_local_costmap`
- `/bt_navigator_navigate_through_poses_rclcpp_node` node_calls_action `/backup`
- `/bt_navigator_navigate_through_poses_rclcpp_node` node_calls_action `/compute_path_through_poses`
- `/bt_navigator_navigate_through_poses_rclcpp_node` node_calls_action `/follow_path`
- `/bt_navigator_navigate_through_poses_rclcpp_node` node_calls_action `/spin`
- `/bt_navigator_navigate_through_poses_rclcpp_node` node_calls_action `/wait`
- `/bt_navigator_navigate_to_pose_rclcpp_node` node_publishes_topic `/behavior_tree_log`
- `/bt_navigator_navigate_to_pose_rclcpp_node` node_calls_service `/global_costmap/clear_entirely_global_costmap`
- `/bt_navigator_navigate_to_pose_rclcpp_node` node_calls_service `/local_costmap/clear_entirely_local_costmap`
- `/bt_navigator_navigate_to_pose_rclcpp_node` node_calls_action `/backup`
- `/bt_navigator_navigate_to_pose_rclcpp_node` node_calls_action `/compute_path_to_pose`
- `/bt_navigator_navigate_to_pose_rclcpp_node` node_calls_action `/follow_path`
- `/bt_navigator_navigate_to_pose_rclcpp_node` node_calls_action `/spin`
- `/bt_navigator_navigate_to_pose_rclcpp_node` node_calls_action `/wait`
- `/collision_monitor` node_publishes_topic `/cmd_vel_safe`
- `/collision_monitor` node_publishes_topic `/polygon_stop`
- `/collision_monitor` node_subscribes_topic `/cmd_vel`
- `/collision_monitor` node_subscribes_topic `/scan`
- `/controller_server` node_publishes_topic `/cost_cloud`
- `/controller_server` node_publishes_topic `/evaluation`
- `/controller_server` node_publishes_topic `/local_plan`
- `/controller_server` node_publishes_topic `/marker`
- `/controller_server` node_publishes_topic `/received_global_plan`
- `/controller_server` node_publishes_topic `/transformed_global_plan`
- `/controller_server` node_subscribes_topic `/odom`
- `/controller_server` node_subscribes_topic `/speed_limit`
- `/controller_server` node_provides_action `/follow_path`
- `/global_costmap/global_costmap` node_publishes_topic `/global_costmap/costmap`
- `/global_costmap/global_costmap` node_publishes_topic `/global_costmap/costmap_raw`
- `/global_costmap/global_costmap` node_publishes_topic `/global_costmap/costmap_updates`
- `/global_costmap/global_costmap` node_publishes_topic `/global_costmap/published_footprint`
- `/global_costmap/global_costmap` node_subscribes_topic `/costmap_filter_info`
- `/global_costmap/global_costmap` node_subscribes_topic `/global_costmap/footprint`
- `/global_costmap/global_costmap` node_subscribes_topic `/keepout_filter_mask`
- `/global_costmap/global_costmap` node_subscribes_topic `/map`
- `/global_costmap/global_costmap` node_subscribes_topic `/scan`
- `/global_costmap/global_costmap` node_provides_service `/global_costmap/clear_around_global_costmap`
- `/global_costmap/global_costmap` node_provides_service `/global_costmap/clear_entirely_global_costmap`
- `/global_costmap/global_costmap` node_provides_service `/global_costmap/clear_except_global_costmap`
- `/global_costmap/global_costmap` node_provides_service `/global_costmap/get_costmap`
- `/global_costmap/global_costmap` node_provides_service `/global_costmap/keepout_filter/toggle_filter`
- `/keepout_costmap_filter_info_server` node_publishes_topic `/costmap_filter_info`
- `/keepout_filter_mask_server` node_publishes_topic `/keepout_filter_mask`
- `/keepout_filter_mask_server` node_provides_service `/keepout_filter_mask_server/load_map`
- `/keepout_filter_mask_server` node_provides_service `/keepout_filter_mask_server/map`
- `/lifecycle_manager_collision_monitor` node_publishes_topic `/diagnostics`
- `/lifecycle_manager_collision_monitor` node_provides_service `/lifecycle_manager_collision_monitor/is_active`
- `/lifecycle_manager_collision_monitor` node_provides_service `/lifecycle_manager_collision_monitor/manage_nodes`
- `/lifecycle_manager_costmap_filters` node_publishes_topic `/diagnostics`
- `/lifecycle_manager_costmap_filters` node_provides_service `/lifecycle_manager_costmap_filters/is_active`
- `/lifecycle_manager_costmap_filters` node_provides_service `/lifecycle_manager_costmap_filters/manage_nodes`
- `/lifecycle_manager_localization` node_publishes_topic `/diagnostics`
- `/lifecycle_manager_localization` node_provides_service `/lifecycle_manager_localization/is_active`
- `/lifecycle_manager_localization` node_provides_service `/lifecycle_manager_localization/manage_nodes`
- `/lifecycle_manager_navigation` node_publishes_topic `/diagnostics`
- `/lifecycle_manager_navigation` node_provides_service `/lifecycle_manager_navigation/is_active`
- `/lifecycle_manager_navigation` node_provides_service `/lifecycle_manager_navigation/manage_nodes`
- `/local_costmap/local_costmap` node_publishes_topic `/local_costmap/clearing_endpoints`
- `/local_costmap/local_costmap` node_publishes_topic `/local_costmap/costmap`
- `/local_costmap/local_costmap` node_publishes_topic `/local_costmap/costmap_raw`
- `/local_costmap/local_costmap` node_publishes_topic `/local_costmap/costmap_updates`
- `/local_costmap/local_costmap` node_publishes_topic `/local_costmap/published_footprint`
- `/local_costmap/local_costmap` node_publishes_topic `/local_costmap/voxel_grid`
- `/local_costmap/local_costmap` node_subscribes_topic `/local_costmap/footprint`
- `/local_costmap/local_costmap` node_subscribes_topic `/scan`
- `/local_costmap/local_costmap` node_provides_service `/local_costmap/clear_around_local_costmap`
- `/local_costmap/local_costmap` node_provides_service `/local_costmap/clear_entirely_local_costmap`
- `/local_costmap/local_costmap` node_provides_service `/local_costmap/clear_except_local_costmap`
- `/local_costmap/local_costmap` node_provides_service `/local_costmap/get_costmap`
- `/map_server` node_publishes_topic `/map`
- `/map_server` node_provides_service `/map_server/load_map`
- `/map_server` node_provides_service `/map_server/map`
- `/planner_server` node_publishes_topic `/plan`
- `/planner_server` node_provides_service `/is_path_valid`
- `/planner_server` node_provides_action `/compute_path_through_poses`
- `/planner_server` node_provides_action `/compute_path_to_pose`
- `/smoother_server` node_publishes_topic `/plan_smoothed`
- `/smoother_server` node_subscribes_topic `/global_costmap/costmap_raw`
- `/smoother_server` node_subscribes_topic `/global_costmap/published_footprint`
- `/smoother_server` node_provides_action `/smooth_path`
- `/velocity_smoother` node_subscribes_topic `/cmd_vel_nav`
- `/waypoint_follower` node_provides_action `/follow_waypoints`
- `/waypoint_follower` node_calls_action `/navigate_to_pose`

## 병기 (반드시 표와 함께 인용)

```
시나리오: nav2_navigating
node_activation_coverage 1.00 / interface_activation_coverage — / scenario_coverage — / assessment partial
observation_window_seconds: 120.03769085600106
unstarted_nodes: []
static_sha256: db2f4509d15b3ba0d54519d91f49eb14c8abdeaf77eef01eed728e063ad957cd
runtime_sha256: 3fdde44c4ca92008ea434aeff62c04d3a6bc740d7ce00e0ea51e8b1c9c05fb8a
mapping_sha256: 96f86020ad57bee07a5230fcfc707f226f05e204c83267e6f1526ad94a4d737f
scenario_sha256: 3c3687602cae9d2e7652955370e37fd0060105074eb210f9063390ba55fff7d8
remappings_sha256: b08380f7618af36e1b1bae69da9dba2b4ff511419575ebabf658e08fea47e702
static_path: /home/swubom/ros2_sbom_project/output/reconcile/week3/graph_prefix.json
runtime_path: /home/swubom/ros2_sbom_project/output/reconcile/week3/data/nav2_navigating_runtime_graph.json
```

표기 규칙: '정확도'가 아니라 '시나리오 내 관측 일치율'. 미관측은 REFUTED가 아니라 UNKNOWN(`not_observed_in_partial_capture`).
