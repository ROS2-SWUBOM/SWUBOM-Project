# Gazebo 실제 주행 화면 캡처 — 보완 완료

2026-11-01 별도 시연을 실행해 **실제 화면 2장과 약 35초 MP4 영상**을 확보했다.
처음에는 화면·보조 의존성 부재로 생략했지만, 사용자 보완 요청에 따라 Xvfb 가상 화면과
공식 apt 보조 패키지 추출 환경을 준비하고 GUI 주행을 재실행했다.

## 발표에 사용할 파일

| 파일 | 내용 |
| --- | --- |
| [주행 화면 1](gazebo_demo/2026-11-01_run01/gazebo_navigation_01.png) | 주행 중 Gazebo와 실시간 `/cmd_vel`·위치·goal 상태 |
| [주행 화면 2](gazebo_demo/2026-11-01_run01/gazebo_navigation_02.png) | 첫 goal 완료 후 복귀 주행 중의 같은 화면 |
| [주행 영상](gazebo_demo/2026-11-01_run01/gazebo_navigation_live.mp4) | 1600×1000, 5 fps, 176 frames, 약 35.2초 |
| [시연 기록](gazebo_demo/2026-11-01_run01/summary.json) | 촬영 시각, 실행 환경, goal 및 스크린샷별 상태 |
| [시연 파일 봉인](gazebo_demo/2026-11-01_run01/SHA256SUMS.json) | 시연 원자료·이미지·영상의 파일별 SHA-256 |

이미지는 실제 X11 화면을 `PIL.ImageGrab`으로 캡처한 원본이다.
Gazebo 창 옆의 xterm은 ROS observer가 실제 수신한 메시지 수·속도·odometry·action 상태를
실시간으로 표시한다. 이미지 위에 수치를 합성하거나 생성 이미지를 사용하지 않았다.
파란 선은 Gazebo의 레이저 센서 시각화이며 로봇 위치에 따라 변한다.

슬라이드 캡션:

> TurtleBot3 + Nav2 Gazebo 발표용 주행 시연 (2026-11-01).
> 오른쪽 카운터는 이번 시연의 실시간 값이며, 본문 정량 수치는 2026-10-16 run09 봉인 캡처를 사용.

## 실행·검증 범위

- ROS 2 Humble 공식 apt Nav2, TurtleBot3 Waffle, Gazebo 11.10.2.
- Xvfb `:97`, 소프트웨어 렌더링, ROS domain 97, Gazebo master port 11397.
- `headless:=False`, `use_rviz:=False`, `use_composition:=False`, `use_sim_time:=True`.
- lifecycle 노드 9/9 active를 확인한 뒤 goal을 전송했다.
- 시연에서 goal 2회 수락, 1회 성공 완료; 다음 goal은 촬영 종료 시 취소 요청 수락.
- 비영속도 `/cmd_vel`과 최대 약 3.311m의 시뮬레이션 변위를 확인했다.
- MP4의 시작·중간·마지막 frame을 디코딩하고 두 PNG를 직접 확인했다.
- 공식 모델·diagnostic-updater archive SHA는 기존 run09 기록과 일치한다.
- 기존 227개 봉인 캡처 파일과 Week 3 정량 수치는 변경하지 않았다.

원자료는 같은 시연 디렉터리의 `traffic_samples.json`, `odometry_samples.json`,
`goal_events.json`, `video_frames.json`에 보존했다. `capture_script_snapshot.py`는
이번 촬영 당시 코드이며, `launch.log`와 `run_config.json`은 재실행 근거다.

## 같은 작업 폴더에서 재촬영

시스템 apt 설치는 변경하지 않았다. 보조 도구·ROS `.deb`를
`output/gazebo_demo_env/`에 다운로드·추출했다. 해당 디렉터리가 준비된 상태에서
먼저 가상 화면을 실행한다.

```bash
output/gazebo_demo_env/tools/usr/bin/Xvfb :97 -screen 0 1600x1000x24 -ac -nolisten tcp
```

별도 터미널에서 Gazebo를 실행한다. 렌더링 material을 찾기 위해
`GAZEBO_RESOURCE_PATH`도 설정해야 한다.

```bash
source /opt/ros/humble/setup.bash
export DISPLAY=:97 ROS_DOMAIN_ID=97 ROS_LOCALHOST_ONLY=1
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp
export GAZEBO_MASTER_URI=http://127.0.0.1:11397
export GAZEBO_RESOURCE_PATH=/usr/share/gazebo-11:/opt/ros/humble/share
export GAZEBO_PLUGIN_PATH=/opt/ros/humble/lib
export GAZEBO_MODEL_DATABASE_URI=
export GAZEBO_MODEL_PATH="$PWD/output/gazebo_demo_env/tb3/opt/ros/humble/share/turtlebot3_gazebo/models:/usr/share/gazebo-11/models"
export LD_LIBRARY_PATH="$PWD/output/gazebo_demo_env/diagnostic/opt/ros/humble/lib:/usr/lib/x86_64-linux-gnu/gazebo-11/plugins:/opt/ros/humble/opt/rviz_ogre_vendor/lib:/opt/ros/humble/lib/x86_64-linux-gnu:/opt/ros/humble/lib"
export LIBGL_ALWAYS_SOFTWARE=1 QT_X11_NO_MITSHM=1
ros2 launch nav2_bringup tb3_simulation_launch.py \
  headless:=False use_rviz:=False use_composition:=False use_sim_time:=True
```

3번째 터미널에서 사용하지 않은 새 출력 경로로 촬영한다. 초기 위치 설정과 goal은
기존 공식 observer를 통해 수행한다.

```bash
python3 -u -B scripts/capture_gazebo_demo.py \
  --out output/gazebo_demo_NEW_RUN
```

이 시연은 화면 설명용이며 공식 apt 정량 표본을 추가한 실험으로 집계하지 않는다.
