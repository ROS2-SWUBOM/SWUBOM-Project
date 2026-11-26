# 재희 7주차: 세연 실행 자료로 CRG 재현 및 비교

## 사용한 원본

- 세연 전달 폴더: `C:/Users/wogml/Downloads/handoff_세연_7주차/`의 `재희/crg_inputs`와 `공통/gt`.
- 최신 프로젝트 사본: `C:/Users/wogml/Downloads/SWUBOM-Project-feature-week6-seyeon-final (1)/SWUBOM-Project-feature-week6-seyeon-final/`. 여기에 각 run의 **원본 Stage 2 18개** 및 세연의 finding 단위 공유 의존성 탐색 수정이 들어 있다. 이전 사본에는 두 자료가 없었다.
- 의존성 Baseline과 CRG에 동일하게 전달한 입력: 각 run의 원본 Stage 2에서 `nav2_bringup` 파일 무결성 기록을 그대로 사용하고, 고정된 2026-10-16 공식 Nav2 apt 스냅샷의 `exec` 의존성만 합친 `stage2_with_dependency_context.json`; 세연의 Stage 4와 런타임 그래프. 원본 Stage 2·Stage 4 SHA-256과 합성 입력 SHA-256은 CSV에 기록했다. `nav2_bringup` apt 버전의 일치를 검증했다.
- 실행 코드: 최신 프로젝트 사본의 `scripts/run_stage5.py`, `ros2_sbom/impact/vd_graph.py`; 출력 provenance의 `dependency_traversal=finding_scoped`를 확인했다.

## 독립 구조 판정과 분석 결과

`independent_structural_gt.csv`를 CRG 실행 **전에** diff, 적용 설정, 실행 노드 그래프만으로 작성했다. 세연 `record.json`의 E7 자동 `manual_reachability_gt=REACHABLE` 값, 런타임 속도 GT, CRG 출력을 구조 GT에 사용하지 않았다. 모든 그래프의 `capture.coverage=partial`이므로 구조 판정은 **관측된 launch 범위**에 한정한다.

| 조건 | run | Stage 4 finding | 독립 구조 판정 | CRG 판정 | 핵심 경로/해석 |
| --- | ---: | ---: | --- | --- | --- |
| E1 | 3 | 0 | finding 없음 | finding 없음 | 같은 날 정상 대조 |
| E7 | 3 | 6 | 관측 launch에서 도달 | 6/6 `critical_interface_reachable` | 변경 키 `FollowPath.max_vel_x` → `/controller_server` → `/cmd_vel_nav` |
| E13A | 3 | 6 | 관측 launch에서 도달 | 6/6 `critical_interface_reachable` | 변경 키 `max_velocity[0]` → 활성 `/velocity_smoother` → `/cmd_vel` |
| E13B0 | 3 | 0 | finding 없음 | finding 없음 | smoother 미실행 정상 대조 |
| E13B1 | 3 | 6 | 관측 launch에서 소비 노드 없음 | 6/6 `graph_evidence_missing` | 설정은 변경됐지만 smoother 미실행; partial 캡처라 CRG의 검증된 비도달은 아님 |
| E14 | 3 | 6 | 관측 launch에서 도달 | 6/6 `critical_interface_reachable` | `smoothing_frequency` → 활성 smoother → `/cmd_vel`; 속도 변화가 아니라 발행 주기 변화 |

도달 18 finding의 score는 각 조건에서 `hash_mismatch=0.722`, `modified_known_package=0.9604`; E13B1 점수는 `null`. E7의 CRG 최단 경로는 `/cmd_vel_nav`에서 끝난다. 이후 `/velocity_smoother → /cmd_vel`은 세연의 실제 ROS 토픽 연결 및 명령 관측으로 확인한 **별도 런타임 근거**이며 Stage 5 최단 경로라고 쓰지 않는다.

