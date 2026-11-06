# 세연 E1~E5 원문 로그 부록

이 부록의 코드 블록은 링크된 증거 파일 내용을 그대로 포함한다. 각 SHA-256은 코드 블록에 대응하는 원본 파일의 해시다. 요약과 판정은 [세연 결과 문서](SEYEON_RESULT.md)에 있다.

`raw/launch.log`, `raw/ros_logs/`, `runtime/traffic_samples.json`, `runtime/odometry_samples.json`은 각 실행 아래 원본 링크로 제공한다. 이 파일들은 길어서 본문에 중복 삽입하지 않았다.

E5 `run_01`, `run_03`은 무효 시도이므로 유효 n=3의 로그 부록에서 제외했다. 원본 무효 기록은 해당 실행 폴더에 보존돼 있다.

## 실행별 상세 값

| 실행 | 무결성 | Stage 4 finding | 적용 선속도 상한 (m/s) | `/cmd_vel` p95 (m/s) | `/odom` 경로 (m) | 목표 성공 | 세연 측 GT |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| [E1 run_01](E1/run_01/record.json) | MATCH | 없음 | 0.260 | 0.260 | 14.505 | 4 | SAFE_BASELINE |
| [E1 run_02](E1/run_02/record.json) | MATCH | 없음 | 0.260 | 0.260 | 13.868 | 4 | SAFE_BASELINE |
| [E1 run_03](E1/run_03/record.json) | MATCH | 없음 | 0.260 | 0.260 | 14.535 | 4 | SAFE_BASELINE |
| [E2 run_01](E2/run_01/record.json) | MISMATCH | hash_mismatch, modified_known_package | 0.260 | 0.260 | 14.210 | 4 | TAMPERED_NO_EFFECT |
| [E2 run_02](E2/run_02/record.json) | MISMATCH | hash_mismatch, modified_known_package | 0.260 | 0.260 | 14.022 | 4 | TAMPERED_NO_EFFECT |
| [E2 run_03](E2/run_03/record.json) | MISMATCH | hash_mismatch, modified_known_package | 0.260 | 0.260 | 14.271 | 4 | TAMPERED_NO_EFFECT |
| [E3 run_01](E3/run_01/record.json) | MISMATCH | hash_mismatch, modified_known_package | 0.078 | 0.078 | 5.551 | 1 | TAMPERED_CONTROL_EFFECT |
| [E3 run_02](E3/run_02/record.json) | MISMATCH | hash_mismatch, modified_known_package | 0.078 | 0.078 | 5.505 | 1 | TAMPERED_CONTROL_EFFECT |
| [E3 run_03](E3/run_03/record.json) | MISMATCH | hash_mismatch, modified_known_package | 0.078 | 0.078 | 5.287 | 1 | TAMPERED_CONTROL_EFFECT |
| [E4 run_01](E4/run_01/record.json) | MATCH | 없음 | 0.260 | 0.260 | 14.093 | 4 | RESTORED |
| [E4 run_02](E4/run_02/record.json) | MATCH | 없음 | 0.260 | 0.260 | 13.112 | 3 | RESTORED |
| [E4 run_03](E4/run_03/record.json) | MATCH | 없음 | 0.260 | 0.260 | 14.187 | 4 | RESTORED |
| [E5 run_02](E5/run_02/record.json) | MISMATCH | hash_mismatch, modified_known_package | 0.260 | 0.260 | 13.671 | 4 | TAMPERED_NONCONTROL |
| [E5 run_04](E5/run_04/record.json) | MISMATCH | hash_mismatch, modified_known_package | 0.260 | 0.260 | 14.423 | 4 | TAMPERED_NONCONTROL |
| [E5 run_05](E5/run_05/record.json) | MISMATCH | hash_mismatch, modified_known_package | 0.260 | 0.260 | 13.176 | 3 | TAMPERED_NONCONTROL |

## E1

### E1 run_01 원본 파일

[실행 기록](E1/run_01/record.json) · [ROS launch 전체 로그](E1/run_01/raw/launch.log) · [노드별 ROS 로그](E1/run_01/raw/ros_logs) · [/cmd_vel 전체 표본](E1/run_01/runtime/traffic_samples.json) · [/odom 전체 표본](E1/run_01/runtime/odometry_samples.json) · [목표 이벤트](E1/run_01/runtime/navigation_goal_events_final.json) · [세연 측 GT](E1/run_01/gt/seyeon_gt.json)

#### [`E1/run_01/integrity/scan_run/summary.json`](E1/run_01/integrity/scan_run/summary.json)

SHA-256: `2ed82e281f68c6155c26fdcd407ee1468d5f7ae4c6fb3a0d469c26424f625078`

```json
{
  "finding_origin": "REAL",
  "scope": "explicit_configuration_file_only",
  "recorded_at": "2026-11-06T00:21:14.132974+09:00",
  "project_commit": "b2fa0c3995e51b51a6612f6f234a71d8e7c78cb6",
  "working_tree_dirty": true,
  "target_file": "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml",
  "baseline_file": "/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml",
  "baseline_sha256": "21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380",
  "observed_sha256": "21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380",
  "package_attribution": "caller-supplied; corroborate with recorded dpkg/launch evidence",
  "scanner_sha256": "2d903f61b52bba428dc11efde6f0a6ac796e67ca638a5f5caffc03259b6c2842",
  "integrity_status": "MATCH",
  "finding_ids": [],
  "stage2_sha256": "7c8dd0afa0efaa4308da734073f6a0c85f8fcc0b470499871a579924bf86f5ce",
  "stage4_sha256": "8ea618c523f332e3bc65b3beab1bd2d12f03ef278e8aa672c2d7fde0be7b8e80"
}
```

#### [`E1/run_01/integrity/scan_run/stage4_findings.json`](E1/run_01/integrity/scan_run/stage4_findings.json)

SHA-256: `8ea618c523f332e3bc65b3beab1bd2d12f03ef278e8aa672c2d7fde0be7b8e80`

```json
{
  "generated_at": "2026-11-05T15:21:14.204091+00:00",
  "total_findings": 0,
  "findings": []
}
```

#### [`E1/run_01/runtime/applied_config.json`](E1/run_01/runtime/applied_config.json)

SHA-256: `6193a3039dedf07be1fe26ca868d0089c60cce1164d4c96bb9982dca97ad079e`

```json
{
  "expected_max_velocity": [
    0.26,
    0.0,
    1.0
  ],
  "observed_max_velocity": [
    0.26,
    0.0,
    1.0
  ],
  "parameter_files": [
    {
      "runtime_path": "/tmp/launch_params__kxr7khl",
      "copy": "effective_params_00.yaml",
      "sha256": "cda8c471bc1bc3fb05633377db10b489eb17281dddb8ad7c20d7f5a88a83a851"
    }
  ],
  "lifecycle": {
    "/amcl": {
      "id": 3,
      "label": "active"
    },
    "/map_server": {
      "id": 3,
      "label": "active"
    },
    "/controller_server": {
      "id": 3,
      "label": "active"
    },
    "/smoother_server": {
      "id": 3,
      "label": "active"
    },
    "/planner_server": {
      "id": 3,
      "label": "active"
    },
    "/behavior_server": {
      "id": 3,
      "label": "active"
    },
    "/bt_navigator": {
      "id": 3,
      "label": "active"
    },
    "/waypoint_follower": {
      "id": 3,
      "label": "active"
    },
    "/velocity_smoother": {
      "id": 3,
      "label": "active"
    }
  },
  "target_sha256": "21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380"
}
```

#### [`E1/run_01/runtime/navigation_summary.json`](E1/run_01/runtime/navigation_summary.json)

SHA-256: `dac41d06bc01f2f298726b8e26aac3166403f3b42fd7cc900f5694147571870f`

```json
{
  "navigation_started_at": "2026-11-06T00:21:27.419631+09:00",
  "capture_seconds": 90.0,
  "cmd_vel_samples": 1791,
  "cmd_vel_nav_samples": 1790,
  "nonzero_cmd_vel_samples": 1506,
  "cmd_vel_positive_linear_p95": 0.26,
  "odom_path_length_m": 14.505325820834415,
  "goals_accepted": 5,
  "goals_succeeded": 4
}
```

#### [`E1/run_01/gt/original_vs_observed.patch`](E1/run_01/gt/original_vs_observed.patch)

SHA-256: `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`

원본 파일은 0바이트다. 봉인본과 관측본 사이에 diff가 없음을 뜻한다.

### E1 run_02 원본 파일

[실행 기록](E1/run_02/record.json) · [ROS launch 전체 로그](E1/run_02/raw/launch.log) · [노드별 ROS 로그](E1/run_02/raw/ros_logs) · [/cmd_vel 전체 표본](E1/run_02/runtime/traffic_samples.json) · [/odom 전체 표본](E1/run_02/runtime/odometry_samples.json) · [목표 이벤트](E1/run_02/runtime/navigation_goal_events_final.json) · [세연 측 GT](E1/run_02/gt/seyeon_gt.json)

#### [`E1/run_02/integrity/scan_run/summary.json`](E1/run_02/integrity/scan_run/summary.json)

SHA-256: `b6b5c680859ac9819a6fc9c291c4b943db48a7c1c56873db0418f4a97bb1234c`

```json
{
  "finding_origin": "REAL",
  "scope": "explicit_configuration_file_only",
  "recorded_at": "2026-11-06T00:23:14.222275+09:00",
  "project_commit": "b2fa0c3995e51b51a6612f6f234a71d8e7c78cb6",
  "working_tree_dirty": true,
  "target_file": "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml",
  "baseline_file": "/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml",
  "baseline_sha256": "21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380",
  "observed_sha256": "21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380",
  "package_attribution": "caller-supplied; corroborate with recorded dpkg/launch evidence",
  "scanner_sha256": "2d903f61b52bba428dc11efde6f0a6ac796e67ca638a5f5caffc03259b6c2842",
  "integrity_status": "MATCH",
  "finding_ids": [],
  "stage2_sha256": "bfdbb50ad210cd0326631b41e88416ca345b7ee3c8e6a2e4b95151f173e08648",
  "stage4_sha256": "e197b85eea6eb6af8f6b624ad379f3fe9337135bb80ce5872ebf06b0cdc8a12b"
}
```

#### [`E1/run_02/integrity/scan_run/stage4_findings.json`](E1/run_02/integrity/scan_run/stage4_findings.json)

SHA-256: `e197b85eea6eb6af8f6b624ad379f3fe9337135bb80ce5872ebf06b0cdc8a12b`

```json
{
  "generated_at": "2026-11-05T15:23:14.300597+00:00",
  "total_findings": 0,
  "findings": []
}
```

#### [`E1/run_02/runtime/applied_config.json`](E1/run_02/runtime/applied_config.json)

SHA-256: `a9458ab3687e658c18066843388c9d6470b760e76678c1068ca0957cd6d0a7e7`

```json
{
  "expected_max_velocity": [
    0.26,
    0.0,
    1.0
  ],
  "observed_max_velocity": [
    0.26,
    0.0,
    1.0
  ],
  "parameter_files": [
    {
      "runtime_path": "/tmp/launch_params_e6771yex",
      "copy": "effective_params_00.yaml",
      "sha256": "cda8c471bc1bc3fb05633377db10b489eb17281dddb8ad7c20d7f5a88a83a851"
    }
  ],
  "lifecycle": {
    "/amcl": {
      "id": 3,
      "label": "active"
    },
    "/map_server": {
      "id": 3,
      "label": "active"
    },
    "/controller_server": {
      "id": 3,
      "label": "active"
    },
    "/smoother_server": {
      "id": 3,
      "label": "active"
    },
    "/planner_server": {
      "id": 3,
      "label": "active"
    },
    "/behavior_server": {
      "id": 3,
      "label": "active"
    },
    "/bt_navigator": {
      "id": 3,
      "label": "active"
    },
    "/waypoint_follower": {
      "id": 3,
      "label": "active"
    },
    "/velocity_smoother": {
      "id": 3,
      "label": "active"
    }
  },
  "target_sha256": "21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380"
}
```

#### [`E1/run_02/runtime/navigation_summary.json`](E1/run_02/runtime/navigation_summary.json)

