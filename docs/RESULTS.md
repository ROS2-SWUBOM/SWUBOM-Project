# 실험 결과

README에서 분리한 평가 지표 모음

| 항목 | 내용 |
|---|---|
| 기준 | 각 절의 출처 보고서 값을 그대로 옮김 |
| 갱신 | 값이 바뀌면 출처 보고서와 이 문서를 함께 수정 |
| 정리 시점 | 2026-11-29 |

## 1. Gazebo 변조 실험 (E1 ~ E5)

공식 apt ROS 2 Humble, Nav2 1.1.20, Gazebo TurtleBot3 환경에서 실행마다 시뮬레이터를 새로 시작하고 90초 주행

| 조건 | 변경 | 무결성 | Stage 4 탐지 | /cmd_vel p95 (m/s) | 90초 주행 거리 평균 (m) |
|---|---|---|---|---|---|
| E1 원본 | 없음 | 3/3 MATCH | 0/3 | 0.260 | 14.303 |
| E2 주석 추가 | YAML 끝에 주석 한 줄 | 3/3 MISMATCH | 3/3 | 0.260 | 14.168 |
| E3 속도 상한 변경 | `velocity_smoother` `max_velocity[0]` 0.26 → 0.078 | 3/3 MISMATCH | 3/3 | 0.078 | 5.448 |
| E4 원본 복원 | E3 이후 원본으로 되돌림 | 3/3 MATCH | 0/3 | 0.260 | 13.797 |
| E5 센서 모델 변경 | IMU z축 noise 평균 0.0 → 0.2 | 3/3 MISMATCH | 3/3 | 0.260 | 13.757 |

| 관찰 | 내용 |
|---|---|
| 탐지 | 파일이 바뀐 E2, E3, E5는 모두 탐지, 원본인 E1, E4는 탐지 없음 |
| 동작 영향 | 실제 주행이 바뀐 조건은 E3뿐 |
| 의미 | 해시 불일치만으로는 동작 영향 여부를 알 수 없어 도달성 분석이 필요함 |

출처: [`experiments/week5/SEYEON_RESULT.md`](../experiments/week5/SEYEON_RESULT.md)

## 2. E2, E3 런타임 재검증 (8주차)

런타임 그래프 수집 방식을 고친 수집기로 E2, E3를 각 3회 다시 실행

| 조건 | 유효 실행 | /cmd_vel p95 (m/s) | 목표 도달 시간 평균 (s) |
|---|---|---|---|
| E2 | 3/3 | 0.260 | 14.26 |
| E3 | 3/3 | 0.078 | 45.63 |

| 항목 | 결과 |
|---|---|
| E3 p95 감소율 | 70% |
| CRG 판정 | E2, E3 모두 구조적 도달 가능, 근거 수준 POSSIBLE |
| 해석 | 동작 차이는 Gazebo 측정 결과이며 CRG는 E2와 E3를 구분하지 않음 |

출처: [`experiments/week8/seyeon/e2_e3_runtime_revalidation/REPORT.md`](../experiments/week8/seyeon/e2_e3_runtime_revalidation/REPORT.md)

## 3. CRG v3 독립 평가

| 데이터 | 실행 | finding |
|---|---|---|
| 5주차 | 15 | 18 |
| 7주차 | 18 | 24 |
| 합계 | 33 | 42 |

| 항목 | 결과 |
|---|---|
| 기존 분석 결과 보존 (상태, 점수, 최선 경로, 대안 경로) | 42/42 |
| 엣지 근거 완전성 | 21365/21365 |
| Precision | 100% (18/18) |
| Recall (판단 유보 포함) | 60% (18/30) |
| F1 | 75% |
| Decision Coverage | 66.67% |

GT 판정 행렬

| GT / 예측 | REACHABLE | NOT_REACHABLE | UNKNOWN |
|---|---|---|---|
| REACHABLE | 18 | 0 | 12 |
| NOT_REACHABLE | 0 | 6 | 0 |
| UNKNOWN | 0 | 0 | 6 |

출처: [`experiments/week8/euna/docs/crg_v3_final_evaluation_report.md`](../experiments/week8/euna/docs/crg_v3_final_evaluation_report.md)

## 4. 입력 근거 보완 재검증

판단 유보였던 E2, E3 finding 12건에 입력 근거를 단계별로 추가

