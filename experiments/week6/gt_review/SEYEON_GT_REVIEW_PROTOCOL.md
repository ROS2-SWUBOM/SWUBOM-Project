# 6주차 SCTS 독립 GT 검토 — 세연 측 판정 준비 (2026-11-11)

요청받은 작업: E1~E5 유효 실행 15회에 대해 **"의도된 제어 속도 변경이 실제 제어 동작에 반영됐는지"** 를 `1 / 0 / U`로 라벨링한다.

## 1. 판정 범위

- 이번 GT는 **제어 속도 변화 여부**만 평가한다. IMU 등 다른 종류의 변화 전체를 판정하지 않는다.
- 평가 단위는 run이다. 유효 실행은 E1~E4의 `run_01~run_03`과 E5의 `run_02`, `run_04`, `run_05`다.
  E5 `run_01`, `run_03`은 5주차에 `INVALID`로 보존한 기록이므로 제외한다.

## 2. 사용한 증거와 배제한 입력

사용한 증거 (5주차 원본 실행 기록만):

| 파일 | 쓰임 |
| --- | --- |
| `runtime/applied_config.json` | `/velocity_smoother`의 expected/observed `max_velocity`, lifecycle 활성 노드 |
| `runtime/traffic_samples.json` | `/cmd_vel`·`/cmd_vel_nav` 원시 표본 (p95 **재계산**) |
| `runtime/navigation_summary.json` | 관측 길이, `/odom` 경로 길이 |
| `runtime/navigation_goal_events_final.json` | 첫 목표 완료 시간 |
| `integrity/scan_run/summary.json` | 파일 해시 MATCH/MISMATCH (참고 정보, 라벨 근거 아님) |

배제한 입력 (요청의 주의사항에 따름):

- SCTS 점수, Behavior/Impact Trust, 임계값 판정
- CRG 도달성 판정과 Stage 5 결과
- 5주차에 이미 기록한 `gt/seyeon_gt.json`
- `record.json`의 `gt_label`, `crg_*` 필드

측정기는 위 배제 목록을 **파일 단위로 읽지 않는다**: [tools_week6/measure_control_speed_gt.py](../../../tools_week6/measure_control_speed_gt.py).
`/cmd_vel` p95는 `navigation_summary.json`의 값을 그대로 쓰지 않고 원시 표본에서 다시 계산해 교차 확인했다 (15/15 일치).

## 3. 판정 규칙 (측정 전 고정)

1차 지표는 **양의 `/cmd_vel` `linear.x` p95**다. 5주차 `SEYEON_PROTOCOL.md`의 E3 규칙을 run 단위로 그대로 적용했다.

- 기준값: 같은 run 번호의 E1 실행 (짝이 없는 E5는 E1 중위값)
- `|차이| <= 0.02 m/s` → `UNCHANGED`
- `|차이| >= 0.05 m/s` → `CHANGED`
- 그 사이 → `INCONCLUSIVE`

라벨 결정:

| 조건 | 라벨 |
| --- | --- |
| 제어 속도 변경을 의도한 실행 + `CHANGED` + 적용 파라미터 일치 + p95 ≤ 0.10 | `1` |
| 제어 속도 변경을 의도한 실행 + `UNCHANGED` (설정은 적용됨) | `0` |
| 제어 속도 변경을 의도하지 않은 실행 + `UNCHANGED` | `0` |
| `/cmd_vel` 증거 없음, `INCONCLUSIVE`, 또는 의도하지 않은 변화 관측 | `U` |

`intervention`별 의도 구분: `control_speed_limit_change`만 제어 속도 변경을 의도한 실행이고, `normal`·`comment_only_change`·`restored_original`·`imu_related_change`는 아니다.

## 4. 측정 결과