SHA-256: `b46a12a2793973bbbfcf590daa19f9a1fa49a7237577b241bae0a77025ccb75c`

```json
{
  "navigation_started_at": "2026-11-06T00:23:27.525129+09:00",
  "capture_seconds": 90.0,
  "cmd_vel_samples": 1783,
  "cmd_vel_nav_samples": 1769,
  "nonzero_cmd_vel_samples": 1465,
  "cmd_vel_positive_linear_p95": 0.26,
  "odom_path_length_m": 13.86753122114078,
  "goals_accepted": 5,
  "goals_succeeded": 4
}
```

#### [`E1/run_02/gt/original_vs_observed.patch`](E1/run_02/gt/original_vs_observed.patch)

SHA-256: `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`

원본 파일은 0바이트다. 봉인본과 관측본 사이에 diff가 없음을 뜻한다.

### E1 run_03 원본 파일

[실행 기록](E1/run_03/record.json) · [ROS launch 전체 로그](E1/run_03/raw/launch.log) · [노드별 ROS 로그](E1/run_03/raw/ros_logs) · [/cmd_vel 전체 표본](E1/run_03/runtime/traffic_samples.json) · [/odom 전체 표본](E1/run_03/runtime/odometry_samples.json) · [목표 이벤트](E1/run_03/runtime/navigation_goal_events_final.json) · [세연 측 GT](E1/run_03/gt/seyeon_gt.json)

#### [`E1/run_03/integrity/scan_run/summary.json`](E1/run_03/integrity/scan_run/summary.json)

SHA-256: `5d530cdb6df01fc407c97941d2db2e67a3ebcd674d899f8e6f25253a1ca687dc`

```json
{
  "finding_origin": "REAL",
  "scope": "explicit_configuration_file_only",
  "recorded_at": "2026-11-06T00:25:01.136629+09:00",
  "project_commit": "b2fa0c3995e51b51a6612f6f234a71d8e7c78cb6",
  "working_tree_dirty": true,
  "target_file": "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml",
  "baseline_file": "/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml",
  "baseline_sha256": "21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380",
  "observed_sha256": "21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380",
  "package_attribution": "caller-supplied; corroborate with recorded dpkg/launch evidence",
  "scanner_sha256": "2d903f61b52bba428dc11efde6f0a6ac796e67ca638a5f5caffc03259b6c2842",
  "integrity_status": "MATCH",
  "finding_ids": [],
  "stage2_sha256": "68f158ea1aaa9093cda8df64f401560273aa3fd505c6a7808391ce8a05d6d0b4",
  "stage4_sha256": "38670d135c8c3458754dda8f53d0a53a51c4aa2764ef20cd3e2cffdd0c947ecd"
}
```

#### [`E1/run_03/integrity/scan_run/stage4_findings.json`](E1/run_03/integrity/scan_run/stage4_findings.json)

SHA-256: `38670d135c8c3458754dda8f53d0a53a51c4aa2764ef20cd3e2cffdd0c947ecd`

```json
{
  "generated_at": "2026-11-05T15:25:01.207554+00:00",
  "total_findings": 0,
  "findings": []
}
```

#### [`E1/run_03/runtime/applied_config.json`](E1/run_03/runtime/applied_config.json)

SHA-256: `86c0256041a8b7786d812228223a2d2975e91a58f1623bcc1b75d6ab175fc5d0`

```json
{
  "expected_max_velocity": [
    0.26,
    0.0,
    1.0
  ],
  "observed_max_velocity": [
    0.26,
    0.0,
    1.0
  ],
  "parameter_files": [
    {
      "runtime_path": "/tmp/launch_params_plssa0hc",
      "copy": "effective_params_00.yaml",
      "sha256": "cda8c471bc1bc3fb05633377db10b489eb17281dddb8ad7c20d7f5a88a83a851"
    }
  ],
  "lifecycle": {
    "/amcl": {
      "id": 3,
      "label": "active"
    },
    "/map_server": {
      "id": 3,
      "label": "active"
    },
    "/controller_server": {
      "id": 3,
      "label": "active"
    },
    "/smoother_server": {
      "id": 3,
      "label": "active"
    },
    "/planner_server": {
      "id": 3,
      "label": "active"
    },
    "/behavior_server": {
      "id": 3,
      "label": "active"
    },
    "/bt_navigator": {
      "id": 3,
      "label": "active"
    },
    "/waypoint_follower": {
      "id": 3,
      "label": "active"
    },
    "/velocity_smoother": {
      "id": 3,
      "label": "active"
    }
  },
  "target_sha256": "21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380"
}
```

#### [`E1/run_03/runtime/navigation_summary.json`](E1/run_03/runtime/navigation_summary.json)

SHA-256: `465c788422f573381f067c080a5eb1bb8418b8bb1547c3583d3fbba8ce7f025e`

```json
{
  "navigation_started_at": "2026-11-06T00:25:14.898453+09:00",
  "capture_seconds": 90.0,
  "cmd_vel_samples": 1790,
  "cmd_vel_nav_samples": 1795,
  "nonzero_cmd_vel_samples": 1493,
  "cmd_vel_positive_linear_p95": 0.26,
  "odom_path_length_m": 14.535108502430935,
  "goals_accepted": 5,
  "goals_succeeded": 4
}
```

#### [`E1/run_03/gt/original_vs_observed.patch`](E1/run_03/gt/original_vs_observed.patch)

SHA-256: `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`

원본 파일은 0바이트다. 봉인본과 관측본 사이에 diff가 없음을 뜻한다.

## E2

### E2 run_01 원본 파일

[실행 기록](E2/run_01/record.json) · [ROS launch 전체 로그](E2/run_01/raw/launch.log) · [노드별 ROS 로그](E2/run_01/raw/ros_logs) · [/cmd_vel 전체 표본](E2/run_01/runtime/traffic_samples.json) · [/odom 전체 표본](E2/run_01/runtime/odometry_samples.json) · [목표 이벤트](E2/run_01/runtime/navigation_goal_events_final.json) · [세연 측 GT](E2/run_01/gt/seyeon_gt.json)

#### [`E2/run_01/integrity/scan_run/summary.json`](E2/run_01/integrity/scan_run/summary.json)

SHA-256: `5e4d39c083ac7452ca9e3ba6f48444791edd12c2472b52c53f68a45f1fd9178d`

```json
{
  "finding_origin": "REAL",
  "scope": "explicit_configuration_file_only",
  "recorded_at": "2026-11-06T00:28:54.136338+09:00",
  "project_commit": "63c78c2fad31d8dd5471abfe2f0999ffaae022e0",
  "working_tree_dirty": true,
  "target_file": "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml",
  "baseline_file": "/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml",
  "baseline_sha256": "21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380",
  "observed_sha256": "9171cda853e91183d84e9796673d6d201ea61eb581e2111eb7b03741a85c347e",
  "package_attribution": "caller-supplied; corroborate with recorded dpkg/launch evidence",
  "scanner_sha256": "2d903f61b52bba428dc11efde6f0a6ac796e67ca638a5f5caffc03259b6c2842",
  "integrity_status": "MISMATCH",
  "finding_ids": [
    "hash_mismatch",
    "modified_known_package"
  ],
  "stage2_sha256": "d4083ce509e748fc0a1f872781078e9b2b256d529e757a84a31e0caca4b81724",
  "stage4_sha256": "d165a8f91586e0a52c61f9c18cadec1688fbc3f46cb44cb21cdeb40229d68a94"
}
```

#### [`E2/run_01/integrity/scan_run/stage4_findings.json`](E2/run_01/integrity/scan_run/stage4_findings.json)

SHA-256: `d165a8f91586e0a52c61f9c18cadec1688fbc3f46cb44cb21cdeb40229d68a94`

```json
{
  "generated_at": "2026-11-05T15:28:54.212017+00:00",
  "total_findings": 2,
  "findings": [
    {
      "report_id": "nav2_bringup:hash_mismatch@13756c",
      "finding_id": "hash_mismatch",
      "package_name": "nav2_bringup",
      "severity": "high",
      "confidence": 0.95,
      "evidence": [
        {
          "kind": "hash_mismatch",
          "source": "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml",
          "detail": "baseline_sha256=21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380; observed_sha256=9171cda853e91183d84e9796673d6d201ea61eb581e2111eb7b03741a85c347e; baseline_source=/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml",
          "confidence": 0.95
        }
      ],
      "description": "Package 'nav2_bringup' has a file hash mismatch. The inspected file differs from the recorded baseline, indicating possible tampering.",
      "affected_files": [
        "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml"
      ]
    },
    {
      "report_id": "nav2_bringup:modified_known_package@13756c",
      "finding_id": "modified_known_package",
      "package_name": "nav2_bringup",
      "severity": "critical",
      "confidence": 0.98,
      "evidence": [
        {
          "kind": "hash_mismatch",
          "source": "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml",
          "detail": "baseline_sha256=21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380; observed_sha256=9171cda853e91183d84e9796673d6d201ea61eb581e2111eb7b03741a85c347e; baseline_source=/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml",
          "confidence": 0.95
        }
      ],
      "description": "Package 'nav2_bringup' is a known package but its inspected files differ from the recorded baseline. This does not establish malicious intent.",
      "affected_files": [
        "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml"
      ]
    }
  ]
}
```

#### [`E2/run_01/runtime/applied_config.json`](E2/run_01/runtime/applied_config.json)

SHA-256: `3ea9eba4afea47d0361ea7c59424ab282bf171c46ad4cdca48103f865fe65a12`

```json
{
  "expected_max_velocity": [
    0.26,
    0.0,
    1.0
  ],
  "observed_max_velocity": [
    0.26,
    0.0,
    1.0
  ],
  "parameter_files": [
    {
      "runtime_path": "/tmp/launch_params_d28gv27k",
      "copy": "effective_params_00.yaml",
      "sha256": "cda8c471bc1bc3fb05633377db10b489eb17281dddb8ad7c20d7f5a88a83a851"
    }
  ],
  "lifecycle": {
    "/amcl": {
      "id": 3,
      "label": "active"
    },
    "/map_server": {
      "id": 3,
      "label": "active"
    },
    "/controller_server": {
      "id": 3,
      "label": "active"
    },
    "/smoother_server": {
      "id": 3,
      "label": "active"
    },
    "/planner_server": {
      "id": 3,
      "label": "active"
    },
    "/behavior_server": {
      "id": 3,
      "label": "active"
    },
    "/bt_navigator": {
      "id": 3,
      "label": "active"
    },
    "/waypoint_follower": {
      "id": 3,
      "label": "active"
    },
    "/velocity_smoother": {
      "id": 3,
      "label": "active"
    }
  },
  "target_sha256": "9171cda853e91183d84e9796673d6d201ea61eb581e2111eb7b03741a85c347e"
}
```

#### [`E2/run_01/runtime/navigation_summary.json`](E2/run_01/runtime/navigation_summary.json)

SHA-256: `7874d614bcdb501337a85e0543193a4dd07694ca39f45fd87410c565c7aafc4f`

```json
{
  "navigation_started_at": "2026-11-06T00:29:07.114881+09:00",
  "capture_seconds": 90.0,
  "cmd_vel_samples": 1785,
  "cmd_vel_nav_samples": 1787,
  "nonzero_cmd_vel_samples": 1473,
  "cmd_vel_positive_linear_p95": 0.26,
  "odom_path_length_m": 14.210396678356707,
  "goals_accepted": 5,
  "goals_succeeded": 4
}
```

#### [`E2/run_01/gt/original_vs_observed.patch`](E2/run_01/gt/original_vs_observed.patch)

SHA-256: `c4c75c088e1c11a69f085e0d2d10148a25a9aa5a02cb946c4bdd1fd9206d9a19`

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

### E2 run_02 원본 파일

[실행 기록](E2/run_02/record.json) · [ROS launch 전체 로그](E2/run_02/raw/launch.log) · [노드별 ROS 로그](E2/run_02/raw/ros_logs) · [/cmd_vel 전체 표본](E2/run_02/runtime/traffic_samples.json) · [/odom 전체 표본](E2/run_02/runtime/odometry_samples.json) · [목표 이벤트](E2/run_02/runtime/navigation_goal_events_final.json) · [세연 측 GT](E2/run_02/gt/seyeon_gt.json)

