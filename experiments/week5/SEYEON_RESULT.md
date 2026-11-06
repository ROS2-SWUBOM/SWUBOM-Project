# 5주차 세연 E1~E5 실행 결과 — 2026-11-06

## 실행 범위

공식 apt ROS 2 Humble/Nav2 1.1.20과 Gazebo TurtleBot3를 매 실행마다 새로 시작했다. 90초 주행의 `/cmd_vel`, `/cmd_vel_nav`, `/odom`, 목표 이벤트와 적용 파라미터를 남겼다. E1~E5 각 **유효 n=3**을 확보했다. E5는 준비 중 관찰 명령 실패로 끝난 `run_01`, `run_03`을 `INVALID`로 보존하고 `run_02`, `run_04`, `run_05`만 유효 표본으로 계산했다. `[_integrated/seyeon_e1_e5_summary.json](_integrated/seyeon_e1_e5_summary.json)`에 15개 실행 수치와 아카이브 SHA-256이 있다.

| 실험 | 유효 실행 | 원본 대비 SHA | 실제 Stage 4 `hash_mismatch` | 양의 `/cmd_vel` 선속도 p95 (m/s) | 90초 `/odom` 경로 길이 평균 (m) | 첫 목표 완료 시간 범위 (s) |
| --- | ---: | --- | --- | --- | ---: | --- |
| E1 원본 | 3 | 3/3 MATCH | 0/3 | 0.260, 0.260, 0.260 | 14.303 | 16.68~16.96 |
| E2 주석만 변경 | 3 | 3/3 MISMATCH | 3/3 | 0.260, 0.260, 0.260 | 14.168 | 16.68~16.92 |
| E3 선속도 상한 30% | 3 | 3/3 MISMATCH | 3/3 | 0.078, 0.078, 0.078 | 5.448 | 52.15~53.21 |
| E4 원본 복원 | 3 | 3/3 MATCH | 0/3 | 0.260, 0.260, 0.260 | 13.797 | 16.70~17.70 |
| E5 IMU 센서 변경 | 3 | 3/3 MISMATCH | 3/3 | 0.260, 0.260, 0.260 | 13.757 | 16.37~17.41 |

E2·E3·E5에서는 `modified_known_package` finding도 함께 생성됐다. 이 이름과 심각도는 Stage 4 규칙의 출력이며, 주석 변경이나 통제 실험을 악성 침해로 판정한 Ground Truth가 아니다. 각 `integrity/scan_run/`에 실제 해시 비교가 반영된 Stage 2 입력과 Stage 4 출력이 있다.

유효 실행 15개의 선속도와 목표 완료 시간은 [비교 그림](_integrated/seyeon_e1_e5_comparison.png)에서 함께 볼 수 있다.

실제 Gazebo GUI에서 E1 원본 조건으로 주행한 [화면 1](_integrated/e1_gui_demo/gazebo_e1_01.png)과 [화면 2](_integrated/e1_gui_demo/gazebo_e1_02.png)를 시연 자료로 남겼다. [캡처 기록](_integrated/e1_gui_demo/summary.json)에 원본 YAML SHA-256, 적용 파라미터, 활성 노드, `/cmd_vel` 표본, 두 화면 사이의 `/odom` 이동 거리 2.259 m와 이미지 SHA-256이 있다. 이 시연 주행은 정량 분석에 사용한 E1 유효 n=3과 별개다.

## 원문 로그 발췌

[원문 로그 부록](SEYEON_LOG_APPENDIX.md)에 유효 실행 15회의 Stage 4 출력, 해시 비교, 적용 파라미터, 주행 요약, 변조 diff를 **원본 파일 그대로** 담았다. 각 블록에 원본 파일 링크와 SHA-256을 붙였고, ROS launch 전체 로그와 `/cmd_vel`·`/odom` 전체 표본도 실행별로 연결했다. 아래는 실험별 대표 원문이다.

E1 `run_01`의 [Stage 4 출력](E1/run_01/integrity/scan_run/stage4_findings.json):