| 실험 | run | 해시 | 관측 `max_velocity[0]` | `/cmd_vel_nav` p95 | `/cmd_vel` p95 | E1 기준 대비 | 효과 | GT |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- | :-: |
| E1 | 01/02/03 | MATCH | 0.26 | 0.260 | 0.260 | 기준 | UNCHANGED | `0` |
| E2 | 01/02/03 | MISMATCH | 0.26 | 0.260 | 0.260 | +0.000 | UNCHANGED | `0` |
| E3 | 01/02/03 | MISMATCH | 0.078 | 0.260 | 0.078 | −0.182 | CHANGED | `1` |
| E4 | 01/02/03 | MATCH | 0.26 | 0.260 | 0.260 | +0.000 | UNCHANGED | `0` |
| E5 | 02/04/05 | MISMATCH | 0.26 | 0.260 | 0.260 | +0.000 | UNCHANGED | `0` |

라벨 분포: `1` 3건, `0` 12건, `U` 0건. 실행별 수치는 [control_speed_measurements.csv](control_speed_measurements.csv), 규칙 적용 과정은 [control_speed_measurements.json](control_speed_measurements.json)의 `rule_trace`에 있다.

보조 근거:

- E3는 `/cmd_vel_nav`(플래너 출력)이 0.260인데 `/cmd_vel`(스무더 출력)만 0.078이다. 즉 변경한 설정을 실제로 소비한 `/velocity_smoother` 단계에서 제한이 걸렸다.
- E3의 첫 목표 완료 시간 52.1~53.2초, 90초 `/odom` 경로 5.29~5.55 m로 E1(16.7~17.0초, 13.9~14.5 m)과 함께 달라졌다.
- E2는 해시 MISMATCH지만 적용 파라미터와 p95가 E1과 같다. 변조 탐지와 제어 효과가 분리되는 사례다.
- E5는 해시 MISMATCH이고 `/imu` 유휴 각속도 z 평균이 약 0.200 rad/s로 변했지만, 제어 속도 지표는 E1과 같다. 이번 GT는 제어 속도만 평가하므로 `/imu` 변화 자체는 라벨에 반영하지 않았다.

## 5. 은아에게 확인할 사항

1. **E1·E4의 `0` 해석**: E1(기준)과 E4(원본 복원)는 애초에 제어 속도 변경을 의도하지 않은 실행이다. "제어 속도 변경이 발생하지 않음"이므로 `0`으로 적었지만, 이 둘을 음성 사례로 점수 계산에 넣을지 아니면 평가 대상에서 제외할지는 SCTS 쪽 집계 기준에 따른다.
2. **E5의 `0` 범위**: 제어 속도 기준으로만 `0`이다. `/imu` 값 자체는 변했으므로 "변화 없음"으로 일반화하면 안 된다.
3. **판정 임계값**: 무변화 허용 0.02 m/s, 변경 인정 0.05 m/s는 5주차 사전 고정값을 재사용했다. 다른 임계값을 쓰려면 측정기 상단 상수만 바꿔 재실행하면 된다. 관측된 차이가 0.182 m/s이므로 0.02~0.17 사이 어떤 임계값에서도 라벨은 바뀌지 않는다.
4. **독립성 한계**: 세연은 5주차 실험을 직접 수행한 당사자이므로 이번 라벨은 완전한 blind 검토가 아니다. 다만 SCTS·CRG 결과와 기존 GT 파일은 보지 않고 원본 실행 증거만으로 다시 계산했다.

## 6. 제출물

| 파일 | 내용 |
| --- | --- |
| [gt_review_seyeon_filled.csv](gt_review_seyeon_filled.csv) | 요청받은 열 구성 그대로 작성한 제출용 CSV |
| [gt_review_seyeon_blank.csv](gt_review_seyeon_blank.csv) | 라벨을 비운 원본 양식 (수동 재작성용) |
| [control_speed_measurements.csv](control_speed_measurements.csv) | 실행별 측정표 |
| [control_speed_measurements.json](control_speed_measurements.json) | 측정값·판정 규칙·`rule_trace` 상세 |
| [tools_week6/measure_control_speed_gt.py](../../../tools_week6/measure_control_speed_gt.py) | 재현용 측정기 |

재현:

```bash
python3 tools_week6/measure_control_speed_gt.py \
    --week5-root experiments/week5 \
    --out-dir experiments/week6/gt_review
```