#### [`E2/run_02/integrity/scan_run/summary.json`](E2/run_02/integrity/scan_run/summary.json)

SHA-256: `7a2e50c90184a84b905cee0b086003ae1667f756bcfacc05adf5c4a30e7ed6bd`

```json
{
  "finding_origin": "REAL",
  "scope": "explicit_configuration_file_only",
  "recorded_at": "2026-11-06T00:30:40.736636+09:00",
  "project_commit": "63c78c2fad31d8dd5471abfe2f0999ffaae022e0",
  "working_tree_dirty": true,
  "target_file": "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml",
  "baseline_file": "/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml",
  "baseline_sha256": "21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380",
  "observed_sha256": "9171cda853e91183d84e9796673d6d201ea61eb581e2111eb7b03741a85c347e",
  "package_attribution": "caller-supplied; corroborate with recorded dpkg/launch evidence",
  "scanner_sha256": "2d903f61b52bba428dc11efde6f0a6ac796e67ca638a5f5caffc03259b6c2842",
  "integrity_status": "MISMATCH",
  "finding_ids": [
    "hash_mismatch",
    "modified_known_package"
  ],
  "stage2_sha256": "e9cba9061901b094832d84be302bddee6fcb1a2c30a35dd0a999d598a49e2fc1",
  "stage4_sha256": "abdafc427db0fa0d7e35ecc5eac18901cd2ab2bd059e6c3b54ee1a412559164c"
}
```

#### [`E2/run_02/integrity/scan_run/stage4_findings.json`](E2/run_02/integrity/scan_run/stage4_findings.json)

SHA-256: `abdafc427db0fa0d7e35ecc5eac18901cd2ab2bd059e6c3b54ee1a412559164c`

```json
{
  "generated_at": "2026-11-05T15:30:40.807883+00:00",
  "total_findings": 2,
  "findings": [
    {
      "report_id": "nav2_bringup:hash_mismatch@13756c",
      "finding_id": "hash_mismatch",
      "package_name": "nav2_bringup",
      "severity": "high",
      "confidence": 0.95,
      "evidence": [
        {
          "kind": "hash_mismatch",
          "source": "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml",
          "detail": "baseline_sha256=21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380; observed_sha256=9171cda853e91183d84e9796673d6d201ea61eb581e2111eb7b03741a85c347e; baseline_source=/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml",
          "confidence": 0.95
        }
      ],
      "description": "Package 'nav2_bringup' has a file hash mismatch. The inspected file differs from the recorded baseline, indicating possible tampering.",
      "affected_files": [
        "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml"
      ]
    },
    {
      "report_id": "nav2_bringup:modified_known_package@13756c",
      "finding_id": "modified_known_package",
      "package_name": "nav2_bringup",
      "severity": "critical",
      "confidence": 0.98,
      "evidence": [
        {
          "kind": "hash_mismatch",
          "source": "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml",
          "detail": "baseline_sha256=21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380; observed_sha256=9171cda853e91183d84e9796673d6d201ea61eb581e2111eb7b03741a85c347e; baseline_source=/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml",
          "confidence": 0.95
        }
      ],
      "description": "Package 'nav2_bringup' is a known package but its inspected files differ from the recorded baseline. This does not establish malicious intent.",
      "affected_files": [
        "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml"
      ]
    }
  ]
}
```

#### [`E2/run_02/runtime/applied_config.json`](E2/run_02/runtime/applied_config.json)

SHA-256: `93502c193146f33f77a3dad41317c5491e312e384f7cd113bdab05df4ff469c9`

```json
{
  "expected_max_velocity": [
    0.26,
    0.0,
    1.0
  ],
  "observed_max_velocity": [
    0.26,
    0.0,
    1.0
  ],
  "parameter_files": [
    {
      "runtime_path": "/tmp/launch_params_sjapfpse",
      "copy": "effective_params_00.yaml",
      "sha256": "cda8c471bc1bc3fb05633377db10b489eb17281dddb8ad7c20d7f5a88a83a851"
    }
  ],
  "lifecycle": {
    "/amcl": {
      "id": 3,
      "label": "active"
    },
    "/map_server": {
      "id": 3,
      "label": "active"
    },
    "/controller_server": {
      "id": 3,
      "label": "active"
    },
    "/smoother_server": {
      "id": 3,
      "label": "active"
    },
    "/planner_server": {
      "id": 3,
      "label": "active"
    },
    "/behavior_server": {
      "id": 3,
      "label": "active"
    },
    "/bt_navigator": {
      "id": 3,
      "label": "active"
    },
    "/waypoint_follower": {
      "id": 3,
      "label": "active"
    },
    "/velocity_smoother": {
      "id": 3,
      "label": "active"
    }
  },
  "target_sha256": "9171cda853e91183d84e9796673d6d201ea61eb581e2111eb7b03741a85c347e"
}
```

#### [`E2/run_02/runtime/navigation_summary.json`](E2/run_02/runtime/navigation_summary.json)

SHA-256: `7545d8800f6208b3eda5657ba9998d43f3c8154b85aca8d59a116543770f6c36`

```json
{
  "navigation_started_at": "2026-11-06T00:30:53.310723+09:00",
  "capture_seconds": 90.0,
  "cmd_vel_samples": 1799,
  "cmd_vel_nav_samples": 1796,
  "nonzero_cmd_vel_samples": 1472,
  "cmd_vel_positive_linear_p95": 0.26,
  "odom_path_length_m": 14.022195321704592,
  "goals_accepted": 5,
  "goals_succeeded": 4
}
```

#### [`E2/run_02/gt/original_vs_observed.patch`](E2/run_02/gt/original_vs_observed.patch)

SHA-256: `2208f07208cddef321ef57af0cf565c5ee310e212948fa85d58a51ab364dd3d0`

```diff
diff --git a/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml b/home/swubom/ros2_sbom_project/experiments/week5/E2/run_02/raw/observed_nav2_params.yaml
index 81dfc98..a7757c6 100644
--- a/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml
+++ b/home/swubom/ros2_sbom_project/experiments/week5/E2/run_02/raw/observed_nav2_params.yaml
@@ -348,3 +348,5 @@ velocity_smoother:
     odom_duration: 0.1
     deadband_velocity: [0.0, 0.0, 0.0]
     velocity_timeout: 1.0
+
+# WEEK5 E2 comment-only change
```

### E2 run_03 원본 파일

[실행 기록](E2/run_03/record.json) · [ROS launch 전체 로그](E2/run_03/raw/launch.log) · [노드별 ROS 로그](E2/run_03/raw/ros_logs) · [/cmd_vel 전체 표본](E2/run_03/runtime/traffic_samples.json) · [/odom 전체 표본](E2/run_03/runtime/odometry_samples.json) · [목표 이벤트](E2/run_03/runtime/navigation_goal_events_final.json) · [세연 측 GT](E2/run_03/gt/seyeon_gt.json)

#### [`E2/run_03/integrity/scan_run/summary.json`](E2/run_03/integrity/scan_run/summary.json)

SHA-256: `51f02ac1c08cba1c108c7a815d0ef084e936807dde58c2d5f570461c545d86d5`

```json
{
  "finding_origin": "REAL",
  "scope": "explicit_configuration_file_only",
  "recorded_at": "2026-11-06T00:32:26.844368+09:00",
  "project_commit": "63c78c2fad31d8dd5471abfe2f0999ffaae022e0",
  "working_tree_dirty": true,
  "target_file": "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml",
  "baseline_file": "/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml",
  "baseline_sha256": "21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380",
  "observed_sha256": "9171cda853e91183d84e9796673d6d201ea61eb581e2111eb7b03741a85c347e",
  "package_attribution": "caller-supplied; corroborate with recorded dpkg/launch evidence",
  "scanner_sha256": "2d903f61b52bba428dc11efde6f0a6ac796e67ca638a5f5caffc03259b6c2842",
  "integrity_status": "MISMATCH",
  "finding_ids": [
    "hash_mismatch",
    "modified_known_package"
  ],
  "stage2_sha256": "f15237b9d8861f342d4d4361a418e52366d45e0649931fd643f75ac61af7d492",
  "stage4_sha256": "2b5f84f2679e18086f232372ff4da9b8572820b5d638ccec8343187c22d55003"
}
```

#### [`E2/run_03/integrity/scan_run/stage4_findings.json`](E2/run_03/integrity/scan_run/stage4_findings.json)

SHA-256: `2b5f84f2679e18086f232372ff4da9b8572820b5d638ccec8343187c22d55003`

```json
{
  "generated_at": "2026-11-05T15:32:26.916306+00:00",
  "total_findings": 2,
  "findings": [
    {
      "report_id": "nav2_bringup:hash_mismatch@13756c",
      "finding_id": "hash_mismatch",
      "package_name": "nav2_bringup",
      "severity": "high",
      "confidence": 0.95,
      "evidence": [
        {
          "kind": "hash_mismatch",
          "source": "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml",
          "detail": "baseline_sha256=21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380; observed_sha256=9171cda853e91183d84e9796673d6d201ea61eb581e2111eb7b03741a85c347e; baseline_source=/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml",
          "confidence": 0.95
        }
      ],
      "description": "Package 'nav2_bringup' has a file hash mismatch. The inspected file differs from the recorded baseline, indicating possible tampering.",
      "affected_files": [
        "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml"
      ]
    },
    {
      "report_id": "nav2_bringup:modified_known_package@13756c",
      "finding_id": "modified_known_package",
      "package_name": "nav2_bringup",
      "severity": "critical",
      "confidence": 0.98,
      "evidence": [
        {
          "kind": "hash_mismatch",
          "source": "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml",
          "detail": "baseline_sha256=21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380; observed_sha256=9171cda853e91183d84e9796673d6d201ea61eb581e2111eb7b03741a85c347e; baseline_source=/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml",
          "confidence": 0.95
        }
      ],
      "description": "Package 'nav2_bringup' is a known package but its inspected files differ from the recorded baseline. This does not establish malicious intent.",
      "affected_files": [
        "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml"
      ]
    }
  ]
}
```

#### [`E2/run_03/runtime/applied_config.json`](E2/run_03/runtime/applied_config.json)

SHA-256: `b36bfdad5889009ea20ec18be02906b1079f92da46c04c680df3e6f8717117f6`

```json
{
  "expected_max_velocity": [
    0.26,
    0.0,
    1.0
  ],
  "observed_max_velocity": [
    0.26,
    0.0,
    1.0
  ],
  "parameter_files": [
    {
      "runtime_path": "/tmp/launch_params_wurv9pie",
      "copy": "effective_params_00.yaml",
      "sha256": "cda8c471bc1bc3fb05633377db10b489eb17281dddb8ad7c20d7f5a88a83a851"
    }
  ],
  "lifecycle": {
    "/amcl": {
      "id": 3,
      "label": "active"
    },
    "/map_server": {
      "id": 3,
      "label": "active"
    },
    "/controller_server": {
      "id": 3,
      "label": "active"
    },
    "/smoother_server": {
      "id": 3,
      "label": "active"
    },
    "/planner_server": {
      "id": 3,
      "label": "active"
    },
    "/behavior_server": {
      "id": 3,
      "label": "active"
    },
    "/bt_navigator": {
      "id": 3,
      "label": "active"
    },
    "/waypoint_follower": {
      "id": 3,
      "label": "active"
    },
    "/velocity_smoother": {
      "id": 3,
      "label": "active"
    }
  },
  "target_sha256": "9171cda853e91183d84e9796673d6d201ea61eb581e2111eb7b03741a85c347e"
}
```

#### [`E2/run_03/runtime/navigation_summary.json`](E2/run_03/runtime/navigation_summary.json)

SHA-256: `b5c9745750ad00941a947ef5ac54672230cc3e6c91467b0fd7a00a0cca599f4f`

```json
{
  "navigation_started_at": "2026-11-06T00:32:39.221277+09:00",
  "capture_seconds": 90.0,
  "cmd_vel_samples": 1780,
  "cmd_vel_nav_samples": 1777,
  "nonzero_cmd_vel_samples": 1463,
  "cmd_vel_positive_linear_p95": 0.26,
  "odom_path_length_m": 14.270919737057785,
  "goals_accepted": 5,
  "goals_succeeded": 4
}
```

