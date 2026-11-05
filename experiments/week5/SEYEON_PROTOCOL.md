# 세연 E1~E5 사전 고정 계획 — 2026-11-06

E1~E4 조건은 E1 주행 전에 `0f54ec4`에 고정했다. E5의 IMU 대상과 변경값은 E1 세 실행 뒤, E5 실행 전에 별도 확정했다. 최상위 판정 규칙은 `DECISIONS.md`를 따른다.

## 입력·탐지 경로

- 작업 브랜치: `feature/week4-reconcile`; 정확한 실행 커밋은 각 `record.json`에 기록한다.
- 실행: 공식 apt ROS Humble/Nav2/Gazebo, `nav2_bringup/tb3_simulation_launch.py`, `use_composition:=False`, `use_rviz:=False`, `use_sim_time:=True`, `params_file:=<실험 복사본의 절대경로>`.
- 원본: `/opt/ros/humble/share/nav2_bringup/params/nav2_params.yaml`. 파일 소유자는 `ros-humble-nav2-bringup`이며, 실제 `/velocity_smoother`가 이 파일의 `max_velocity`를 읽는지 GetParameters로 확인한다.
- 대상 파일의 원본 SHA-256: `21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380`.
- Stage 4는 `tools_week5/scan_integrity.py`가 봉인된 원본과 실제 실험 복사본을 해시 비교한 Stage 2 입력을 생성한 뒤 `scripts/run_stage4.py`를 호출한다. `finding_origin=REAL`은 이 경로를 실행했음을 뜻한다. `verify_sha.sh` 출력만으로 finding이라고 하지 않는다.
- 소유 패키지 `nav2_bringup`과 설정 소비 노드 `/velocity_smoother`를 구분한다. CRG 입력에 파일→노드 소비 관계가 없으면 도달성은 `GRAPH_EVIDENCE_MISSING`으로 보고한다.

## 변조 조건

| ID | 파일 상태 | 예상 무결성 | 런타임 비교 |
| --- | --- | --- | --- |
| E1 | 봉인 원본 바이트를 복사 | MATCH | 기준 주행 |
| E2 | 원본 끝에 `# WEEK5 E2 comment-only change` 한 줄 추가 | MISMATCH | 행동 변화 없는지 확인 |
| E3 | 원본의 `velocity_smoother.ros__parameters.max_velocity[0]`만 `0.26`에서 `0.078`로 변경 | MISMATCH | 양의 선속도 제한 확인 |
| E4 | E3 후 원본 바이트 그대로 복원 | MATCH | E1 해시와 주행 비교 |
| E5 | 봉인된 `waffle.model`의 IMU 센서 z축 각속도 noise `<mean>` 한 곳만 `0.0`→`0.2`로 변경 | MISMATCH | `/imu` 변화, `/cmd_vel` 제어 무영향 검토 |

E3의 `0.078`은 실제 GetParameters에서 확인한 원본 선속도 상한 `0.26`의 30%다. `max_velocity[1:]`와 `min_velocity`, 다른 YAML 필드는 유지한다. 원본 값을 결과를 본 뒤 조정하지 않는다.

## 반복·판정

- E1~E5 각 n=3. 모든 실행은 독립된 시뮬레이터 시작과 같은 시작 위치 `(-2.0,-0.5)`를 사용한다. NavigateToPose 목표는 `(1.5,-0.5)`와 시작점 복귀를 교대로 반복한다.
- 각 실행은 초기화·관리 노드 9/9 활성화 후 90초 관측한다. `/cmd_vel`, `/cmd_vel_nav`, `/odom`, 목표 수락·피드백을 저장한다. 초기화 실패나 관측 중단은 `INVALID`로 기록하며 표본 수에 넣지 않는다.
- E3의 1차 지표는 `/cmd_vel`의 양의 선속도 `linear.x` p95다. E3 `CHANGED`는 E1의 동일 번호 실행보다 각 0.05 m/s 이상 낮고 E3 p95가 0.10 m/s 이하인 경우에만 인정한다. **3회 모두** 같은 방향이어야 한다. 충족하지 않으면 결과를 있는 그대로 기록한다. `/odom` 이동거리와 목표 피드백은 별도 지표이며 구조적 도달성을 대체하지 않는다.
- E2의 행동 무변화와 E4의 복원은 명령·오도메트리 분포 및 SHA를 근거로 판단한다. 시뮬레이터 변동성을 고려해 정량 수치와 판단 이유를 모두 남긴다.
- E5 원본은 `/opt/ros/humble/share/nav2_bringup/worlds/waffle.model` (`ros-humble-nav2-bringup` 소유, SHA-256 `4c57fc31210114cef24ec88408c07a53ece8497c32a0377666e9bc18a3eca30c`)이고 `_sealed/E5_original/`에 봉인한다. 실행은 `robot_sdf:=<실험 복사본>`으로 실제 Gazebo가 변경 파일을 읽게 한다. 변경 구간은 `turtlebot3_imu`의 `/imu` 발행 센서에 한정하며, 런타임에서 `/imu` 구독자가 0명인지 확인한다. 무변조 원본은 `<mean>0.0</mean>`, E5의 유휴 `/imu` 각속도 z 평균 예상 범위는 `0.10~0.30 rad/s`다. 한 SDF 파일에 diff-drive 플러그인도 공존하므로 파일 단위 CRG가 세부 센서 구간을 구분하지 못하면 비도달로 강제하지 않고 `GRAPH_EVIDENCE_MISSING` 또는 오탐 근거로 보고한다.
- `runtime_effect_gt`는 제어 출력(`/cmd_vel`, `/odom`)에 대한 변화다. E5는 `/imu` 자체의 변화와 제어 출력의 무변화를 각각 기록한다.
- 세연과 재희의 GT는 CRG 결과를 보기 전에 각각 작성하고 은아가 검토한다. CRG 결과는 GT 확정 후 제출한다.

## 준비 실행 확인

- `_preflight/nav2_run01/summary.json`: Gazebo 9/9 활성화, `/velocity_smoother`의 관측 `max_velocity=[0.26,0.0,1.0]`, `/cmd_vel_nav` 구독 및 `/cmd_vel` 발행.
- `_preflight/integrity/verification.json`: 실제 설치 YAML의 정상→주석 변경→복원 결과가 MATCH→MISMATCH→MATCH. 이 확인은 E1/E2/E4의 반복에 포함하지 않는다.
- 공유 폴더가 연결되지 않아 대용량 증거는 우선 이 컴퓨터의 `output/week5/evidence`에 묶고 SHA-256과 현재 경로를 `record.json`에 기록한다. 공유 폴더 사용 가능 시 같은 해시를 확인한 후 지정 경로로 옮긴다.