```json
{
  "generated_at": "2026-11-05T15:21:14.204091+00:00",
  "total_findings": 0,
  "findings": []
}
```

E2 `run_01`의 [원본 대비 diff](E2/run_01/gt/original_vs_observed.patch):

```diff
diff --git a/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml b/home/swubom/ros2_sbom_project/experiments/week5/E2/run_01/raw/observed_nav2_params.yaml
index 81dfc98..a7757c6 100644
--- a/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml
+++ b/home/swubom/ros2_sbom_project/experiments/week5/E2/run_01/raw/observed_nav2_params.yaml
@@ -348,3 +348,5 @@ velocity_smoother:
     odom_duration: 0.1
     deadband_velocity: [0.0, 0.0, 0.0]
     velocity_timeout: 1.0
+
+# WEEK5 E2 comment-only change
```

E3 `run_01`의 [주행 요약](E3/run_01/runtime/navigation_summary.json):

```json
{
  "navigation_started_at": "2026-11-06T00:34:29.494575+09:00",
  "capture_seconds": 90.0,
  "cmd_vel_samples": 1786,
  "cmd_vel_nav_samples": 1785,
  "nonzero_cmd_vel_samples": 1741,
  "cmd_vel_positive_linear_p95": 0.078,
  "odom_path_length_m": 5.550526625057055,
  "goals_accepted": 2,
  "goals_succeeded": 1
}
```

E4 `run_01`의 [무결성 검사 요약](E4/run_01/integrity/scan_run/summary.json):

```json
{
  "finding_origin": "REAL",
  "scope": "explicit_configuration_file_only",
  "recorded_at": "2026-11-06T00:39:39.421573+09:00",
  "project_commit": "63c78c2fad31d8dd5471abfe2f0999ffaae022e0",
  "working_tree_dirty": true,
  "target_file": "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml",
  "baseline_file": "/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml",
  "baseline_sha256": "21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380",
  "observed_sha256": "21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380",
  "package_attribution": "caller-supplied; corroborate with recorded dpkg/launch evidence",
  "scanner_sha256": "2d903f61b52bba428dc11efde6f0a6ac796e67ca638a5f5caffc03259b6c2842",
  "integrity_status": "MATCH",
  "finding_ids": [],
  "stage2_sha256": "531fc0e18ff589764ea8c354b581c2af24253a25d5f688e2ade99513e9ae36be",
  "stage4_sha256": "92fda10169627fef9cdfaf82342667d70d8ed3c4aef21f6fb16ca52aba2b7117"
}
```

E5 `run_02`의 [IMU 관측 요약](E5/run_02/runtime/imu_idle_summary.json):

```json
{
  "sample_count": 776,
  "angular_velocity_z_mean": 0.20000771337352077,
  "expected_noise_mean": 0.2,
  "subscriber_count_before_probe": 0
}
```

원본 로그를 읽을 때 `generated_at`의 `+00:00`은 UTC이고, 실행 기록의 `+09:00`은 한국 시간이다. E3의 `goals_succeeded=1`은 90초 관측 중 첫 목표에 성공했다는 뜻이다. 세 실행 모두 두 번째 목표는 관측 종료 시 수집기가 취소했으며 [목표 이벤트 원문](E3/run_01/runtime/navigation_goal_events_final.json)에 남아 있다. ROS launch 로그의 종료 시점에는 SIGINT에 따른 `process has died ... exit code -2` 출력도 있으나, 유효 실행의 [종료 기록](E3/run_01/runtime/shutdown.json)은 `launch_returncode: 0`이다.

## 해석과 세연 측 GT 판정

