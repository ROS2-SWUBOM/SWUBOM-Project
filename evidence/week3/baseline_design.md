# Nav2 Week 3 기준선 설계 및 승인 기록

## 상태

**검토 준비 완료 — 사람 승인 대기.** 이 문서는 자동 산출물의 재현성과
매핑 근거를 고정한다. `approved_by`와 `approved_at`가 비어 있는 동안에는
"서명된 기준선" 또는 "사람 승인 완료"라고 표현하지 않는다.

## 고정 대상

| 항목 | 값 |
| --- | --- |
| 기준선 범위 | Nav2 40 finding의 Stage 5 critical-interface 도달성 |
| frozen Stage 2 SHA-256 | `4bd5bd552c5a6649ceac819fa6a60bb39db8a505632f35915e75f0069635ccd6` |
| Stage 4 provenance | semantic-equivalent (`40/40` normalized finding signature 일치). 원본 byte artifact가 아님 |
| 재생성 Stage 4 SHA-256 | `2acf107c1e8abf6a7a2bcf7524a32c605e0f1b8a8912e31d6a73703424ca0d58` |
| 최종 그래프 | [`graph_final.json`](graph_final.json), SHA-256 `cbe75e205fa1e1d1de5fbf2f6e3eb694cdb7c247b0c8c277fffdc5d420dff4b9` |
| 최종 Stage 5 결과 | [`stage5_final.json`](stage5_final.json), SHA-256 `e8420d488e576596f582a4b9a3844ed5745b3c219ab410acb7d55b83edb25500` |
| 최종 평가 | [`stage5_eval_final.json`](stage5_eval_final.json), SHA-256 `531516163f8c6aa2f0362bf598274ed56934aca9d23cfa030320906af592eed2` |
| D9 구성 설정 | [`critical_interfaces_nav2_d9.yaml`](../../config/critical_interfaces_nav2_d9.yaml), SHA-256 `ad23ebb0e5b78194e79009da3471d7a2b3954a8a826cac6b51b199d5949b5948` |
| 그래프 구현 기준 | `e465d6e` (D11), `9f63788` (artifact provenance) |
| 재대조 기준 | `9e01575` |

동결 입력 복구와 Stage 4의 semantic-equivalent 제한은
[`frozen_input_VERIFICATION.txt`](../week3_reconcile/frozen_input_VERIFICATION.txt)에 기록되어 있다.

## 승인 대상 매핑

### 노드 및 리매핑

아래 항목은 기존 Nav2 런타임 캡처의 launch/process/parameter 근거와 Week 3
재대조 checksum manifest의 `node_package_map.json`, `effective_remappings.json`에
기반한다. 매핑은 추측으로 보완하지 않는다.

| 구분 | 승인할 매핑 | 확인 근거 |
| --- | --- | --- |
| 실행 노드 | `controller_server → nav2_controller` | launch executable 및 실행 process |
| 실행 노드 | `behavior_server → nav2_behaviors` | launch executable 및 실행 process |
| 리매핑 | `controller_server: /cmd_vel → /cmd_vel_nav` (publish) | effective remapping |
| 리매핑 | `velocity_smoother: /cmd_vel → /cmd_vel_nav` (subscribe) | effective remapping |
| 리매핑 | `velocity_smoother: /cmd_vel_smoothed → /cmd_vel` (publish) | effective remapping |

### D9 플러그인 composition

다음 7개는 [`critical_interfaces_nav2_d9.yaml`](../../config/critical_interfaces_nav2_d9.yaml)의
operator-approved mapping이다. plugin XML, `nav2_params.yaml` 및 host node parameter를
함께 확인해야 승인할 수 있다.

| 플러그인 패키지 | alias | host node |
| --- | --- | --- |
| `nav2_controller` | `general_goal_checker` | `controller_server` |
| `dwb_core` | `FollowPath` | `controller_server` |
| `nav2_behaviors` | `spin` | `behavior_server` |
| `nav2_behaviors` | `backup` | `behavior_server` |
| `nav2_behaviors` | `drive_on_heading` | `behavior_server` |
| `nav2_behaviors` | `assisted_teleop` | `behavior_server` |
| `nav2_behaviors` | `wait` | `behavior_server` |