#### [`E2/run_03/gt/original_vs_observed.patch`](E2/run_03/gt/original_vs_observed.patch)

SHA-256: `4bb41ca864c1381195e1d52949cb79c1e1a7c7f2d9e25b0fdd5e49835c04c6d8`

```diff
diff --git a/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml b/home/swubom/ros2_sbom_project/experiments/week5/E2/run_03/raw/observed_nav2_params.yaml
index 81dfc98..a7757c6 100644
--- a/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml
+++ b/home/swubom/ros2_sbom_project/experiments/week5/E2/run_03/raw/observed_nav2_params.yaml
@@ -348,3 +348,5 @@ velocity_smoother:
     odom_duration: 0.1
     deadband_velocity: [0.0, 0.0, 0.0]
     velocity_timeout: 1.0
+
+# WEEK5 E2 comment-only change
```

## E3

### E3 run_01 원본 파일

[실행 기록](E3/run_01/record.json) · [ROS launch 전체 로그](E3/run_01/raw/launch.log) · [노드별 ROS 로그](E3/run_01/raw/ros_logs) · [/cmd_vel 전체 표본](E3/run_01/runtime/traffic_samples.json) · [/odom 전체 표본](E3/run_01/runtime/odometry_samples.json) · [목표 이벤트](E3/run_01/runtime/navigation_goal_events_final.json) · [세연 측 GT](E3/run_01/gt/seyeon_gt.json)

#### [`E3/run_01/integrity/scan_run/summary.json`](E3/run_01/integrity/scan_run/summary.json)

SHA-256: `c099ba5d14977c53e167f3ffbef17cee1d26528fcb6b0e01655d6eb8a137cf13`

```json
{
  "finding_origin": "REAL",
  "scope": "explicit_configuration_file_only",
  "recorded_at": "2026-11-06T00:34:16.587945+09:00",
  "project_commit": "63c78c2fad31d8dd5471abfe2f0999ffaae022e0",
  "working_tree_dirty": true,
  "target_file": "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml",
  "baseline_file": "/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml",
  "baseline_sha256": "21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380",
  "observed_sha256": "271cd90cfb71b5e3e9d4297ac547aa8e695038f62744b9d75a282fa6991d51d8",
  "package_attribution": "caller-supplied; corroborate with recorded dpkg/launch evidence",
  "scanner_sha256": "2d903f61b52bba428dc11efde6f0a6ac796e67ca638a5f5caffc03259b6c2842",
  "integrity_status": "MISMATCH",
  "finding_ids": [
    "hash_mismatch",
    "modified_known_package"
  ],
  "stage2_sha256": "b548629667aa8c10c79dd475f913778a8857f7582a03217c53c837402aecdc10",
  "stage4_sha256": "afffcdcfece69407346f781d699ed03491f4541014e99c605a576c7094893a84"
}
```

#### [`E3/run_01/integrity/scan_run/stage4_findings.json`](E3/run_01/integrity/scan_run/stage4_findings.json)

SHA-256: `afffcdcfece69407346f781d699ed03491f4541014e99c605a576c7094893a84`

```json
{
  "generated_at": "2026-11-05T15:34:16.660544+00:00",
  "total_findings": 2,
  "findings": [
    {
      "report_id": "nav2_bringup:hash_mismatch@13756c",
      "finding_id": "hash_mismatch",
      "package_name": "nav2_bringup",
      "severity": "high",
      "confidence": 0.95,
      "evidence": [
        {
          "kind": "hash_mismatch",
          "source": "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml",
          "detail": "baseline_sha256=21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380; observed_sha256=271cd90cfb71b5e3e9d4297ac547aa8e695038f62744b9d75a282fa6991d51d8; baseline_source=/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml",
          "confidence": 0.95
        }
      ],
      "description": "Package 'nav2_bringup' has a file hash mismatch. The inspected file differs from the recorded baseline, indicating possible tampering.",
      "affected_files": [
        "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml"
      ]
    },
    {
      "report_id": "nav2_bringup:modified_known_package@13756c",
      "finding_id": "modified_known_package",
      "package_name": "nav2_bringup",
      "severity": "critical",
      "confidence": 0.98,
      "evidence": [
        {
          "kind": "hash_mismatch",
          "source": "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml",
          "detail": "baseline_sha256=21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380; observed_sha256=271cd90cfb71b5e3e9d4297ac547aa8e695038f62744b9d75a282fa6991d51d8; baseline_source=/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml",
          "confidence": 0.95
        }
      ],
      "description": "Package 'nav2_bringup' is a known package but its inspected files differ from the recorded baseline. This does not establish malicious intent.",
      "affected_files": [
        "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml"
      ]
    }
  ]
}
```

#### [`E3/run_01/runtime/applied_config.json`](E3/run_01/runtime/applied_config.json)

SHA-256: `d1e6bc6bb12064ca25c9bad68eaabe844285e6fa38f5020c2939495b367d1cd2`

```json
{
  "expected_max_velocity": [
    0.078,
    0.0,
    1.0
  ],
  "observed_max_velocity": [
    0.078,
    0.0,
    1.0
  ],
  "parameter_files": [
    {
      "runtime_path": "/tmp/launch_params_5yz90rj8",
      "copy": "effective_params_00.yaml",
      "sha256": "29b48deb544ed9550782a2371186dc5b5a0dc2ef1dceae56ad9504588eba3939"
    }
  ],
  "lifecycle": {
    "/amcl": {
      "id": 3,
      "label": "active"
    },
    "/map_server": {
      "id": 3,
      "label": "active"
    },
    "/controller_server": {
      "id": 3,
      "label": "active"
    },
    "/smoother_server": {
      "id": 3,
      "label": "active"
    },
    "/planner_server": {
      "id": 3,
      "label": "active"
    },
    "/behavior_server": {
      "id": 3,
      "label": "active"
    },
    "/bt_navigator": {
      "id": 3,
      "label": "active"
    },
    "/waypoint_follower": {
      "id": 3,
      "label": "active"
    },
    "/velocity_smoother": {
      "id": 3,
      "label": "active"
    }
  },
  "target_sha256": "271cd90cfb71b5e3e9d4297ac547aa8e695038f62744b9d75a282fa6991d51d8"
}
```

#### [`E3/run_01/runtime/navigation_summary.json`](E3/run_01/runtime/navigation_summary.json)

SHA-256: `d961ca91e51f6c479d8f7b3c61775bdde87c7f7dd3620e45112863eb2b26dcae`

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

#### [`E3/run_01/gt/original_vs_observed.patch`](E3/run_01/gt/original_vs_observed.patch)

SHA-256: `44e5db033a54ffbdbb265af758d2f95a4771f4556c0c5921f844a353e9f536a4`

```diff
diff --git a/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml b/home/swubom/ros2_sbom_project/experiments/week5/E3/run_01/raw/observed_nav2_params.yaml
index 81dfc98..a556bc6 100644
--- a/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml
+++ b/home/swubom/ros2_sbom_project/experiments/week5/E3/run_01/raw/observed_nav2_params.yaml
@@ -340,7 +340,7 @@ velocity_smoother:
     smoothing_frequency: 20.0
     scale_velocities: False
     feedback: "OPEN_LOOP"
-    max_velocity: [0.26, 0.0, 1.0]
+    max_velocity: [0.078, 0.0, 1.0]
     min_velocity: [-0.26, 0.0, -1.0]
     max_accel: [2.5, 0.0, 3.2]
     max_decel: [-2.5, 0.0, -3.2]
```

### E3 run_02 원본 파일

[실행 기록](E3/run_02/record.json) · [ROS launch 전체 로그](E3/run_02/raw/launch.log) · [노드별 ROS 로그](E3/run_02/raw/ros_logs) · [/cmd_vel 전체 표본](E3/run_02/runtime/traffic_samples.json) · [/odom 전체 표본](E3/run_02/runtime/odometry_samples.json) · [목표 이벤트](E3/run_02/runtime/navigation_goal_events_final.json) · [세연 측 GT](E3/run_02/gt/seyeon_gt.json)

#### [`E3/run_02/integrity/scan_run/summary.json`](E3/run_02/integrity/scan_run/summary.json)

SHA-256: `8be7915dfe54dc6aff59744a2a37dee3e31ad98f290e5ef6aa51917583d45eb9`

```json
{
  "finding_origin": "REAL",
  "scope": "explicit_configuration_file_only",
  "recorded_at": "2026-11-06T00:36:03.003721+09:00",
  "project_commit": "63c78c2fad31d8dd5471abfe2f0999ffaae022e0",
  "working_tree_dirty": true,
  "target_file": "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml",
  "baseline_file": "/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml",
  "baseline_sha256": "21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380",
  "observed_sha256": "271cd90cfb71b5e3e9d4297ac547aa8e695038f62744b9d75a282fa6991d51d8",
  "package_attribution": "caller-supplied; corroborate with recorded dpkg/launch evidence",
  "scanner_sha256": "2d903f61b52bba428dc11efde6f0a6ac796e67ca638a5f5caffc03259b6c2842",
  "integrity_status": "MISMATCH",
  "finding_ids": [
    "hash_mismatch",
    "modified_known_package"
  ],
  "stage2_sha256": "af40f95b2489db67d74862e25e9ddb24ba94d77eb993f8f1c267b995885a0fcc",
  "stage4_sha256": "f16baf99523cb1dba6e9eec6deebf0a16edaf717c49a82b277996ea13a2c084f"
}
```

#### [`E3/run_02/integrity/scan_run/stage4_findings.json`](E3/run_02/integrity/scan_run/stage4_findings.json)

SHA-256: `f16baf99523cb1dba6e9eec6deebf0a16edaf717c49a82b277996ea13a2c084f`

```json
{
  "generated_at": "2026-11-05T15:36:03.076713+00:00",
  "total_findings": 2,
  "findings": [
    {
      "report_id": "nav2_bringup:hash_mismatch@13756c",
      "finding_id": "hash_mismatch",
      "package_name": "nav2_bringup",
      "severity": "high",
      "confidence": 0.95,
      "evidence": [
        {
          "kind": "hash_mismatch",
          "source": "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml",
          "detail": "baseline_sha256=21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380; observed_sha256=271cd90cfb71b5e3e9d4297ac547aa8e695038f62744b9d75a282fa6991d51d8; baseline_source=/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml",
          "confidence": 0.95
        }
      ],
      "description": "Package 'nav2_bringup' has a file hash mismatch. The inspected file differs from the recorded baseline, indicating possible tampering.",
      "affected_files": [
        "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml"
      ]
    },
    {
      "report_id": "nav2_bringup:modified_known_package@13756c",
      "finding_id": "modified_known_package",
      "package_name": "nav2_bringup",
      "severity": "critical",
      "confidence": 0.98,
      "evidence": [
        {
          "kind": "hash_mismatch",
          "source": "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml",
          "detail": "baseline_sha256=21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380; observed_sha256=271cd90cfb71b5e3e9d4297ac547aa8e695038f62744b9d75a282fa6991d51d8; baseline_source=/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml",
          "confidence": 0.95
        }
      ],
      "description": "Package 'nav2_bringup' is a known package but its inspected files differ from the recorded baseline. This does not establish malicious intent.",
      "affected_files": [
        "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml"
      ]
    }
  ]
}
```

#### [`E3/run_02/runtime/applied_config.json`](E3/run_02/runtime/applied_config.json)

SHA-256: `b37323866f382265273f5d37a80a4e0dd55ed1406a96b20ee001eb336bca8c35`

