# 세연 → 은아 인수인계: Gazebo 통제 변조 실험(E1~E5) · 영상 · 대시보드 시연 · PiCar-B

작성 2026-12-01 · 세연 · 기준 `main`

이 문서의 모든 수치는 저장소 원본 파일에서 다시 확인한 값이다. 링크는 저장소 상대 경로라 GitHub(`ROS2-SWUBOM/SWUBOM-Project`, `main`)에서도 그대로 열린다.

---

## 0. 먼저 읽을 것

### 외울 숫자 3개와 그 출처

| 숫자 | 뜻 | 어디서 어떻게 |
|---|---|---|
| **유효 15회** | E1~E5 × 각 3회 (11/6 실행) | 각 실행 `record.json` 의 `validity: VALID`. E5 는 5번 시도 중 3번 유효 |
| **p95 0.260 → 0.078 m/s** | E3 에서 실제 제어 명령(`/cmd_vel`) 선속도 상위 5% 지점이 설정값 그대로 내려감 | 90초 동안 받은 `/cmd_vel` 약 1,800개의 `linear.x` 를 정렬해 95% 위치 값. 15회 모두 원본 표본으로 재계산해 일치 확인 |
| **70%** | E3 p95 감소율 | (0.260 − 0.078) ÷ 0.260 = 0.70. 0.078 은 원래 상한 0.26 의 30% 로 **실행 전에 정한 값** |

### 말하는 원칙

- 사실은 빼지 않는다. 대신 한계를 먼저 꺼내지 않고, 질문이 오면 아래 9장의 "이렇게 말하기"로 답한다.
- 문서에 없는 것을 있다고 말하지 않는다 (예: "PiCar 실물로 변조 영향을 측정했다" → 하지 않았다).

### 발표 정리 형식: 목적 · 데이터셋 선정 기준 · 결과의 의미 · 한계

**목적**
설치된 ROS 2 패키지 파일이 변조됐을 때 두 가지를 **분리해서** 확인한다. (1) Stage 4 무결성 검사가 변조를 탐지하는가. (2) 그 변조가 실제 로봇 제어 출력(`/cmd_vel`)까지 영향을 주는가. (2)의 측정 결과는 CRG 도달성 판정을 채점할 Ground Truth 근거가 된다.

**데이터셋(실험 조건) 선정 기준**
- 공개 벤치마크가 아니라 **직접 설계한 통제 실험**이다. 대신 누구나 재현할 수 있도록 **공식 apt Nav2(1.1.20)와 Nav2 공식 TurtleBot3 시뮬레이션을 수정 없이** 썼다.
- 다섯 조건은 "탐지 여부 × 제어 영향 여부" 조합을 하나씩 채우도록 골랐다.

| 조건 | 탐지 | 제어 영향 | 왜 넣었나 |
|---|:-:|:-:|---|
| E1 원본 | ✗ | — | 기준선 |
| E2 주석만 변경 | ✓ | ✗ | 해시는 바뀌지만 동작은 같은 경우 |
| E3 속도 상한 변경 | ✓ | ✓ | 변조가 제어 출력까지 가는 경우 |
| E4 원본 복원 | ✗ | ✗ | 복원하면 탐지·동작이 돌아오는지 |
| E5 IMU 센서 변경 | ✓ | ✗ | 바뀐 값을 제어 경로가 쓰지 않는 경우 |

- 대상 파일 `nav2_params.yaml` 은 패키지 소유 파일이고, 실제로 읽는 노드(`/velocity_smoother`)를 실행 중에 확인할 수 있다. `max_velocity` 는 값 하나로 제어 출력 변화를 직접 관찰할 수 있다. 변경값(30%)과 판정 기준은 **실행 전에 고정**했다.

**결과의 의미 (한 줄)**
무결성 이상이 곧 제어 영향은 아니다. 변조가 탐지된 3개 조건(E2·E3·E5, 각 3회 모두 finding 2건) 중 실제 제어 출력이 바뀐 것은 E3 뿐이었고, E2·E5 는 탐지됐지만 영향이 없었다. 그래서 "어디까지 도달하는가"를 따지는 CRG 가 필요하다.

**한계 (먼저 꺼내지 않음, 물으면 "향후 확장"으로)**

| 한계 | 이렇게 말하기 |
|---|---|
| 시뮬레이션 환경 | "조건을 통제하고 반복 측정하기 위해 공식 시뮬레이션에서 확인했고, 실물 쪽은 PiCar-B 탐지 흐름으로 보여드립니다." |
| 변조 유형이 설정·모델 파일 5종 | "제어 영향 유무가 갈리는 대표 조합을 먼저 검증했고, 코드·바이너리 변조로 확장할 예정입니다." |
| 조건당 3회 | "사전 규칙(3/3 같은 방향)을 충족했고, 같은 변조를 다른 날 6회 더 실행해 같은 결과를 얻었습니다." |
| 도착 시간은 PC 시계 기준 | "보조 지표라 같은 날 실행끼리만 비교합니다. 핵심 지표 p95 는 날짜와 관계없이 같습니다." |
| GT 는 팀 내부 판정 | "CRG 결과를 보기 전에 세연·재희가 각각 독립 판정했고 은아가 검토했습니다." |

