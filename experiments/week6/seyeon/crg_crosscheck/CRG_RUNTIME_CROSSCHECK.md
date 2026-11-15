# CRG 구조적 도달성과 실제 제어 변화의 교차 검토 — 세연 (2026-11-15)

6주차 세연 항목 **S4 "CRG 도달성 결과와 실제 런타임 관측 결과 교차 검토"** 와
**S5 "E2·E3·E5의 구조적 도달성과 제어 변화 차이 정리"** 의 결과다.

## 1. 두 축을 따로 읽었다

| 축 | 출처 | 지표 |
| --- | --- | --- |
| 구조적 도달성 (최종) | [euna/crg_findings_18.csv](../../euna/crg_findings_18.csv) — `crg-v2-week5` | `impact_status` |
| 구조적 도달성 (참조) | `experiments/week5/validation/euna/E*/run_*/stage5_result.json` | 경로·`impact_score`·과거 판정 |
| 실제 제어 변화 | `experiments/week6/seyeon/runtime_stats/runtime_stats.json` | 양의 `/cmd_vel` `linear.x` p95 |

`crg-v2-week5` 판정이 최종이다. 커밋된 과거 Stage 5 결과는 경로 근거와 `impact_score`를
가져오는 데 쓰고, 과거 판정은 `committed_impact_status` 열에 함께 남겼다.
두 버전이 다른 곳은 E5 `run_02` 2건뿐이다 (§5).

제어 변화 판정은 5주차에 고정한 기준을 그대로 썼다. 기준값은 같은 run 번호의 E1이고,
차이 절댓값이 0.02 m/s 이하면 `UNCHANGED`, 0.05 m/s 이상이면 `CHANGED`다.

런타임 지표는 `navigation_summary.json`의 저장값을 복사하지 않고 `traffic_samples.json`,
`odometry_samples.json`, `navigation_goal_events_final.json` 원시 표본에서 다시 계산했으며,
저장된 요약값과 **60/60 일치**를 확인했다.

## 2. run 단위 교차 결과 (15회)

| 실험 | run | CRG finding | 구조적 도달성 | `/cmd_vel_nav` p95 | `/cmd_vel` p95 | 제어 변화 | 사전 기대 일치 |
| --- | --- | ---: | --- | ---: | ---: | --- | :-: |
| E1 | 01·02·03 | 0 | `NO_FINDING` | 0.260 | 0.260 | UNCHANGED | ○ |
| E2 | 01·02·03 | 2 each | `REACHABLE` | 0.260 | 0.260 | UNCHANGED | ○ |
| E3 | 01·02·03 | 2 each | `REACHABLE` | 0.260 | **0.078** | CHANGED | ○ |
| E4 | 01·02·03 | 0 | `NO_FINDING` | 0.260 | 0.260 | UNCHANGED | ○ |
| E5 | 02·04·05 | 2 each | `VERIFIED_NOT_REACHABLE` | 0.260 | 0.260 | UNCHANGED | ○ |

**15/15 run이 사전 기대 조합과 일치한다.**

## 3. finding 단위 4분면 분포 (18개)

| 조합 | 개수 | 해당 |
| --- | ---: | --- |
| `REACHABLE` + `CHANGED` | 6 | E3 |
| `REACHABLE` + `UNCHANGED` | 6 | **E2 ← 핵심 한계 사례** |
| `VERIFIED_NOT_REACHABLE` + `UNCHANGED` | 6 | E5 |
| `GRAPH_EVIDENCE_MISSING` | 0 | 없음 |
| `NOT_REACHABLE` + `CHANGED` | 0 | 없음 |

`NOT_REACHABLE` + `CHANGED`가 0건이라는 점이 중요하다. 비도달로 판정한 변경에서
제어 속도 변화가 관측된 사례는 없었다. 다만 이는 5개 조건·조건당 3회의 탐색 실험 범위이며,
CRG 비도달 판정의 일반적 정확도를 입증하는 표본 크기는 아니다.

## 4. E2·E3·E5의 차이 (S5)

| | 파일 무결성 | Stage 4 | CRG 도달성 | `/cmd_vel_nav` p95 | `/cmd_vel` p95 | 첫 목표 완료 | 90초 odom | 제어 변화 | 최종 GT | 기존 SCTS |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- | :-: | ---: |
| E2 | MISMATCH | 2 finding | REACHABLE | 0.260 | 0.260 | 16.82 s | 14.17 m | 없음 | 0 | 0.03176 |
| E3 | MISMATCH | 2 finding | REACHABLE | 0.260 | **0.078** | **52.66 s** | **5.45 m** | 있음 | 1 | 0.03176 |
| E5 | MISMATCH | 2 finding | NOT REACHABLE | 0.260 | 0.260 | 16.73 s | 13.76 m | 없음 | 0 | 0.608 |