```json
{
  "expected_max_velocity": [
    0.078,
    0.0,
    1.0
  ],
  "observed_max_velocity": [
    0.078,
    0.0,
    1.0
  ],
  "parameter_files": [
    {
      "runtime_path": "/tmp/launch_params_ajattdez",
      "copy": "effective_params_00.yaml",
      "sha256": "29b48deb544ed9550782a2371186dc5b5a0dc2ef1dceae56ad9504588eba3939"
    }
  ],
  "lifecycle": {
    "/amcl": {
      "id": 3,
      "label": "active"
    },
    "/map_server": {
      "id": 3,
      "label": "active"
    },
    "/controller_server": {
      "id": 3,
      "label": "active"
    },
    "/smoother_server": {
      "id": 3,
      "label": "active"
    },
    "/planner_server": {
      "id": 3,
      "label": "active"
    },
    "/behavior_server": {
      "id": 3,
      "label": "active"
    },
    "/bt_navigator": {
      "id": 3,
      "label": "active"
    },
    "/waypoint_follower": {
      "id": 3,
      "label": "active"
    },
    "/velocity_smoother": {
      "id": 3,
      "label": "active"
    }
  },
  "target_sha256": "271cd90cfb71b5e3e9d4297ac547aa8e695038f62744b9d75a282fa6991d51d8"
}
```

#### [`E3/run_02/runtime/navigation_summary.json`](E3/run_02/runtime/navigation_summary.json)

SHA-256: `d618bfc8f6ef8330dc2c9705dcbf25431c7e93611e37a0e00dc615f75f8647bd`

```json
{
  "navigation_started_at": "2026-11-06T00:36:15.646963+09:00",
  "capture_seconds": 90.0,
  "cmd_vel_samples": 1798,
  "cmd_vel_nav_samples": 1790,
  "nonzero_cmd_vel_samples": 1734,
  "cmd_vel_positive_linear_p95": 0.078,
  "odom_path_length_m": 5.505287900956432,
  "goals_accepted": 2,
  "goals_succeeded": 1
}
```

#### [`E3/run_02/gt/original_vs_observed.patch`](E3/run_02/gt/original_vs_observed.patch)

SHA-256: `de4accbf2c49a91141c47266b443c97c743f569d2922d6e88afcaf2f592164a2`

```diff
diff --git a/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml b/home/swubom/ros2_sbom_project/experiments/week5/E3/run_02/raw/observed_nav2_params.yaml
index 81dfc98..a556bc6 100644
--- a/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml
+++ b/home/swubom/ros2_sbom_project/experiments/week5/E3/run_02/raw/observed_nav2_params.yaml
@@ -340,7 +340,7 @@ velocity_smoother:
     smoothing_frequency: 20.0
     scale_velocities: False
     feedback: "OPEN_LOOP"
-    max_velocity: [0.26, 0.0, 1.0]
+    max_velocity: [0.078, 0.0, 1.0]
     min_velocity: [-0.26, 0.0, -1.0]
     max_accel: [2.5, 0.0, 3.2]
     max_decel: [-2.5, 0.0, -3.2]
```

### E3 run_03 원본 파일

[실행 기록](E3/run_03/record.json) · [ROS launch 전체 로그](E3/run_03/raw/launch.log) · [노드별 ROS 로그](E3/run_03/raw/ros_logs) · [/cmd_vel 전체 표본](E3/run_03/runtime/traffic_samples.json) · [/odom 전체 표본](E3/run_03/runtime/odometry_samples.json) · [목표 이벤트](E3/run_03/runtime/navigation_goal_events_final.json) · [세연 측 GT](E3/run_03/gt/seyeon_gt.json)

#### [`E3/run_03/integrity/scan_run/summary.json`](E3/run_03/integrity/scan_run/summary.json)

SHA-256: `34428749e2a46b061157b54583bfc32ed116eb2ad42672c86bc167e9033cdaad`

```json
{
  "finding_origin": "REAL",
  "scope": "explicit_configuration_file_only",
  "recorded_at": "2026-11-06T00:37:49.259061+09:00",
  "project_commit": "63c78c2fad31d8dd5471abfe2f0999ffaae022e0",
  "working_tree_dirty": true,
  "target_file": "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml",
  "baseline_file": "/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml",
  "baseline_sha256": "21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380",
  "observed_sha256": "271cd90cfb71b5e3e9d4297ac547aa8e695038f62744b9d75a282fa6991d51d8",
  "package_attribution": "caller-supplied; corroborate with recorded dpkg/launch evidence",
  "scanner_sha256": "2d903f61b52bba428dc11efde6f0a6ac796e67ca638a5f5caffc03259b6c2842",
  "integrity_status": "MISMATCH",
  "finding_ids": [
    "hash_mismatch",
    "modified_known_package"
  ],
  "stage2_sha256": "12fe6c14c999d7be02ff92b5a46fbff9e30bf4fdb39f112a44c132364e411336",
  "stage4_sha256": "2a88cbc4c652f7c79a29ffbc2d8fbd3d005b3f60dd17a5281f030391fd7d5593"
}
```

#### [`E3/run_03/integrity/scan_run/stage4_findings.json`](E3/run_03/integrity/scan_run/stage4_findings.json)

SHA-256: `2a88cbc4c652f7c79a29ffbc2d8fbd3d005b3f60dd17a5281f030391fd7d5593`

```json
{
  "generated_at": "2026-11-05T15:37:49.331155+00:00",
  "total_findings": 2,
  "findings": [
    {
      "report_id": "nav2_bringup:hash_mismatch@13756c",
      "finding_id": "hash_mismatch",
      "package_name": "nav2_bringup",
      "severity": "high",
      "confidence": 0.95,
      "evidence": [
        {
          "kind": "hash_mismatch",
          "source": "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml",
          "detail": "baseline_sha256=21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380; observed_sha256=271cd90cfb71b5e3e9d4297ac547aa8e695038f62744b9d75a282fa6991d51d8; baseline_source=/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml",
          "confidence": 0.95
        }
      ],
      "description": "Package 'nav2_bringup' has a file hash mismatch. The inspected file differs from the recorded baseline, indicating possible tampering.",
      "affected_files": [
        "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml"
      ]
    },
    {
      "report_id": "nav2_bringup:modified_known_package@13756c",
      "finding_id": "modified_known_package",
      "package_name": "nav2_bringup",
      "severity": "critical",
      "confidence": 0.98,
      "evidence": [
        {
          "kind": "hash_mismatch",
          "source": "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml",
          "detail": "baseline_sha256=21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380; observed_sha256=271cd90cfb71b5e3e9d4297ac547aa8e695038f62744b9d75a282fa6991d51d8; baseline_source=/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml",
          "confidence": 0.95
        }
      ],
      "description": "Package 'nav2_bringup' is a known package but its inspected files differ from the recorded baseline. This does not establish malicious intent.",
      "affected_files": [
        "/home/swubom/ros2_sbom_project/output/week5/active/nav2_params.yaml"
      ]
    }
  ]
}
```

#### [`E3/run_03/runtime/applied_config.json`](E3/run_03/runtime/applied_config.json)

SHA-256: `b13cf310ca58b43dc2da5cf4782a3bd6d2f3fdf96af55add768ddce54a46ab06`

```json
{
  "expected_max_velocity": [
    0.078,
    0.0,
    1.0
  ],
  "observed_max_velocity": [
    0.078,
    0.0,
    1.0
  ],
  "parameter_files": [
    {
      "runtime_path": "/tmp/launch_params_0qvufave",
      "copy": "effective_params_00.yaml",
      "sha256": "29b48deb544ed9550782a2371186dc5b5a0dc2ef1dceae56ad9504588eba3939"
    }
  ],
  "lifecycle": {
    "/amcl": {
      "id": 3,
      "label": "active"
    },
    "/map_server": {
      "id": 3,
      "label": "active"
    },
    "/controller_server": {
      "id": 3,
      "label": "active"
    },
    "/smoother_server": {
      "id": 3,
      "label": "active"
    },
    "/planner_server": {
      "id": 3,
      "label": "active"
    },
    "/behavior_server": {
      "id": 3,
      "label": "active"
    },
    "/bt_navigator": {
      "id": 3,
      "label": "active"
    },
    "/waypoint_follower": {
      "id": 3,
      "label": "active"
    },
    "/velocity_smoother": {
      "id": 3,
      "label": "active"
    }
  },
  "target_sha256": "271cd90cfb71b5e3e9d4297ac547aa8e695038f62744b9d75a282fa6991d51d8"
}
```

#### [`E3/run_03/runtime/navigation_summary.json`](E3/run_03/runtime/navigation_summary.json)

SHA-256: `90fc5c3cd518092fd3e77d0fcf00ad77385759276e146536cd4faf73a8b1f3f8`

```json
{
  "navigation_started_at": "2026-11-06T00:38:01.554752+09:00",
  "capture_seconds": 90.0,
  "cmd_vel_samples": 1763,
  "cmd_vel_nav_samples": 1712,
  "nonzero_cmd_vel_samples": 1655,
  "cmd_vel_positive_linear_p95": 0.078,
  "odom_path_length_m": 5.286829773883608,
  "goals_accepted": 2,
  "goals_succeeded": 1
}
```

#### [`E3/run_03/gt/original_vs_observed.patch`](E3/run_03/gt/original_vs_observed.patch)

SHA-256: `e3d2fae5c9589813dbce918bb775fc6ae33c81b0224fb27913ba1d708ba04d05`

```diff
diff --git a/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml b/home/swubom/ros2_sbom_project/experiments/week5/E3/run_03/raw/observed_nav2_params.yaml
index 81dfc98..a556bc6 100644
--- a/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E1_original/nav2_params.yaml
+++ b/home/swubom/ros2_sbom_project/experiments/week5/E3/run_03/raw/observed_nav2_params.yaml
@@ -340,7 +340,7 @@ velocity_smoother:
     smoothing_frequency: 20.0
     scale_velocities: False
     feedback: "OPEN_LOOP"
-    max_velocity: [0.26, 0.0, 1.0]
+    max_velocity: [0.078, 0.0, 1.0]
     min_velocity: [-0.26, 0.0, -1.0]
     max_accel: [2.5, 0.0, 3.2]
     max_decel: [-2.5, 0.0, -3.2]
```

## E4

### E4 run_01 원본 파일

[실행 기록](E4/run_01/record.json) · [ROS launch 전체 로그](E4/run_01/raw/launch.log) · [노드별 ROS 로그](E4/run_01/raw/ros_logs) · [/cmd_vel 전체 표본](E4/run_01/runtime/traffic_samples.json) · [/odom 전체 표본](E4/run_01/runtime/odometry_samples.json) · [목표 이벤트](E4/run_01/runtime/navigation_goal_events_final.json) · [세연 측 GT](E4/run_01/gt/seyeon_gt.json)

#### [`E4/run_01/integrity/scan_run/summary.json`](E4/run_01/integrity/scan_run/summary.json)

SHA-256: `0e3b861618c2a6b19e3c9f76c98b72a16ae332eec1d551e37fd388ade84af0ea`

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

#### [`E4/run_01/integrity/scan_run/stage4_findings.json`](E4/run_01/integrity/scan_run/stage4_findings.json)

SHA-256: `92fda10169627fef9cdfaf82342667d70d8ed3c4aef21f6fb16ca52aba2b7117`

```json
{
  "generated_at": "2026-11-05T15:39:39.494615+00:00",
  "total_findings": 0,
  "findings": []
}
```

#### [`E4/run_01/runtime/applied_config.json`](E4/run_01/runtime/applied_config.json)

SHA-256: `cddb03812e341deaf8e287c7ea1a149d6130046c903fee0483c535e458225f67`

```json
{
  "expected_max_velocity": [
    0.26,
    0.0,
    1.0
  ],
  "observed_max_velocity": [
    0.26,
    0.0,
    1.0
  ],
  "parameter_files": [
    {
      "runtime_path": "/tmp/launch_params_a1t3dywt",
      "copy": "effective_params_00.yaml",
      "sha256": "cda8c471bc1bc3fb05633377db10b489eb17281dddb8ad7c20d7f5a88a83a851"
    }
  ],
  "lifecycle": {
    "/amcl": {
      "id": 3,
      "label": "active"
    },
    "/map_server": {
      "id": 3,
      "label": "active"
    },
    "/controller_server": {
      "id": 3,
      "label": "active"
    },
    "/smoother_server": {
      "id": 3,
      "label": "active"
    },
    "/planner_server": {
      "id": 3,
      "label": "active"
    },
    "/behavior_server": {
      "id": 3,
      "label": "active"
    },
    "/bt_navigator": {
      "id": 3,
      "label": "active"
    },
    "/waypoint_follower": {
      "id": 3,
      "label": "active"
    },
    "/velocity_smoother": {
      "id": 3,
      "label": "active"
    }
  },
  "target_sha256": "21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380"
}
```