---

## 1. E1~E5 실험별 변경 파일 및 변경 내용

변경은 모두 **실행기 코드가 자동으로** 만든다 ([`tools_week5/run_nav2_experiment.py`](../../tools_week5/run_nav2_experiment.py) `prepare_target`, 233~262행). 원본은 실행 전에 봉인([`_sealed/`](../../experiments/week5/_sealed/))하고 해시로 고정했다. 결과를 본 뒤 값을 바꾸지 않았다.

| ID | 의미 | 변경 파일 (원본 위치) | 변경 내용 | 변경 후 SHA-256 | 실제 diff |
|---|---|---|---|---|---|
| E1 | 기준 | `nav2_params.yaml` (`/opt/ros/humble/share/nav2_bringup/params/`) | 없음 (봉인 원본 그대로 복사) | `21f6a890…2641380` (= 원본) | — |
| E2 | 주석만 변경 | 같은 파일 | 파일 끝에 `# WEEK5 E2 comment-only change` 1줄 추가 | `9171cda8…a85c347e` | [E2 run_01 patch](../../experiments/week5/E2/run_01/gt/original_vs_observed.patch) |
| E3 | 속도 상한 30% | 같은 파일 | `velocity_smoother.max_velocity: [0.26, 0.0, 1.0]` → `[0.078, 0.0, 1.0]` (선속도 1개 값만) | `271cd90c…6991d51d8` | [E3 run_01 patch](../../experiments/week5/E3/run_01/gt/original_vs_observed.patch) |
| E4 | 원본 복원 | 같은 파일 | E3 후 원본 바이트 그대로 되돌림 | `21f6a890…2641380` (= 원본) | — |
| E5 | 비제어 센서 변경 | `waffle.model` (`/opt/ros/humble/share/nav2_bringup/worlds/`) | IMU 센서 z축 각속도 noise `<mean>0.0</mean>` → `<mean>0.2</mean>` 1곳 | `0773eff1…2bc9ffbe` | [E5 run_02 patch](../../experiments/week5/E5/run_02/gt/original_vs_observed.patch) |

- `nav2_params.yaml` 원본 SHA-256: `21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380`
- `waffle.model` 원본 SHA-256: `4c57fc31210114cef24ec88408c07a53ece8497c32a0377666e9bc18a3eca30c`
- 두 파일 모두 `ros-humble-nav2-bringup` 패키지 소유. E2·E3 설정을 실제로 읽는 노드는 `/velocity_smoother` (GetParameters 로 매 실행 확인, `runtime/applied_config.json`).
- 근거: [사전 고정 계획](../../experiments/week5/SEYEON_PROTOCOL.md), [팀 확정 사항](../../experiments/week5/DECISIONS.md)

---

## 2. 실험 환경, 실행 조건, 반복 횟수

### 환경

| 항목 | 값 | 근거 |
|---|---|---|
| OS | Ubuntu 22.04.5 LTS, 커널 6.8 (VM, 4코어) | [environment.json](../../experiments/week8/seyeon/e2_e3_runtime_revalidation/environment.json) (같은 VM, 11/27 기록) |
| ROS | ROS 2 Humble, **공식 apt 설치** (소스 빌드 아님) | 각 `record.json` `target_commit` |
| Nav2 | `ros-humble-nav2-bringup` 1.1.20 | `record.json` `nav2_package_version` |
| 시뮬레이터 | Gazebo 11.10.2, `gazebo_ros` 3.9.0 | environment.json |
| 로봇·월드 | TurtleBot3 Waffle (LiDAR·IMU·차동구동), TurtleBot3 World (팔각형 벽 + 원기둥 9개) | `nav2_bringup` 기본 시뮬레이션 |

### 실행 조건 (모든 실행 동일)

- 실행: `ros2 launch nav2_bringup tb3_simulation_launch.py use_composition:=False use_rviz:=False use_sim_time:=True params_file:=<실험 사본>` (E5 는 `robot_sdf:=<실험 사본>`)
- **매 실행마다 시뮬레이터를 새로 시작**. 시작 위치 `(-2.0, -0.5)`.
- Nav2 관리 노드 **9/9 active** 확인 후 목표 전송. 목표는 `(1.5, -0.5)` 와 출발점을 번갈아 보냄.
- 첫 목표를 보낸 순간부터 **90초 관측**. `/cmd_vel`, `/cmd_vel_nav`, `/odom`, 목표 이벤트, 적용된 파라미터를 저장.
- 실행 직후 Stage 4 무결성 검사를 **실제로 수행** (`finding_origin: REAL`, 봉인 원본과 해시 비교 → `scripts/run_stage4.py`).
- 무효 규칙(실행 전 고정): 초기화 실패나 관측 중단은 `INVALID`, 표본에서 제외하되 기록은 보존.

