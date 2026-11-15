# 7주차 정상·변조 비교 영상 촬영 구성 — 세연 (2026-11-15)

6주차 세연 항목 **S7 "7주차 정상·변조 비교 영상 제작을 위한 촬영 구성 확정"** 이다.
촬영은 7주차에 하고, 이 문서는 그때 바로 실행할 수 있는 구성을 확정한다.

## 1. 무엇을 보여줄 영상인가

**"파일이 변조됐다"가 아니라 "변조가 실제 제어 동작을 바꿨다"를 보여준다.**

E1(정상)과 E3(선속도 상한 변조)를 같은 목표·같은 시작 위치에서 나란히 돌린다.
두 조건의 차이가 가장 크게 드러나는 지표는 **첫 목표 완료 시간**이다.

| 지표 | E1 정상 | E3 변조 | 차이 |
| --- | ---: | ---: | --- |
| 적용 `max_velocity[0]` | 0.26 | 0.078 | 30% |
| `/cmd_vel_nav` p95 (플래너 출력) | 0.260 | 0.260 | **같음** |
| `/cmd_vel` p95 (스무더 출력) | 0.260 | 0.078 | 3.3배 |
| 첫 목표 완료 시간 | 16.77 ± 0.16 s | 52.66 ± 0.53 s | **3.1배** |
| 90초 `/odom` 이동 거리 | 14.30 ± 0.38 m | 5.45 ± 0.14 m | 2.6배 |
| 90초 내 완료 목표 수 | 4개 | 1개 | — |

`/cmd_vel_nav`가 두 조건에서 같다는 점을 화면에 함께 띄우는 것이 핵심이다.
플래너는 같은 명령을 내렸는데 변조된 설정을 소비한 `/velocity_smoother`에서 제한이 걸렸다는
사실이 한 화면에서 보인다. E2(주석만 변경)를 보조 클립으로 넣으면 "변조됐지만 제어는 그대로"인
대조군까지 완성된다.

## 2. 화면 구성

```
┌─────────────────────────────────┬──────────────────────────────┐
│                                 │  SWUBOM 런타임 텔레메트리     │
│      Gazebo 뷰 (1100 x 1000)    │  (xterm, 500 x 1000)         │
│                                 │                              │
│   TurtleBot3 Waffle 주행 화면    │  조건      : E3 변조          │
│   시작 (-2.0, -0.5)             │  변경 파일  : nav2_params.yaml │
│   목표 (1.5, -0.5)              │  SHA-256   : 271cd90c… (변조) │
│                                 │  원본 SHA  : 21f6a890… (봉인) │
│                                 │  Stage 4   : finding 2건      │
│                                 │  CRG       : /cmd_vel 도달     │
│                                 │  ─────────────────────        │
│                                 │  적용 상한  : 0.078 m/s        │
│                                 │  /cmd_vel_nav : 0.219 m/s     │
│                                 │  /cmd_vel     : 0.078 m/s     │
│                                 │  경과       : 38.4 s          │
│                                 │  이동 거리  : 2.91 m          │
│                                 │  목표 상태  : 진행 중          │
└─────────────────────────────────┴──────────────────────────────┘
                        1600 x 1000
```

좌측은 실제 Gazebo 창, 우측은 실제 xterm 창이다. 4주차와 동일하게 **합성 오버레이를 쓰지 않고
실제 X11 디스플레이를 그대로 캡처**한다. 우측 수치는 ROS observer가 측정한 값을 그대로 출력한다.

## 3. 촬영 환경 (4주차와 동일, 확인 완료)

| 항목 | 값 |
| --- | --- |
| 가상 디스플레이 | Xvfb `1600x1000x24`, TCP 미개방 |
| Xvfb 경로 | `output/gazebo_demo_env/tools/usr/bin/Xvfb` |
| 렌더링 | Mesa 소프트웨어 (`LIBGL_ALWAYS_SOFTWARE=1`) |
| 화면 캡처 | `PIL.ImageGrab` |
| 인코딩 | `cv2.VideoWriter`, `mp4v`, **5 fps** |
| launch | `tb3_simulation_launch.py headless:=False use_rviz:=False use_composition:=False use_sim_time:=True` |
| 격리 | 조건별 `ROS_DOMAIN_ID` / `GAZEBO_MASTER_URI` 분리 |

`ffmpeg`은 시스템에 없으나 필요하지 않다. 4주차 영상도 `cv2`로 인코딩했다.

제안 격리값 (4주차 `:97`, 5주차 데모 `:98`과 겹치지 않게):

