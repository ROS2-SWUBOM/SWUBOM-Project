# 발표용 런타임 수치 — 봉인 공식 apt 캡처

출처: [2026-10-16_run09](../nav2_official_apt/2026-10-16_run09/).
기준선 `nav2-humble-apt-20261016-core-v1`, `core` profile.
환경은 ROS 2 Humble 공식 apt Nav2 + TurtleBot3 Gazebo이며, 소스 overlay를 사용하지 않았다.
보조 모델 및 diagnostic-updater 4.0.7은 공식 `.deb` 추출본을 사용했다.
전체 봉인 227개 파일을 재검증했으며, 아래 수치를 얻기 위한 재수집은 하지 않았다.

## 슬라이드에 넣을 비교표

| 시나리오 내 관측 | idle | navigating |
| --- | --- | --- |
| 관측 구간 (wall time) | 66.49초 | 120.01초 |
| `/cmd_vel` 메시지 수 | 0건 | 2,396건 |
| `/cmd_vel` 비영속도 메시지 수 | 0건 | 2,376건 |
| `/cmd_vel_nav` 메시지 수 | 0건 | 2,373건 |
| `/cmd_vel_nav` 비영속도 메시지 수 | 0건 | 2,366건 |
| navigation goal | 미전송 | 7회 수락, 6회 성공 완료; 마지막 1회는 종료 시 취소 요청 수락 |
| 관측 노드 / 패키지 귀속 완료 노드 | 26개 / 21개 | 26개 / 21개 |
| 소유 미지정 TF listener | 5개, raw 보존 | 5개, raw 보존 |
| lifecycle active | 시작·종료 각각 9/9 | 시작·종료 각각 9/9 |

21은 노드→패키지 매핑 건수이며, 21개 서로 다른 패키지라는 뜻이 아니다.
설치 인벤토리는 별도로 Nav2 38개 패키지 / 38개 SBOM component / 2,726개 파일 해시다.

## 발표 문구

> 공식 apt Nav2와 TurtleBot3 Gazebo의 두 시나리오를 관측했습니다.
> idle의 66.49초 구간에서는 /cmd_vel 메시지가 관측되지 않았고,
> navigating의 120.01초 구간에서는 2,396건이 관측됐습니다.
> goal 7회가 수락되어 6회가 완료됐으며, 마지막 goal은 관측 종료 시 취소 요청이 수락됐습니다.
> 각 시나리오에서 노드 26개를 관측했고, 근거가 확인된 21개만 패키지에 귀속했습니다.
> 이 결과는 해당 시뮬레이션 시나리오 내 런타임 관측입니다.

슬라이드 각주: “관측 구간·목적이 다른 시나리오의 메시지 수이며, 탐지 정확도나 일반 성능 비교가 아님.
실물 로봇 검증은 한계·향후 과제.”

## 원자료와 해석 주의

- 시간·traffic·노드: 각 시나리오의 `metadata.yaml`, `traffic_samples.json`,
  `runtime_graph.json`, `node_list.txt`, `unresolved_nodes.json`.
- goal: `navigation_goal_events_final.json`. status 4인 6건을 성공 완료로 세며,
  마지막 1건은 `cancel_accepted: true`다. 마지막 goal의 최종 CANCELED 상태는 기록되지 않았으므로
  “취소 완료를 관측했다” 또는 “7회 모두 완주”라고 쓰지 않는다.
- idle 0건은 그 관측 구간의 수신 결과다. idle 상태에서 항상 발행이 없다고 일반화하지 않는다.
- `core`에는 collision_monitor·keepout 확장 노드가 포함되지 않는다. RViz도 실행하지 않았다.
- v2 일치율 n=5는 별도 재대조 산출물의 인터페이스 관계 수다.
  공식 apt traffic 2,396건을 n으로 삼거나 두 결과를 합쳐 독립 표본을 늘리지 않는다.
- goal을 보냈다는 사실, endpoint가 존재한다는 사실, 실제 메시지가 흐른 사실은 서로 다른 근거다.

## 세연 담당 기여 문구

“공식 apt Nav2의 인벤토리·SBOM과 Gazebo idle/navigation 캡처를 수집·봉인하고,
노드 21개의 패키지 귀속 및 플러그인·리매핑 근거를 검토했다.
발표에는 재검증한 봉인 캡처 수치와 관측 범위를 제공했다.”