세 조건 모두 파일 무결성은 깨졌고 Stage 4 finding도 2개씩 나왔다. 그런데 결과는 셋 다 다르다.

**E2와 E3의 차이 — 구조는 같고 결과만 다르다.**
두 조건은 같은 파일(`nav2_params.yaml`)을 바꿨고, CRG 경로도 완전히 동일하다.

```
finding → file:nav2_params.yaml → node:/velocity_smoother → topic:/cmd_vel
          (finding_affects_file)   (configuration_consumed_by_node)  (node_publishes_topic)
```

그래서 `impact_score`도 같고(0.722 / 0.9604), 기존 SCTS도 똑같이 0.03176이다.
그러나 실제 제어 출력은 E3에서만 바뀌었다. 바뀐 내용이 주석인지 실제 파라미터 값인지를
구조적 도달성이 구분하지 못하기 때문이다.

이 차이를 실행 증거로 직접 보여주는 지표가 **`/cmd_vel_nav`와 `/cmd_vel`의 분리**다.
E3에서 플래너 출력 `/cmd_vel_nav`는 0.260 m/s인데, 변경된 설정을 실제로 소비한
`/velocity_smoother`를 통과한 `/cmd_vel`은 0.078 m/s다. 변경이 적용된 지점이 어디인지
런타임에서 특정된다. E2에서는 두 토픽이 모두 0.260 m/s로 같다.

부수 지표도 함께 움직였다. E3의 첫 목표 완료 시간은 52.66 ± 0.53초로 E1의 16.77 ± 0.16초보다
3배 이상 길고, 90초 관측 중 이동 거리는 5.45 m로 E1의 14.30 m보다 짧다.
90초 고정 관측에서 완료된 목표 수도 E3는 1개, E1·E2·E4는 3~4개다.

**E5의 차이 — 변경은 실재하지만 제어 경로에 닿지 않는다.**
E5는 `waffle.model`의 IMU z축 각속도 잡음 평균만 `0.0 → 0.2`로 바꿨다.
`/imu`의 유휴 각속도 평균은 세 실행에서 각각 약 0.200 rad/s로 **실제로 변했다**.
그런데 실행 당시 `/imu` 구독자는 0명이었고 제어 속도 p95는 E1과 같았다.
기존 SCTS가 0.608로 E2·E3(0.03176)보다 높게 나오는 것은 Impact Trust가 1.0이기 때문이며,
"변경이 더 안전하다"는 뜻이 아니라 **제어 경로 도달성이 낮다**는 뜻이다.

## 5. 불일치 1건 — E5 run_02 (해소됨)

**2026-11-15 은아가 `crg_findings_18.csv`를 전달해 해소됐다.** 아래는 경위 기록이다.

커밋된 Stage 5 결과에서 E5 run_02만 `graph_evidence_missing`이었다. 반면 재희의 6주차 보고와
은아의 [e5_scts_provenance_check.csv](../../euna/paper_results/e5_scts_provenance_check.csv)는
run_02도 `verified_not_reachable` / `scoped_complete` / SCTS 0.608 `complete`로 기록했다.

원인을 확인했다. **같은 run에 대해 CRG 입력이 두 가지 있다.**

| 입력 | E5 run_02 | E5 run_04 | E5 run_05 |
| --- | --- | --- | --- |
| partial 그래프 | `graph_evidence_missing` | `graph_evidence_missing` (`stage5_partial.json`) | — |
| scoped_complete 그래프 | 이 저장소에 없음 | `verified_not_reachable` | `verified_not_reachable` |

run_04는 두 결과가 **같은 디렉터리에 둘 다** 들어 있어 이 메커니즘이 확인된다.
run_02는 `runtime/imu_graph.json`이 없어서(실행 당시 `ros2 topic info` 실패로 구조화 기록이 빠졌다)
partial 결과만 커밋됐다.

은아 CSV가 가리키는 `experiments/week6/week5_crg_v2_week5/02_full_results/...`는
이 저장소에 존재하지 않는다(git 이력에도 없음). 재희의 handoff tar.gz가 커밋되지 않았기 때문이다.