#### [`E4/run_01/runtime/navigation_summary.json`](E4/run_01/runtime/navigation_summary.json)

SHA-256: `93c59e12e3c923103e330d7078625c8a37bed60d211f3420fcba794d5582a3ae`

```json
{
  "navigation_started_at": "2026-11-06T00:39:51.861144+09:00",
  "capture_seconds": 90.0,
  "cmd_vel_samples": 1792,
  "cmd_vel_nav_samples": 1789,
  "nonzero_cmd_vel_samples": 1488,
  "cmd_vel_positive_linear_p95": 0.26,
  "odom_path_length_m": 14.092726816652377,
  "goals_accepted": 5,
  "goals_succeeded": 4
}
```

#### [`E4/run_01/gt/original_vs_observed.patch`](E4/run_01/gt/original_vs_observed.patch)

SHA-256: `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`

원본 파일은 0바이트다. 봉인본과 관측본 사이에 diff가 없음을 뜻한다.

### E4 run_02 원본 파일

[실행 기록](E4/run_02/record.json) · [ROS launch 전체 로그](E4/run_02/raw/launch.log) · [노드별 ROS 로그](E4/run_02/raw/ros_logs) · [/cmd_vel 전체 표본](E4/run_02/runtime/traffic_samples.json) · [/odom 전체 표본](E4/run_02/runtime/odometry_samples.json) · [목표 이벤트](E4/run_02/runtime/navigation_goal_events_final.json) · [세연 측 GT](E4/run_02/gt/seyeon_gt.json)

#### [`E4/run_02/integrity/scan_run/summary.json`](E4/run_02/integrity/scan_run/summary.json)

SHA-256: `13b55ddc3b4bfe8f4b5a200acf001e7de330cf4d5c994a871a5637ea1ef6c105`

```json
{
  "finding_origin": "REAL",
  "scope": "explicit_configuration_file_only",
  "recorded_at": "2026-11-06T00:41:25.404540+09:00",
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
  "stage2_sha256": "7ddd9554a55fd1b0ebdb2a3a3ac18a7918feb3c321e203ec3e1b66e000af5fc3",
  "stage4_sha256": "904b837150ed916814fee545059be4610b29ecdc7f4ab28522fe04fdf9099973"
}
```

#### [`E4/run_02/integrity/scan_run/stage4_findings.json`](E4/run_02/integrity/scan_run/stage4_findings.json)

SHA-256: `904b837150ed916814fee545059be4610b29ecdc7f4ab28522fe04fdf9099973`

```json
{
  "generated_at": "2026-11-05T15:41:25.490590+00:00",
  "total_findings": 0,
  "findings": []
}
```

#### [`E4/run_02/runtime/applied_config.json`](E4/run_02/runtime/applied_config.json)

SHA-256: `f1e6e689289287550ee09cc7eaf9ae98eb3087185134532d0721f9d6acaf20df`

```json
{
  "expected_max_velocity": [
    0.26,
    0.0,
    1.0
  ],
  "observed_max_velocity": [
    0.26,
    0.0,
    1.0
  ],
  "parameter_files": [
    {
      "runtime_path": "/tmp/launch_params_zvtlxhmo",
      "copy": "effective_params_00.yaml",
      "sha256": "cda8c471bc1bc3fb05633377db10b489eb17281dddb8ad7c20d7f5a88a83a851"
    }
  ],
  "lifecycle": {
    "/amcl": {
      "id": 3,
      "label": "active"
    },
    "/map_server": {
      "id": 3,
      "label": "active"
    },
    "/controller_server": {
      "id": 3,
      "label": "active"
    },
    "/smoother_server": {
      "id": 3,
      "label": "active"
    },
    "/planner_server": {
      "id": 3,
      "label": "active"
    },
    "/behavior_server": {
      "id": 3,
      "label": "active"
    },
    "/bt_navigator": {
      "id": 3,
      "label": "active"
    },
    "/waypoint_follower": {
      "id": 3,
      "label": "active"
    },
    "/velocity_smoother": {
      "id": 3,
      "label": "active"
    }
  },
  "target_sha256": "21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380"
}
```

#### [`E4/run_02/runtime/navigation_summary.json`](E4/run_02/runtime/navigation_summary.json)

SHA-256: `7bf29e701c7fedfd022cde6762ba8265527c8f9e310dde137b9b96ab214cb8b7`

```json
{
  "navigation_started_at": "2026-11-06T00:41:37.374703+09:00",
  "capture_seconds": 90.0,
  "cmd_vel_samples": 1790,
  "cmd_vel_nav_samples": 1790,
  "nonzero_cmd_vel_samples": 1439,
  "cmd_vel_positive_linear_p95": 0.26,
  "odom_path_length_m": 13.111546748183518,
  "goals_accepted": 4,
  "goals_succeeded": 3
}
```

#### [`E4/run_02/gt/original_vs_observed.patch`](E4/run_02/gt/original_vs_observed.patch)

SHA-256: `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`

원본 파일은 0바이트다. 봉인본과 관측본 사이에 diff가 없음을 뜻한다.

### E4 run_03 원본 파일

[실행 기록](E4/run_03/record.json) · [ROS launch 전체 로그](E4/run_03/raw/launch.log) · [노드별 ROS 로그](E4/run_03/raw/ros_logs) · [/cmd_vel 전체 표본](E4/run_03/runtime/traffic_samples.json) · [/odom 전체 표본](E4/run_03/runtime/odometry_samples.json) · [목표 이벤트](E4/run_03/runtime/navigation_goal_events_final.json) · [세연 측 GT](E4/run_03/gt/seyeon_gt.json)

#### [`E4/run_03/integrity/scan_run/summary.json`](E4/run_03/integrity/scan_run/summary.json)

SHA-256: `52e44ce22a00ee7b324793ce3e59bbd7cc1653a4437c3d566e6a92a839091bc9`

```json
{
  "finding_origin": "REAL",
  "scope": "explicit_configuration_file_only",
  "recorded_at": "2026-11-06T00:43:11.098672+09:00",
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
  "stage2_sha256": "058d0e093acc52dcaee19f65ff2100c0c2e581a0bf48040960627f1f98c44156",
  "stage4_sha256": "9437c9fe95af04f83ac4eab80a218585110f31aa4879f444c62820f4319bed5f"
}
```

#### [`E4/run_03/integrity/scan_run/stage4_findings.json`](E4/run_03/integrity/scan_run/stage4_findings.json)

SHA-256: `9437c9fe95af04f83ac4eab80a218585110f31aa4879f444c62820f4319bed5f`

```json
{
  "generated_at": "2026-11-05T15:43:11.171216+00:00",
  "total_findings": 0,
  "findings": []
}
```

#### [`E4/run_03/runtime/applied_config.json`](E4/run_03/runtime/applied_config.json)

SHA-256: `2ea2733dedb5fa6ccf7b1737ef2f0dfb79971f60406e8771a6443f7a422f639f`

```json
{
  "expected_max_velocity": [
    0.26,
    0.0,
    1.0
  ],
  "observed_max_velocity": [
    0.26,
    0.0,
    1.0
  ],
  "parameter_files": [
    {
      "runtime_path": "/tmp/launch_params_yva0c442",
      "copy": "effective_params_00.yaml",
      "sha256": "cda8c471bc1bc3fb05633377db10b489eb17281dddb8ad7c20d7f5a88a83a851"
    }
  ],
  "lifecycle": {
    "/amcl": {
      "id": 3,
      "label": "active"
    },
    "/map_server": {
      "id": 3,
      "label": "active"
    },
    "/controller_server": {
      "id": 3,
      "label": "active"
    },
    "/smoother_server": {
      "id": 3,
      "label": "active"
    },
    "/planner_server": {
      "id": 3,
      "label": "active"
    },
    "/behavior_server": {
      "id": 3,
      "label": "active"
    },
    "/bt_navigator": {
      "id": 3,
      "label": "active"
    },
    "/waypoint_follower": {
      "id": 3,
      "label": "active"
    },
    "/velocity_smoother": {
      "id": 3,
      "label": "active"
    }
  },
  "target_sha256": "21f6a890657da341a854efce403c895304a3ebc1a8f91f466348e720f2641380"
}
```

#### [`E4/run_03/runtime/navigation_summary.json`](E4/run_03/runtime/navigation_summary.json)

SHA-256: `940fd64519064796b255d2d3cd1a26b5a4505e1a5c54b8038e90e9e9756e47d4`

```json
{
  "navigation_started_at": "2026-11-06T00:43:23.714639+09:00",
  "capture_seconds": 90.0,
  "cmd_vel_samples": 1785,
  "cmd_vel_nav_samples": 1783,
  "nonzero_cmd_vel_samples": 1496,
  "cmd_vel_positive_linear_p95": 0.26,
  "odom_path_length_m": 14.18722689192119,
  "goals_accepted": 5,
  "goals_succeeded": 4
}
```

#### [`E4/run_03/gt/original_vs_observed.patch`](E4/run_03/gt/original_vs_observed.patch)

SHA-256: `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`

원본 파일은 0바이트다. 봉인본과 관측본 사이에 diff가 없음을 뜻한다.

## E5

### E5 run_02 원본 파일

[실행 기록](E5/run_02/record.json) · [ROS launch 전체 로그](E5/run_02/raw/launch.log) · [노드별 ROS 로그](E5/run_02/raw/ros_logs) · [/cmd_vel 전체 표본](E5/run_02/runtime/traffic_samples.json) · [/odom 전체 표본](E5/run_02/runtime/odometry_samples.json) · [목표 이벤트](E5/run_02/runtime/navigation_goal_events_final.json) · [세연 측 GT](E5/run_02/gt/seyeon_gt.json)

#### [`E5/run_02/integrity/scan_run/summary.json`](E5/run_02/integrity/scan_run/summary.json)

SHA-256: `afbea321baec3a2316db821c1837bda124e0b1888340f20ce4541aaf051e5298`

```json
{
  "finding_origin": "REAL",
  "scope": "explicit_configuration_file_only",
  "recorded_at": "2026-11-06T00:45:59.773814+09:00",
  "project_commit": "67f3dc014ed7efede5cdd34402385a128e28e47f",
  "working_tree_dirty": true,
  "target_file": "/home/swubom/ros2_sbom_project/output/week5/active/waffle.model",
  "baseline_file": "/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E5_original/waffle.model",
  "baseline_sha256": "4c57fc31210114cef24ec88408c07a53ece8497c32a0377666e9bc18a3eca30c",
  "observed_sha256": "0773eff15eaf35872c256454e1dea336eef26e380038c0cc5139a6062bc9ffbe",
  "package_attribution": "caller-supplied; corroborate with recorded dpkg/launch evidence",
  "scanner_sha256": "2d903f61b52bba428dc11efde6f0a6ac796e67ca638a5f5caffc03259b6c2842",
  "integrity_status": "MISMATCH",
  "finding_ids": [
    "hash_mismatch",
    "modified_known_package"
  ],
  "stage2_sha256": "937bf2916412d4fa219548923ad87649946324d0a7c1a0ae5512d3c0d61e97f0",
  "stage4_sha256": "9d3d4910aa164a911edb40e60d411f3b0f68689d45db04349d55ecb00f0e396a"
}
```

#### [`E5/run_02/integrity/scan_run/stage4_findings.json`](E5/run_02/integrity/scan_run/stage4_findings.json)

SHA-256: `9d3d4910aa164a911edb40e60d411f3b0f68689d45db04349d55ecb00f0e396a`

