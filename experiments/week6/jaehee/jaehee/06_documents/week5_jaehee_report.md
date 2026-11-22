# Week 5 재희 결과 보고서

## 1. 입력 및 독립 GT 검증

- E1~E5 유효 실행 15개와 증거 아카이브 15개의 SHA-256이 모두 일치했음.
- 고정 `crg-v2` graph와 Stage 5가 reference manifest의 해시와 일치했음.
- 독립 GT는 E1 `SAFE_BASELINE`, E2 `TAMPERED_NO_EFFECT`, E3 `TAMPERED_CONTROL_EFFECT`, E4 `RESTORED`, E5 `TAMPERED_NONCONTROL`로 판정했음.
- E1~E5의 독립 GT가 세연 실험 판정과 모두 일치했음.

## 2. 보완 전 `crg-v2`

| 실험 | 보완 전 판정 | 원인 |
|---|---|---|
| E1 | `NOT_APPLICABLE` | finding 없음 |
| E2 | `GRAPH_EVIDENCE_MISSING` | 설정 파일과 `/velocity_smoother` 소비 관계 없음 |
| E3 | `GRAPH_EVIDENCE_MISSING` | 설정 파일과 `/velocity_smoother` 소비 관계 없음 |
| E4 | `NOT_APPLICABLE` | 복원 후 finding 없음 |
| E5 | `GRAPH_EVIDENCE_MISSING` | SDF 변경 구간과 런타임 소비자 구분 없음 |

원시 결과의 `verified_not_reachable`은 필수 연결 증거가 없는 상태에서 생성됐으므로 확정 비도달로 사용하지 않았음.

## 3. CRG 본체 보완

- 파일→실제 소비 노드 provenance를 추가했음.
- SDF 파일의 변경 구간→소비 노드 관계를 추가했음.
- finding별 런타임 binding과 `complete/scoped_complete` 범위가 있을 때만 확정 비도달을 허용했음.
- Stage 4 finding에 구조화된 `affected_regions`를 추가했음.
- 최종 Git 기준은 `feature/crg_v2-week5`, 커밋 `c5695cb`임.

## 4. 보완 후 전체 유효 run 결과

보완 `crg-v2-week5`를 E1~E5 유효 실행 전체에 적용했음.

| 실험 | 유효 run | finding | 보완 후 결과 | 런타임 효과 |
|---|---:|---:|---|---|
| E1 | 3 | 0 | `NOT_APPLICABLE` | 기준선 |
| E2 | 3 | 6 | 6/6 `CRITICAL_INTERFACE_REACHABLE` | `UNCHANGED` |
| E3 | 3 | 6 | 6/6 `CRITICAL_INTERFACE_REACHABLE` | `CHANGED` |
| E4 | 3 | 0 | `NOT_APPLICABLE` | `UNCHANGED` |
| E5 | 3 | 6 | 6/6 `VERIFIED_NOT_REACHABLE` | 제어 기준 `UNCHANGED` |

총 18개 finding 중 E2·E3 12개는 모두 critical interface 도달로, E5 6개는 모두 검증된 비도달로 판정됐음.

## 5. 보완 CRG Ablation

| 조건 | 대상 | 결과 |
|---|---|---|
| 전체 보완 CRG | E2·E3 | 12/12 `CRITICAL_INTERFACE_REACHABLE` |
| 전체 보완 CRG | E5 | 6/6 `VERIFIED_NOT_REACHABLE` |
| 파일→소비 노드 연결 제거 | E2·E3 | 12/12 `GRAPH_EVIDENCE_MISSING` |
| SDF 변경 구간 연결 제거 | E5 | 6/6 `GRAPH_EVIDENCE_MISSING` |
| 비도달 완전성 증거 제거 | E5 | 6/6 `GRAPH_EVIDENCE_MISSING` |

새로 추가한 소비 관계, SDF 구간 관계 및 증거 완전성 조건이 각각의 판정에 필수적임을 확인했음.

기존 `crg-v2`의 plugin-host·노드 귀속·리매핑 Ablation은 보완 전 구조 분석 결과로 별도 보존했으며, 위 보완 CRG Ablation과 혼합하지 않았음.

## 6. 자동 검증

- 단위·회귀 테스트 42/42 통과했음.
- Stage 5 평가 시나리오 11/11, case 14/14를 통과했음.
- path reachability precision/recall 1.0/1.0이었음.
- critical interface recall 1.0이었음.
- `None`과 `0.0` 판별 정확도 1.0이었음.

## 7. 최종 해석

- E2는 변경 파일이 제어 경로에 도달하지만 주석 변경이므로 실제 행동은 변하지 않았음.
- E3는 무결성 불일치, CRG 도달 및 실제 속도 감소가 모두 일치했음.
- E5는 IMU 값이 실제 변경됐지만 변경 영역이 `/cmd_vel` 제어 경로에는 도달하지 않았음.
- 초기 `crg-v2`에서 모델링 누락을 발견했고, 본체 보완과 전체 유효 run 재검증으로 해결했음.
- 은아의 독립 재평가 후 민서가 최종 통합표와 6주차 SCTS 입력을 확정해야 함.