### run_02의 `scoped_complete` 주장은 원본 증거로 뒷받침된다

결과 파일을 고치지 않고, run_02의 범위 주장 세 가지를 실행 당시 저장한 `ros2` CLI 원문으로
직접 확인했다. 검증기는 [tools_week6/verify_e5_scope_assertions.py](../../../../tools_week6/verify_e5_scope_assertions.py),
결과는 [e5_scope_assertion_verification.json](e5_scope_assertion_verification.json)이다.

| 주장 | run_02 근거 | 결과 |
| --- | --- | --- |
| `/turtlebot3_imu` 가 `/imu` 발행 | `runtime/turtlebot3_imu_node_info.txt` Publishers | OK |
| `/imu` 구독자 수 0 | `runtime/imu_topic_info.txt` `Subscription count: 0` | OK |
| `/turtlebot3_diff_drive` 가 `/cmd_vel` 구독 | `runtime/turtlebot3_diff_drive_node_info.txt` Subscribers | OK |

run_04·run_05는 `runtime/imu_graph.json`으로 같은 세 주장이 OK다. 즉 **E5 세 실행 모두**
지정된 관측 범위에서 `scoped_complete` 조건을 만족한다.

이는 지정 범위에 대한 확인이며 시스템 전체 그래프의 완전성 증명이 아니다.

### 해소 결과

은아가 [crg_findings_18.csv](../../euna/crg_findings_18.csv)를 전달했다.
`crg_version` 열이 `crg-v2-week5`이고 E5 `run_02`가 `verified_not_reachable`이다.
세연 교차검토의 18개 finding과 대조한 결과:

| 대조 항목 | 결과 |
| --- | --- |
| `impact_status` 일치 | **16/18** — 다른 2건은 E5 run_02 (과거 partial 입력) |
| `impact_score` 일치 | **18/18** |

따라서 최종 판정은 `crg-v2-week5` 기준으로 확정했고, E5는 **6/6 `verified_not_reachable`** 이다.
커밋된 과거 결과는 소급 수정하지 않고 `committed_impact_status` 열에 남겼다.

### 남은 요청 — 재희

`crg-v2-week5` **전체 결과 39개 파일**은 아직 저장소에 없다. 지금 있는 것은 은아가 뽑은
finding 요약 CSV 1개뿐이다. 다음 경로 참조가 여전히 깨져 있다.

- 은아 `e5_scts_provenance_check.csv` → `experiments/week6/week5_crg_v2_week5/02_full_results/...`
- 민서 `llm_inputs/*.json` `provenance` → `experiments/week5/_handoff/jaehee/02_full_results/...`

E5 `run_02`의 `scoped_complete` 그래프 파일이 저장소에 없어 **재실행 재현이 아직 불가능하다.**
판정 근거는 세연이 원본 `ros2` CLI 증거로 독립 확인했으므로(3/3 OK) 결과 신뢰에는 문제가 없다.

## 6. 산출물

| 파일 | 내용 |
| --- | --- |
| [crg_runtime_crosscheck.csv](crg_runtime_crosscheck.csv) | run 15줄 교차 결과 |
| [crg_finding_crosscheck.csv](crg_finding_crosscheck.csv) | finding 18줄, 경로·4분면 포함 |
| [crg_runtime_crosscheck.json](crg_runtime_crosscheck.json) | 전체 수치, 기대 불일치, Stage 5 결과 SHA-256 |
| [e5_scope_assertion_verification.json](e5_scope_assertion_verification.json) | E5 범위 주장 검증 |
| [tools_week6/crosscheck_crg_runtime.py](../../../../tools_week6/crosscheck_crg_runtime.py) | 교차 검토 재현용 |
| [tools_week6/verify_e5_scope_assertions.py](../../../../tools_week6/verify_e5_scope_assertions.py) | 범위 주장 검증 재현용 |

## 7. 한계

- 제어 변화 지표는 속도 단일 축이다. 지연·누락은 측정 범위 밖이며 7주차 E14 과제다.
- 실제 제어 영향이 관측된 조건은 E3 하나이므로, 구조적 도달성과 제어 영향의 분리를
  일반적으로 입증한 것이 아니라 **분리가 실제로 발생한다는 사례**를 확보한 것이다.
- E2·E3는 같은 과거 Nav2 런타임 그래프를 입력으로 쓴다. run마다 독립 수집한 그래프로
  검증한 것이 아니다.
- 모든 실행은 Nav2·TurtleBot3·Gazebo의 동일 구성이다.
