# SWUBOM 3주차 세연 작업 결과

## 한 줄 요약

Week 3 기준선을 승인 가능한 형태로 정리하고, 공식 apt Nav2에서 idle과 navigation을 실제 수집했다. 38개 패키지의 인벤토리와 SBOM, 120초 navigation 증거, 정적·런타임 대조 결과를 확보했으며 전체 테스트 178개를 통과했다. 서명을 제외한 기술 작업은 완료됐고, 사람 검토·승인 서명은 대기 중이다.

## 담당 범위와 완료 상태

세연 파트의 목표는 기준선 승인 준비와 공식 배포본 표본 수집이다. 소스 워크스페이스의 부분 빌드 조건을 피하기 위해 공식 `ros-humble-navigation2` 설치본을 사용하고, 기존 Week 3 그래프를 새 실행 조건에서 대조했다.

| 담당 항목 | 결과 |
| --- | --- |
| 기준선 설계와 증거 고정 | 완료 |
| 노드 소유 매핑 기술 검토 | 21개 완료 |
| effective remappings 기록과 확인 | 3개 완료 |
| plugin composition 기록과 확인 | 7개 완료 |
| 공식 apt 배포본 수집 | idle과 navigation 2개 시나리오 완료 |
| 원본 덤프와 파생 그래프 대조 | 완료 |
| SHA 봉인과 독립 검증 | 완료 |
| 정적·런타임 비교 및 인계서 | 완료 |
| GitHub 공유 | `feature/week3-baseline-approval` 브랜치에 push 완료 |
| 사람 검토와 승인 서명 | 대기 |

재희의 D8·D11·D9 구현과 민서의 frozen 입력 복구·SCTS 재측정은 인계받은 결과다. 세연 파트에서는 두 브랜치를 통합해 재검증하고, 새 공식 apt 표본과 매핑·무결성 증거를 추가했다.

## 완료한 작업

1. 재희의 `feature/crg-semantics-week2` (`9f63788`)와 민서의 `feature/week3-reconcile` (`9e01575`)를 전용 기준선 브랜치에 통합했다.
2. `baseline_design.md`에 입력 해시, 최종 그래프·Stage 5 평가, 예외 사유, 매핑과 승인 기록을 정리했다.
3. 소스 overlay를 배제한 공식 apt 수집기를 만들고 설치 패키지 소유 파일에서 Stage 2 인벤토리와 CycloneDX SBOM을 생성했다.
4. Gazebo 모델·라이브러리 의존성, 실행 충돌, clock QoS와 AMCL 초기화를 수정했다.
5. 기존 2주차의 `rclpy` 관측 흐름으로 initial pose, lifecycle, action, traffic, feedback, odometry를 수집했다.
6. plugin XML과 live parameter 7개, node 소유 매핑 21개, remapping 3개를 기술 검토했다.
7. 원본 node-info 덤프에서 그래프를 재구성하고, 저장된 그래프·메타데이터·traffic 집계·파일 SHA와 대조했다.
8. apt 설치 인벤토리만의 정적 그래프와 기존 source-final 그래프를 각각 공식 런타임에 대조하고 결과표를 생성했다.
9. 변조된 증거, 실패한 run, goal을 거절당한 snapshot을 완료 표본으로 오승인하지 않도록 검증 테스트 4개를 추가했다.

## 공식 배포본 수집 결과

기준선 ID는 `nav2-humble-apt-20261016-core-v1`, 유효한 캡처는 `2026-10-16_run09`이다. 수집일은 2026-10-16 KST이며 기본 `core` 시뮬레이션 profile을 사용했다.

| 항목 | 결과 |
| --- | --- |
| apt Nav2 설치 인벤토리 | 38개 패키지, 수집 범위 38/38 설치 |
| SBOM | 38 components |
| 설치파일 hash | 2,726개 |
| idle 관측 시간 | 66.49초 |
| navigation 관측 시간 | 120.01초 |
| idle `/cmd_vel`과 `/cmd_vel_nav` traffic | 모두 0건 |
| navigation `/cmd_vel` | 2,396건, 비영속도 2,376건 |
| navigation `/cmd_vel_nav` | 2,373건, 비영속도 2,366건 |
| navigation goal | 7회 수락, 6회 완주, 관측 종료 시 마지막 1회 취소 수락 |
| navigation feedback | 11,894개, 관측 span 120.01초 |
| 시작점 대비 최대 변위 | 3.2374m, 시뮬레이션 odometry 기준 |
| 각 시나리오 관측 노드 | 26개 |
| 패키지 소유 매핑 노드 | 21개 |
| 소유 미지정 노드 | 동적 TF listener 5개, raw 증거에 보존 |
| Stage 2 소유 런타임 노드 | 15개, 서로 다른 Nav2 패키지 12개 |
| lifecycle | 각 시나리오 시작·종료 모두 9/9 active |
| 매핑된 노드의 endpoint 관계 | 각 시나리오 242개, 수집기 인프라 필터 적용 기준 |
| runtime binary와 static inventory | Nav2 실행 프로세스 11개 바이너리 SHA 일치 |
| 캡처 봉인 | 227개 파일 SHA 검증 통과 |

