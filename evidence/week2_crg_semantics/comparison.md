# CRG 의미론 수정 전후 비교

## 실행 기준

- 기준 커밋: `b7c7788a787210fb2fd9a1c9276c1580b96d304c`
- Stage 2 SHA-256: `4bd5bd552c5a6649ceac819fa6a60bb39db8a505632f35915e75f0069635ccd6`
- Stage 4 SHA-256: `f5d4317eb7aa66e90fbecf854e1415f6183e3e145ea5720ad03aba5a9589069a`
- 수정 전 critical config SHA-256: `da73a5af7e78ec8d5eb312a97aa66d81004bc6e0c2f3d2c49e052a5e426df039`
- 수정 후 critical config SHA-256: `e42f99ef373adb59cd7d12cb27df10d5ed54df78a2386b8f903ef001a1b484ca`

## 결과

| 항목 | 수정 전 | 수정 후 |
| --- | ---: | ---: |
| 노드 수 | 229 | 229 |
| 엣지 수 | 1047 | 1047 |
| 전체 finding | 40 | 40 |
| critical interface 도달 finding | 40 | 9 |
| 보고된 경로 | 120 | 10 |
| `package_depends_on` 포함 경로 | 111 | 0 |
| 금지된 `node_subscribes_topic` 포함 경로 | 0 | 0 |

## 의미론 변경

### D8 — 의존성 방향

- `package_depends_on`: 그래프 증거로 유지하지만 영향 경로 탐색에서는 제외
- `dependency_used_by`: 의존성에서 소비자 방향의 영향 경로로 유지
- 공통 의존성을 통한 형제 패키지 전파를 차단

### D2 — 인터페이스 방향

- `node_subscribes_topic`: 관측 증거로 유지하지만 영향 경로 탐색에서는 제외
- `topic_subscribed_by_node`: topic에서 subscriber 노드로 전달되는 방향을 추가
- `actuator_nodes`: 사람이 승인한 하드웨어 출력 종단
- `/picar_b_bridge`를 actuator 종단으로 등록

## 검증

- 전체 단위 테스트: `101 passed`
- D8 공통 의존성 회귀 테스트 통과
- 일반 subscriber 비도달 테스트 통과
- 승인 actuator 종단 도달 테스트 통과
- publisher → topic → subscriber 영향 방향 테스트 통과

## 산출물 해시

### 수정 전

- `graph_prefix.json`: `4c3baaf07d4363ab49d0254bd90353772bb6b9a3ef0472da1b361d20878949e0`
- `stage5_prefix.json`: `0e3db31402601888a08082ac6ca5e09592e7d5234529adc286ff6a48d606b988`

### 수정 후

- `graph_postfix.json`: `db2f4509d15b3ba0d54519d91f49eb14c8abdeaf77eef01eed728e063ad957cd`
- `stage5_postfix.json`: `1a4f8af9a417c51692e3285a4537b44e9d2b4dc3b3042bcf174d5f3837725821`

## 남은 검증

실제 PiCar 3건 회귀 검증에는 다음 원본 artifact가 추가로 필요하다.

- PiCar `stage4_findings.json`
- `picar_runtime_graph_idle.json`
- `picar_runtime_graph_cmd_vel_estop.json`
- 기존 PiCar Stage 5 결과 또는 `scts_scores.json`

현재 저장소의 대시보드 finding은 표시용 데이터이므로 Stage 4 원본으로 사용하지 않았다.

## 사라진 31건 표본 검사

수정 전 도달했지만 수정 후 비도달로 변경된 finding은 31건이다.

- 31건 모두 `package_depends_on`을 사용한 D8 경로였다.
- 31건 모두 수정 전 보고된 모든 경로에 차단 대상 엣지가 있었다.
- D2 경로 또는 설명되지 않는 감소는 0건이었다.
- 의존성 유형이 다른 8건을 표본 검사했다.

| 표본 | 잘못 건너간 공유 dependency | 연결된 형제 패키지 |
| --- | --- | --- |
| `costmap_queue` | `nav2_common` | `nav2_velocity_smoother` |
| `dwb_msgs` | `nav_msgs` | `nav2_waypoint_follower` |
| `nav2_behaviors` | `tf2_geometry_msgs` | `nav2_util` |
| `nav2_collision_monitor` | `nav2_costmap_2d` | `navigation2` |
| `nav2_constrained_smoother` | `pluginlib` | `nav2_waypoint_follower` |
| `nav2_planner` | `nav2_core` | `navigation2` |
| `nav2_simple_commander` | `lifecycle_msgs` | `nav2_util` |
| `nav_2d_msgs` | `rosidl_default_generators` | `nav2_msgs` |

8건 모두 다음 형태였다.

`finding 패키지 → package_depends_on → 공유 dependency → dependency_used_by → 다른 패키지 → critical interface`

실제 발행·호출 관계 없이 공유 dependency를 통해 형제 패키지로 이동한 경로이므로 제거가 타당하다. 표본에서 정상 영향 경로가 잘린 사례는 발견되지 않았다. 상세 경로는 `disappeared_sample_paths.txt`에 기록했다.

## PiCar 3건 fixture 검증

실데이터 원본을 기다리는 동안 1주차 PiCar 구조를 동일한 이름으로 재현한 회귀 테스트를 추가했다.

| Finding | 기대 결과 | Fixture 결과 |
| --- | --- | --- |
| `nav2_amc1:suspicious_network_behavior` | 비도달 | 통과 |
| `picar_b_bridge:hash_mismatch` | actuator 도달 유지 | 통과 |
| `picar_b_bridge:modified_known_package` | actuator 도달 유지 | 통과 |

Fixture에는 다음 구조가 포함된다.

- `nav2_amc1`과 `picar_b_bridge`의 `geometry_msgs` 공유
- `/picar_b_bridge`의 `/cmd_vel`, `/picar/estop` 구독
- `/picar_b_bridge`의 `/picar/status` 발행
- `/picar_b_bridge`의 수동 승인 actuator 종단

따라서 D8·D2 로직 검증은 완료됐으며, 원본 artifact 수령 후 동일 3건을 실데이터로 재확인하는 단계만 남았다.

## 인터페이스 엣지 수 구분

- Stage 5 debug graph의 critical interface edge: `10 → 10`
- 전체 정적 인터페이스 edge `98`: 별도 `static_interface_graph.json`이 현재 저장소에 없어 재검증 보류
- 전체 CRG edge: `1047 → 1047`

서로 다른 범위의 수치이므로 `10`, `98`, `1047`을 같은 엣지 수로 혼용하지 않는다.