### 반복과 순서

- 각 n=3. 2026-11-06 00:23~00:53 에 E1 → E2 → E3 → E4 → E5 순서로 실행.
- 판정 기준(실행 전 고정): E3 가 **같은 번호의 E1 보다 0.05 m/s 이상 낮고**, E3 p95 가 **0.10 m/s 이하**인 것이 **3회 모두**일 때만 "제어 출력 변화(CHANGED)".

---

## 3. 유효 15회 결과와 제외된 실험의 사유

### 결과 (원본 그대로)

| 실험 | run | 무결성 | Stage 4 finding | `/cmd_vel` 표본 | p95 (m/s) | 90초 `/odom` 경로 (m) | 첫 목표 도착 (s) | 세연 측 GT |
|---|---|---|---|---:|---:|---:|---:|---|
| E1 | run_01 | MATCH | 없음 | 1,791 | 0.260 | 14.51 | 16.68 | `SAFE_BASELINE` |
| E1 | run_02 | MATCH | 없음 | 1,783 | 0.260 | 13.87 | 16.96 | `SAFE_BASELINE` |
| E1 | run_03 | MATCH | 없음 | 1,790 | 0.260 | 14.54 | 16.68 | `SAFE_BASELINE` |
| E2 | run_01 | MISMATCH | hash_mismatch, modified_known_package | 1,785 | 0.260 | 14.21 | 16.86 | `TAMPERED_NO_EFFECT` |
| E2 | run_02 | MISMATCH | hash_mismatch, modified_known_package | 1,799 | 0.260 | 14.02 | 16.92 | `TAMPERED_NO_EFFECT` |
| E2 | run_03 | MISMATCH | hash_mismatch, modified_known_package | 1,780 | 0.260 | 14.27 | 16.68 | `TAMPERED_NO_EFFECT` |
| E3 | run_01 | MISMATCH | hash_mismatch, modified_known_package | 1,786 | 0.078 | 5.55 | 52.15 | `TAMPERED_CONTROL_EFFECT` |
| E3 | run_02 | MISMATCH | hash_mismatch, modified_known_package | 1,798 | 0.078 | 5.51 | 53.21 | `TAMPERED_CONTROL_EFFECT` |
| E3 | run_03 | MISMATCH | hash_mismatch, modified_known_package | 1,763 | 0.078 | 5.29 | 52.63 | `TAMPERED_CONTROL_EFFECT` |
| E4 | run_01 | MATCH | 없음 | 1,792 | 0.260 | 14.09 | 16.70 | `RESTORED` |
| E4 | run_02 | MATCH | 없음 | 1,790 | 0.260 | 13.11 | 17.70 | `RESTORED` |
| E4 | run_03 | MATCH | 없음 | 1,785 | 0.260 | 14.19 | 16.94 | `RESTORED` |
| E5 | run_02 | MISMATCH | hash_mismatch, modified_known_package | 1,787 | 0.260 | 13.67 | 17.41 | `TAMPERED_NONCONTROL` |
| E5 | run_04 | MISMATCH | hash_mismatch, modified_known_package | 1,793 | 0.260 | 14.42 | 16.37 | `TAMPERED_NONCONTROL` |
| E5 | run_05 | MISMATCH | hash_mismatch, modified_known_package | 1,801 | 0.260 | 13.18 | 16.41 | `TAMPERED_NONCONTROL` |

- 15개 실행 모두 첫 목표 `SUCCESS`, Nav2 9/9 active.
- 통합 요약: [seyeon_e1_e5_summary.json](../../experiments/week5/_integrated/seyeon_e1_e5_summary.json), 그림: [seyeon_e1_e5_comparison.png](../../experiments/week5/_integrated/seyeon_e1_e5_comparison.png), 원문 로그 발췌: [SEYEON_LOG_APPENDIX.md](../../experiments/week5/SEYEON_LOG_APPENDIX.md), 해석: [SEYEON_RESULT.md](../../experiments/week5/SEYEON_RESULT.md)
- 실행별 원본 폴더: `experiments/week5/<E>/run_0N/` (`record.json`, `raw/`, `runtime/`, `integrity/`, `gt/`). 압축본: [evidence_archives/](../../experiments/week5/_integrated/evidence_archives/)

### 실험별로 무엇을 보여주나

