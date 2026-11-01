# Nav2 Week 3 기준선 설계 및 승인 기록

세연 담당 범위의 전체 작업과 결과는 [Week 3 결과 정리본](../week3_baseline_audit/SEYEON_WEEK3_RESULT.md)에 정리했다.

## 상태

**Week 3 동결 스냅샷 승인 완료 — 2026-11-01 세연 사용자 요청에 따라 대리 기록.** 공식 apt 캡처의 idle/navigation,
원본 재대조, 인벤토리·SBOM 무결성, 매핑 기술 검토를 완료했다.
승인 대상은 `acd130ade9760da986d05d186a1a8d849dc54810`에 보존된
`nav2-humble-apt-20261016-core-v1`이며, 변경 중인 브랜치 HEAD 전체가 아니다.
자동 검증과 사용자 승인 요청에 따른 대리 기록을 구분한다.
현재 승인 기록은 [세연 Week 4 승인 기록](../week4_seyeon/approval_record.json)을 따른다.
기존 `week3_baseline_audit`의 `human_signoff: null` 등은 당시의 기술 검토 기록으로 보존한다.

## 승인 스냅샷과 현재 브랜치의 차이

동결 커밋의 `BASELINE_SHA256SUMS.json` 58개 항목과 공식 apt 캡처 봉인 227개 파일을
다시 검증했다. 동결 manifest SHA-256은
`a83cec969d4f7ba689951b2bb1c6962aad93396c6dc9da4b8635caa3d81e097e`이다.
재검증 결과와 실행 절차는 [세연 Week 4 인계서](../week4_seyeon/README.md)에 있다.

현재 브랜치의 `config/critical_interfaces_nav2_d9.yaml`에는 Week 4 설정 참조가
추가되어 아래 동결 해시와 다르다. 이 파일로 재생성한 결과는 이번 Week 3 승인에
포함하지 않는다. 동결 설정은 위 커밋의 동일 경로를 사용한다.
현재의 ablation 문서·승인표도 이후 문서 갱신을 포함한다.
이 차이를 감추기 위해 과거 manifest를 다시 봉인하지 않는다.

## 고정 대상

