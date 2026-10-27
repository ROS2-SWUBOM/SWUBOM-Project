# D8 제거 31건 전수 분류

| 분류 | 건수 |
| --- | --- |
| 실제 근거로 복귀 | 4 |
| 설정 의존 | 1 |
| 런타임 노드 없음 (제거 타당) | 19 |
| 노드는 있으나 critical 사용 없음 (제거 타당) | 6 |
| 모델링 공백 (BT/action 연쇄 미모델링) | 1 |
| 오제거 의심 (사람 검토) | 0 |

critical 인터페이스: /cmd_vel, /drive, /cmd_vel_nav, /navigate_to_pose

| 패키지 | 분류 | 근거 |
| --- | --- | --- |
| `dwb_core` | 실제 근거로 복귀 | final: /cmd_vel_nav · path 0.675 |
| `nav2_behaviors` | 실제 근거로 복귀 | final: /cmd_vel · path 0.675 |
| `nav2_rviz_plugins` | 실제 근거로 복귀 | final: /navigate_to_pose · path 0.675 |
| `nav2_waypoint_follower` | 실제 근거로 복귀 | final: /navigate_to_pose · path 0.675 |
| `nav2_collision_monitor` | 설정 의존 | cmd_vel_in_topic / cmd_vel_out_topic 파라미터 (params yaml) |
| `costmap_queue` | 런타임 노드 없음 (제거 타당) | 런타임 캡처에 이 패키지 노드 없음 |
| `dwb_critics` | 런타임 노드 없음 (제거 타당) | 런타임 캡처에 이 패키지 노드 없음 |
| `dwb_msgs` | 런타임 노드 없음 (제거 타당) | 런타임 캡처에 이 패키지 노드 없음 |
| `dwb_plugins` | 런타임 노드 없음 (제거 타당) | 런타임 캡처에 이 패키지 노드 없음 |
| `nav2_bringup` | 런타임 노드 없음 (제거 타당) | 런타임 캡처에 이 패키지 노드 없음 |
| `nav2_common` | 런타임 노드 없음 (제거 타당) | 런타임 캡처에 이 패키지 노드 없음 |
| `nav2_constrained_smoother` | 런타임 노드 없음 (제거 타당) | 런타임 캡처에 이 패키지 노드 없음 |
| `nav2_core` | 런타임 노드 없음 (제거 타당) | 런타임 캡처에 이 패키지 노드 없음 |
| `nav2_msgs` | 런타임 노드 없음 (제거 타당) | 런타임 캡처에 이 패키지 노드 없음 |
| `nav2_navfn_planner` | 런타임 노드 없음 (제거 타당) | 런타임 캡처에 이 패키지 노드 없음 |
| `nav2_route` | 런타임 노드 없음 (제거 타당) | 런타임 캡처에 이 패키지 노드 없음 |
| `nav2_simple_commander` | 런타임 노드 없음 (제거 타당) | 런타임 캡처에 이 패키지 노드 없음 |
| `nav2_smac_planner` | 런타임 노드 없음 (제거 타당) | 런타임 캡처에 이 패키지 노드 없음 |
| `nav2_system_tests` | 런타임 노드 없음 (제거 타당) | 런타임 캡처에 이 패키지 노드 없음 |
| `nav2_theta_star_planner` | 런타임 노드 없음 (제거 타당) | 런타임 캡처에 이 패키지 노드 없음 |
| `nav2_util` | 런타임 노드 없음 (제거 타당) | 런타임 캡처에 이 패키지 노드 없음 |
| `nav2_voxel_grid` | 런타임 노드 없음 (제거 타당) | 런타임 캡처에 이 패키지 노드 없음 |
| `nav_2d_msgs` | 런타임 노드 없음 (제거 타당) | 런타임 캡처에 이 패키지 노드 없음 |
| `nav_2d_utils` | 런타임 노드 없음 (제거 타당) | 런타임 캡처에 이 패키지 노드 없음 |
| `nav2_amcl` | 노드는 있으나 critical 사용 없음 (제거 타당) | 노드 /amcl |
| `nav2_costmap_2d` | 노드는 있으나 critical 사용 없음 (제거 타당) | 노드 /global_costmap/global_costmap, /local_costmap/local_costmap |
| `nav2_lifecycle_manager` | 노드는 있으나 critical 사용 없음 (제거 타당) | 노드 /lifecycle_manager_collision_monitor, /lifecycle_manager_costmap_filters, /lifecycle_manager_localization, /lifecycle_manager_navigation |
| `nav2_map_server` | 노드는 있으나 critical 사용 없음 (제거 타당) | 노드 /keepout_costmap_filter_info_server, /keepout_filter_mask_server, /map_server |
| `nav2_planner` | 노드는 있으나 critical 사용 없음 (제거 타당) | 노드 /planner_server |
| `nav2_smoother` | 노드는 있으나 critical 사용 없음 (제거 타당) | 노드 /smoother_server |
| `nav2_bt_navigator` | 모델링 공백 (BT/action 연쇄 미모델링) | /bt_navigator 의 /navigate_to_pose client 는 자기 서버로 가는 self-client. 실제 /follow_path client 는 nav2_behavior_tree 소유 *_rclcpp_node. /follow_path → controller_server → /cmd_vel_nav 연쇄는 관측됐으나 CRG 가 중간 action 연쇄를 모델링하지 않음 → 향후 과제. nav2_bt_navigator 직접 경로 복귀는 소유 귀속 오류라 하지 않음 (v2 verified_not_reachable 유지) (자동 근거: /bt_navigator → /navigate_to_pose (같은 노드가 action 서버이기도 함 — self client)) |
