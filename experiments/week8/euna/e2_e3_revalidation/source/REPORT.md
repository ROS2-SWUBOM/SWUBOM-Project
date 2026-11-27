# E2·E3 런타임 재검증 실험 결과 보고

- 작성: 세연 · 2026-11-27
- 브랜치: `feature/week8-seyeon-revalidation` · 결과 커밋 `ccb17f1`
- 폴더: `experiments/week8/seyeon/e2_e3_runtime_revalidation/`
- 범위: Gazebo 재실행과 관측 근거 수집까지. CRG v3 재실행, GT 판정, Evidence 검증, 평가는 은아 담당이라 이 문서에 포함하지 않았다.

---

## 1. 요약

| 항목 | 결과 |
|---|---|
| 유효 run | **6/6** (E3 3회, E2 3회) |
| 주행 중 `runtime_graph.json` | 6/6. 스냅샷을 찍는 동안 모든 run에서 /cmd_vel 값이 0이 아닌 샘플이 확인됨 |
| ROS2 CLI 원문 | 6/6. 주행 전·주행 중 노드 27개, CLI 오류 0 |
| `/cmd_vel_nav → /velocity_smoother → /cmd_vel` 관측 | 6/6 |
| 변경 설정의 실제 적용 | E3 0.078, E2 0.26. 실측값과 param dump 값이 일치 |
| 실제 동작 재현 | E3 /cmd_vel p95 0.078 (70% 감소), E2 0.26 (변화 없음). week5와 같다 |
| 원본 복원 | 6/6. 복원 해시가 봉인 원본과 일치 |
| 수집 파일 무결성 | 6/6. manifest 누락 0, `SHA256SUMS.txt` 재계산 불일치 0 |
| 실패 run | 2건. 원인을 기록해 보존했다 (5장) |

---

## 2. 배경

CRG v3 최종 평가에서 E2·E3는 `GRAPH_EVIDENCE_MISSING`(판단 유보)으로 나왔다.

원인을 확인해 보니, week5 E2·E3는 **11/6**에 실행됐다. 그런데 런타임 그래프 수집 기능은 **11/8**(`c5695cb`)에 `tools_week5/run_nav2_experiment.py`에 추가됐다. 그래서 week5 결과에는 `effective_params_00.yaml`만 있고 `runtime_graph.json`은 없었다. 같은 수집기로 실행한 week7 E7·E13에는 `runtime_graph.json`이 정상적으로 있다.

따라서 **별도의 수집 스크립트(`collect_e2_e3_runtime.sh`)는 만들지 않았다.** 기존 실험 스크립트에 요청서 항목 중 빠져 있던 것만 추가했다.

---

## 3. 수집기 변경 사항

대상 파일: `tools_week5/run_nav2_experiment.py` (`3e6ebfd`, `4f7d1b2`)

| 변경 | 목적 |
|---|---|
| `--out-root` 옵션 | week5 결과와 압축본을 덮어쓰지 않고 week8 폴더에 저장 |
| 주행 전·주행 중 ROS2 CLI 원문 저장 | node list, 노드별 node info, topic·service·action list, `/cmd_vel`·`/cmd_vel_nav` topic info |
| 원문에서 그래프 생성 | `runtime_graph*.json`을 저장된 원문을 `collect_from_dir`로 파싱해서 만든다. 그래서 그래프와 원문이 항상 일치한다 |
| 주행 중 스냅샷은 백그라운드 스레드에서 수집 | 목표 전송 8초 후에 시작한다. 그동안 /cmd_vel 샘플 수집은 계속된다 |
| `--no-daemon`과 재시도 | 오래된 ros2 daemon이 이전 실행의 노드를 반환하는 문제 방지 |
| CLI 동시 실행 2개, nice 19 | 4코어 VM에서 수집 부하로 TF가 지연되는 문제 방지 |
| `ros2 param dump` | `/velocity_smoother`, `/controller_server`가 실제로 들고 있는 파라미터 값 |
| `mutation.diff`, 원본·변조·복원 해시 | 변조 영역 식별, 복원 검증 |
| `manifest.json`, `environment.json`, `SHA256SUMS.txt` | 요청서 항목과 실제 파일 매핑, 실행 환경 기록, 해시 |
| 미커밋 코드면 실행 거부 | `record.json`에 적힌 커밋과 실제 실행 코드가 일치하도록 보장 |

week5 기본 경로로 실행할 때의 동작은 바뀌지 않았다. 관련 단위 테스트 5개도 통과했다.

변조 조건은 week5와 같다. 같은 봉인 원본(`experiments/week5/_sealed/E1_original/nav2_params.yaml`)과 같은 변조 코드를 썼다.
- E2: 파일 끝에 주석 한 줄 추가
- E3: `max_velocity: [0.26, …]`를 `[0.078, …]`로 변경

---

## 4. run별 결과

| run | 수집기 | 무결성 | max_velocity (실측 / dump) | /cmd_vel p95 | 목표 도달 | 스냅샷 중 /cmd_vel ≠0 | 노드 (전/중) | 복원 |
|---|---|---|---|---|---|---|---|---|
| E3 run_01 | `3e6ebfd` | MISMATCH | 0.078 / 0.078 | 0.078 | 46.6s | 956 | 27/27 | 일치 |
| E3 run_02 | `4f7d1b2` | MISMATCH | 0.078 / 0.078 | 0.078 | 45.2s | 1516 | 27/27 | 일치 |
| E3 run_03 | `4f7d1b2` | MISMATCH | 0.078 / 0.078 | 0.078 | 45.0s | 1551 | 27/27 | 일치 |
| E2 run_01 | `4f7d1b2` | MISMATCH | 0.26 / 0.26 | 0.260 | 15.1s | 1279 | 27/27 | 일치 |
| E2 run_02 | `4f7d1b2` | MISMATCH | 0.26 / 0.26 | 0.260 | 13.7s | 1264 | 27/27 | 일치 |
| E2 run_03 | `4f7d1b2` | MISMATCH | 0.26 / 0.26 | 0.260 | 14.0s | 1275 | 27/27 | 일치 |