| 항목 | 값 |
| --- | --- |
| 기준선 범위 | Nav2 40 finding의 Stage 5 critical-interface 도달성 |
| frozen Stage 2 SHA-256 | `4bd5bd552c5a6649ceac819fa6a60bb39db8a505632f35915e75f0069635ccd6` |
| Stage 4 provenance | semantic-equivalent (`40/40` normalized finding signature 일치). 원본 byte artifact가 아님 |
| 재생성 Stage 4 SHA-256 | `2acf107c1e8abf6a7a2bcf7524a32c605e0f1b8a8912e31d6a73703424ca0d58` |
| final Stage 5 실제 enriched Stage 2 입력 SHA-256 | `b272976917e9803aa63e83c5c509c2df9fd4f984a569ffafcf31ae0bcc12f677` (frozen 원본에 소스 추출 결과를 병합한 입력) |
| 최종 그래프 | [`graph_final.json`](graph_final.json), SHA-256 `cbe75e205fa1e1d1de5fbf2f6e3eb694cdb7c247b0c8c277fffdc5d420dff4b9` |
| 최종 Stage 5 결과 | [`stage5_final.json`](stage5_final.json), SHA-256 `e8420d488e576596f582a4b9a3844ed5745b3c219ab410acb7d55b83edb25500` |
| 최종 평가 | [`stage5_eval_final.json`](stage5_eval_final.json), SHA-256 `531516163f8c6aa2f0362bf598274ed56934aca9d23cfa030320906af592eed2` |
| D9 구성 설정 | [동결 커밋의 `critical_interfaces_nav2_d9.yaml`](https://github.com/ROS2-SWUBOM/SWUBOM-Project/blob/acd130ade9760da986d05d186a1a8d849dc54810/config/critical_interfaces_nav2_d9.yaml), SHA-256 `ad23ebb0e5b78194e79009da3471d7a2b3954a8a826cac6b51b199d5949b5948` |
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
구성 매핑이다. 이번 공식 apt 캡처에서 plugin XML과 live host parameter 7/7을
기술 검증했다. 사람의 매핑 승인은 아래 서명란에서 별도로 기록한다.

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
| 현재 병합 기준 전체 테스트 (공식 캡처 검증·실패 재현 검사 포함) | 178 passed |

세부 ablation은 [`ablation_d8_d11_d9.md`](ablation_d8_d11_d9.md), 런타임 재대조는
[`week3_summary.md`](../week3_reconcile/week3_summary.md), checksum chain은
[`SHA256SUMS.txt`](../week3_reconcile/SHA256SUMS.txt)를 따른다.

## 공식 apt 배포본 수집 상태

2026-10-16 (KST)에 공식 apt Nav2 캡처를 완료했다.
기준선 ID는 `nav2-humble-apt-20261016-core-v1`이다.
[`2026-10-16_run09`](../nav2_official_apt/2026-10-16_run09/)가 유효한 표본이며,
이전 실패 run은 완료 표본으로 사용하지 않는다. Nav2 실행은 `/opt/ros/humble` 설치본,
보조 모델 및 diagnostic-updater 4.0.7은 공식 `.deb` 추출본을 사용했다.
보조 의존성의 archive SHA·버전 및 파일 hash도 함께 보관했다.

| 검증 | 결과 |
| --- | --- |
| apt Nav2 package inventory | 38/38 설치, 파일 2,726개 해시 및 38 component SBOM |
| source overlay | 미사용 (`AMENT_PREFIX_PATH=/opt/ros/humble`), 보조 apt 추출 의존성 명시 |
| Gazebo factory / robot spawn | 성공 (`SpawnEntity: Successfully spawned entity`) |
| idle 관측 | 66.49초, `/cmd_vel` 0건 |
| navigation 관측 | 120.01초, goal 7회 수락·6회 완주, 종료 시 마지막 goal 정상 취소 |
| `/cmd_vel` traffic | 2,396건, 비영속도 2,376건 |
| `/cmd_vel_nav` traffic | 2,373건, 비영속도 2,366건 |
| navigation feedback | 11,894개, 120.01초 span |
| 시뮬레이션 최대 시작점 변위 | 3.2374m |
| node graph | 각 시나리오 26개 관측, 21개 매핑, TF listener 5개 소유 미지정(raw 보존) |
| lifecycle | 각 시나리오 시작/종료 9/9 active |
| D9 매핑 및 remapping | plugin 7/7 live parameter + XML 일치, remapping 3/3 endpoint 확인 |
| static/runtime binary 연결 | 실행 Nav2 process 11개 바이너리 hash가 인벤토리와 일치 |
| artifact seal | 227 files, SHA-256 및 raw/derived 재검증 통과 |
| seal SHA-256 | `695023d73322273cd3b6354b55b5abd17737510a431a56ccf8b217484234f715` |

기술 검토 결과는 [`official_capture_verification.json`](../week3_baseline_audit/official_capture_verification.json),
node 매핑 21개 검토는 [`mapping_verification.json`](../week3_baseline_audit/mapping_verification.json),
완료 상태는 [`baseline_status.json`](../week3_baseline_audit/baseline_status.json)에 기록했다.

## 공식 배포본 비교의 해석

- 소스 그래프 40개 패키지 중 공식 apt에 설치된 대응 패키지는 38개이며,
  `nav2_graceful_controller`, `nav2_system_tests`가 없다. apt 수집 범위 38개는 모두 설치됐다.
- apt 설치본은 `.cpp` 구현 소스를 제공하지 않으므로, 설치 인벤토리만의 정적 그래프와
  Week 3 source-final 그래프를 분리해서 대조했다. 기존 source-final을 apt에서 다시
  추출한 그래프로 표현하지 않는다.
- source-final ↔ apt runtime 대조: 각 시나리오 판정 가능 4개 중 4개 확인(1.00),
  RViz 미실행으로 1개 mapping 미해결. 이 표본 4개는 같은 인터페이스의 다른 조건
  반복 관측이므로 기존 n=4에 더해 독립 표본 n=8이라고 주장하지 않는다.
- apt 설치 인벤토리만의 그래프: keyword 11개 중 판정 가능 2개가 확인되고
  9개 mapping 미해결. source-call 0개이므로 강한 소스 근거로 해석하지 않는다.
- 공식 캡처는 기본 `core` profile이다. `collision_monitor`와 keepout 확장 노드는
  이 profile에 포함되지 않는다. 이전 `extended20`과 수치를 합산하지 않는다.
- 본 결과는 두 시나리오 내 부분 관측이다. ML 학습·탐지기 구현은 이번 완료 범위가 아니다.

재실행 절차와 제어 경로 표는 [`공식 배포본 인계서`](../week3_baseline_audit/HANDOFF.md)를 따른다.

## 승인 기록

| 역할 | 검토 범위 | 승인자 | 승인 시각 (KST) | 서명/commit |
| --- | --- | --- | --- | --- |
| 자동 기술 검토 (Codex) | 공식 apt capture, artifact hash, D8/D11/D9, 매핑 21개·plugin 7개·remapping 3개 | 완료 (자동 검토, 사람 승인 아님) | 2026-10-16 | `week3_baseline_audit`의 봉인 manifest |
| 기술 검토자 (재희) | D9 7개 plugin-host mapping, D11 제외 정책 | 한재희 | 2026-10-27 11:55 KST | 기존 승인 `e47b314` |
| 기준선 관리자 (세연) | 동결 스냅샷 artifact hash, 범위, 예외 사유, 문서 완결성 | 세연 (사용자 요청에 따른 Codex 대리 기록) | 2026-11-01 KST | [승인 기록](../week4_seyeon/approval_record.json) |
| 최종 승인자 | 위 Week 3 동결 스냅샷의 기준선 사용 승인 | 세연 (사용자 요청에 따른 Codex 대리 기록) | 2026-11-01 KST | [승인 기록](../week4_seyeon/approval_record.json) |

승인은 위 세 행에 기록된 동결 스냅샷에 한해 유효하다. 그래프/config/hash가 달라진
산출물은 새 기준선 ID와 새 승인 기록이 필요하다. 이 기록은 사용자 지시에 따른
승인 기입이며, 자동 검증자가 사람의 직접 검토나 암호학적 전자서명을 수행했다는 뜻이 아니다.