Nav2 바이너리는 `/opt/ros/humble`의 공식 apt 설치본을 사용했다. 모델은 공식 `turtlebot3-gazebo` 2.3.8, 추가 라이브러리는 공식 `diagnostic-updater` 4.0.7 `.deb`에서 추출해 제공했다. 시스템 apt 설치를 변경하지 않았으며 보조 archive 버전·SHA와 추출파일 hash를 별도로 기록했다.

근거: [캡처 검증 결과](official_capture_verification.json), [원본 캡처](../nav2_official_apt/2026-10-16_run09/), [goal 기록](../nav2_official_apt/2026-10-16_run09/navigation_goal_events_final.json).

## 매핑과 plugin composition 검토

실행파일과 launch, 라이브러리·헤더, Gazebo 모델 plugin 및 패키지 소유 근거를 연결해 노드 매핑 21개를 기술 검토했다. 자동 검토 결과와 사람 승인 필드는 구분해 기록했다.

| 검토 구분 | 확인 결과 |
| --- | --- |
| node와 package 소유 관계 | 21개 기술 검토 완료 |
| `controller_server` 발행 리매핑 | `/cmd_vel → /cmd_vel_nav` 확인 |
| `velocity_smoother` 구독 리매핑 | `/cmd_vel → /cmd_vel_nav` 확인 |
| `velocity_smoother` 발행 리매핑 | `/cmd_vel_smoothed → /cmd_vel` 확인 |
| `nav2_controller` plugin | `general_goal_checker → controller_server` |
| `dwb_core` plugin | `FollowPath → controller_server` |
| `nav2_behaviors` plugins | `spin`, `backup`, `drive_on_heading`, `assisted_teleop`, `wait` → `behavior_server` |

plugin 매핑 7개는 설치된 plugin XML과 live host parameter가 모두 일치했다. 동적 TF listener의 package는 추측해 채우지 않았다.

근거: [매핑 기술 검토](mapping_verification.json), [live plugin 구성](../nav2_official_apt/2026-10-16_run09/plugin_composition.json), [노드별 리매핑](../nav2_official_apt/2026-10-16_run09/effective_remappings.json).

## 정적 런타임 대조 결과

| 대조 조건 | 정적 인터페이스 엣지 | 판정 가능 | 확인 | 미해결 매핑 |
| --- | --- | --- | --- | --- |
| 기존 Week 3 source-final ↔ 공식 apt runtime | 5개, source_call | 4개 | 4/4, 1.00 | 1개 |
| apt 설치 인벤토리 정적 그래프 ↔ 공식 apt runtime | 11개, keyword | 2개 | 2/2, 1.00 | 9개 |

idle과 navigation에서 같은 endpoint 대조 결과를 얻었다. source-final의 미해결 1개는 실행하지 않은 RViz의 `/navigate_to_pose` action client다. apt 설치 인벤토리의 2/2는 keyword 근거와 작은 판정 가능 분모에 한정된 값이다.

| 제어 관계 | 기존 source-final ↔ 공식 apt runtime | apt 설치 인벤토리 정적 그래프 ↔ runtime |
| --- | --- | --- |
| `controller_server → /cmd_vel_nav` | CONFIRMED, source_call과 remapping | CONFIRMED, keyword와 remapping |
| `behavior_server → /cmd_vel` | CONFIRMED, source_call | RUNTIME_ONLY |
| `velocity_smoother → /cmd_vel` 발행 | RUNTIME_ONLY, 기존 critical-filter remapping 한계 | CONFIRMED, keyword |
| `velocity_smoother ← /cmd_vel_nav` 구독 | CONFIRMED, source_call과 remapping | 추출 근거 없음 |
| `collision_monitor → /cmd_vel_safe` | core profile에 포함되지 않음 | core profile에 포함되지 않음 |

apt 수집 범위의 38개는 모두 설치됐지만, 소스 그래프 40개 중 `nav2_graceful_controller`와 `nav2_system_tests`는 해당 apt 인벤토리에 없다. 라이브러리와 메타패키지는 독립 런타임 노드를 갖지 않을 수 있다.

apt 설치 인벤토리 그래프는 설치파일을 분석한 결과이고, 기존 source-final은 인계받은 소스 분석 결과다. 공식 apt에서 C++ 구현 소스를 다시 추출한 결과로 혼동하지 않는다. 이번 확보분은 다른 배포 조건에서의 반복 관측 표본이며 기존 인터페이스 n=4와 합쳐 독립 표본 n=8로 계산하지 않는다.

근거: [source-final 대조표](source_final_cross_distribution_nav2_navigating.md), [apt 설치 인벤토리 대조표](apt_install_static_nav2_navigating.md).

## 실행 문제 해결 내역

