# 세연 Week 3 — 서명 외 작업 완료

기준선 ID: `nav2-humble-apt-20261016-core-v1`.
기술 상태는 `complete`, 사람 서명 상태는 `pending_human_signatures`이다.
사람 승인은 요청에 따라 비워 두었다. 구현과 캡처 증거 커밋 `acd130a`는 GitHub의
[`feature/week3-baseline-approval`](https://github.com/ROS2-SWUBOM/SWUBOM-Project/tree/feature/week3-baseline-approval)
브랜치에 push했다.

전체 작업 결과는 [세연 Week 3 결과 정리본](SEYEON_WEEK3_RESULT.md)을 참고한다.

## 유효한 공식 apt 표본

[`2026-10-16_run09`](../nav2_official_apt/2026-10-16_run09/)를 사용한다.
이전 run01/run05는 실패 이력이다. run06~08도 성공 표본이 아니다.
run06~08 원본은 `/tmp/swubom-nav2-failed.Zz5pIP/`에 이동 보관했다.

| 확인 | 결과 |
| --- | --- |
| Nav2 apt 인벤토리/SBOM | 38 packages / 38 components, 설치파일 2,726개 hash |
| idle / navigating | 66.49초 / 120.01초 |
| goal | 7회 수락, 6회 성공, 관측 종료 시 1회 취소 수락 |
| navigation `/cmd_vel` | 2,396건 중 2,376건 비영속도 |
| navigation `/cmd_vel_nav` | 2,373건 중 2,366건 비영속도 |
| feedback | 11,894개, span 120.01초 |
| 최대 시작점 대비 변위 | 3.2374m (시뮬레이션) |
| graph / lifecycle | 26 observed / 21 mapped; 9/9 active |
| dynamic TF listener | 5개, package null로 raw 보존 |
| D9 plugin / remapping | 7/7 parameter + XML, 3/3 effective endpoint |
| binary ↔ inventory | Nav2 실행 바이너리 11개 SHA 일치 |
| 봉인 | 227 files, 재검증 통과 |
| 회귀 | 178 passed (추가 4개는 tampering/실패 run/goal 거절 오승인 방지) |

증거 파일:

- [`official_capture_verification.json`](official_capture_verification.json): 독립 검증 수치
- [`mapping_verification.json`](mapping_verification.json): 21 node 소유·host 근거와 검토 기록
- [`source_graph_review.json`](source_graph_review.json): final graph D8/D11/D9 및 평가 검증
- [`baseline_status.json`](baseline_status.json): 서명 제외 기술 완료 상태
- [`BASELINE_SHA256SUMS.json`](BASELINE_SHA256SUMS.json): 캡처 봉인·검토·문서·코드·Week 3 산출물을 연결한 전체 기준선 manifest
- [`source_final_cross_distribution_nav2_navigating.classified.json`](source_final_cross_distribution_nav2_navigating.classified.json): source-final과 apt 조건의 대조
- [`apt_install_static_nav2_navigating.classified.json`](apt_install_static_nav2_navigating.classified.json): apt 설치 인벤토리만의 대조

## 제어 경로

idle/navigation 모두 같은 endpoint 판정이다.

| 관계 | Week 3 source-final ↔ 공식 apt runtime | apt 설치 인벤토리만 ↔ runtime |
| --- | --- | --- |
| `controller_server → /cmd_vel_nav` | CONFIRMED, node remapping | CONFIRMED, keyword + remapping |
| `behavior_server → /cmd_vel` | CONFIRMED, source_call | RUNTIME_ONLY |
| `velocity_smoother → /cmd_vel` 발행 | RUNTIME_ONLY (기존 critical-filter remapping 한계) | CONFIRMED, keyword |
| `velocity_smoother ← /cmd_vel_nav` 구독 | CONFIRMED, source_call + remapping | 추출 근거 없음 |
| `collision_monitor → /cmd_vel_safe` | core profile에서 미기동 | core profile에서 미기동 |

source-final의 판정 가능 4개가 모두 확인됐다. RViz action client는 RViz 미실행으로
mapping 미해결이다. 반복 관측을 독립 인터페이스 표본으로 중복 집계하지 않는다.
기존 5 reachable findings는 소스 그래프 결과로 유지하며 apt에서 5개 취약점을
독립 검증했다는 의미로 사용하지 않는다.

apt Nav2 38개는 모두 설치돼 부분 빌드 문제를 피했다. 소스 패키지 40개 중
`nav2_graceful_controller`와 `nav2_system_tests`는 해당 apt 인벤토리에 없다.
실행하지 않는 라이브러리/메타패키지도 있으므로 38개 모두 runtime node가 생기는 것은 아니다.

## 실행 문제의 실제 원인과 수정

1. world 모델 경로 누락: 공식 `turtlebot3-gazebo` 모델 데이터를 제공했다.
2. dependency 버전 차이: 설치된 diagnostic-updater 4.0.6은 필요한 `.so`를
   제공하지 않아, 공식 4.0.7 `.deb`를 추출해 loader path로 제공했다.
3. 이전 process/포트 충돌: 전용 ROS domain 96과 Gazebo master port 11396을 사용한다.
4. `/clock` QoS 불일치: Gazebo best-effort publisher에 맞춰 sensor-data QoS로 수신한다.
   `use_sim_time=True`만으로는 QoS 불일치가 해결되지 않는다.
5. AMCL 초기화: clock/odometry와 initial-pose subscriber를 기다린 뒤,
   simulation timestamp와 양의 covariance로 1초 간격 3회 publish하고
   유한한 AMCL pose와 `map → odom` TF를 확인한다.
6. goal/traffic 검증 누락: CLI 종료 코드 대신 실제 action 수락·성공, feedback,
   비영속도 traffic·odometry·lifecycle·node-set 안정성을 완료 조건으로 사용한다.

run09는 이 조건을 모두 통과했다. 시스템 apt 설치는 변경하지 않았고,
보조 공식 `.deb` 2개의 버전·SHA는 `input_files.json`, 추출파일 hash는
`extra_apt_manifest.json`, 실행 환경은 `provenance.json`에 있다.

## 재검증

저장소 root에서 실행한다. ROS simulation을 다시 띄우지 않고 봉인과 원본 일관성을 검증한다.

```bash
python3 scripts/verify_official_nav2.py evidence/nav2_official_apt/2026-10-16_run09
pytest -q
```

검토·대조 산출물을 새 디렉터리에 재생성하려면:

```bash
python3 scripts/review_week3_baseline.py \
  --capture evidence/nav2_official_apt/2026-10-16_run09 \
  --out output/week3_baseline_recheck
```

## 새 공식 apt 캡처 재실행

ROS Humble/Gazebo/apt Nav2가 설치된 Ubuntu Jammy에서 실행한다. source workspace를
source하지 않는다. 수집기가 apt 환경으로 interpreter를 다시 실행한다.
관리자 권한이 없는 환경에서는 공식 보조 의존성을 다음처럼 준비한다.
아래 버전은 이번 캡처에서 실제 사용한 버전이다. 저장소에서 해당 버전이 보존돼 있어야 한다.

```bash
task_deps=$(mktemp -d /tmp/swubom-nav2-official.XXXXXX)
cd "$task_deps"
apt download ros-humble-turtlebot3-gazebo=2.3.8-1jammy.20260915.233431
apt download ros-humble-diagnostic-updater=4.0.7-1jammy.20260907.223805
dpkg-deb -x ros-humble-turtlebot3-gazebo_2.3.8-1jammy.20260915.233431_amd64.deb tb3
dpkg-deb -x ros-humble-diagnostic-updater_4.0.7-1jammy.20260907.223805_amd64.deb diagnostic
cd /home/swubom/swubom_week3_baseline
python3 scripts/capture_official_nav2.py \
  --turtlebot3-model-root "$task_deps/tb3/opt/ros/humble" \
  --extra-apt-prefix "$task_deps/diagnostic/opt/ros/humble" \
  --apt-archive "$task_deps/ros-humble-turtlebot3-gazebo_2.3.8-1jammy.20260915.233431_amd64.deb" \
  --apt-archive "$task_deps/ros-humble-diagnostic-updater_4.0.7-1jammy.20260907.223805_amd64.deb" \
  --out evidence/nav2_official_apt/NEW_CAPTURE_ID
```

실행은 보통 수분 걸린다. 기본 navigation 관측은 120초이며 CLI graph 수집이
동시에 수행된다. 중단되거나 완료 조건을 통과하지 못하면 실패 증거로 보관한다.
새 run을 받은 뒤 독립 verifier가 통과해야 표본으로 사용한다.

## 남은 사람 작업

서명만 남았다. [기준선 승인표](../week3/baseline_design.md)의 재희 기술 검토,
세연 기준선 관리, 최종 승인 행을 실제 승인자가 채운다.
이번 자동 검토 기록은 사람의 검토·서명을 대체하지 않는다.
commit, Git SHA, SHA-256 봉인은 승인자 신원을 증명하는 서명이 아니다.
