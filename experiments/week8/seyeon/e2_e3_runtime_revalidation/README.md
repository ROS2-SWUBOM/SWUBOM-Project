# E2·E3 런타임 재검증 (CRG v3 `GRAPH_EVIDENCE_MISSING` 보완)

week5 E2·E3(11/6 실행)에는 `runtime_graph.json`이 없었다. 런타임 그래프 수집은
11/8(`c5695cb`)에 `tools_week5/run_nav2_experiment.py`에 추가되었기 때문이다.
변조 조건은 week5와 동일하다(같은 봉인 원본, 같은 변조 코드). 기존 week5·week7 결과는 수정하지 않았다.

## 실행

```bash
source /opt/ros/humble/setup.bash
python3 tools_week5/run_nav2_experiment.py E3 01 \
  --out-root experiments/week8/seyeon/e2_e3_runtime_revalidation
```

week5 대비 수집기에 추가된 것:

- `--out-root`: 실행 결과를 이 폴더에 저장한다. 압축본은 `output/evidence/<out-root>/`에 저장되어 week5 압축본을 덮어쓰지 않는다.
- ROS2 CLI 원문을 주행 전과 주행 중 두 번 저장한다. `runtime_graph*.json`은 이 저장된 원문을
  `collect_from_dir`로 파싱해서 만든다. 따라서 그래프의 엣지와 원문이 항상 일치한다.
- 주행 중 스냅샷은 목표 전송 8초 후 백그라운드 스레드에서 수집한다. 그동안 /cmd_vel 샘플 수집은 계속된다.
- 모든 그래프 조회에 `--no-daemon`을 쓴다. 오래된 ros2 daemon이 이전 실행의 노드를 보여주는 문제가 있었기 때문이다(`E3/_failed/` 참고).
- `raw/mutation.diff`, `raw/hashes.json`(원본/변조/복원 SHA256)을 남긴다. `SHA256SUMS.txt`도 생성한다.
- `/velocity_smoother`, `/controller_server`의 `ros2 param dump` 결과를 남긴다(노드가 실제로 들고 있는 값).
- run마다 `manifest.json`(요청서 이름 → 실제 파일, sha256, 누락 목록)과 `environment.json`을 생성한다.
  최상위 `environment.json`에는 마지막 run의 환경이 기록된다.
- week5 밖에 저장하는 실행은 수집 코드(`tools_week5`, `scripts`, `ros2_sbom`, `config`)가
  커밋되어 있지 않으면 실행을 거부한다. `record.json`에 적힌 커밋과 실제 코드가 일치하도록 하기 위해서다.

수집기 커밋: `3e6ebfd` (branch `feature/week8-seyeon-revalidation`)

## 요청서 항목과 파일 위치 (run 폴더 기준)

정확한 위치와 해시는 각 run의 `manifest.json`에 있다.

| 요청 항목 | 파일 |
|---|---|
| 원본/변조 설정, diff, 해시 | `experiments/week5/_sealed/E1_original/nav2_params.yaml`, `raw/observed_nav2_params.yaml`, `raw/mutation.diff`, `raw/hashes.json` |
| Stage 2·4 | `integrity/scan_run/` (`stage4_findings.json` 등) |
| 런타임 그래프 (주행 중) | `runtime/runtime_graph.json` (`capture.phase = driving`) |
| 런타임 그래프 (주행 전) | `runtime/runtime_graph_pre_nav.json` |
| ROS2 CLI 원문 | `runtime/raw/{pre_nav,driving}/` 아래 `node_list.txt`, `node_info/*.txt`, `topic_list.txt`, `service_list.txt`, `action_list.txt`, `cmd_vel_info.txt`, `cmd_vel_nav_info.txt`, `capture_meta.json` |
| 스냅샷 중 실제 주행 여부 | `runtime/driving_snapshot_window.json` |
| 실행 노드 / 설정 소비 근거 | `runtime/live_processes.json` (velocity_smoother의 `--params-file` argv), `runtime/applied_config.json` (실측 `max_velocity`), `runtime/effective_params_00.yaml`, `runtime/raw/{pre_nav,driving}/params/velocity_smoother.yaml` (param dump) |
| 실행 환경·버전·커밋 | `environment.json` (OS, 커널, ROS·Nav2·Gazebo 버전, 커밋, 미커밋 경로, 수집기 sha256) |
| Launch | `raw/launch_command.json`, `raw/launch.log` |
| 동작 측정 | `runtime/traffic_samples.json`, `odometry_samples.json`, `navigation_summary.json`, `navigation_goal_events_final.json`, `shutdown.json` |
| 실험 기록 | `record.json` |

