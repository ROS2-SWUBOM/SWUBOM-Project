# Week 3 — D8/D11/D9 Ablation 최종 결과

## 재현 입력

- frozen Stage 2 SHA-256: `4bd5bd552c5a6649ceac819fa6a60bb39db8a505632f35915e75f0069635ccd6`
- semantic-equivalent Stage 4 SHA-256: `2acf107c1e8abf6a7a2bcf7524a32c605e0f1b8a8912e31d6a73703424ca0d58`
- D9 config SHA-256: `ad23ebb0e5b78194e79009da3471d7a2b3954a8a826cac6b51b199d5949b5948`
- final graph SHA-256: `cbe75e205fa1e1d1de5fbf2f6e3eb694cdb7c247b0c8c277fffdc5d420dff4b9`
- final Stage 5 SHA-256: `e8420d488e576596f582a4b9a3844ed5745b3c219ab410acb7d55b83edb25500`

## Ablation

| 조건 | 노드 | 엣지 | 도달 finding | 보고 경로 | package_depends_on 경로 | source_call | keyword |
|---|---:|---:|---:|---:|---:|---:|---:|
| D8 적용 전 | 229 | 1047 | 40 | 120 | 111 | 0 | 10 |
| D8 적용 후 (frozen) | 229 | 1047 | 9 | 10 | 0 | 0 | 10 |
| 소스 추출+D9, D11 전 | 237 | 1066 | 13 | 17 | 0 | 7 | 8 |
| 최종 D8+D11+D9 | 236 | 1056 | 5 | 8 | 0 | 5 | 0 |

## D11 제거 후보

- `nav2_behavior_tree`
- `nav2_dwb_controller`
- `nav2_graceful_controller`
- `nav2_mppi_controller`
- `nav2_regulated_pure_pursuit_controller`
- `nav2_rotation_shim_controller`
- `nav2_system_tests`
- `navigation2`

## 최종 생존 finding

| 패키지 | 대상 인터페이스 | 점수 | 최선 경로 |
|---|---|---:|---|
| `dwb_core` | `/cmd_vel` | 0.2531 | `finding_affects_package → package_provides_plugin → plugin_loaded_by_node → node_publishes_topic` |
| `nav2_behaviors` | `/cmd_vel` | 0.2531 | `finding_affects_package → package_provides_plugin → plugin_loaded_by_node → node_publishes_topic` |
| `nav2_controller` | `/cmd_vel` | 0.2531 | `finding_affects_package → package_provides_plugin → plugin_loaded_by_node → node_publishes_topic` |
| `nav2_rviz_plugins` | `/navigate_to_pose` | 0.1013 | `finding_affects_package → node_calls_action` |
| `nav2_waypoint_follower` | `/navigate_to_pose` | 0.1013 | `finding_affects_package → node_calls_action` |

## 판정

- D8: `package_depends_on`을 포함한 영향 경로가 111건에서 0건으로 감소했으며 최종 그래프에서도 0건이다.
- D11: 패키지명·의존성명·플러그인 라이브러리명에 의한 직접 인터페이스 귀속과 테스트 전용 패키지 오염을 제거했다.
- D9: `dwb_core`, `nav2_behaviors`, `nav2_controller`가 승인된 `plugin → host_node → /cmd_vel` 경로로 남았다.
- 최종 결과: 전체 40개 finding 중 5개가 critical interface 도달 후보로 남았다.
- 회귀 검증: Stage 5 시나리오 11/11, case 14/14, P/R 1.0/1.0, 전체 테스트 178 passed.

## 재희 역할 요약

- CRG 의미론 교정 D8·D11·D9를 구현하고 최종 critical-interface 도달 후보를 40건에서 5건으로 정제했다.
- D8에서 `package_depends_on`을 영향 경로에서 제외해 의존성 전파로 발생한 과대 추론을 제거했다.
- D11에서 패키지명·의존성명·플러그인 라이브러리명 기반 직접 인터페이스 귀속과 테스트 전용 패키지 오염을 제거했다.
- D9에서 승인된 plugin-host 구성을 반영해 `dwb_core`, `nav2_behaviors`, `nav2_controller`를 실제 호스트 노드의 `/cmd_vel` 경로로 연결했다.