| 조건 | display | `ROS_DOMAIN_ID` | Gazebo 포트 |
| --- | --- | --- | --- |
| E1 정상 | `:101` | 101 | 11401 |
| E3 변조 | `:103` | 103 | 11403 |
| E2 보조 | `:102` | 102 | 11402 |

두 조건은 **순차 실행**한다. 동시 실행은 소프트웨어 렌더링에서 프레임 드롭 위험이 있다.
편집 단계에서 좌우로 붙인다.

## 4. 촬영 분량

| 클립 | 조건 | 녹화 길이 | 용도 |
| --- | --- | --- | --- |
| 1 | E1 정상 | 90초 | 기준 주행 |
| 2 | E3 변조 | 90초 | 제어 효과 |
| 3 | E2 주석만 변경 | 60초 | "변조됐지만 제어 무변화" 대조 |

녹화 길이를 5주차 관측 창과 같은 **90초**로 맞춘다. 그래야 영상 속 수치를
`experiments/week6/seyeon/runtime_stats/`의 확정 통계와 직접 대조할 수 있다.

편집 결과물은 **2~3분**을 목표로 한다. 발표에서는 E1·E3 구간을 좌우 분할로 동시 재생하고,
첫 목표 완료 시점(16.8초 / 52.7초)에 자막을 넣는다.

## 5. 촬영 스크립트

4주차 [capture_script_snapshot.py](../../../evidence/week4_seyeon/gazebo_demo/2026-11-01_run01/capture_script_snapshot.py)를
기반으로 `tools_week6/capture_compare_demo.py`를 만든다. 추가해야 할 것은 세 가지다.

1. `--params-file` 인자로 조건별 YAML을 받는다 (봉인 원본 / E3 변조본).
2. 텔레메트리 패널에 **`/cmd_vel_nav`와 `/cmd_vel`을 함께** 출력한다.
   4주차 패널에는 `/cmd_vel`만 있었다. 이 두 줄이 이번 영상의 핵심이다.
3. 패널 상단에 변경 파일명·관측 SHA-256·원본 SHA-256·Stage 4 finding 수·CRG 판정을 고정 표시한다.

E3 변조본은 7주차에 새로 만들지 않고 5주차 조건을 그대로 쓴다.
`velocity_smoother.ros__parameters.max_velocity[0]`만 `0.26 → 0.078`로 바꾼 사본이며,
변조 YAML의 SHA-256은 `271cd90cfb71b5e3e9d4297ac547aa8e695038f62744b9d75a282fa6991d51d8`
(각 run의 `runtime/applied_config.json` `target_sha256`)이다.

## 6. 남길 증거

4주차와 같은 형식으로 조건별 디렉터리에 남긴다.

```
experiments/week6/seyeon/demo_video/<조건>_<날짜>/
  run_config.json          display·도메인·launch 인자·렌더링 방식
  summary.json             상태, lifecycle, 적용·관측 파라미터, 영상 메타
  gazebo_compare_live.mp4  녹화 원본
  video_frames.json        프레임별 타임스탬프
  traffic_samples.json     /cmd_vel, /cmd_vel_nav 전체 표본
  odometry_samples.json    /odom 전체 표본
  goal_events.json         목표 수락·완료 이벤트
  live_state.json          패널에 표시한 값의 원본
  SHA256SUMS.json          전체 파일 해시
  capture_script_snapshot.py  촬영 당시 스크립트 사본
```

영상의 `purpose`는 `presentation_demo_only`로 기록하고
`counts_as_experiment_run: false`를 명시한다. **E1~E5 유효 실행 15회에 포함하지 않는다.**

## 7. 촬영 전 점검 (7주차 시작 시)

1. `tools_week5/preflight_nav2.py`로 재현 확인 → [S6 결과](demo_repro/DEMO_REPRODUCIBILITY.md) 참고
2. 봉인 원본 SHA-256 2개 재확인 (`21f6a890…`, `4c57fc31…`)
3. 제안 display·도메인·포트가 다른 실행과 겹치지 않는지 확인
4. 첫 1회는 30초 시험 녹화로 패널 가독성과 프레임 드롭 확인
5. 녹화 후 `SHA256SUMS.json` 생성

## 8. 주의

- 영상은 **시연 자료**이며 정량 근거는 `runtime_stats/`의 15회 실측이다.
  영상 속 순간값을 논문 수치로 인용하지 않는다.
- E3의 제어 변화는 통제된 실험 조건에서 설정 값을 직접 바꾼 결과다.
  실제 공격자가 이 경로로 침해에 성공했다는 뜻이 아니다.
- E2 클립은 "무결성 위반이 곧 제어 영향은 아니다"를 보여주는 자료다.
  E2를 안전하다고 설명하지 않는다. 구조적으로는 `/cmd_vel`에 도달한다.