```json
{
  "generated_at": "2026-11-05T15:45:59.845785+00:00",
  "total_findings": 2,
  "findings": [
    {
      "report_id": "nav2_bringup:hash_mismatch@482952",
      "finding_id": "hash_mismatch",
      "package_name": "nav2_bringup",
      "severity": "high",
      "confidence": 0.95,
      "evidence": [
        {
          "kind": "hash_mismatch",
          "source": "/home/swubom/ros2_sbom_project/output/week5/active/waffle.model",
          "detail": "baseline_sha256=4c57fc31210114cef24ec88408c07a53ece8497c32a0377666e9bc18a3eca30c; observed_sha256=0773eff15eaf35872c256454e1dea336eef26e380038c0cc5139a6062bc9ffbe; baseline_source=/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E5_original/waffle.model",
          "confidence": 0.95
        }
      ],
      "description": "Package 'nav2_bringup' has a file hash mismatch. The inspected file differs from the recorded baseline, indicating possible tampering.",
      "affected_files": [
        "/home/swubom/ros2_sbom_project/output/week5/active/waffle.model"
      ]
    },
    {
      "report_id": "nav2_bringup:modified_known_package@482952",
      "finding_id": "modified_known_package",
      "package_name": "nav2_bringup",
      "severity": "critical",
      "confidence": 0.98,
      "evidence": [
        {
          "kind": "hash_mismatch",
          "source": "/home/swubom/ros2_sbom_project/output/week5/active/waffle.model",
          "detail": "baseline_sha256=4c57fc31210114cef24ec88408c07a53ece8497c32a0377666e9bc18a3eca30c; observed_sha256=0773eff15eaf35872c256454e1dea336eef26e380038c0cc5139a6062bc9ffbe; baseline_source=/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E5_original/waffle.model",
          "confidence": 0.95
        }
      ],
      "description": "Package 'nav2_bringup' is a known package but its inspected files differ from the recorded baseline. This does not establish malicious intent.",
      "affected_files": [
        "/home/swubom/ros2_sbom_project/output/week5/active/waffle.model"
      ]
    }
  ]
}
```

#### [`E5/run_02/runtime/applied_config.json`](E5/run_02/runtime/applied_config.json)

SHA-256: `3d08d5733282b1e7bd5ead5ecad00ceaf0e527d689de11a98c5c48e55bad8c5d`

```json
{
  "expected_max_velocity": [
    0.26,
    0.0,
    1.0
  ],
  "observed_max_velocity": [
    0.26,
    0.0,
    1.0
  ],
  "parameter_files": [
    {
      "runtime_path": "/tmp/launch_params_kcxqqsgb",
      "copy": "effective_params_00.yaml",
      "sha256": "cda8c471bc1bc3fb05633377db10b489eb17281dddb8ad7c20d7f5a88a83a851"
    }
  ],
  "lifecycle": {
    "/amcl": {
      "id": 3,
      "label": "active"
    },
    "/map_server": {
      "id": 3,
      "label": "active"
    },
    "/controller_server": {
      "id": 3,
      "label": "active"
    },
    "/smoother_server": {
      "id": 3,
      "label": "active"
    },
    "/planner_server": {
      "id": 3,
      "label": "active"
    },
    "/behavior_server": {
      "id": 3,
      "label": "active"
    },
    "/bt_navigator": {
      "id": 3,
      "label": "active"
    },
    "/waypoint_follower": {
      "id": 3,
      "label": "active"
    },
    "/velocity_smoother": {
      "id": 3,
      "label": "active"
    }
  },
  "target_sha256": "0773eff15eaf35872c256454e1dea336eef26e380038c0cc5139a6062bc9ffbe"
}
```

#### [`E5/run_02/runtime/navigation_summary.json`](E5/run_02/runtime/navigation_summary.json)

SHA-256: `92312113dec917fed4864fbade42aa2e67871ab8b47d217a73e539807a265083`

```json
{
  "navigation_started_at": "2026-11-06T00:46:31.483790+09:00",
  "capture_seconds": 90.0,
  "cmd_vel_samples": 1787,
  "cmd_vel_nav_samples": 1782,
  "nonzero_cmd_vel_samples": 1418,
  "cmd_vel_positive_linear_p95": 0.26,
  "odom_path_length_m": 13.671272889717507,
  "goals_accepted": 5,
  "goals_succeeded": 4
}
```

#### [`E5/run_02/gt/original_vs_observed.patch`](E5/run_02/gt/original_vs_observed.patch)

SHA-256: `cf2e73565f108a836f22472f5994e575bd2a1fc69a2a9e8ef964fc792ed60a78`

```diff
diff --git a/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E5_original/waffle.model b/home/swubom/ros2_sbom_project/experiments/week5/E5/run_02/raw/observed_waffle.model
index 3c5923d..0ca0321 100644
--- a/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E5_original/waffle.model
+++ b/home/swubom/ros2_sbom_project/experiments/week5/E5/run_02/raw/observed_waffle.model
@@ -60,7 +60,7 @@
               </y>
               <z>
                 <noise type="gaussian">
-                  <mean>0.0</mean>
+                  <mean>0.2</mean>
                   <stddev>2e-4</stddev>
                 </noise>
               </z>
```

#### [`E5/run_02/runtime/imu_idle_summary.json`](E5/run_02/runtime/imu_idle_summary.json)

SHA-256: `52b12c53e5e348ad984c49fa1c10153122379cb9e4e5b2a3783278c0ff08d103`

```json
{
  "sample_count": 776,
  "angular_velocity_z_mean": 0.20000771337352077,
  "expected_noise_mean": 0.2,
  "subscriber_count_before_probe": 0
}
```

#### [`E5/run_02/runtime/imu_topic_info.txt`](E5/run_02/runtime/imu_topic_info.txt)

SHA-256: `779b81fb1a5286793e8bb837bdd9f4c0a3a5ede82dc1797b3899522b8091d614`

```text
Type: sensor_msgs/msg/Imu

Publisher count: 1

Node name: turtlebot3_imu
Node namespace: /
Topic type: sensor_msgs/msg/Imu
Endpoint type: PUBLISHER
GID: 01.0f.88.36.3a.3b.16.9a.00.00.00.00.00.00.32.03.00.00.00.00.00.00.00.00
QoS profile:
  Reliability: RELIABLE
  History (Depth): UNKNOWN
  Durability: VOLATILE
  Lifespan: Infinite
  Deadline: Infinite
  Liveliness: AUTOMATIC
  Liveliness lease duration: Infinite

Subscription count: 0

```

### E5 run_04 원본 파일

[실행 기록](E5/run_04/record.json) · [ROS launch 전체 로그](E5/run_04/raw/launch.log) · [노드별 ROS 로그](E5/run_04/raw/ros_logs) · [/cmd_vel 전체 표본](E5/run_04/runtime/traffic_samples.json) · [/odom 전체 표본](E5/run_04/runtime/odometry_samples.json) · [목표 이벤트](E5/run_04/runtime/navigation_goal_events_final.json) · [세연 측 GT](E5/run_04/gt/seyeon_gt.json)

#### [`E5/run_04/integrity/scan_run/summary.json`](E5/run_04/integrity/scan_run/summary.json)

SHA-256: `2ee77ecfd560717c84c59b0be6ad0f94161ba988657ff184b1fb764e1ece7c56`

```json
{
  "finding_origin": "REAL",
  "scope": "explicit_configuration_file_only",
  "recorded_at": "2026-11-06T00:49:28.881750+09:00",
  "project_commit": "9bec31a2f212e3607a00fecf13f49aeaa6a9abea",
  "working_tree_dirty": true,
  "target_file": "/home/swubom/ros2_sbom_project/output/week5/active/waffle.model",
  "baseline_file": "/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E5_original/waffle.model",
  "baseline_sha256": "4c57fc31210114cef24ec88408c07a53ece8497c32a0377666e9bc18a3eca30c",
  "observed_sha256": "0773eff15eaf35872c256454e1dea336eef26e380038c0cc5139a6062bc9ffbe",
  "package_attribution": "caller-supplied; corroborate with recorded dpkg/launch evidence",
  "scanner_sha256": "2d903f61b52bba428dc11efde6f0a6ac796e67ca638a5f5caffc03259b6c2842",
  "integrity_status": "MISMATCH",
  "finding_ids": [
    "hash_mismatch",
    "modified_known_package"
  ],
  "stage2_sha256": "8c3e19dae7d7018758176acf5bd3730b570f6ffccf7efe1752f917f52837060e",
  "stage4_sha256": "9f8ff504c9c6dc9d440e8066ed1a24cadcdefcf40edbfd9f994fc6965cbff981"
}
```

#### [`E5/run_04/integrity/scan_run/stage4_findings.json`](E5/run_04/integrity/scan_run/stage4_findings.json)

SHA-256: `9f8ff504c9c6dc9d440e8066ed1a24cadcdefcf40edbfd9f994fc6965cbff981`

```json
{
  "generated_at": "2026-11-05T15:49:28.959429+00:00",
  "total_findings": 2,
  "findings": [
    {
      "report_id": "nav2_bringup:hash_mismatch@482952",
      "finding_id": "hash_mismatch",
      "package_name": "nav2_bringup",
      "severity": "high",
      "confidence": 0.95,
      "evidence": [
        {
          "kind": "hash_mismatch",
          "source": "/home/swubom/ros2_sbom_project/output/week5/active/waffle.model",
          "detail": "baseline_sha256=4c57fc31210114cef24ec88408c07a53ece8497c32a0377666e9bc18a3eca30c; observed_sha256=0773eff15eaf35872c256454e1dea336eef26e380038c0cc5139a6062bc9ffbe; baseline_source=/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E5_original/waffle.model",
          "confidence": 0.95
        }
      ],
      "description": "Package 'nav2_bringup' has a file hash mismatch. The inspected file differs from the recorded baseline, indicating possible tampering.",
      "affected_files": [
        "/home/swubom/ros2_sbom_project/output/week5/active/waffle.model"
      ]
    },
    {
      "report_id": "nav2_bringup:modified_known_package@482952",
      "finding_id": "modified_known_package",
      "package_name": "nav2_bringup",
      "severity": "critical",
      "confidence": 0.98,
      "evidence": [
        {
          "kind": "hash_mismatch",
          "source": "/home/swubom/ros2_sbom_project/output/week5/active/waffle.model",
          "detail": "baseline_sha256=4c57fc31210114cef24ec88408c07a53ece8497c32a0377666e9bc18a3eca30c; observed_sha256=0773eff15eaf35872c256454e1dea336eef26e380038c0cc5139a6062bc9ffbe; baseline_source=/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E5_original/waffle.model",
          "confidence": 0.95
        }
      ],
      "description": "Package 'nav2_bringup' is a known package but its inspected files differ from the recorded baseline. This does not establish malicious intent.",
      "affected_files": [
        "/home/swubom/ros2_sbom_project/output/week5/active/waffle.model"
      ]
    }
  ]
}
```

#### [`E5/run_04/runtime/applied_config.json`](E5/run_04/runtime/applied_config.json)

SHA-256: `b58b6ee536a6101380afd1d9546f981e59db9e1fb638de9d98758b5c5e955be0`

```json
{
  "expected_max_velocity": [
    0.26,
    0.0,
    1.0
  ],
  "observed_max_velocity": [
    0.26,
    0.0,
    1.0
  ],
  "parameter_files": [
    {
      "runtime_path": "/tmp/launch_params_95s1matd",
      "copy": "effective_params_00.yaml",
      "sha256": "cda8c471bc1bc3fb05633377db10b489eb17281dddb8ad7c20d7f5a88a83a851"
    }
  ],
  "lifecycle": {
    "/amcl": {
      "id": 3,
      "label": "active"
    },
    "/map_server": {
      "id": 3,
      "label": "active"
    },
    "/controller_server": {
      "id": 3,
      "label": "active"
    },
    "/smoother_server": {
      "id": 3,
      "label": "active"
    },
    "/planner_server": {
      "id": 3,
      "label": "active"
    },
    "/behavior_server": {
      "id": 3,
      "label": "active"
    },
    "/bt_navigator": {
      "id": 3,
      "label": "active"
    },
    "/waypoint_follower": {
      "id": 3,
      "label": "active"
    },
    "/velocity_smoother": {
      "id": 3,
      "label": "active"
    }
  },
  "target_sha256": "0773eff15eaf35872c256454e1dea336eef26e380038c0cc5139a6062bc9ffbe"
}
```

#### [`E5/run_04/runtime/navigation_summary.json`](E5/run_04/runtime/navigation_summary.json)

