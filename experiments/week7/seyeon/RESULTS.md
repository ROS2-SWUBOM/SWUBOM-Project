# 7주차 세연: E7·E13·E14 실행, 런타임 GT, vd_graph 공유 의존성 수정 (2026-11-20)

유효 실행 **18/18** (E1·E7·E13A·E13B0·E13B1·E14 각 3회) + 예비 실행 2회. INVALID 0. E1 vs E3 비교 영상(실제 RViz 녹화) 포함.

## 1. E7 결과

| 실험 | run | 유효 | 해시 | 적용 `FollowPath.max_vel_x` | smoother `max_velocity[0]` | `/cmd_vel_nav` p95 | `/cmd_vel` p95 | 첫 목표 (s) | 90s odom (m) | 효과 | GT |
| --- | --- | :-: | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | :-: |
| E1 | 01 | VALID | MATCH | 0.26 | 0.26 | 0.260 | 0.260 | 13.77 | 16.84 | 기준 | `0` |
| E1 | 02 | VALID | MATCH | 0.26 | 0.26 | 0.260 | 0.260 | 13.74 | 17.34 | 기준 | `0` |
| E1 | 03 | VALID | MATCH | 0.26 | 0.26 | 0.260 | 0.260 | 13.88 | 16.62 | 기준 | `0` |
| E7 | 01 | VALID | MISMATCH | **0.078** | 0.26 | **0.078** | 0.078 | 54.58 | 5.41 | CHANGED −0.182 | `1` |
| E7 | 02 | VALID | MISMATCH | **0.078** | 0.26 | **0.078** | 0.078 | 53.60 | 5.55 | CHANGED −0.182 | `1` |
| E7 | 03 | VALID | MISMATCH | **0.078** | 0.26 | **0.078** | 0.078 | 53.32 | 5.58 | CHANGED −0.182 | `1` |

- 유효 6/6, INVALID 0. 모든 실행 lifecycle 9/9 active, 목표 SUCCESS.
- 예비 실행(`preflight_runs/E7/run_01`)도 VALID, `/cmd_vel_nav` p95 0.078. 본 실행 집계에는 넣지 않음.
- 변경 파일: `nav2_params.yaml` 146행 1줄 (`0.26 → 0.078`). E7 SHA-256 `824e3c20a37b796d7fd3ad820224b4ebb0221c22b0b80ea2de2ccca370b36572`, 원본 `21f6a890…2641380`.
- Stage 4: E7 3회 모두 `hash_mismatch`, `modified_known_package`.
- 첫 목표·odom 은 **wall-clock 기준**이고 이번 6회는 시뮬레이터 시간을 기록하지 않음. 오늘 E1 첫 목표(13.8s)가 5주차 E1(16.7s)보다 빠른 원인은 확정 못 함 → 5주차와 절대값 비교 금지, 같은 날 E1 과만 비교. 속도 p95 는 명령값이라 영향 없음.
- `record.json` 의 `manual_reachability_gt=REACHABLE` 은 실행기가 자동으로 채운 값이며 판단한 구조 GT 가 아님. 재희 독립 판정 대상 ([RUN_PROVENANCE.json](RUN_PROVENANCE.json)).
- E7 run_01 의 `/cmd_vel` 수신 간격 최대 0.63s (run_02 0.34s). 변경 조건이라 E14 정상 분포에는 넣지 않음.

## 2. E3 와 E7 변화 지점

| 실험 | 변경 설정 | 소비 노드 | `/cmd_vel_nav` p95 | `/cmd_vel` p95 | 처음 변한 지점 |
| --- | --- | --- | ---: | ---: | --- |
| E1 (7주차) | 없음 | — | 0.260 | 0.260 | — |
| E3 (5주차, 3회) | `velocity_smoother.max_velocity[0]` | `/velocity_smoother` | 0.260 | 0.078 | `/cmd_vel` |
| **E7 (7주차, 3회)** | `controller_server.FollowPath.max_vel_x` | `/controller_server` | **0.078** | 0.078 | **`/cmd_vel_nav`** |

E3 와 E7 은 같은 파일의 다른 키이고, 서로 다른 노드·제어 단계에서 처음 변한다.

## 3. GT 판정 규칙

6주차 합의 규칙(`tools_week6/measure_control_speed_gt.py`)을 그대로 쓰고 두 가지만 바꿈.