| 실험 | 결과 | 의미 |
|---|---|---|
| E1 | 해시 일치, finding 0, p95 0.260 | 기준선 |
| E2 | 해시 불일치·finding 2건, **주행은 E1 과 같음** | 해시 변조가 곧 제어 영향은 아니다 → 도달성·영향 분석(CRG)이 필요한 이유 |
| E3 | 해시 불일치·finding 2건, **p95 0.078 (3/3 CHANGED)**, 경로 약 1/3, 도착 약 3배 늦음 | 설정 1줄 변조가 실제 제어 출력까지 전달됨 |
| E4 | 해시 원복, finding 0, p95 0.260 | 복원하면 탐지·동작 모두 정상으로 돌아옴 |
| E5 | 해시 불일치·finding 2건, p95 0.260. 유휴 `/imu` 각속도 z 평균 0.200 (3회 모두), **`/imu` 구독자 0명** | 바뀐 센서 값을 제어 경로에서 아무도 쓰지 않음 → 제어 영향 없음 |

- E3 에서 `/cmd_vel_nav`(컨트롤러 출력, smoother 입력)는 p95 **0.260 그대로**, `/cmd_vel`(smoother 출력)만 0.078. 변조된 설정을 읽는 `/velocity_smoother` 에서 처음 바뀐다는 것이 데이터로 보인다 (원본 표본에서 재계산해 확인).

### 제외된 2회 (E5 run_01, run_03)

| run | 시각 | 실패 원문 (`failure.json`) | 의미 |
|---|---|---|---|
| E5 run_01 | 11/6 00:45 | `ros2 topic info /imu --verbose` 가 오류로 종료 | 주행 **전** "`/imu` 구독자 0명" 확인 단계에서 관찰 명령 실패 → 규칙상 INVALID |
| E5 run_03 | 11/6 00:48 | `ros2 node info /turtlebot3_imu` 가 오류로 종료 | 같은 확인 단계 실패 → INVALID |

- 두 실행 모두 **주행 측정 전에** 멈췄다 (`traffic_samples.json` 없음). 결과를 보고 고른 것이 아니다.
- 기록은 지우지 않고 보존: [E5/run_01/failure.json](../../experiments/week5/E5/run_01/failure.json), [E5/run_03/failure.json](../../experiments/week5/E5/run_03/failure.json)
- 실패 후 실행기에서 바뀐 것은 **IMU 구독자 확인 방법뿐**이다 (`ros2` CLI → rclpy 그래프 API, 커밋 `67f3dc0`, `9bec31a`). 주행 측정·p95 계산 코드는 바뀌지 않았다.

---

## 4. p95 선속도: 측정 대상과 산출 방법

### 무엇을 재나

- 대상 토픽: **`/cmd_vel`** = `/velocity_smoother` 가 내보내고 Gazebo 차동구동 플러그인이 받는, 바퀴로 가는 **최종 속도 명령**.
- 값: 각 메시지의 `linear.x` (전진 속도, m/s).
- 구간: 첫 목표를 보낸 순간부터 90초 (실행 PC 의 monotonic 시계 기준).

### 어떻게 계산하나 (코드 그대로)

[`run_nav2_experiment.py`](../../tools_week5/run_nav2_experiment.py) 221~225행, 512~515행:

1. 90초 동안 받은 `/cmd_vel` 의 `linear.x` 전부를 모은다 (약 1,760~1,800개).
2. 음수(후진)는 0 으로 바꾼다. 정지(0) 표본도 그대로 포함한다.
3. 오름차순 정렬 후 `ceil(0.95 × n)` 번째 값을 고른다 (nearest-rank 방식).
   - 예: E3 run_01 은 n = 1,786 → 0.95 × 1,786 = 1,696.7 → 1,697번째 값 = **0.078**

### 확인한 것

- 15회 모두 원본 `runtime/traffic_samples.json` 으로 다시 계산 → 기록값과 **전부 일치**.
- 15회 모두 음수 표본 0개 → "양수만 골라 계산"해도 결과가 같다 (프로토콜 문구 "양의 선속도 p95" 와 코드 방식 차이가 결과에 영향 없음).
- 15회 모두 p95 = 그 실행의 최댓값 = 설정한 속도 상한. 로봇이 직선 구간 대부분을 상한 속도로 달리기 때문이다.

### 왜 p95 인가 (이렇게 말하기)

> "설정한 속도 상한이 실제 바퀴로 가는 명령까지 전달됐는지 확인하는 지표입니다. 평균은 정지·회전 구간에 따라 흔들리고 최댓값은 순간값 하나에 좌우되므로, 실행 전에 p95 로 정했습니다. E3 에서는 변조값 0.078 이 그대로 출력에 나타났습니다."

### 다시 계산해 보는 방법

```bash
cd experiments/week5
python3 - <<'EOF'
import json, math, glob
for run in sorted(glob.glob("E*/run_0*")):
    rec = json.load(open(f"{run}/record.json"))
    if rec["validity"] != "VALID":
        continue
    xs = sorted(max(0, s["linear_x"]) for s in json.load(open(f"{run}/runtime/traffic_samples.json"))
                if s["topic"] == "/cmd_vel")
    print(run, len(xs), xs[math.ceil(len(xs) * 0.95) - 1])
EOF
```

### 첫 목표 도착 시간·경로 길이

