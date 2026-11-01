# Gazebo 시연 캡처 환경 확인

2026-11-01 확인 결과: **화면 모드 즉시 실행 불가, 캡처 0장.**
요청에 명시된 “headless만 가능하거나 재설정이 오래 걸리면 생략” 조건을 적용했다.

| 확인 | 결과 |
| --- | --- |
| Gazebo | 11.10.2 설치, gazebo/gz 명령 존재 |
| DISPLAY / WAYLAND_DISPLAY | 둘 다 미설정 |
| `/tmp/.X11-unix` | X11 화면 소켓 없음 |
| `$XDG_RUNTIME_DIR`의 Wayland 화면 소켓 | 없음 |
| Xvfb | 미설치 |
| 기존 Gazebo / RViz 프로세스 | 없음 |
| 봉인 run09의 launch | `headless:=True`, `use_rviz:=False` |
| run09 보조 모델·진단 라이브러리 `/tmp` 경로 | 현재 없음 |

이 상태에서 Gazebo GUI를 실행하거나 모델·화면 서버를 새로 설치하지 않았다.
봉인 원자료도 수정하지 않았다. 실제 주행 화면을 확보한 것처럼 생성 이미지나
수치 그래프를 Gazebo 스크린샷으로 제시하지 않는다.

## 화면 환경이 있는 장비에서 촬영할 때

공식 apt Nav2와 TurtleBot3 모델·diagnostic-updater 의존성이 준비된 데스크톱에서
실행한다. 정확한 보조 의존성 버전·해시는
[공식 기준선 인계서](../week3_baseline_audit/HANDOFF.md)의 실행 환경을 따른다.

```bash
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=97
export ROS_LOCALHOST_ONLY=1
export GAZEBO_MASTER_URI=http://127.0.0.1:11397
ros2 launch nav2_bringup tb3_simulation_launch.py \
  headless:=False use_rviz:=True use_composition:=False use_sim_time:=True
```

같은 환경을 적용한 별도 터미널에서:

```bash
ros2 topic echo /cmd_vel
```

RViz에서 초기 위치를 설정하고 goal을 준 뒤, 주행 화면과 `/cmd_vel` 출력이 함께
보이는 1~2장을 저장한다. RViz를 켠 새 시연은 봉인 run09와 관측 노드 수가 다를 수 있다.
캡션은 “발표용 시연 재실행, 근거 수치는 2026-10-16 run09 봉인 캡처”로 표기한다.
새 이미지는 이 디렉터리 아래에 보관하고 기존 run09에는 넣지 않는다.