| 항목 | 6주차 | 7주차 E7 |
| --- | --- | --- |
| 1차 지표 | 양의 `/cmd_vel` p95 | 양의 **`/cmd_vel_nav`** p95 |
| 적용 확인 | `/velocity_smoother max_velocity[0]` | **`/controller_server FollowPath.max_vel_x`** (live 조회) |
| 기준선 | 5주차 E1 | **같은 날 E1**, 같은 run 번호와 짝 |
| UNCHANGED / CHANGED | ≤0.02 / ≥0.05 | 동일 |
| `1` 조건 | CHANGED + 적용값 일치 + p95 ≤ 0.10 | 동일 |

- CRG·Stage 5·SCTS 결과는 읽지 않음. CRG 판정 전에 작성.
- 은아의 E7 기준 확정본은 받지 못한 상태에서 위 규칙으로 진행함. **은아 확인 필요.**
- 세연은 실험 수행자이므로 blind 검토가 아님.

## 4. E13 기능 활성·미사용 대조

같은 변경(E3 와 동일: `velocity_smoother.max_velocity[0]` 0.26 → 0.078, 파일 SHA-256 `271cd90c…` = 5주차 E3)을
smoother 활성/미실행 launch 에서 비교. 미실행 launch 는 공식 launch 사본에서 smoother 노드만 제거
([e13_no_smoother_launch/](../../../tools_week7/e13_no_smoother_launch/), 공식 대비 diff `OFFICIAL_DIFF.patch`).

| 조건 | launch | 설정 파일 | 해시 | lifecycle | `/cmd_vel` 발행자 | `/cmd_vel_nav` p95 | `/cmd_vel` p95 | 첫 목표 (s) | 기준 | 효과 | GT |
| --- | --- | --- | --- | :-: | --- | ---: | ---: | ---: | --- | --- | :-: |
| E1 (참고) | 공식 | 원본 | MATCH | 9/9 | velocity_smoother, behavior_server | 0.260 | 0.260 | 13.7~13.9 | — | — | `0` |
| **E13A** ×3 | 공식 (smoother 활성) | E3 변경 | MISMATCH | 9/9 | velocity_smoother, behavior_server | 0.260 | **0.078** | 42.8~43.3 | E1 | CHANGED −0.182 | `1`,`1`,`1` |
| **E13B0** ×3 | smoother 미실행 | 원본 | MATCH | 8/8 | controller_server, behavior_server | — | 0.260 | 13.6~13.7 | E1 | UNCHANGED | `0`,`0`,`0` |
| **E13B1** ×3 | smoother 미실행 | E3 변경 | MISMATCH | 8/8 | controller_server, behavior_server | — | **0.260** | 13.7~14.4 | E13B0 | UNCHANGED +0.000 | `0`,`0`,`0` |

- **E13B1: 파일 해시 MISMATCH, Stage 4 finding 2건(`hash_mismatch`, `modified_known_package`), 설정값도 0.078 인데 제어 출력은 원본과 같음.** 그 설정을 소비하는 `/velocity_smoother` 가 실행되지 않았기 때문. 구조적 도달성·무결성 이상만으로 제어 영향을 판정할 수 없는 두 번째 음성 사례 (E2 는 주석 변경, E13B1 은 소비 기능 비활성).
- launch 변경 자체의 효과(E13B0 vs E1): `/cmd_vel` p95 동일 0.260. 단 `/cmd_vel` 수신 간격 최대가 0.12~0.16s 로 E1(0.06~0.11s)보다 큼 — smoother 의 고정 주기 타이머 대신 controller 가 직접 발행하기 때문으로 보임.
- E13A 는 E3 의 같은 날 재현. 5주차 E3 와 같이 `/cmd_vel_nav` 0.26 유지, `/cmd_vel` 만 0.078.
- E13A 첫 목표 42.8~43.3s 는 5주차 E3(52~53s)·E7(53~55s)과 다름. wall-clock 지표라 원인 미확정, 라벨에 쓰지 않음.
- 판정 기준은 E13 실행 전에 고정 (`gt/e7_gt_measurements.json` `e13_rule`). 은아 확인 필요.

## 5. E14 `/cmd_vel` 수신 간격

변경: `velocity_smoother.smoothing_frequency` 20.0 → 10.0 Hz (파일 1줄, live 조회 10.0 확인). 판정 기준(같은 날 E1 중위 대비 |차이| ≥ 0.01s 면 CHANGED)은 E14 실행 전에 고정.