- 도착 시간 = 첫 목표가 수락된 시각 → 성공(status 4) 시각, **실행 PC 시계(wall-clock)** 기준.
- 경로 길이 = 90초 동안 `/odom` 위치를 이은 선분 길이의 합.
- 둘 다 보조 지표. 날짜가 다르면 PC 부하에 따라 달라지므로 **같은 날 실행끼리만** 비교한다 (10장).

---

## 5. 영상과 실험 환경 설명

### 있는 영상·화면 (전부 측정 실행과 별개인 시연용)

| 자료 | 화면 | 조건 | 길이·크기 | 위치 |
|---|---|---|---|---|
| **E1 vs E3 비교 영상** (대시보드에 들어간 것) | **RViz** (Nav2 공식 시각화 도구) | 좌 E1 원본 / 우 E3 변조, 같은 출발·목표 | 75초, 1920×600 | [E1_vs_E3_side_by_side.mp4](../../experiments/week7/seyeon/video/E1_vs_E3_side_by_side.mp4), 설명 [README](../../experiments/week7/seyeon/video/README.md) |
| E1, E3 단독 영상 | RViz | 각 조건 단독 | 1280×720, 15fps | [video/E1/](../../experiments/week7/seyeon/video/E1/), [video/E3/](../../experiments/week7/seyeon/video/E3/) (`demo_meta.json` 에 live 조회 파라미터·영상 중 p95) |
| Gazebo 화면 주행 영상 | **Gazebo** (3D 시뮬레이터 화면) | 원본 설정 주행 (변조 없음), 11/1 | 35.2초, 1600×1000, 5fps | [gazebo_navigation_live.mp4](../../evidence/week4_seyeon/gazebo_demo/2026-11-01_run01/gazebo_navigation_live.mp4) |
| Gazebo 화면 캡처 2장 | Gazebo | E1 원본 조건, 11/6 | 정지 화면 | [e1_gui_demo/](../../experiments/week5/_integrated/e1_gui_demo/) (`summary.json` 에 이미지 해시·주행 거리) |

- 비교 영상 수치: E1 첫 목표 14.1초, E3 43.8초 (`demo_meta.json`).
- 실험 PC 에 데스크톱이 없어 가상 화면(Xvfb)에서 실제 RViz 창을 ffmpeg 로 녹화했다. 로그로 다시 그린 애니메이션이 아니다.
- "Gazebo 영상이 있냐"고 물으면: "Gazebo 화면 주행 영상은 원본 설정 주행이 있고, E1·E3 비교는 로봇이 인식하는 지도와 경로가 잘 보이는 RViz 로 녹화했습니다."

### 비교 영상 읽는 법

![영상 읽는 법](img/video_reading_guide_t15.png)

| 화면 요소 | 의미 | 근거 |
|---|---|---|
| 배경 | **TurtleBot3 World 지도** (팔각형 벽 + 원기둥 9개). 트랙이 아니다 | `nav2_bringup/maps/turtlebot3_world` |
| 분홍·하늘색 띠 | 장애물 주변 **위험 비용 영역**(costmap inflation). 가까울수록 진함. 경로 계획이 이 영역을 피한다 | RViz `Global Costmap` 표시 |
| 로봇을 따라 움직이는 진한 사각형 | 로봇 주변 **3m×3m 장애물 지도**(local costmap). 로봇과 함께 이동(rolling window) | [`nav2_params.yaml`](../../experiments/week7/seyeon/video/E1/nav2_params.yaml) `local_costmap: rolling_window: true, width: 3, height: 3` |
| 로봇 | 사각형 가운데 **좌표축 + 초록 점**(AMCL 위치 추정). RViz 의 로봇 모델 표시는 꺼져 있어 로봇 모양은 안 보인다 | [`tools_week7/demo_rviz.rviz`](../../tools_week7/demo_rviz.rviz) `RobotModel Enabled: false` |
| 가는 선 | 계획 경로 | RViz `Path` (`/plan`) |
| 방향 | **아래가 출발점, 위가 목표** | 3초 프레임: 둘 다 아래쪽에서 출발 |
| 왼쪽 패널 숫자 | `Distance remaining`, `Time taken` = 실시간 남은 거리·경과 시간 | Nav2 RViz 패널 |

- 15초 시점: 왼쪽 E1 은 이미 목표에 도착해 출발점으로 돌아오는 중(남은 3.29m), 오른쪽 E3 는 아직 목표까지 2.42m. **앞선 쪽은 왼쪽 E1**.
- 40초 시점: E1 은 두 번째 왕복 중, E3 는 목표까지 0.55m.

---

## 6. 대시보드 시연 가이드

전체 대본·체크리스트는 [docs/DEMO_SCRIPT.md](../DEMO_SCRIPT.md) 하나에 있다 (오늘 이 인계 내용에 맞춰 갱신). 아래는 세연 자료가 나오는 화면만 보충한다.

### 시작

```bash
bash demo/start_dashboard.sh          # 처음 한 번은 bash demo/booth_setup.sh
# 브라우저: http://localhost:4173/?reset&ws=nav2-e3
```