## 해석 경계

- 최종 5건은 취약점 확정 건수가 아니라, 현재 정적 증거에서 critical interface에
  도달 가능한 finding 후보 수다.
- `package_depends_on`은 그래프 증거로 보존하지만 영향 경로에는 사용하지 않는다.
- 테스트·메타패키지와 package/dependency/plugin-library 이름만으로 만든 직접
  publisher 추론은 D11에서 제외한다.
- `collision_monitor → /cmd_vel_safe`는 토픽명이 파라미터에서 결정되는
  **설정 의존 인터페이스**다. 이 기준선에서 source-confirmed로 승격하지 않는다.
- `velocity_smoother → /cmd_vel`의 정적 누락은 launch remapping 적용 전 이름을
  critical filter가 비교하는 한계다. 별도 개선 과제로 유지한다.

## 재현·검증 결과

| 확인 | 결과 |
| --- | --- |
| final critical-interface finding | 5 |
| final source_call / keyword edge | 5 / 0 |
| `plugin_loaded_by_node` | 7 |
| `package_depends_on` 영향 경로 | 0 |
| Stage 5 scenario / case | 11/11, 14/14 |
| path precision / recall | 1.0 / 1.0 |
| 현재 병합 기준 전체 테스트 | 174 passed |

세부 ablation은 [`ablation_d8_d11_d9.md`](ablation_d8_d11_d9.md), 런타임 재대조는
[`week3_summary.md`](../week3_reconcile/week3_summary.md), checksum chain은
[`SHA256SUMS.txt`](../week3_reconcile/SHA256SUMS.txt)를 따른다.

## 공식 apt 배포본 수집 상태

2026-10-15에 source overlay를 배제하고 `/opt/ros/humble`만 사용하여
`ros-humble-navigation2` 및 `ros-humble-nav2-*`를 수집했다. 재현 가능한
apt launch·spawn·graph 증거는
[`nav2_official_apt/2026-10-15_run05`](../nav2_official_apt/2026-10-15_run05)에
봉인되어 있다.

| 검증 | 결과 |
| --- | --- |
| apt Nav2 package inventory | 31 packages, version 및 dpkg file-list hash 기록 |
| source overlay | 미사용 (`AMENT_PREFIX_PATH=/opt/ros/humble`) |
| Gazebo factory / robot spawn | 성공 (`SpawnEntity: Successfully spawned entity`) |
| idle ROS graph | 26 nodes와 각 node/topic CLI 원본 확보 |
| navigation graph | 26 nodes의 snapshot 확보, action goal은 거절됨 |
| artifact seal | 71 files, SHA-256 재검증 통과 |

초기 실패의 `gzserver` factory-plugin 문제는 apt loader path, TurtleBot3 Gazebo model,
독립 Gazebo master URI를 명시해 해결했다. 이 run에서는 `/spawn_entity`와 initial pose
게시가 성공했다. 다만 AMCL이 NaN transform을 보고하면서 `/navigate_to_pose` goal을
거절했다. 따라서 이 artifact는 공식 배포본의 설치·launch·spawn·endpoint graph 증거로
사용하되, navigation traffic·control-path 대조 또는 표본 확대 수치에는 사용하지 않는다.

## 승인 기록

| 역할 | 검토 범위 | 승인자 | 승인 시각 (KST) | 서명/commit |
| --- | --- | --- | --- | --- |
| 자동 기술 검토 (Codex) | artifact hash, D8/D11/D9 evidence, apt capture failure 분류 | 완료 (자동 검토, 사람 승인 아님) | 2026-10-15 | `1afb091` |
| 기술 검토자 (재희) | D9 7개 plugin-host mapping, D11 제외 정책 | _pending_ | _pending_ | _pending_ |
| 기준선 관리자 (세연) | artifact hash, 범위, 예외 사유, 문서 완결성 | _pending_ | _pending_ | _pending_ |
| 최종 승인자 | 기준선 사용 승인 | _pending_ | _pending_ | _pending_ |

승인은 위 세 행이 모두 채워지고, 승인 뒤 그래프/config/hash가 변경되지 않았을 때만
유효하다. 변경 시 새 기준선 ID와 새 승인 기록을 생성한다.