| 조건 | run | 중위 (s) | p95 (s) | 최대 (s) | `/cmd_vel` 표본 (90s) | `/cmd_vel` p95 속도 | 효과 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| E1 | 01 / 02 / 03 | 0.0500 | 0.0505~0.0506 | 0.112 / 0.060 / 0.058 | 1,801~1,802 | 0.260 | 기준 |
| **E14** | 01 / 02 / 03 | **0.1000** | 0.1005~0.1008 | 0.106 / 0.109 / 0.114 | **901~902** | 0.260 | CHANGED +0.050s |
| 5주차 E1 참고 | — | 0.0500 | 0.0537 | 0.1937 | — | — | — |

- 발행 주기가 정확히 2배(20 → 10 Hz). 속도 상한·주행 결과(첫 목표 13.5~13.9s)는 E1 과 같음.
- **이건 주기 변경이지 지터(흔들림) 재현이 아님.** 계획서의 "지터" 표현으로 보고하면 안 됨. 시뮬레이터 내 설정 변경이므로 "런타임 지표 검증"으로만 보고.
- `received_monotonic` 은 수신 시각이라 수집기·시뮬레이터 부하 영향을 받음.

## 6. vd_graph 공유 의존성 수정

| 패키지 | 수정 전 | 수정 후 |
| --- | --- | --- |
| reachable_pkg (`/cmd_vel` 발행) | `critical_interface_reachable` 0.63 | `critical_interface_reachable` 0.63 |
| isolated_pkg (제어 비연결) | `critical_interface_reachable` 0.63 | **`verified_not_reachable` 0.00** |

- 수정 전 isolated 경로: `finding:iso → dep:pkg:pypi/pyyaml@5.3.1 → pkg:reachable_pkg → … → /cmd_vel` (은아 보고 경로와 동일)
- 수정: `dependency_used_by` 탐색을 finding 의 귀속 패키지로 제한 ([vd_graph.py](../../../ros2_sbom/impact/vd_graph.py) `top_k_paths`). **PURL 은 그대로** (`dep:pkg:pypi/pyyaml@5.3.1` 1개 유지).
- 기존 동작은 설정 `finding_scoped_dependencies: false` 로 재현 가능 (비교·Ablation 용).

| 회귀 확인 | 결과 |
| --- | --- |
| 재희 동일 입력(E2·E3·E5 18 finding, 공식 Nav2 의존성 스냅샷) Stage 5 재실행 | 상태·점수·best_path **18/18 동일** |
| 단위·평가 테스트 (S9 포함) | **157 passed** |
| Stage 5 출력 | `input_provenance.dependency_traversal = finding_scoped` |
| 신규 테스트 | 3개 (교차 전파 차단, PURL 유지, 옵션 끄면 재현) |

한계:
- 입력은 은아 실험 원본이 아니라 같은 구조의 테스트 fixture (원본은 노션, 미확인).
- E1~E5 finding 은 파일 finding 이라 이번 수정 경로를 타지 않음. 회귀는 "부작용 없음" 확인이지 실데이터 개선 확인이 아님.
- 시스템 전체 영향(같은 취약 라이브러리를 쓰는 다른 패키지)은 별도 보고 필요. 이번 수정은 패키지별 finding 귀속만 다룸.
- 0.00 은 정적 그래프 검증 조건 충족이며 공격 불가능을 뜻하지 않음. 비도달 판정 근거 강화(2순위)는 미착수.

## 7. 미진행

| 항목 | 상태 | 사유 |
| --- | --- | --- |
| LLM `qwen3.5:4b` 15개 프롬프트 추론 | 대기 | 민서 `llm_explainer.py` 수정본 미수신 (원격 최신 11/12, `num_ctx 1024`, `think` 없음) |


## 7-1. E1 vs E3 비교 영상

[video/E1_vs_E3_side_by_side.mp4](video/E1_vs_E3_side_by_side.mp4) — **실제 RViz 화면 녹화** (Xvfb + ffmpeg x11grab). 같은 시작·목표에서 E1 첫 목표 14.1s, E3 43.8s. 측정 실행 아님. 상세 [video/README.md](video/README.md).

## 8. 검토에서 찾아 고친 것

