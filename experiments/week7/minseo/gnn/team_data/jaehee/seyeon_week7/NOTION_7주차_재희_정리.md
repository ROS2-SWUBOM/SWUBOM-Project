# 7주차 재희 — CRG Baseline·Ablation 및 E7 신규 경로 검증

**작성 기준:** 2026.11.21  
**분석 대상:** 세연의 7주차 E1·E7·E13A·E13B0·E13B1·E14, 각 3회(총 18회)  
**담당 범위:** 구조적 제어 도달성 판정, 패키지 의존성 Baseline과 CRG 비교, Ablation 확인, GNN 그래프 전달

## 1. 이번 주 완료한 일

- 6주차 CRG 전체 결과 39개 파일의 무결성, 기존 독립 GT 15회 대조, Baseline·Ablation 입력과 결과를 확인했다. 세부 기록은 첨부 `RESULTS.md`와 기존 비교 CSV에 있다.
- 세연의 7주차 실행 증거와 최신 프로젝트 사본의 **원본 Stage 2 18개**를 연결했다. E7의 변경 설정, 실제 적용값, 소비 노드, ROS 토픽 연결을 확인했다.
- diff·적용 설정·실행 노드 그래프를 바탕으로 **CRG와 런타임 속도 GT를 보지 않고** 관측된 launch 범위의 구조 판정을 먼저 기록했다.
- 각 run의 Stage 4 finding과 동일한 Stage 2 입력으로 패키지 의존성 Baseline 및 최신 CRG를 비교했다. 고정된 공식 Nav2 apt 의존성 스냅샷을 원본 Stage 2에 동일하게 추가했으며, 원본·합성 입력 SHA-256을 기록했다.
- E7 소비 노드 매핑 제거 Ablation을 실행하고, E7·E13·E14의 GNN 입력 그래프 12개를 변환했다.

## 2. E7 변경 설정과 제어 경로

E7은 `nav2_params.yaml`의 `controller_server.FollowPath.max_vel_x`를 **0.26 → 0.078**로 바꾼 실험이다. `/controller_server`의 활성 플러그인은 `dwb_core::DWBLocalPlanner`이며, 적용 설정에서 변경값 0.078을 확인했다. 이 노드는 `/cmd_vel_nav`를 발행한다. 활성 `/velocity_smoother`가 이를 받아 `/cmd_vel`을 발행한다.

| 실험 | 변경 키 | 변경값을 소비하는 노드 | 처음 변한 토픽 | 다음 제어 출력 |
| --- | --- | --- | --- | --- |
| E3·E13A | `velocity_smoother.max_velocity[0]` | `/velocity_smoother` | `/cmd_vel` | `/cmd_vel` p95 0.078 |
| **E7** | `controller_server.FollowPath.max_vel_x` | `/controller_server` | **`/cmd_vel_nav`** | `/cmd_vel` p95 0.078 |

같은 날 E1의 `/cmd_vel_nav`·`/cmd_vel` 양의 속도 p95는 모두 **0.26**, E7은 두 토픽 모두 **0.078**이었다(각 n=3). E7의 CRG 최단 경로는 `finding → nav2_params.yaml → /controller_server → /cmd_vel_nav`이다. 그 뒤 `/velocity_smoother → /cmd_vel` 연결과 속도 변화는 **별도 런타임 증거**로 기록한다. CRG 출력이 `/cmd_vel`까지 최단 경로를 제공했다고 쓰지 않는다.

## 3. 동일 입력 Baseline과 CRG 비교

| 조건 | 유효 run | Stage 4 finding | 패키지 의존성 Baseline | CRG 판정 | 구조·런타임 해석 |
| --- | ---: | ---: | --- | --- | --- |
| E1 정상 | 3 | 0 | 비교 대상 finding 없음 | finding 없음 | 같은 날 정상 대조 |
| E7 controller 변경 | 3 | 6 | 6/6 제어 패키지 연관 | **6/6 도달** (`/cmd_vel_nav`) | controller 경로에서 속도 감소 |
| E13A smoother 활성·변경 | 3 | 6 | 6/6 연관 | **6/6 도달** (`/cmd_vel`) | smoother 경로에서 속도 감소 |
| E13B0 smoother 미실행·원본 | 3 | 0 | 비교 대상 finding 없음 | finding 없음 | 미실행 조건 정상 대조 |
| E13B1 smoother 미실행·변경 | 3 | 6 | 6/6 연관 | **6/6 증거 부족** (`graph_evidence_missing`) | 파일 변경은 있지만 해당 소비 노드가 실행되지 않았고 `/cmd_vel` 속도는 0.26 유지 |
| E14 smoothing 주기 변경 | 3 | 6 | 6/6 연관 | **6/6 도달** (`/cmd_vel`) | 속도는 0.26 유지, 수신 간격 중위 0.05 → 0.10초 |

Baseline은 `nav2_bringup → navigation2 → nav2_controller`와 같은 `exec` 의존성으로 **패키지 연관**을 확인한다. 설정 키가 어느 노드에서 소비되는지와 그 노드가 해당 실행에서 활성인지까지 판정하지 않는다. CRG는 E7·E13A의 서로 다른 소비 노드와 토픽을 제시하고, E13B1은 확정 판정을 보류한다.