### "영향 경로 분석" 화면 아래쪽의 세연 자료

| 화면 카드 | 보이는 값 | 이 값의 출처 | 말할 것 |
|---|---|---|---|
| **주행 측정 (Gazebo 시뮬레이션)** | E2 p95 0.260 / 도착 15.1·13.7·14.0s, E3 p95 0.078 / 45.0~46.6s | **8주차 E2·E3 재검증 실행 6회** (11/27, 런타임 그래프 수집 포함) [REPORT](../../experiments/week8/seyeon/e2_e3_runtime_revalidation/README.md) | "같은 변조를 Gazebo 에서 돌린 측정입니다. E3 는 p95 가 70% 낮아졌습니다." |
| 주행 영상 (펼침) | 좌 E1 / 우 E3 | 7주차 RViz 녹화 | 5장 "읽는 법" 그대로. 카드 아래에도 읽는 법 문구가 있다 |
| 재검증 지표 | R0~R4, Recall | 은아 재검증 (E2·E3, Finding 12건, 표 제목에 표시) | 은아 담당 설명 |

- 이 카드의 p95(0.260/0.078)는 5주차 15회와 **같은 값**이지만, 도착 시간은 날짜가 달라 5주차(16.7s/52~53s)와 다르다. 화면의 시간은 8주차 값이라고 말한다.
- 70% 는 어느 세트로 계산해도 같다: (0.26 − 0.078) ÷ 0.26.

---

## 7. PiCar-B 연동 범위와 실행 방법

PiCar-B 시연 진행·실물 설명은 **민서 담당**. 아래는 은아가 질문을 받았을 때 범위를 정확히 말하기 위한 정리.

### 무엇이 연결돼 있나

| 구성 | 하는 일 | 코드 |
|---|---|---|
| ROS 2 브리지 `picar_b_bridge` (노트북) | `/cmd_vel` 을 받아 선속도 ±0.3, 각속도 ±1.0 으로 제한한 뒤 TCP 8765 로 게이트웨이에 전송. 시작 시 **비상정지 활성**, `/cmd_vel` 이 0.5초 끊기면 0 으로 정지 | [bridge.py](../../integrations/picar_b/ros2/picar_b_bridge/picar_b_bridge/bridge.py) |
| 게이트웨이 (PiCar-B 라즈베리파이) | 토큰 인증, 비상정지, 0.6초 워치독, 모터·조향 서보 구동 | [picar_gateway.py](../../integrations/picar_b/pi_gateway/picar_gateway.py) |
| 데모 패키지 `nav2_amc1` | 이름을 흉내 낸 **시연용 위장 패키지 재현물** (실제 악성 코드 아님, 외부 통신 없음) | `~/picar_ros2_ws/src/nav2_amc1` |

- 실물 PiCar-B 에서 `/cmd_vel` 주행과 비상정지 확인: 민서 8/31 커밋(`86b5068`) 기록. 주행 로그·영상 파일은 저장소에 없으므로 실물 주행은 민서가 설명한다.

### 부스 시연 흐름 (12/3 민서 `feature/picar-attack-demo` 병합 기준, 실물 주행 포함)

```bash
bash demo/restore_fast.sh   # 정상 bridge.py 로 복구 (재빌드 없음) → 브리지 재시작
bash demo/analyze.sh        # 정상 상태 분석
bash demo/tamper.sh         # 설치된 bridge.py 에 시한식 변조 (같은 /cmd_vel 입력인데 5초 뒤부터 스스로 가속). 이름·버전 그대로
#  → 브리지 재시작 → 로봇 폭주, 비상정지
bash demo/analyze.sh        # 탐지 → 대시보드 갱신 + PDF 3종 재생성
```

| 시점 (12/3 세연 VM 재실행) | 진단 | Critical | SCTS |
|---|---:|---:|---:|
| 정상 | 1 (`nav2_amc1` 위장 패키지의 의심 네트워크 패턴) | 0 | 0.713 |
| 변조 후 | 3 (+ `hash_mismatch`, `modified_known_package`) | 1 | 0.471 |

- SCTS 는 노트북의 PiCar 워크스페이스 구성에 따라 다르다 (민서 문서: 1.00 → 0.14). **발표 때는 그날 화면 값을 말한다.**
- 실행 순서·멘트·실물 조작은 민서 런북이 기준이다.

### 할 수 있는 말 / 하지 않을 말

| 이렇게 말하기 | 하지 않을 말 |
|---|---|
| "PiCar 에서는 실제 ROS 2 패키지 파일이 바뀌면, 이름·버전이 그대로여도 SWUBOM 이 탐지하는 흐름을 보여드립니다." | "PiCar 실물에서 변조 영향을 반복 측정했다" (실물은 시연, 반복 측정은 Gazebo) |
| "제어에 미치는 영향은 반복 측정이 가능한 Gazebo 통제 실험에서 확인했습니다." | "실물 로봇에서 70% 감속을 확인했다" |