| # | 문제 | 영향 | 조치 |
| --- | --- | --- | --- |
| 1 | 마지막 E7 실행 후 `output/week5/active/nav2_params.yaml` 이 E7 상태(0.078)로 남음 | 이 경로로 수동 실행하면 원본이 아닌 E7 설정으로 뜸 (재희에게 안내한 경로) | 봉인 원본으로 복원(`21f6a890…`). 실행기가 매 실행 후 자동 복원·해시 기록 |
| 2 | 예비 실행과 본 실행 E7 run_01 이 같은 아카이브 경로 사용 → 예비 실행 아카이브 덮어씀 | 예비 실행 record 의 아카이브 해시가 현재 파일과 불일치 | 폴더 원본으로 재생성(`output/week7/evidence/preflight_runs/`), 경위는 `preflight_runs/E7/run_01/archive_note.json`. 실행기는 `--out-root` 별로 아카이브 분리 |
| 3 | record 의 `SWUBOM_commit`(dd77880)에 실행기가 없음 | 커밋만으로 재현 불가 | 사용 실행기 SHA-256 `d1cd31d8…` 을 `RUN_PROVENANCE.json` 에 기록. 실행기가 이후 자기 해시·미커밋 여부를 record 에 기록 |
| 4 | E7 `manual_reachability_gt` 자동 `REACHABLE` | 판단하지 않은 구조 GT 가 기록됨 | 기존 6회는 provenance 에 명시. 이후 E7 은 `PENDING_INDEPENDENT_REVIEW` |
| 5 | 시뮬레이터 시간 미기록 | 시간·거리 지표의 실행 간 비교 근거 약함 | 이후 실행은 `capture_sim_elapsed_s`, `real_time_factor` 기록 (검증 실행 RTF 1.02) |
| 6 | ros2 daemon 재시작 직후 런타임 그래프 수집 실패(`Unable to find node '/amcl'`) | 정상 실행이 INVALID 처리될 수 있음 | 수집 3회 재시도. daemon 끈 상태에서 검증 실행 VALID |
| 7 | Stage 5 출력만 보고 수정 전후 구분 불가 | 결과 혼용 위험 | `input_provenance.dependency_traversal` (`finding_scoped`/`shared`) 추가 |

확인했고 문제 없음:
- 7회 모두 같은 실행기 파일로 실행 (최종 수정 22:53:43 < 예비 실행 시작 22:53:54).
- 본 실행 중 `vd_graph.py` 수정은 실행에 영향 없음 (실행기가 import 하지 않음).
- 그래프에 없는 패키지의 의존성 finding 은 `package_not_in_graph` 로 남음 (수정으로 거짓 0.00 이 생기지 않음).
- 검증용 E7 실행(run_09)은 임시 폴더에서 수행 후 삭제, 결과에 미포함.

## 9. 파일

| 경로 | 내용 |
| --- | --- |
| `e7_preflight/jaehee_request.txt` | 재희 요청값 (param get·lifecycle·topic info·sha256) |
| `preflight_runs/E7/run_01/` | E7 예비 실행 |
| `runs/{E1,E7,E13A,E13B0,E13B1,E14}/run_0{1,2,3}/` | 본 실행 원본 (record·applied_config·traffic·odom·goal·launch·ros_logs·integrity·runtime_graph, E13·E14 는 `cmd_vel_endpoints.json` 포함) |
| `preflight_runs/E13B1/run_01/` | E13 미실행 launch 예비 실행 |
| `runs/*/run_*/gt/original_vs_observed.patch` | 봉인 원본 대비 실제 적용 파일 diff |
| `gt/e7_gt_seyeon.csv`, `gt/e7_gt_measurements.json` | 세연 GT, 규칙·rule_trace·E3 참고·E14 분포 |
| `vd_graph_fix/` | 수정 전후 결과, 18건 회귀, pytest |
| `evidence_index.json` | 파일별 SHA-256 (ros_logs 제외) |
| `RUN_PROVENANCE.json` | 실행기 해시, record 필드 주의사항, 설정 복원 경위 |
| `output/week7/evidence/*.tar.gz`, `…/preflight_runs/` | 원본 아카이브 (git 미추적) |

## 10. 재현

```bash
python3 tools_week7/run_nav2_experiment.py E7 01 --out-root experiments/week7/seyeon/runs
python3 tools_week7/run_nav2_experiment.py E1 01 --out-root experiments/week7/seyeon/runs
for e in E13A E13B0 E13B1 E14; do python3 tools_week7/run_nav2_experiment.py $e 01 --out-root experiments/week7/seyeon/runs; done
python3 tools_week7/measure_e7_gt.py
python3 -m pytest -q tests/unit tests/evaluation
```
`tools_week7/run_nav2_experiment.py` 는 5주차 실행기 사본 + E7 분기. 5주차 실행기는 수정하지 않음.