| 조건 | 런타임 그래프 | consumer map | process binding | TP | 판단 유보 | Recall |
|---|---|---|---|---|---|---|
| R0 | 없음 | 없음 | 없음 | 0 | 12 | 0% |
| R1 | 있음 | 없음 | 없음 | 0 | 12 | 0% |
| R2 | 없음 | 있음 | 없음 | 0 | 12 | 0% |
| R3 | 있음 | 있음 | 없음 | 12 | 0 | 100% |
| R4 | 있음 | 있음 | 있음 | 12 | 0 | 100% |

| 평가 | 실행 | finding | Recall | F1 | Decision Coverage |
|---|---|---|---|---|---|
| A 기존 평가 | 33 | 42 | 60% | 75% | 66.7% |
| B 재검증 (R4) | 6 | 12 | 100% | 100% | 100% |
| C 보완 통합 | 33 | 42 | 100% | 100% | 100% |

| 항목 | 결과 |
|---|---|
| 판정 복원 조건 | 런타임 그래프와 consumer map이 둘 다 있어야 함 |
| process binding 효과 | 판정은 그대로이고 일부 관계의 근거 수준이 POSSIBLE에서 CONFIRMED로 올라감 |
| 해석 | 기존 평가 Recall 60%는 그대로 유지하며 100%는 입력 보완에 따른 판정 복원으로 봄 (알고리즘 변경 없음, CRG v2와 결과 동일) |

출처: [`experiments/week8/euna/e2_e3_revalidation/docs/final_revalidation_report.md`](../experiments/week8/euna/e2_e3_revalidation/docs/final_revalidation_report.md) 12장

## 5. 근거 감사

| 항목 | 결과 |
|---|---|
| 근거 위치(locator) 해석 | 6324/6324 |
| 원본 파일 해시 일치 | 6324/6324 |
| 그래프와 경로 근거 일관성 | 312/312 |

출처: 같은 보고서 11장

## 6. 외부 도구 대조

| 항목 | 결과 |
|---|---|
| APT 메타데이터 일치 (범위 정렬 후) | 56/56 |
| dpkg 통제 조건 | 4/4 |
| ROS 2 CLI와 수집기 관계 일치 | 6/6 |
| CRG 런타임 엣지 | 7/7 |

독립적인 탐지 정확도 벤치마크가 아니라 구성 요소별 보완 검증 자료임

출처: [`experiments/week8/euna/external_comparison/`](../experiments/week8/euna/external_comparison/)

## 7. 기존 SBOM 도구 비교

Nav2 워크스페이스 (`src`, `build`, `install`), ROS 패키지 40개 기준

| 도구 | ROS 패키지 식별 | 비고 |
|---|---|---|
| Syft 1.42.4 | 0/40 | 빌드 산출물에서 5개를 pip 패키지로 검출 |
| Trivy 0.69.3 | 0/40 | 검출 컴포넌트 없음 |
| SWUBOM | 40/40 | |

출처: [`experiments/tool_comparison/`](../experiments/tool_comparison/)

## 8. 여러 워크스페이스 적용

| 워크스페이스 | 패키지 | 진단 | NIS-SBOM 기본항목 충족 | 그래프 노드 / 엣지 |
|---|---|---|---|---|
| Nav2 Navigation Stack | 40 | 6 | 99.1% | 478 / 2525 |
| ros2_control Demos | 18 | 2 | 99.4% | 250 / 1412 |
| SMART DiffBot | 15 | 6 | 99.6% | 215 / 598 |
| TurtleBot4 | 15 | 7 | 97.5% | 209 / 531 |
| TortoiseBot | 10 | 2 | 99.5% | 96 / 177 |
| Linorobot2 | 6 | 3 | 98.2% | 91 / 168 |
| PiCar-B | 2 | 3 | 100% | 25 / 38 |

출처: [`dashboard/public/data/workspaces.json`](../dashboard/public/data/workspaces.json)

## 9. LLM 설명

| 항목 | 결과 |
|---|---|
| 모델 | qwen3.5:4b, temperature 0 |
| 후처리 검증 통과 | 5/6 실행 (1건 실패 기록) |
| 근거 연결 (통과한 실행 기준) | 최상위 경로 35/35, 대안 경로 20/20 |
| 표시 방식 | 대시보드에서 LLM 생성 문장으로 구분해 표시 |

출처: [`docs/week8_seyeon_prep/llm_r4/`](../docs/week8_seyeon_prep/llm_r4/)