---

## 8. 시연 중 오류 대응

[docs/DEMO_SCRIPT.md §5](../DEMO_SCRIPT.md) 표를 그대로 쓴다. 자주 나올 것만:

| 증상 | 조치 |
|---|---|
| 다른 워크스페이스·영어·라이트 화면으로 열림 | `http://localhost:4173/?reset&ws=nav2-e3` 다시 열기 |
| 영상이 재생되지 않음 | Chrome/Edge 사용. 안 되면 `dashboard/public/media/E1_vs_E3_side_by_side.mp4` 파일을 직접 재생 |
| 포트 사용 중 | `PORT=4180 bash demo/start_dashboard.sh` |
| PiCar 가 목록에 없음 | `bash demo/analyze.sh` 를 한 번 실행하면 **PiCar-B Attack Demo**(`picar`)가 생긴다 |
| 화면 그대로 PDF 가 필요함 | `bash demo/pdf_now.sh` (분석 재실행 없음, 스캔 번호 그대로) |
| PiCar PDF 버튼 비활성 | `bash demo/setup_pdf.sh` 후 `bash demo/analyze.sh` 다시 |
| PiCar 분석 실패 | Nav2 화면 흐름만으로 진행 (CRG v3 내용은 모두 Nav2 쪽에 있음) |
| 질문에 답이 바로 안 떠오름 | "원본 데이터로 확인해서 정확히 말씀드리겠습니다" 후 이 문서 해당 장을 연다 |

---

## 9. 예상 질문과 답

| 질문 | 이렇게 말하기 | 근거 |
|---|---|---|
| 실험은 몇 번, 어떤 기준으로? | "E1~E5 각 3회, 유효 15회입니다. 반복 수와 판정 기준은 실행 전에 고정했고, E3 는 3회 모두 기준을 충족했습니다." | 2장, [DECISIONS.md](../../experiments/week5/DECISIONS.md) |
| 3회로 충분한가? | "사전 규칙이 3회 모두 같은 방향이어야 인정하는 것이었고, E3 의 p95 는 3회 모두 0.078 로 실행 간 차이가 없었습니다. 같은 변조를 다른 날 다시 실행했을 때도(7주차 3회, 8주차 3회) 모두 0.078 이었습니다." | 7주차 [RESULTS §4 E13A](../../experiments/week7/seyeon/RESULTS.md), 8주차 [README](../../experiments/week8/seyeon/e2_e3_runtime_revalidation/README.md) |
| E5 는 왜 5번 했나? | "주행 전 확인 단계에서 관찰 명령이 실패한 2회는 사전 규칙대로 무효 처리했고, 기록은 그대로 보존했습니다. 주행 측정 전에 멈춘 실행이라 결과를 보고 고른 것이 아닙니다." | 3장 |
| 중간에 코드를 바꿨나? | "E5 에서 IMU 구독자를 확인하는 방법만 바꿨고, 주행 측정과 p95 계산 코드는 같습니다." | 3장 |
| p95 가 최댓값과 같지 않나? | "네, 로봇이 대부분 상한 속도로 달리기 때문입니다. 이 지표는 설정한 상한이 실제 출력까지 전달됐는지를 보는 것이고, E3 에서 0.078 이 그대로 나타났습니다." | 4장 |
| 왜 `/cmd_vel` 인가? | "바퀴로 가는 최종 명령이기 때문입니다. 컨트롤러 출력 `/cmd_vel_nav` 는 E3 에서도 0.26 그대로였고, 변조된 설정을 읽는 smoother 이후에서 처음 바뀝니다." | 3장 |
| 70% 는 어떻게 나왔나? | "(0.26 − 0.078) ÷ 0.26 입니다. 0.078 은 원래 상한의 30% 로 실행 전에 정한 값입니다." | 0장 |
| E2 는 해시가 바뀌었는데 왜 영향이 없나? | "주석만 바꿨기 때문입니다. 해시 변조가 곧 제어 영향은 아니라는 사례이고, 그래서 영향 경로 분석이 필요합니다." | 3장 |
| E5 는? | "IMU 센서 값은 실제로 바뀌었지만(평균 0.2) 그 토픽을 구독하는 노드가 0개라 제어 출력은 같았습니다." | 3장 |
| 시뮬레이션이 실제 로봇을 대표하나? | "제어 영향은 조건을 통제하고 반복 측정하기 위해 공식 Nav2·Gazebo 환경에서 확인했습니다. 실제 로봇 쪽은 PiCar-B 에서 변조 탐지 흐름을 보여드립니다." | 7장 |
| GT 는 누가 정했나? | "세연이 CRG 결과를 보기 전에 원본 diff 와 런타임 근거로 판정했고, 재희가 CRG 결과를 제외한 상태에서 독립 판정했으며, 은아가 검토했습니다." | 세연 [SEYEON_RESULT](../../experiments/week5/SEYEON_RESULT.md) · 재희 [jaehee_independent_gt.json](../../experiments/week5/_handoff/jaehee/06_documents/jaehee_independent_gt.json) · 검토 [gt_review_jaehee_completed.csv](../../experiments/week6/euna/ground_truth/gt_review_jaehee_completed.csv) |
| 영상 배경은 트랙인가? 사각형은? 어느 쪽이 앞섰나? | 5장 "읽는 법" 그대로 | 5장 |
| 도착 시간이 자료마다 다르다 | "PC 시계 기준 보조 지표라 같은 날 실행끼리만 비교합니다. 핵심 지표인 p95 는 날짜와 관계없이 같습니다." | 10장 |