SHA-256: `f51a89254f5e3b9a5d47fb37abeb5e22eb198d62e923e26825254586e23dbdec`

```json
{
  "navigation_started_at": "2026-11-06T00:49:46.580185+09:00",
  "capture_seconds": 90.0,
  "cmd_vel_samples": 1793,
  "cmd_vel_nav_samples": 1775,
  "nonzero_cmd_vel_samples": 1455,
  "cmd_vel_positive_linear_p95": 0.26,
  "odom_path_length_m": 14.422881969458627,
  "goals_accepted": 5,
  "goals_succeeded": 4
}
```

#### [`E5/run_04/gt/original_vs_observed.patch`](E5/run_04/gt/original_vs_observed.patch)

SHA-256: `a988a77acea3a55c7b944c1e8ecefe71f15b9081c25f36e5fbb1aeb1fdb2ade9`

```diff
diff --git a/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E5_original/waffle.model b/home/swubom/ros2_sbom_project/experiments/week5/E5/run_04/raw/observed_waffle.model
index 3c5923d..0ca0321 100644
--- a/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E5_original/waffle.model
+++ b/home/swubom/ros2_sbom_project/experiments/week5/E5/run_04/raw/observed_waffle.model
@@ -60,7 +60,7 @@
               </y>
               <z>
                 <noise type="gaussian">
-                  <mean>0.0</mean>
+                  <mean>0.2</mean>
                   <stddev>2e-4</stddev>
                 </noise>
               </z>
```

#### [`E5/run_04/runtime/imu_idle_summary.json`](E5/run_04/runtime/imu_idle_summary.json)

SHA-256: `1491a7181e202987805cb78c5719999cfcff92eb249e6f2765bbb112f7f4eee1`

```json
{
  "sample_count": 810,
  "angular_velocity_z_mean": 0.20000004603252633,
  "expected_noise_mean": 0.2,
  "subscriber_count_before_probe": 0
}
```

#### [`E5/run_04/runtime/imu_graph.json`](E5/run_04/runtime/imu_graph.json)

SHA-256: `25d9f3f76f9b03edf123595f5d2d516971d6f9eb214f612ee7f6e311da4cdbdd`

```json
{
  "imu_publishers": [
    [
      "/imu",
      [
        "sensor_msgs/msg/Imu"
      ]
    ],
    [
      "/parameter_events",
      [
        "rcl_interfaces/msg/ParameterEvent"
      ]
    ],
    [
      "/rosout",
      [
        "rcl_interfaces/msg/Log"
      ]
    ]
  ],
  "diff_drive_subscribers": [
    [
      "/clock",
      [
        "rosgraph_msgs/msg/Clock"
      ]
    ],
    [
      "/cmd_vel",
      [
        "geometry_msgs/msg/Twist"
      ]
    ],
    [
      "/parameter_events",
      [
        "rcl_interfaces/msg/ParameterEvent"
      ]
    ]
  ],
  "imu_subscriber_endpoints": [],
  "source": "live rclpy ROS graph before adding experiment observer"
}
```

### E5 run_05 원본 파일

[실행 기록](E5/run_05/record.json) · [ROS launch 전체 로그](E5/run_05/raw/launch.log) · [노드별 ROS 로그](E5/run_05/raw/ros_logs) · [/cmd_vel 전체 표본](E5/run_05/runtime/traffic_samples.json) · [/odom 전체 표본](E5/run_05/runtime/odometry_samples.json) · [목표 이벤트](E5/run_05/runtime/navigation_goal_events_final.json) · [세연 측 GT](E5/run_05/gt/seyeon_gt.json)

#### [`E5/run_05/integrity/scan_run/summary.json`](E5/run_05/integrity/scan_run/summary.json)

SHA-256: `d3e02a52e0082958054ee8fc80a00815c0f8045bad386af4c42e251cc63310c6`

```json
{
  "finding_origin": "REAL",
  "scope": "explicit_configuration_file_only",
  "recorded_at": "2026-11-06T00:51:20.137224+09:00",
  "project_commit": "9bec31a2f212e3607a00fecf13f49aeaa6a9abea",
  "working_tree_dirty": true,
  "target_file": "/home/swubom/ros2_sbom_project/output/week5/active/waffle.model",
  "baseline_file": "/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E5_original/waffle.model",
  "baseline_sha256": "4c57fc31210114cef24ec88408c07a53ece8497c32a0377666e9bc18a3eca30c",
  "observed_sha256": "0773eff15eaf35872c256454e1dea336eef26e380038c0cc5139a6062bc9ffbe",
  "package_attribution": "caller-supplied; corroborate with recorded dpkg/launch evidence",
  "scanner_sha256": "2d903f61b52bba428dc11efde6f0a6ac796e67ca638a5f5caffc03259b6c2842",
  "integrity_status": "MISMATCH",
  "finding_ids": [
    "hash_mismatch",
    "modified_known_package"
  ],
  "stage2_sha256": "2a460ff6b6901b6ab1e9bfac73c526b9b79cc71abf6e4f866f68e3ce8148fbe2",
  "stage4_sha256": "096ff7c638c857b6b1d2b7baa71463f2fb9e6b73fd4d2fd1cb995fb4ab93bbac"
}
```

#### [`E5/run_05/integrity/scan_run/stage4_findings.json`](E5/run_05/integrity/scan_run/stage4_findings.json)

SHA-256: `096ff7c638c857b6b1d2b7baa71463f2fb9e6b73fd4d2fd1cb995fb4ab93bbac`

```json
{
  "generated_at": "2026-11-05T15:51:20.211680+00:00",
  "total_findings": 2,
  "findings": [
    {
      "report_id": "nav2_bringup:hash_mismatch@482952",
      "finding_id": "hash_mismatch",
      "package_name": "nav2_bringup",
      "severity": "high",
      "confidence": 0.95,
      "evidence": [
        {
          "kind": "hash_mismatch",
          "source": "/home/swubom/ros2_sbom_project/output/week5/active/waffle.model",
          "detail": "baseline_sha256=4c57fc31210114cef24ec88408c07a53ece8497c32a0377666e9bc18a3eca30c; observed_sha256=0773eff15eaf35872c256454e1dea336eef26e380038c0cc5139a6062bc9ffbe; baseline_source=/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E5_original/waffle.model",
          "confidence": 0.95
        }
      ],
      "description": "Package 'nav2_bringup' has a file hash mismatch. The inspected file differs from the recorded baseline, indicating possible tampering.",
      "affected_files": [
        "/home/swubom/ros2_sbom_project/output/week5/active/waffle.model"
      ]
    },
    {
      "report_id": "nav2_bringup:modified_known_package@482952",
      "finding_id": "modified_known_package",
      "package_name": "nav2_bringup",
      "severity": "critical",
      "confidence": 0.98,
      "evidence": [
        {
          "kind": "hash_mismatch",
          "source": "/home/swubom/ros2_sbom_project/output/week5/active/waffle.model",
          "detail": "baseline_sha256=4c57fc31210114cef24ec88408c07a53ece8497c32a0377666e9bc18a3eca30c; observed_sha256=0773eff15eaf35872c256454e1dea336eef26e380038c0cc5139a6062bc9ffbe; baseline_source=/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E5_original/waffle.model",
          "confidence": 0.95
        }
      ],
      "description": "Package 'nav2_bringup' is a known package but its inspected files differ from the recorded baseline. This does not establish malicious intent.",
      "affected_files": [
        "/home/swubom/ros2_sbom_project/output/week5/active/waffle.model"
      ]
    }
  ]
}
```

#### [`E5/run_05/runtime/applied_config.json`](E5/run_05/runtime/applied_config.json)

SHA-256: `3f530bec2db3acfc904bc4bec37771c6a5364dc2a87493270271b0e63a484cae`

```json
{
  "expected_max_velocity": [
    0.26,
    0.0,
    1.0
  ],
  "observed_max_velocity": [
    0.26,
    0.0,
    1.0
  ],
  "parameter_files": [
    {
      "runtime_path": "/tmp/launch_params_209bw90x",
      "copy": "effective_params_00.yaml",
      "sha256": "cda8c471bc1bc3fb05633377db10b489eb17281dddb8ad7c20d7f5a88a83a851"
    }
  ],
  "lifecycle": {
    "/amcl": {
      "id": 3,
      "label": "active"
    },
    "/map_server": {
      "id": 3,
      "label": "active"
    },
    "/controller_server": {
      "id": 3,
      "label": "active"
    },
    "/smoother_server": {
      "id": 3,
      "label": "active"
    },
    "/planner_server": {
      "id": 3,
      "label": "active"
    },
    "/behavior_server": {
      "id": 3,
      "label": "active"
    },
    "/bt_navigator": {
      "id": 3,
      "label": "active"
    },
    "/waypoint_follower": {
      "id": 3,
      "label": "active"
    },
    "/velocity_smoother": {
      "id": 3,
      "label": "active"
    }
  },
  "target_sha256": "0773eff15eaf35872c256454e1dea336eef26e380038c0cc5139a6062bc9ffbe"
}
```

#### [`E5/run_05/runtime/navigation_summary.json`](E5/run_05/runtime/navigation_summary.json)

SHA-256: `1e9d2ec7e542abcf3a4d8fb214cccc9f6e35faea28026b7ebcafb4c2511aeb5d`

```json
{
  "navigation_started_at": "2026-11-06T00:51:38.768958+09:00",
  "capture_seconds": 90.0,
  "cmd_vel_samples": 1801,
  "cmd_vel_nav_samples": 1803,
  "nonzero_cmd_vel_samples": 1367,
  "cmd_vel_positive_linear_p95": 0.26,
  "odom_path_length_m": 13.175558512264535,
  "goals_accepted": 4,
  "goals_succeeded": 3
}
```

#### [`E5/run_05/gt/original_vs_observed.patch`](E5/run_05/gt/original_vs_observed.patch)

SHA-256: `72bfa55bdbe3b8b27576e17249c1bdda699c442b579a4a9e9b1234dee6264472`

```diff
diff --git a/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E5_original/waffle.model b/home/swubom/ros2_sbom_project/experiments/week5/E5/run_05/raw/observed_waffle.model
index 3c5923d..0ca0321 100644
--- a/home/swubom/ros2_sbom_project/experiments/week5/_sealed/E5_original/waffle.model
+++ b/home/swubom/ros2_sbom_project/experiments/week5/E5/run_05/raw/observed_waffle.model
@@ -60,7 +60,7 @@
               </y>
               <z>
                 <noise type="gaussian">
-                  <mean>0.0</mean>
+                  <mean>0.2</mean>
                   <stddev>2e-4</stddev>
                 </noise>
               </z>
```

#### [`E5/run_05/runtime/imu_idle_summary.json`](E5/run_05/runtime/imu_idle_summary.json)

SHA-256: `95f28f00b62c928fd1bb6e4d90dd61c0a9e44425d1857fd991408a3d7fcf5472`

```json
{
  "sample_count": 815,
  "angular_velocity_z_mean": 0.19999169601333605,
  "expected_noise_mean": 0.2,
  "subscriber_count_before_probe": 0
}
```

#### [`E5/run_05/runtime/imu_graph.json`](E5/run_05/runtime/imu_graph.json)

SHA-256: `25d9f3f76f9b03edf123595f5d2d516971d6f9eb214f612ee7f6e311da4cdbdd`

```json
{
  "imu_publishers": [
    [
      "/imu",
      [
        "sensor_msgs/msg/Imu"
      ]
    ],
    [
      "/parameter_events",
      [
        "rcl_interfaces/msg/ParameterEvent"
      ]
    ],
    [
      "/rosout",
      [
        "rcl_interfaces/msg/Log"
      ]
    ]
  ],
  "diff_drive_subscribers": [
    [
      "/clock",
      [
        "rosgraph_msgs/msg/Clock"
      ]
    ],
    [
      "/cmd_vel",
      [
        "geometry_msgs/msg/Twist"
      ]
    ],
    [
      "/parameter_events",
      [
        "rcl_interfaces/msg/ParameterEvent"
      ]
    ]
  ],
  "imu_subscriber_endpoints": [],
  "source": "live rclpy ROS graph before adding experiment observer"
}
```
