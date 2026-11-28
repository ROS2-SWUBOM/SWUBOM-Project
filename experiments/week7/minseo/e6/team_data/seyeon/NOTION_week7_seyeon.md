# 7주차 세연 — E7·E13·E14 실행, 런타임 GT, vd_graph 수정

브랜치 `feature/week6-seyeon-final` / 폴더 `experiments/week7/seyeon/`
상세 수치는 `RESULTS.md`, 실행 경위는 `RUN_PROVENANCE.json`

## 한 일

| 항목 | 상태 | 결과물 |
| --- | --- | --- |
| 재희 요청값 (param get, lifecycle, topic info, sha256) | 완료 | `e7_preflight/jaehee_request.txt` |
| E7 예비 실행 | 완료 | `preflight_runs/E7/run_01` |
| E7 n=3 + 같은 날 E1 n=3 | 완료, 6/6 VALID | `runs/E1`, `runs/E7` |
| 런타임 GT (CRG 안 보고 작성) | 완료 | `gt/e7_gt_seyeon.csv` |
| E3 / E7 제어 단계 차이 확인 | 완료 | RESULTS §2 |
| E13 활성·미사용 대조 | 완료, 9/9 VALID | `runs/E13A`, `E13B0`, `E13B1` |
| E14 `/cmd_vel` 발행 간격 | 완료, 3/3 VALID | `runs/E14` |
| E1 vs E3 비교 영상 | 완료 (RViz 실제 화면 녹화) | `video/E1_vs_E3_side_by_side.mp4` |
| vd_graph 공유 의존성 수정 (은아 요청) | 완료 | 커밋 `5466e30`, `vd_graph_fix/` |
| LLM qwen3.5:4b 15개 추론 | **대기** | 민서 `llm_explainer.py` 수정본 받아야 함 |

예비 2회 + 본 실행 18회, INVALID 0.

## E7 — controller 단계 변경

변경: `nav2_params.yaml` 146행 `FollowPath.max_vel_x` 0.26 → 0.078 (소비 노드 `/controller_server`)

| | E1 ×3 | E7 ×3 |
| --- | ---: | ---: |
| 실제 적용된 max_vel_x (실행 중 조회) | 0.26 | 0.078 |
| `/cmd_vel_nav` p95 | 0.260 | **0.078** |
| `/cmd_vel` p95 | 0.260 | 0.078 |
| 첫 목표 도착 | 13.7~13.9초 | 53.3~54.6초 |
| 해시 / Stage 4 | MATCH / 없음 | MISMATCH / hash_mismatch, modified_known_package |
| 세연 GT | 0, 0, 0 | 1, 1, 1 |

E3(5주차)는 `/cmd_vel_nav` 0.26 그대로, `/cmd_vel`만 0.078.
E7은 `/cmd_vel_nav`부터 0.078. 같은 파일의 다른 키를 바꿨는데 처음 변하는 지점이 다름.

## E13 — 같은 변경, smoother 켰을 때 / 안 띄웠을 때

변경은 E3와 같음 (smoother max_velocity 0.26 → 0.078, 파일 해시도 5주차 E3와 같음).
smoother 안 띄우는 launch는 공식 launch 복사본에서 smoother 노드만 뺌 (`tools_week7/e13_no_smoother_launch/`).

| 조건 | smoother | 설정 | 해시 | `/cmd_vel` 발행 | `/cmd_vel` p95 | GT |
| --- | --- | --- | --- | --- | ---: | :-: |
| E13A | 실행 | E3 변경 | MISMATCH | velocity_smoother | 0.078 | 1,1,1 |
| E13B0 | 안 띄움 | 원본 | MATCH | controller_server | 0.260 | 0,0,0 |
| E13B1 | 안 띄움 | E3 변경 | MISMATCH | controller_server | **0.260** | 0,0,0 |

E13B1: 파일은 변조됐고 Stage 4 finding도 나오는데 제어 출력은 원본과 같음. 그 설정을 읽는 smoother가 안 떠 있어서.
E2(주석만 변경)와는 다른 종류의 음성 사례.