참고: 관측용 프로브 노드 `/official_nav2_capture_probe`가 /cmd_vel·/cmd_vel_nav를 구독한다.
이 노드는 CLI 원문과 그래프에 그대로 남겨두었다. CRG 입력을 만들 때 제외해야 한다.

## 실행 현황

| 실험 | run | 결과 | 비고 |
|---|---|---|---|
| E3 | `_failed/run_01_stale_daemon` | INVALID | daemon이 오래된 그래프를 반환해 노드 5개만 잡힘. 수집기를 수정한 뒤 재실행. 기록은 보존 |
| E3 | `_superseded/run_01_uncommitted_collector` | VALID (대체됨) | 노드 27개, CLI 오류 0, 스냅샷 동안 /cmd_vel 704건 모두 0이 아님, p95=0.078. 미커밋 수집기로 실행해 record의 커밋이 실제 코드와 불일치하므로 아래 run으로 대체. 기록은 보존 |
| E3 | `_failed/run_02_nav_abort_cli_load` | INVALID | 주행 중 ros2 CLI를 6개 병렬로 실행하자 4코어 VM에서 AMCL/TF가 지연됨("Transform data too old"). 그 결과 goal ABORTED(6). 동시 실행을 2개로 줄이고 nice 19를 적용(`4f7d1b2`) |
| E2 | `_failed/run_02_nav2_bringup_hang` | INVALID | 수집 시작 전 Nav2 기동 단계에서 smoother_server configure가 멈춤(lifecycle 60s timeout). 수집기와 무관. 같은 조건으로 재실행 |

### 유효 run (6/6)

| run | 수집기 | 무결성 | 적용 max_velocity (실측 / param dump) | /cmd_vel p95 | 목표 도달 | 스냅샷 중 주행 (/cmd_vel ≠0) | 노드 (전/중) | 복원 |
|---|---|---|---|---|---|---|---|---|
| E3 run_01 | `3e6ebfd` | MISMATCH | 0.078 / 0.078 | 0.078 | 46.6s | 956 | 27/27 | 일치 |
| E3 run_02 | `4f7d1b2` | MISMATCH | 0.078 / 0.078 | 0.078 | 45.2s | 1516 | 27/27 | 일치 |
| E3 run_03 | `4f7d1b2` | MISMATCH | 0.078 / 0.078 | 0.078 | 45.0s | 1551 | 27/27 | 일치 |
| E2 run_01 | `4f7d1b2` | MISMATCH | 0.26 / 0.26 | 0.260 | 15.1s | 1279 | 27/27 | 일치 |
| E2 run_02 | `4f7d1b2` | MISMATCH | 0.26 / 0.26 | 0.260 | 13.7s | 1264 | 27/27 | 일치 |
| E2 run_03 | `4f7d1b2` | MISMATCH | 0.26 / 0.26 | 0.260 | 14.0s | 1275 | 27/27 | 일치 |

- 6개 run 모두 CLI 오류 0, manifest 누락 0, 미커밋 코드 0, `SHA256SUMS.txt` 재계산 불일치 0.
- 주행 중 `runtime_graph.json`에서 `/velocity_smoother`가 `/cmd_vel_nav`를 구독하고 `/cmd_vel`을 발행하는 것이 6개 run 모두에서 관측됨.
- 실제 동작은 week5와 같다. E3는 p95가 0.26에서 0.078로 70% 감소했고 목표 도달이 약 3배 늦었다. E2는 변화가 없다.
- E3 run_01은 `3e6ebfd`로 실행했다. 이후 `4f7d1b2`는 CLI 실행 동시성과 우선순위만 바꾼 것이고 수집 항목은 같다.
- GT·CRG 판정은 이 폴더에 넣지 않았다. GT는 은아가 CRG 출력을 보기 전에 별도로 판정한다.