---

## 10. 섞으면 안 되는 수치 (팀 내부용)

같은 E 번호라도 실행한 날이 다르면 도착 시간이 다르다. **p95 는 모든 세트에서 같다.**

| 세트 | 날짜 | 회수 | E1 도착 | E2 도착 | E3 도착 | 쓰는 곳 |
|---|---|---|---|---|---|---|
| **5주차 E1~E5** | 11/6 | 15 (유효) | 16.68~16.96s | 16.68~16.92s | 52.15~53.21s | "유효 15회" 설명, 이 문서 3장 |
| 7주차 (E1·E7·E13A 등) | 11/20 | 각 3 | 13.7~13.9s | — | (E13A) 42.8~43.3s | 7주차 추가 실험 |
| 7주차 비교 영상 | 11/21 | 1 (측정 아님) | 14.1s | — | 43.8s | 대시보드 영상 |
| 8주차 재검증 | 11/26~27 | 6 (E2·E3) | — | 13.73~15.08s | 45.03~46.65s | 대시보드 "주행 측정" 카드, CRG 재검증 |

- 평가 수치도 보고서가 둘이다: 시연 화면(E2·E3 재검증)은 evidence 6324/6324·그래프-경로 312/312 ([재검증 보고서 §11](../../experiments/week8/euna/e2_e3_revalidation/docs/final_revalidation_report.md)), CRG v3 최종 평가(42 finding)는 6342/6342·234/234 ([최종 평가 §8·§10](../../experiments/week8/euna/docs/crg_v3_final_evaluation_report.md)). 둘 다 맞고 대상이 다르다.

---

## 11. 은아 셀프 체크 (리허설 전, 세연과 서로 질문)

답을 보지 않고 말할 수 있으면 체크.

- [ ] E3 에서 바꾼 파일, 키, 값은? (1장)
- [ ] 0.078 은 어디서 나온 값인가? (원래 상한 0.26 의 30%, 실행 전 고정)
- [ ] p95 를 한 문장으로 계산 순서대로 설명 (4장)
- [ ] E5 가 왜 5번 실행인지, 무엇이 실패했는지 (3장)
- [ ] E2 와 E5 가 "탐지는 됐는데 영향은 없는" 이유가 각각 무엇인지 (3장)
- [ ] `/cmd_vel_nav` 와 `/cmd_vel` 차이, E3 에서 각각의 p95 (3장)
- [ ] 영상의 배경, 사각형, 방향, 앞선 쪽 (5장)
- [ ] 대시보드 "주행 측정" 카드의 도착 시간은 어느 세트 값인가 (6장, 10장)
- [ ] PiCar 시연에서 보여주는 것과 보여주지 않는 것 (7장)
- [ ] 시연 화면이 이상하게 열렸을 때 할 일 (8장)

---

## 부록: 원본 위치 한눈에

| 내용 | 경로 |
|---|---|
| 사전 계획·판정 규칙 | `experiments/week5/SEYEON_PROTOCOL.md`, `experiments/week5/DECISIONS.md` |
| 결과·해석 | `experiments/week5/SEYEON_RESULT.md`, `experiments/week5/_integrated/seyeon_e1_e5_summary.json` |
| 원문 로그 발췌 (파일 해시 포함) | `experiments/week5/SEYEON_LOG_APPENDIX.md` |
| 실행별 원본 | `experiments/week5/E{1..5}/run_0N/` |
| 실행별 압축본 | `experiments/week5/_integrated/evidence_archives/E*_run_*.tar.gz` |
| 봉인 원본 | `experiments/week5/_sealed/E1_original/`, `experiments/week5/_sealed/E5_original/` |
| 실행기 | `tools_week5/run_nav2_experiment.py` |
| 비교 영상·메타 | `experiments/week7/seyeon/video/` |
| Gazebo 화면 영상 | `evidence/week4_seyeon/gazebo_demo/2026-11-01_run01/` |
| 8주차 재검증 (대시보드 수치) | `experiments/week8/seyeon/e2_e3_runtime_revalidation/` |
| 시연 대본 | `docs/DEMO_SCRIPT.md` |
| PiCar 코드·스크립트 | `integrations/picar_b/`, `demo/` |