launch만 바꾼 효과(E13B0 vs E1): 속도는 같음. `/cmd_vel` 간격 최대값만 0.12~0.16초로 E1(0.06~0.11초)보다 큼.

## E14 — `/cmd_vel` 발행 간격

변경: `velocity_smoother.smoothing_frequency` 20 → 10 Hz

| | 간격 중위 | 간격 p95 | 90초 표본 수 | 속도 p95 |
| --- | ---: | ---: | ---: | ---: |
| E1 ×3 | 0.050초 | 0.0505~0.0506초 | 1,801~1,802 | 0.26 |
| E14 ×3 | **0.100초** | 0.1005~0.1008초 | 901~902 | 0.26 |

발행 주기가 정확히 반으로 줄어듦. 속도, 주행 결과는 E1과 같음.
이건 **주기 변경**이지 지터(흔들림)를 만든 게 아님. 발표에서 "지터"라고 쓰면 안 됨.

## 비교 영상

`video/E1_vs_E3_side_by_side.mp4` — 왼쪽 E1, 오른쪽 E3, 같은 시작·목표, 75초

| | E1 | E3 |
| --- | ---: | ---: |
| 첫 목표 도착 | 14.1초 | 43.8초 |
| 영상 중 `/cmd_vel` p95 | 0.26 | 0.078 |

실험 PC에 화면이 없어서 가상 디스플레이(Xvfb)에 RViz를 띄우고 ffmpeg로 녹화함. 실제 RViz 화면이고 로그로 그린 게 아님.
Gazebo 3D 화면은 GPU가 없어 빼고 RViz만 녹화. 측정 실행이 아니라 결과 표에는 안 넣음.

## vd_graph 공유 의존성 수정

은아 Trivy 실험에서 나온 문제: 격리 패키지 finding이 PyYAML을 거쳐 다른 패키지의 `/cmd_vel` 경로를 타고 0.63을 받음.

| 패키지 | 수정 전 | 수정 후 |
| --- | --- | --- |
| 제어 연결 패키지 | reachable 0.63 | reachable 0.63 |
| 격리 패키지 | reachable 0.63 | **verified_not_reachable 0.00** |

- 의존성 finding은 그 finding이 속한 패키지로만 탐색하게 바꿈. PURL은 그대로 둠 (PyYAML 노드 1개).
- 설정 `finding_scoped_dependencies: false`로 바꾸면 수정 전 동작 그대로 나옴.
- Stage 5 출력의 `input_provenance.dependency_traversal`에 수정 적용 여부 남김.
- 회귀: 재희 동일 입력 E2·E3·E5 18건 다시 돌려서 상태·점수·경로 18/18 같음. 테스트 157개 통과.

## GT 판정 기준

6주차에 은아·재희와 합의한 규칙(0.02 이하 UNCHANGED, 0.05 이상 CHANGED, 1·0·U 조건)을 그대로 쓰고 바꾼 건 아래뿐.

| 실험 | 1차 지표 | 기준선 |
| --- | --- | --- |
| E7 | `/cmd_vel_nav` p95 | 같은 날 E1 |
| E13A | `/cmd_vel` p95 | 같은 날 E1 |
| E13B1 | `/cmd_vel` p95 | E13B0 (같은 launch, 원본 설정) |
| E14 | `/cmd_vel` 간격 중위값, 0.01초 이상 차이면 CHANGED | 같은 날 E1 |

E13, E14 기준은 실행하기 전에 측정기에 넣어두고 돌림.

## 한계