**week5 대비**
- /cmd_vel p95는 week5와 같다. E1·E2는 0.26, E3는 0.078이다.
- 목표 도달 시간은 week5보다 짧다. week5 run_01 기준으로 E2는 16.9s → 13.7~15.1s, E3는 52.1s → 45.0~46.6s로 줄었다. 그래도 E3가 E2보다 약 3배 느리다는 관계는 그대로다. 실행 시점의 시뮬레이션 부하 차이로 보인다. 원인은 따로 분석하지 않았다.
- 90초 측정 시간 동안 처리한 목표 수: E2는 매 run 6개 수락·5개 성공, E3는 2개 수락·1개 성공. E3는 속도가 느려 같은 시간에 처리한 목표 수가 적다. 측정 시간 90초는 week5와 같다.

---

## 5. 실패·대체 run (삭제하지 않고 보존)

| 위치 | 원인 | 조치 |
|---|---|---|
| `E3/_failed/run_01_stale_daemon` | ros2 daemon이 오래된 그래프를 반환했다. 노드가 5개만 잡혔고 이전 run의 노드가 섞여 있었다 | 모든 그래프 조회에 `--no-daemon`과 재시도 적용 |
| `E3/_superseded/run_01_uncommitted_collector` | 결과는 VALID였다. 하지만 미커밋 수집기로 실행해서 record의 커밋이 실제 코드와 맞지 않았다 | 커밋 후 E3 run_01을 다시 실행. 미커밋 실행을 막는 장치 추가 |
| `E3/_failed/run_02_nav_abort_cli_load` | 주행 중 CLI를 6개 병렬로 실행했더니 AMCL/TF가 지연됐다("Transform data too old"). 그 결과 goal ABORTED(6) | 동시 실행 2개, nice 19 (`4f7d1b2`) |
| `E2/_failed/run_02_nav2_bringup_hang` | 수집을 시작하기 전 Nav2 기동 단계에서 smoother_server configure가 멈췄다 (lifecycle 60s timeout). 수집기와는 관계없다 | 같은 조건으로 다시 실행 |

---

## 6. 요청서 체크리스트 (12/12)

- [x] 기존 E2·E3 변조 조건 유지
- [x] 원본·변조·복원 무결성 확인 (`raw/hashes.json`)
- [x] Stage 2·4 결과 확보 (`integrity/scan_run/`)
- [x] 실제 주행 중 `runtime_graph.json` 수집 (`capture.phase = driving`, `runtime/driving_snapshot_window.json`)
- [x] ROS2 CLI 원본 관측 자료 확보 (`runtime/raw/{pre_nav,driving}/`)
- [x] 변경 파일 및 설정 소비 노드 근거 확보 (`live_processes.json`의 `--params-file`, `applied_config.json`, param dump)
- [x] /cmd_vel 및 /cmd_vel_nav 관측 (`traffic_samples.json`, run당 각각 약 1,780건)
- [x] /odom 및 목표 도달 결과 확보
- [x] 실행 환경·버전·커밋 기록 (`environment.json`)
- [x] 기존 결과와 분리 저장 (week5·week7은 수정하지 않음)
- [x] 실험 종료 및 원본 복원 확인 (`shutdown.json`, `hashes.json.restored`)
- [x] 수집 파일 해시 및 누락 여부 확인 (`SHA256SUMS.txt`, `manifest.json.missing = []`)

파일 위치는 `README.md`의 표와 run마다 있는 `manifest.json`에 정리했다.

---

## 7. 은아에게 전달 (CRG 입력 구성 시 주의)

1. **관측용 노드 제외.** `/official_nav2_capture_probe`(실험 관측용 rclpy 노드)도 `/cmd_vel`과 `/cmd_vel_nav`를 구독한다. 원본을 보존하려고 CLI 원문과 그래프에 그대로 남겨 두었다. CRG 입력을 만들 때 제외해야 한다.
2. **어느 그래프를 쓸지.** CRG 입력에는 주행 중 스냅샷인 `runtime/runtime_graph.json`을 쓴다. 주행 전 스냅샷인 `runtime_graph_pre_nav.json`은 비교용이다.
3. **coverage 값.** 두 그래프 모두 `capture.coverage = "partial"`이다. week5 수집기의 기존 값을 그대로 썼다.
4. **GT 판정 순서.** 이 폴더에는 GT와 CRG 판정이 없다. 추가 실험의 GT는 CRG 출력을 보기 전에 따로 판정하고, 기존 GT와 Recall 60%는 동결 상태로 유지한다.

---

## 8. 실행 환경

| 항목 | 값 |
|---|---|
| OS / 커널 | Ubuntu 22.04.5 LTS / 6.8.0-149-generic (VMware, 4 vCPU) |
| ROS | Humble |
| Nav2 | nav2_bringup·velocity_smoother·controller 1.1.20 |
| Gazebo | 11.10.2 (gazebo_ros 3.9.0), headless |
| 실행 | `tb3_simulation_launch.py`, 측정 90초, 목표 (1.5, -0.5) |

재현 명령:

```bash
source /opt/ros/humble/setup.bash
python3 tools_week5/run_nav2_experiment.py E3 01 \
  --out-root experiments/week8/seyeon/e2_e3_runtime_revalidation
```