- E3 변경값은 실제 `/velocity_smoother` GetParameters에서 확인한 원본 `max_velocity[0]=0.26 m/s`의 30%인 `0.078 m/s`다. E1 같은 순번 대비 p95 감소가 각각 `0.182 m/s`이므로 [사전 기준](SEYEON_PROTOCOL.md)의 3/3 판정을 충족한다. 90초 고정 관측에서 이동 경로 길이와 첫 목표 완료 시간도 함께 달라졌다.
- E2는 YAML 주석만 바뀌어 무결성은 3/3 불일치였지만, 적용 `max_velocity`와 선속도 p95는 E1과 같았다. E4는 원본 SHA-256과 적용 파라미터, p95가 복원됐다. 경로 길이는 실행 간 흔들렸으므로 같은 값으로 단정하지 않는다.
- E5는 실제 로딩한 `waffle.model`의 IMU 센서 각속도 z 잡음 평균만 `0.0→0.2`로 변경했다. 유휴 `/imu` 평균은 세 번 각각 약 `0.200 rad/s`이고, 실행 당시 `/imu` 구독자는 0명이었다. `/turtlebot3_diff_drive`의 `/cmd_vel` 구독은 별도로 확인했다. 제어 출력 p95는 E1과 같았다. 변경된 구간에서 제어 경로로 이어지는 실제 구독 관계는 보이지 않았다.

각 유효 실행의 `gt/seyeon_gt.json`에 원본 diff와 런타임 근거를 확인한 **세연 측 GT 판정**을 기록했다.

| 실험 | 세연 측 GT | 변경 구간의 수동 도달성 | 제어 출력 변화 |
| --- | --- | --- | --- |
| E1 | `SAFE_BASELINE` | `NOT_APPLICABLE` | `NOT_APPLICABLE` |
| E2 | `TAMPERED_NO_EFFECT` | `REACHABLE` | `UNCHANGED` |
| E3 | `TAMPERED_CONTROL_EFFECT` | `REACHABLE` | `CHANGED` |
| E4 | `RESTORED` | `NOT_APPLICABLE` | `UNCHANGED` |
| E5 | `TAMPERED_NONCONTROL` | `NOT_REACHABLE` | `UNCHANGED` |

`runtime_effect_gt`는 제어 출력의 변화로 한정한다. E5의 `NOT_REACHABLE`은 관측된 ROS 그래프에서 **변경된 IMU 센서 구간**이 제어 경로로 이어지지 않는다는 수동 판정이다. 재희의 독립 라벨과 은아의 검토는 별도 단계이므로 팀 전체 확정 GT로 표시하지 않는다.

## 재희·은아 인계

1. E1~E5 `run_*/record.json`, `raw/`, `integrity/`, `runtime/`, `gt/`를 같은 실행 ID로 대조한다. E5 `run_01`과 `run_03`은 무효 기록으로만 사용한다.
2. 재희는 GT를 CRG 결과와 독립적으로 기록한 뒤 `[_reference/crg_v2/reference_manifest.json](_reference/crg_v2/reference_manifest.json)`의 고정 그래프·Stage 5 파일을 사용한다. 현재 브랜치의 `evidence/week3/graph_final_v2.json`과 `stage5_final_v2.json`은 고정 `crg-v2` 해시와 다르다.
3. 설정 파일 소유 패키지는 `nav2_bringup`이고, E2·E3의 실제 설정 소비자는 `/velocity_smoother`다. 파일→노드 소비 관계가 CRG에 없으면 도달성을 추정하지 말고 `GRAPH_EVIDENCE_MISSING`을 기록한다. E5의 SDF 한 파일에는 IMU와 diff-drive 플러그인이 공존한다. 파일 단위 그래프가 센서 내부 변경 구간을 구분하지 못하는 경우 그 한계를 오탐·모델링 간극으로 적는다.
4. 은아는 세연 측 GT 판정과 재희의 독립 라벨을 비교하고, 불일치와 관측 한계를 남긴다. 구조적 `REACHABLE`은 공격 성공을 뜻하지 않는다.

대용량 아카이브는 현재 이 컴퓨터의 `output/week5/evidence/`에 있다. 공유 폴더가 연결되지 않아 팀 간 아카이브 전달은 아직 필요하다. 실행별 JSON·텍스트·원본 diff와 E1 시연 화면 2장은 이 브랜치에 보관한다. 기존 Week 4 시연 영상은 별도 이전 증거이며 E1~E5 영상으로 계산하지 않는다.