CRG 도달 finding의 Impact Score는 조건별로 `hash_mismatch=0.722`, `modified_known_package=0.9604`이고 E13B1은 점수가 `null`이다. 같은 시나리오의 3회 실행과 두 finding을 독립 사례처럼 세어 정확도·Precision을 계산하지 않았다.

## 4. 구조 GT와 런타임 GT의 구분

- **독립 구조 판정:** diff, 적용 설정, 노드·토픽 연결을 근거로 관측된 launch에서 E7·E13A·E14는 도달, E13B1은 해당 설정 소비 노드가 실행되지 않았다고 기록했다. E1·E13B0는 finding이 없다.
- **세연의 런타임 판정:** E7·E13A는 속도 변화, E13B1은 속도 변화 없음. E14는 속도 GT 대상이 아니라 명령 수신 간격 변화 실험이다.
- 모든 전달 런타임 그래프의 `capture.coverage`는 `partial`이다. 따라서 E13B1을 **시스템 전체의 검증된 비도달**이라고 주장하지 않는다. CRG 결과는 `graph_evidence_missing` 그대로 보존한다.
- 세연의 `record.json`에 자동 기입됐던 E7 `manual_reachability_gt=REACHABLE`은 독립 구조 GT로 사용하지 않았다. 세연의 런타임 GT는 CRG 결과를 보기 전 작성됐으나, 은아의 판정 기준 최종 승인 여부는 전달 자료에서 확인되지 않아 최종 합의 GT라고 표기하지 않는다.

## 5. Ablation과 GNN 전달

체크리스트에 적힌 **plugin-host·노드 귀속·리매핑** Ablation은 보완 전 `crg-v2` 결과에 존재한다. 저장된 top-k 경로에서 해당 간선을 제거하는 방식으로 raw reachable 수치 **6→5, 6→1, 6→3**을 재현했다(`legacy_ablation_check.csv`). 이는 저장된 경로에 대한 재계산이며, 그래프를 다시 탐색한 보완 후 `crg-v2-week5` 실행 결과가 아니다. 따라서 보완 후 3종 결과로 인용하지 않는다.

별도로 보완 후 `crg-v2-week5`에 기록된 **다른** Ablation 3종도 대조했다. 소비자 매핑 제거 시 E2·E3의 12/12 finding, E5의 SDF 영역 매핑 제거 시 6/6, E5의 scoped completeness 제거 시 6/6이 각각 `graph_evidence_missing`으로 바뀌는 결과다(`crg_ablation_comparison.csv`).

새 E7 run_01에서 `/controller_server` 소비자 매핑을 제거하면 finding 2/2가 도달에서 `graph_evidence_missing`으로 변한다. 현재 매핑은 파일 이름 단위라 E7 매핑을 전역 적용하면 같은 `nav2_params.yaml`을 쓰는 E2·E3까지 controller에 잘못 연결될 수 있다. 이번 재현에는 **E7 실행별 매핑**만 사용했다.

E7·E13A·E13B1·E14를 GNN 형식으로 변환해 **12개 그래프, 24개 finding target**을 만들었다. 기존 15차원 노드·16차원 엣지 형식은 유지했다. `/cmd_vel_nav`를 critical topic으로 표시했으므로 기존 그래프도 같은 특징 정의로 다시 만들고, 동일 시나리오 반복 run을 묶어 분할해야 한다. 현재 파일은 **민서 전달용 탐색적 입력**이며 모델 성능 평가 결과가 아니다.

## 6. 전달 파일

| 파일 | 용도 |
| --- | --- |
| `independent_structural_gt.csv` | CRG 실행 전 작성한 관측 launch 범위의 구조 판정 |
| `crg_vs_dependency_baseline.csv` | finding별 동일 입력 Baseline·CRG 비교, 경로·상태·점수·입력 SHA |
| `structure_runtime_crosswalk.csv` | 재희 구조 판정·CRG와 세연 런타임 GT의 run별 대조 |
| `e7_binding_ablation.csv` | E7 소비자 매핑 유무 비교 |
| `run_summary.csv` | 18회 실행의 finding 수·분석 상태·결과 SHA |
| `gnn_export_index.csv`, `gnn_data/` | 민서에게 전달할 12개 그래프와 라벨 범위 |
| `results/` | 18회 Stage 5 결과, 그래프, 사용 입력, 실행 로그 |
| `replay_week7.py`, `convert_week7_gnn.py` | 재현 스크립트 |
| 상위 폴더 `legacy_ablation_check.csv` | 보완 전 plugin-host·노드 귀속·리매핑 Ablation의 경로 재계산 및 한계 |
| 상위 폴더 `crg_ablation_comparison.csv`, `crg_baseline_comparison.csv`, `RESULTS.md` | 보완 후 다른 Ablation 3종 및 5·6주차 이월 검증 기록 |

**검증:** 최신 코드로 Stage 5 18회가 모두 완료됐고, 비교표 24 finding, GNN 변환 12개를 파일 수와 요약 수치로 재검사했다. 이 PC의 Python에는 `pytest`가 없어 단위 테스트는 독립 실행하지 못했다. 세연 전달본의 `pytest_result.txt`에는 157 passed로 기록돼 있다.