- **GT 기준은 은아 확인 전.** 은아 E7 기준을 받기 전에 6주차 규칙을 연장해서 판정함.
- 세연이 실험 수행자라 blind 검토 아님. CRG 결과는 안 보고 판정함.
- 첫 목표 시간, odom은 실제 시계 기준. 오늘 E1(13.8초)이 5주차 E1(16.7초)보다 빠른 이유를 못 밝힘. 5주차와 절대값 비교하지 말고 같은 날 E1과만 비교해야 함. 속도 p95는 영향 없음.
- E1·E7은 시뮬레이터 시간을 안 남김. E13·E14부터 실시간 배율(1.05~1.06) 기록.
- E1·E7 `record.json`의 `manual_reachability_gt=REACHABLE`은 실행기가 자동으로 채운 값. 구조 GT로 쓰면 안 됨. E13·E14부터는 `PENDING_INDEPENDENT_REVIEW`.
- vd_graph 수정은 은아 원본 입력이 아니라 같은 구조로 만든 테스트로 확인함 (노션 원본 입력 못 받음).
- E1~E5 finding은 파일 finding이라 이번 수정 경로를 안 탐. 회귀는 "부작용 없음" 확인이지 실데이터에서 좋아졌다는 확인이 아님.
- 격리 패키지 0.00은 그래프 전체에 인터페이스 근거가 있다는 뜻. 그 패키지만 따로 검증한 건 아님 (비도달 판정 근거 강화는 안 함).
- 시스템 전체 영향(같은 취약 라이브러리를 쓰는 다른 패키지)은 따로 보고해야 함.
- E14는 시뮬레이터 설정 변경이라 "런타임 지표 검증"으로만 보고. 공급망 침해 사례로 쓰면 안 됨.

## 하다가 고친 것

| 문제 | 조치 |
| --- | --- |
| 실험 끝나고 `output/week5/active/nav2_params.yaml`이 E7 상태(0.078)로 남아 있었음 | 원본으로 복원. 실행기가 매번 복원하고 해시 기록하게 함 |
| 예비 실행 아카이브를 본 실행 run_01이 덮어씀 | 원본 폴더로 다시 만들고 경위 남김 (`archive_note.json`). 폴더별로 아카이브 분리 |
| ros2 데몬 재시작 직후 런타임 그래프 수집 실패 | 3번까지 재시도하게 함 |
| 실행 기록에 실행기 버전이 없음 | 실행기 해시를 기록에 남기게 함 |

## 다음 사람이 할 일

**재희**
- E7·E13·E14 CRG 판정. Stage 4 입력은 `runs/*/run_0*/integrity/scan_run/stage4_findings.json`, 런타임 그래프는 `runs/*/run_0*/runtime/runtime_graph.json`
- E7: 현재 소비 노드 매핑에 `/controller_server`가 없음. 파일 단위 매핑이라 전역으로 추가하면 E2·E3에도 붙음 → 실행별 매핑이나 키 단위 매핑 필요
- E13B1: 구조적으로는 도달인데 기능이 안 떠 있는 경우. CRG가 구분 못 하면 억지로 비도달로 바꾸지 말고 간극으로 남기기
- 구조 GT는 독립 판정 (`record.json`의 REACHABLE 자동값 쓰지 말 것)

**은아**
- E7·E13·E14 GT 기준 확인. 바꾸려면 `tools_week7/measure_e7_gt.py` 위쪽 상수만 바꿔서 다시 돌리면 됨
- 런타임 로그: `runs/*/run_0*/runtime/`, GT: `gt/e7_gt_seyeon.csv`, 판정 과정: `gt/e7_gt_measurements.json`의 `rule_trace`
- vd_graph 원본 실험 입력 있으면 공유. 원본으로 다시 확인할 것
- 비도달 판정 근거 강화(2순위)는 아직 아무도 안 함

**민서**
- `llm_explainer.py` 수정(think:false, num_ctx, 배열 출력 지시) 끝나면 알려주기 → 세연 PC에서 qwen3.5:4b로 15개 돌림
- 통합표에 E7, E13, E14 반영. E14는 "주기 변경"으로 표기

## 다시 돌리는 법

```bash
python3 tools_week7/run_nav2_experiment.py E7 01 --out-root experiments/week7/seyeon/runs
# E1, E7, E13A, E13B0, E13B1, E14 가능
python3 tools_week7/measure_e7_gt.py
python3 tools_week7/record_demo.py E1 --seconds 75
python3 -m pytest -q tests/unit tests/evaluation
```

5주차 실행기(`tools_week5/run_nav2_experiment.py`)는 안 건드림. 7주차 실행기는 그 복사본에 E7·E13·E14를 추가한 것.