| 문제 | 조치와 확인 |
| --- | --- |
| Gazebo world와 robot 모델 경로 누락 | 공식 TurtleBot3 Gazebo 모델을 제공해 robot spawn 성공 |
| lifecycle manager의 `libdiagnostic_updater.so` 의존성 | 공식 4.0.7 `.deb` 추출 라이브러리를 loader path로 제공 |
| 이전 실행의 process와 포트 충돌 | 전용 ROS domain 96, Gazebo master port 11396 사용 |
| `/clock` 메시지 수신 실패 | best-effort publisher와 맞는 sensor-data QoS로 구독 |
| AMCL pose와 TF 초기화 실패 | clock·odometry·subscriber 확인 후 simulation timestamp와 양의 covariance로 initial pose 3회 발행 |
| endpoint snapshot만으로 완료 처리될 가능성 | 실제 goal 수락·성공, feedback, 비영속도 traffic, odometry, lifecycle과 노드 집합 안정성을 완료 조건으로 확인 |

최종 run에서는 AMCL의 유한한 pose와 `map → odom` TF를 확인한 후 navigation을 시작했다. 이전 실패 run은 완료 표본에서 제외했다.

## 회귀와 인계 산출물 재검증

| 항목 | 결과 |
| --- | --- |
| 전체 테스트 | 178 passed |
| 추가 공식 캡처 검증 테스트 | 4개 통과 |
| 원본 덤프에서 파생 그래프 재구성 | 저장 그래프와 일치 |
| 캡처 파일 봉인 | 227개 일치 |
| 기준선 문서와 코드 및 인계 산출물 연결 | 전체 기준선 SHA manifest에 기록 |
| 인계된 Stage 5 평가 | 11/11 scenarios, 14/14 cases |
| 인계된 최종 그래프 | 236 nodes, 1,056 edges |
| 인계된 critical interface 도달 후보 | 5개, 보고 경로 8개 |
| 최종 그래프의 critical interface 근거 | source_call 5개, keyword 0개 |
| D9 구성 엣지 | 7개 |
| `package_depends_on` 포함 보고 경로 | 0개 |

인계된 5개 finding은 기존 소스 그래프의 도달 가능 후보 수다. 공식 apt 캡처가 취약점 5개를 새로 확정했다는 뜻은 아니다.

근거: [회귀 결과](regression_result.json), [소스 그래프 검토](source_graph_review.json), [전체 기준선 manifest](BASELINE_SHA256SUMS.json).

## 산출물과 GitHub

- 브랜치: [`feature/week3-baseline-approval`](https://github.com/ROS2-SWUBOM/SWUBOM-Project/tree/feature/week3-baseline-approval)
- 구현과 캡처 증거 기준 커밋: `acd130a`
- 기준선 설계와 승인표: [`evidence/week3/baseline_design.md`](../week3/baseline_design.md)
- 공식 apt 캡처: [`evidence/nav2_official_apt/2026-10-16_run09`](../nav2_official_apt/2026-10-16_run09/)
- 검토와 대조 결과: [`evidence/week3_baseline_audit`](./)
- 실행·재검증 절차: [`HANDOFF.md`](HANDOFF.md)
- 수집기: [`capture_official_nav2.py`](../../scripts/capture_official_nav2.py)
- rclpy 관측기: [`official_nav2_observer.py`](../../scripts/official_nav2_observer.py)
- 독립 검증기: [`verify_official_nav2.py`](../../scripts/verify_official_nav2.py)
- 기준선 검토와 대조 재생성: [`review_week3_baseline.py`](../../scripts/review_week3_baseline.py)

주요 SHA-256:

| 대상 | SHA-256 |
| --- | --- |
| 공식 apt Stage 2 | `7c20e9e4ef8ce0e3b9f681f1bdf13ae90e41efacbbdd8ca024bea947a47d074c` |
| 공식 apt SBOM | `e2a4850723f044ef68604618501936ba499cddb2ad6b9db662cf8bb13114409e` |
| 공식 apt 캡처 봉인 | `695023d73322273cd3b6354b55b5abd17737510a431a56ccf8b217484234f715` |

## 다음 담당자 인계와 남은 승인

- 민서: 공식 apt 표본의 provenance와 package 범위를 기준으로 새 비교 조건을 재현할 수 있다. 재실행 절차는 인계서에 있다.
- 은아: 공식 apt 수집 수치와 source-final 대조 4/4를 결과표에 반영할 수 있다. `core`와 `extended20`, 반복 관측과 독립 표본 수를 구분한다.
- 재희: D9 plugin 7개와 remapping 3개의 live 근거를 검토할 수 있다. 기존 velocity_smoother critical-filter remapping 한계는 후속 개선 과제로 유지한다.
- 사람 승인: 실제 검토자가 기준선 승인표의 재희·세연·최종 승인 행을 채운다.

기술 완료 상태는 `complete`이고 승인 상태는 `pending_human_signatures`다. 두 시나리오 내 부분 관측 표본이라는 범위를 유지하며, 자동 기술 검토와 SHA 봉인은 사람 서명으로 표현하지 않는다.