패키지 의존성 Baseline은 `nav2_bringup → navigation2 → nav2_controller` 등 `exec` 의존성만 따라 제어 패키지와의 **연관**을 판정한다. 동일 24 finding 모두 `ASSOCIATED_WITH_CONTROL_PACKAGE`이다. 이는 설정 키의 실제 소비 노드, launch 활성화, 토픽 도달성을 검증하지 않는 규칙이다. CRG는 E7과 E13A의 서로 다른 소비 노드·토픽을 제시하고 E13B1에서는 증거 부족을 명시한다. 반복 run과 finding 24개는 독립 시나리오 24개가 아니므로 정확도 수치를 산출하지 않았다.

`structure_runtime_crosswalk.csv`는 위 구조 GT·CRG와 세연의 **사전 작성 런타임 GT**를 run별 연결한다. E7은 `/cmd_vel_nav`와 `/cmd_vel` p95가 0.26→0.078, E13A는 `/cmd_vel_nav` 0.26 유지·`/cmd_vel` 0.078, E13B1은 `/cmd_vel` 0.26 유지. E14는 `/cmd_vel` 속도 0.26 유지·수신 간격 중위 0.05→0.10초다. 런타임 효과는 구조 도달성 GT가 아니다. 세연의 E7/E13/E14 판정 기준은 은아의 사전 승인 여부가 전달 자료에 확인되지 않아 최종 합의 GT로 표기하지 않는다.

## Ablation과 GNN

E7 run_01에서 실제 controller 소비자 매핑을 빼면 두 finding 모두 `critical_interface_reachable`에서 `graph_evidence_missing`으로 변한다 (`e7_binding_ablation.csv`). 이 결과는 **키별 소비 노드 근거**의 중요성을 보여준다. 현재 매핑 구현은 `nav2_params.yaml` basename 단위이므로 E7 controller 매핑을 전역 설정에 추가하면 E2/E3도 잘못 controller에 연결된다. 따라서 여기서는 E7 실행에만 적용했다. 이전 5주차 3종 Ablation과 재현 검토는 상위 폴더의 `crg_ablation_comparison.csv`, `RESULTS.md` 참조.

`gnn_data/`에 E7·E13A·E13B1·E14 각각 3개, **12개 그래프/24개 finding target**을 변환했다 (`gnn_export_index.csv`). 기존 converter의 15차원 노드·16차원 엣지 형식을 유지하려고 GNN 그래프에는 각 run의 **원본 Stage 2**를 사용했다. 이 원본 입력의 Stage 5 판정과 점수는 의존성 맥락을 더한 비교 실험과 24/24 동일함을 스크립트에서 검증했다. `/cmd_vel_nav`도 critical topic 특징으로 표시했다. 이전 GNN 데이터는 이 특징을 반영해 다시 만들고, 같은 시나리오의 3개 run을 한 분할에 묶기 전까지 새 모델 성능을 산출하지 않는다. E13B1 음성 라벨도 관측 launch 한정이다.

## 재현 파일

- `replay_week7.py`: GT 선작성, 원본/스냅샷 SHA 확인, 18회 Stage 5 실행 및 Baseline 비교.
- `independent_structural_gt.csv`: 런타임 속도·CRG 출력을 보지 않은 구조 판정.
- `crg_vs_dependency_baseline.csv`: finding별 동일 입력 비교, 경로·상태·점수·입력 SHA.
- `run_summary.csv`: 18회 실행·분석 범위·결과 SHA.
- `results/{조건}/{run}/`: 실제 Stage 5·그래프·입력·실행 로그.
- `e7_binding_ablation.csv`: E7 소비자 매핑 제거 비교.
- `structure_runtime_crosswalk.csv`: 구조 판정과 세연의 런타임 판정 대조.
- `convert_week7_gnn.py`, `gnn_data/`, `gnn_export_index.csv`: 새 finding GNN 변환.

재현 명령: `python replay_week7.py`, `python build_evidence_crosswalk.py`, `python convert_week7_gnn.py` (원본 다운로드 경로가 위와 같을 때). 이 환경에는 `pytest` 모듈이 없어 새 코드의 단위 테스트는 독립 실행하지 못했다. 세연 전달 `pytest_result.txt`에는 157 passed라고 기록돼 있으며, 여기서는 최신 코드로 18개 Stage 5 실실행을 확인했다.
