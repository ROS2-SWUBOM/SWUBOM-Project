# E1 vs E3 비교 영상

**실제 RViz 화면 녹화**다. 가상 디스플레이(Xvfb)에 RViz 를 띄우고 ffmpeg `x11grab` 으로 그 화면을 녹화했다.
로그로 다시 그린 애니메이션이 아니다. 실험 PC 에 데스크톱이 없어(`multi-user.target`) 이 방식을 썼다.

| 파일 | 내용 |
| --- | --- |
| `E1_vs_E3_side_by_side.mp4` | 좌 E1 / 우 E3, 1920×600, 75초 (SHA-256 `806a35994c37349bb697a7d80e7d412c11d5df98c68bd1332b4497c3f8e99e34`) |
| `E1/E1_rviz.mp4` | E1 단독, 1280×720, 15fps (SHA-256 `a326176563717f421fd5068c09c45baa5e8255b3d16bcda4a09dec280951f758`) |
| `E3/E3_rviz.mp4` | E3 단독 (SHA-256 `88545ce9607090d255c3b57942a6bef55effbdba942d85b242ab379468dbd0b9`) |
| `*/demo_meta.json` | 적용 파라미터 live 조회값, 영상 중 `/cmd_vel` p95, 첫 목표 시간 |
| `*/nav2_params.yaml` | 실제로 띄운 설정 파일 사본 |

| 조건 | 설정 | live 조회 `max_velocity` | 영상 중 `/cmd_vel` p95 | 첫 목표 도착 |
| --- | --- | --- | ---: | ---: |
| E1 | 봉인 원본 (`21f6a890657d…`) | [0.26, 0.0, 1.0] | 0.26 | 14.1 s |
| E3 | smoother 0.26 → 0.078 (`271cd90cfb71…`, 5주차 E3 와 동일) | [0.078, 0.0, 1.0] | 0.078 | 43.8 s |

보는 법:
- 시작 (-2.0, -0.5), 목표 (1.5, -0.5) 동일. 측정 실행과 같은 관찰기가 초기 위치·목표를 자동 전송.
- 좌하단 `t` 는 녹화 경과 시간. 왼쪽 Nav2 패널의 `Time taken`, `Distance remaining` 이 실시간 값.
- E1 은 약 14초에 첫 목표에 도착한 뒤 관찰기가 다음 목표(시작점)를 보내 왕복을 계속한다. 15초 화면에서 E1 은 이미 복귀 중, E3 는 첫 목표까지 2.42 m 남음.

주의:
- **측정 실행이 아니다.** 결과 표·GT 에 넣지 않았다 (`not_a_measurement_run: true`). ROS_DOMAIN_ID 107 로 측정과 분리.
- GPU 없이 소프트웨어 렌더링. Gazebo 화면(gzclient)이 아니라 RViz 만 녹화했다.
- RViz 설정은 공식 `nav2_default_view.rviz` 사본에서 창 크기·위치·확대만 바꿈 (`tools_week7/demo_rviz.rviz`).
- 활성 설정 파일(`output/week5/active/nav2_params.yaml`)은 건드리지 않음.

재현: `python3 tools_week7/record_demo.py E1 --seconds 75`, `… E3 --seconds 75` 후 README 생성 명령은 RESULTS.md 참고.
