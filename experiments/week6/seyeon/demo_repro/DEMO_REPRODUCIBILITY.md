# Gazebo 시연 환경 재현 확인 — 세연 (2026-11-15)

6주차 세연 항목 **S6 "기존 Gazebo 시연 환경 재실행 가능 여부 확인"** 의 결과다.

## 1. 결론

**재현 가능하다.** 5주차와 동일한 도구·동일한 봉인 원본으로 Nav2를 다시 띄워
lifecycle 9/9 활성과 적용 파라미터 일치를 확인했다.

| 항목 | 결과 |
| --- | --- |
| 상태 | `pass` |
| 소요 시간 | 41초 (19:01:39 → 19:02:20) |
| lifecycle | **9/9 active** |
| 기대 `max_velocity` | `[0.26, 0.0, 1.0]` |
| 관측 `max_velocity` | `[0.26, 0.0, 1.0]` |
| 관측 `min_velocity` | `[-0.26, 0.0, -1.0]` |
| `controller_server` `max_vel_x` | 0.26 |
| `/odom` 표본 | 416 |
| `/clock` 수신 | True |
| launch 종료 코드 | 0 |

산출물: [nav2_reproduction_2026-11-15/](nav2_reproduction_2026-11-15/)

## 2. 재현 조건이 그대로 남아 있는지 확인

| 확인 대상 | 5주차 봉인값 | 2026-11-15 확인 | 일치 |
| --- | --- | --- | :-: |
| `nav2_params.yaml` SHA-256 | `21f6a890…1380` | `21f6a890…1380` | ○ |
| `waffle.model` SHA-256 | `4c57fc31…a30c` | `4c57fc31…a30c` | ○ |
| preflight 스크립트 SHA-256 | `216755fc…fa28a` | `216755fc…fa28a` | ○ |
| ROS 배포 | Humble (apt) | Humble (apt) | ○ |
| Gazebo | `/usr/bin/gzserver` | 동일 | ○ |

봉인 원본은 `/opt/ros/humble/share/nav2_bringup/` 설치본과 `experiments/week5/_sealed/`
양쪽에서 해시가 같다. 즉 5주차 실험 입력이 변형되지 않았다.

## 3. 재현 명령

```bash
python3 tools_week5/preflight_nav2.py \
    --params-file experiments/week5/_sealed/E1_original/nav2_params.yaml \
    --out experiments/week6/seyeon/demo_repro/nav2_reproduction_<YYYY-MM-DD>
```

`--out`은 이미 있으면 실패하므로 날짜를 바꿔 쓴다. 도구는 5주차와 같은
`tools_week5/preflight_nav2.py`이며, `output/gazebo_demo_env/`의 격리된 의존성
(diagnostic, tb3 모델, Xvfb 등)을 사용한다. 시스템 apt 설치본은 수정하지 않는다.

launch 인자는 5주차와 동일하다.

```
ros2 launch nav2_bringup tb3_simulation_launch.py \
    headless:=True use_rviz:=False use_composition:=False use_sim_time:=True \
    params_file:=<봉인 원본 절대경로>
```

## 4. 이 실행의 성격

산출물의 `purpose`는 `readiness_preflight_only`, `counts_as_experiment_run`은 `false`다.
**E1 유효 실행 n=3에 포함되지 않는다.** 5주차 정량 분석 표본은 그대로 15회다.

## 5. GUI·영상 경로도 살아 있는지 확인

7주차 비교 영상에 필요한 구성 요소를 모두 확인했다.

| 구성 요소 | 위치·상태 |
| --- | --- |
| Xvfb 가상 디스플레이 | `output/gazebo_demo_env/tools/usr/bin/Xvfb` (시스템 PATH에는 없음) |
| xterm (텔레메트리 패널) | `output/gazebo_demo_env/tools/usr/bin/xterm` |
| xdotool (창 배치) | `output/gazebo_demo_env/tools/usr/bin/xdotool` |
| 화면 캡처 | `PIL.ImageGrab` — 설치됨 |
| MP4 인코더 | `cv2.VideoWriter` (`mp4v`) — 설치됨 |
| 소프트웨어 렌더링 | `LIBGL_ALWAYS_SOFTWARE=1`, Mesa |
| 4주차 촬영 스크립트 원본 | [capture_script_snapshot.py](../../../../evidence/week4_seyeon/gazebo_demo/2026-11-01_run01/capture_script_snapshot.py) |

`ffmpeg`은 시스템에 없지만 4주차 영상도 `cv2.VideoWriter`로 만들었으므로 필요하지 않다.

촬영 구성은 [WEEK7_VIDEO_PLAN.md](../WEEK7_VIDEO_PLAN.md)에 정리했다.
