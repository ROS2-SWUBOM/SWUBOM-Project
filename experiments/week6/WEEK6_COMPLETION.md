# SWUBOM 6주차 완료 판정 — 2026-11-15

6주차 계획의 완료 체크리스트 7항목을 네 사람의 실제 산출물로 판정한다.
작성은 세연이 맡았고, 각 판정의 근거 파일을 모두 저장소 경로로 연결했다.

통합 브랜치: `feature/euna-scts` (세연 week5 → 재희 CRG v2 → 은아 week6 → 민서 통합 머지)

## 1. 체크리스트 판정 — 3 완료 / 4 부분

계획서 문구를 기준으로 엄격하게 판정했다. 분석·문서화는 대부분 끝났으나,
계획서가 명시한 **산출물이나 실행 중 일부가 비어 있는 항목은 완료로 적지 않았다.**

| # | 항목 | 판정 | 근거와 빠진 것 |
| --- | --- | :-: | --- |
| 1 | CRG — 보완 전후 결과와 재실행 증거 범위 확정 | **부분** | 판정은 [crg_findings_18.csv](euna/crg_findings_18.csv)(`crg-v2-week5`)로 확정, E5 불일치 해소. 다만 전체 결과 39개 파일이 저장소에 없어 **재실행 재현 불가** (§3) |
| 2 | SCTS — 기존·개선 후보 비교 및 민감도 분석 | **부분** | 가중치 99행·임계값 민감도·대안 산식 4종 비교 완료. 계획서의 개선 후보 $w_BB+w_II+w_RR$는 **미구현** |
| 3 | GT — 세연·재희 독립 라벨 검토 및 평가 기준 정리 | **완료** | 15/15 일치, Cohen's κ 1.000. [GT 프로토콜](gt_review/SEYEON_GT_REVIEW_PROTOCOL.md) |
| 4 | GNN — 입력 그래프 샘플·특징·라벨·데이터 분할안 | **완료** | [gnn_poc/data/](../../gnn_poc/data/) 15개 커밋, 라벨 내장, 노드 1,035·엣지 1,746·finding 18 |
| 5 | LLM — 입출력 JSON 스키마 확정 및 최소 연결 테스트 | **부분** | 스키마·입력 15·프롬프트 15·검증기 완료. **연결 테스트는 세연 PC에서 PASS**([기록](seyeon/llm_connection_test/LLM_CONNECTION_TEST.md)). 단 기준 모델이 아닌 `qwen3:8b`였고 출력 스키마 검증 FAIL |
| 6 | 통합 — E1~E6 통합표와 이중 출력 구조 정리 | **부분** | 이중 출력 구조는 [two_axis_results.csv](euna/results/two_axis_results.csv)로 정리. E1~E5 통합표는 문서 내 표로 존재. **E6는 민서가 "미검증"으로 둠**, `integration_table.csv`도 저장소에 없음 |
| 7 | 의사결정 — GNN Go/No-Go 문서화 | **완료** | §4 |

### 부분 판정 2·5·6번의 내용 (1번은 §3)

**2번 SCTS** — 은아 본인 기록대로 "SCTS 수식 자체를 개선하는 실험은 아직 진행하지 않았다".
런타임 영향 $R$은 계산했으나(E3 0.70, 나머지 0.00) 기존 SCTS에 결합하지 않았다.
비교한 4종(가중합·산술평균·기하평균·최솟값)은 모두 $B$와 $I$만 쓴다.
이는 계획서 "일정 지연 방지 규칙"이 예상한 경로다. 개선 후보가 검증되지 않으면
기존 SCTS를 유지하고 개선 모델은 실험 결과로만 발표하기로 했으므로,
**일정 위험은 아니지만 6주차 완료 항목으로 적을 수는 없다.**

**5번 LLM** — 민서 PC의 메모리 부족(필요 5.3GiB / 가용 4.3GiB)으로 막혀 있던 연결 테스트를
**세연 PC(12.6GiB, 가용 10.7GiB)에서 실행해 PASS**를 받았다. 요청 → 응답 → JSON 파싱 →
민서 검증기까지 전부 동작했다. 남은 것이 두 가지라 부분으로 둔다.

1. **기준 모델이 아니다.** 이 PC에 받아둔 `qwen3:8b`로 돌렸다. `qwen3.5:4b`는 미설치다.
2. **출력 스키마 검증 FAIL.** `limitations`와 `unknowns`가 리스트 대신 문자열로 왔다.
   민서 검증기가 이를 정확히 잡았으므로 **검증기 자체는 정상 작동한다.**

실행 중 `llm_explainer.py`의 문제 3개를 확인했다 (§3 민서에게).
특히 `think: false`가 없으면 메모리를 확보해도 실패한다.

**6번 통합** — E6는 민서 보고서에서 "E6 파이프라인 실행 여부는 별도 실행 로그가
확보되기 전까지 미검증으로 둔다"로 기록돼 있다. Stage 3/4 PASS·Finding 0건은
5주차 공유 폴더 작업 결과이고 실행 로그가 저장소에 없다.
또 GNN 라벨 출처로 쓰인 `integration_table`이 저장소에 없다.

### 3번·4번을 완료로 둔 이유와 남은 후속

- **3번**: 제어 속도 GT 15건의 두 검토자 라벨 비교와 평가 기준 정리가 모두 끝났다.
  다만 재희가 handoff에 적은 "세연 **원본 GT**(5주차 `SAFE_BASELINE`/`TAMPERED_*` 체계)와
  `jaehee_independent_gt.json`의 원자료 대조"는 아직 아무도 하지 않았다.
  재희 GT 파일이 저장소에 없어 지금은 불가능하다. 세연 원본 GT 15건은
  `experiments/week5/E*/run_*/gt/seyeon_gt.json`에 있다.
- **4번**: 계획서 문구가 "데이터 분할**안** 확보"이므로 완료로 둔다. 분할 원칙
  (같은 시나리오의 run을 학습·평가에 섞지 않음)은 재희 정의서에 있다.
  단 실제 PoC에 적용된 분할은 **그래프 실행 단위**여서 원칙과 다르다.
  민서도 이를 일반화 성능 미입증의 원인으로 적었다.

## 2. 세연 담당 7항목 — 7/7 완료

| # | 항목 | 결과 | 산출물 |
| --- | --- | --- | --- |
| S1 | 증거 아카이브 공유 | 유효 실행 15개를 추적 경로로 이동, SHA-256 **15/15 OK** | [week5/_integrated/EVIDENCE_ARCHIVES.md](../week5/_integrated/EVIDENCE_ARCHIVES.md) |
| S2 | 런타임 통계 확정 | 원시 표본 재계산, 저장 요약과 **60/60 일치** | [seyeon/runtime_stats/](seyeon/runtime_stats/) |
| S3 | 은아 R 계산용 데이터 | 기존 산식·컬럼 유지, 은아 CSV와 **45/45 일치** | [seyeon/for_euna/](seyeon/for_euna/) |
| S4 | CRG × 런타임 교차 검토 | finding 18개 4분면 분류, 불일치 1건 원인 규명 | [CRG_RUNTIME_CROSSCHECK.md](seyeon/crg_crosscheck/CRG_RUNTIME_CROSSCHECK.md) |
| S5 | E2·E3·E5 차이 정리 | 구조적 도달성과 제어 영향의 분리 사례 확정 | 같은 문서 §4 |
| S6 | 데모 재현성 확인 | 재실행 `pass`, lifecycle 9/9, 봉인 SHA 3개 일치 | [DEMO_REPRODUCIBILITY.md](seyeon/demo_repro/DEMO_REPRODUCIBILITY.md) |
| S7 | 7주차 영상 촬영 구성 | E1/E3/E2 클립 구성, 환경·격리값·증거 목록 확정 | [WEEK7_VIDEO_PLAN.md](seyeon/WEEK7_VIDEO_PLAN.md) |

추가로 민서의 LLM 입력에서 비어 있던 런타임 축을 채울 블록을 만들었다 (§3).

### 핵심 결과

| | 무결성 | CRG | `/cmd_vel_nav` p95 | `/cmd_vel` p95 | 첫 목표 | 제어 변화 | GT | 기존 SCTS |
| --- | --- | --- | ---: | ---: | ---: | --- | :-: | ---: |
| E1 | MATCH | finding 없음 | 0.260 | 0.260 | 16.77 s | 없음 | 0 | 1.0\* |
| E2 | MISMATCH | REACHABLE | 0.260 | 0.260 | 16.82 s | 없음 | 0 | 0.03176 |
| E3 | MISMATCH | REACHABLE | 0.260 | **0.078** | **52.66 s** | 있음 | 1 | 0.03176 |
| E4 | MATCH | finding 없음 | 0.260 | 0.260 | 17.11 s | 없음 | 0 | 1.0\* |
| E5 | MISMATCH | NOT REACHABLE | 0.260 | 0.260 | 16.73 s | 없음 | 0 | 0.608 |

\* E1·E4는 `partial/no_findings` 상태이며 Impact Trust가 산출되지 않았다.

finding 단위 4분면 (18개, `crg-v2-week5` 기준): `REACHABLE+CHANGED` 6,
`REACHABLE+UNCHANGED` 6, `VERIFIED_NOT_REACHABLE+UNCHANGED` 6,
`GRAPH_EVIDENCE_MISSING` **0**, `NOT_REACHABLE+CHANGED` **0**.
**15/15 run이 사전 기대 조합과 일치한다.**

E2와 E3는 CRG 경로·`impact_score`·SCTS가 전부 같은데 제어 출력은 E3만 바뀌었다.
이것이 6주차에 확보한 가장 중요한 사례다. 기존 SCTS가 두 조건을 구분하지 못하는 이유는
가중치가 아니라 **입력 지표에 실제 제어 관측이 없기 때문**이다.
은아의 대안 산식 4종에서도 두 조건의 점수는 모두 동일했다.

## 3. 저장소에 없는 산출물 — 요청 사항

### 재희에게

`crg-v2-week5` **전체 결과 39개 파일**이 커밋되지 않았다. 커밋된 것은 엔진 코드와 설정
(`config/week5_artifact_consumers.json`, `week5_artifact_regions.json`,
`ros2_sbom/impact/vd_graph.py` 등)이고, 판정값은 은아가 뽑아 준 요약 CSV 1개뿐이다.

경로 참조가 아직 깨져 있다.

| 참조하는 쪽 | 없는 경로 |
| --- | --- |
| 은아 [e5_scts_provenance_check.csv](euna/paper_results/e5_scts_provenance_check.csv) | `experiments/week6/week5_crg_v2_week5/02_full_results/...` |
| 민서 [llm_inputs/*.json](minseo/llm_inputs/) `provenance` | `experiments/week5/_handoff/jaehee/02_full_results/...` |

E5 `run_02`의 `scoped_complete` 그래프 파일이 없어 **재실행 재현이 불가능하다.**
판정 자체는 세연이 원본 `ros2` CLI 증거로 독립 확인했다(3/3 OK).

### 은아에게

1. **전달받은 CSV 2개는 반영 완료다.** 고맙게 썼음.
   - `crg_findings_18.csv` → 세연 교차검토의 기준 CRG 판정으로 채택.
     세연 결과와 `impact_status` 16/18, `impact_score` 18/18 일치.
     다른 2건은 E5 `run_02`이고, 과거 partial 입력 결과와의 차이로 설명된다.
     이걸로 **E5 6/6 `verified_not_reachable`이 확정**됐다.
   - `scenario_review.csv` → 시나리오 단위 GT·CRG 대조로 확인.
2. 아직 git에 없는 11월 11일 산출물 3개. 논문 핵심 근거이므로 커밋 부탁함.
   - `ground_truth/final_ground_truth.csv`
   - `ground_truth/gt_reviewer_comparison.csv`
   - `paper_results/scts_formula_comparison.csv`
3. [runtime_results/runtime_impact_scores.csv](euna/runtime_results/runtime_impact_scores.csv)의
   `scenario aggregate values are user-reported`, `not_independent_run_measurement` 플래그를
   [seyeon/for_euna/runtime_impact_input.csv](seyeon/for_euna/runtime_impact_input.csv) 기준으로
   갱신 부탁함. 기존 run 단위 값과 45/45 일치하므로 수치 변경은 없고 근거 표기만 바뀐다.
4. `scenario_review.csv`의 E5 비고가 `0.608 (run04/05 only; old CRG)`인데,
   `crg_findings_18.csv` 기준으로는 run_02도 `verified_not_reachable`이다.
   SCTS도 3개 run 모두 0.608 `complete`로 통일할 수 있는지 확인 부탁함.

### 민서에게

**Qwen은 세연 PC에서 돌아간다.** 메모리 12.6GiB / 가용 10.7GiB로 요구치 5.3GiB를 넘고
Ollama 0.24.0이 이미 떠 있다. 세연 PC에서 `llm_explainer.py`를 그대로 실행해
**연결 테스트 PASS**를 받았다 ([기록](seyeon/llm_connection_test/LLM_CONNECTION_TEST.md)).

다만 코드에서 고쳐야 할 것이 3개 있다. 메모리만 확보해도 ①을 고치지 않으면 실패한다.

| # | 문제 | 수정 |
| --- | --- | --- |
| ① | qwen3 계열은 thinking이 `num_predict`를 다 써서 `content`가 비고 `JSONDecodeError` | 요청 본문에 `"think": false` 추가 |
| ② | `num_ctx: 1024`인데 프롬프트가 6KB~39KB → **15개 전부 잘림** | `num_ctx` 상향, 또는 `control_impact`에 그래프 전체 대신 `best_path`·요약 수치만 넣기 |
| ③ | 모델이 `limitations`·`unknowns`를 리스트 대신 문자열로 반환 → 스키마 FAIL | 시스템 프롬프트에 "문자열 배열로 반환" 명시. 검증기를 느슨하게 하지 말 것 |

`qwen3.5:4b`는 세연 PC에도 아직 없어서 `ollama pull`이 필요하다.
8B가 돌아갔으므로 4B는 여유 있게 가능하다.

LLM 입력의 런타임 축도 비어 있다.

[LLM_IO_SPEC.json](minseo/LLM_IO_SPEC.json)은 `control_impact` 안에
`runtime_confirmation`, `runtime_effect`, `evidence`를 정의하는데,
생성된 [llm_inputs/*.json](minseo/llm_inputs/)에는 세 항목이 없다. CRG `graph.json` 덤프만 있어
**런타임 관측 축이 비어 있다.**

명세의 필드명 그대로 run별 블록을 만들어 두었다.

- [seyeon/for_minseo/runtime_block/](seyeon/for_minseo/runtime_block/) — 15개
- [seyeon/for_minseo/runtime_block_index.json](seyeon/for_minseo/runtime_block_index.json)

`build_llm_inputs.py`에서 각 run의 `control_impact`에 병합하면 된다.
`runtime_confirmation` 분포는 `CONFIRMED` 3(E3), `NOT_CONFIRMED` 3(E2),
`CONSISTENT_NOT_REACHABLE` 3(E5), `NOT_APPLICABLE` 6(E1·E4)이다.

`NOT_CONFIRMED`(E2)를 안전으로 서술하지 않도록 블록에 guardrail 문구를 함께 넣었다.

## 4. GNN Go/No-Go 기록 (11/16 결정)

| 항목 | 결과 |
| --- | --- |
| 라벨 보유 finding | 18개 (positive 12 / negative 6) |
| 그래프 | 15개, 노드 1,035, 엣지 1,746 |
| GNN (PyTorch, Edge-aware) | Accuracy 0.5556, Precision 0.4444, Recall 0.6667, **F1 0.5333** |
| MLP baseline | **F1 0.8000** |
| Logistic Regression baseline | F1 0.0000 |
| **성능 주장** | **NO-GO** |
| 탐색용 PoC 유지 | GO |

근거: [GNN_GO_NO_GO.md](minseo/GNN_GO_NO_GO.md),
[GNN_WEEK6_FINAL_ASSESSMENT.md](minseo/GNN_WEEK6_FINAL_ASSESSMENT.md)

**결정:** GNN의 탐지 성능 우위를 주장하지 않는다. 7주차에도 CRG의 기존 경로 탐색을
기준선으로 두고 GNN은 PoC로만 비교한다. 데이터 한계가 명확하다.

- 양성은 E2·E3에서만, 음성은 E5에서만 나온다.
- E2와 E3의 그래프 구조가 동일해 시나리오 일반화를 평가할 수 없다.
- E5를 통째로 평가셋으로 빼면 학습셋에 음성 사례가 없어진다.

따라서 **7주차의 선행 조건은 모델 개선이 아니라 독립 시나리오 확보**다.
세연·재희가 새 제어 영향 사례와 E13 활성·비활성 대조를 먼저 만든다.

## 5. 검증 상태

| 항목 | 결과 |
| --- | --- |
| 회귀 테스트 | `python3 -m pytest -q` → **196 passed** |
| 증거 아카이브 SHA-256 | 15/15 OK |
| 런타임 재계산 ↔ 저장 요약 | 60/60 일치 |
| 세연 R 입력 ↔ 은아 run 단위 CSV | 45/45 일치 |
| 세연 교차검토 ↔ 은아 `crg_findings_18.csv` | `impact_status` 16/18, `impact_score` **18/18** 일치 |
| CRG × 런타임 기대 조합 | **15/15 run 일치** (`crg-v2-week5` 기준) |
| E5 범위 주장 ↔ 원본 ROS 증거 | 3/3 × 3 run OK |
| Gazebo 재현 실행 | `pass`, lifecycle 9/9 |
| LLM 연결 테스트 | **PASS** (세연 PC, `qwen3:8b`, 93.5초) |
| LLM 출력 스키마 검증 | FAIL — `limitations`·`unknowns` 자료형 |

민서 보고의 186 passed와 차이 나는 10개는 재희의
`tests/unit/test_crg_v2_1_week5.py`가 민서 브랜치에 없었기 때문이다. 머지 후 196개가 모두 통과한다.

## 6. 남은 일

부분 판정 4건을 닫기 위해 필요한 일을 담당별로 정리했다.

| 담당 | 항목 | 닫히는 체크리스트 |
| --- | --- | :-: |
| 재희 | `crg-v2-week5` 전체 결과 39개 파일 커밋 (E5 run_02 `scoped_complete` 그래프 포함) | 1 |
| 재희 | `jaehee_independent_gt.json` 커밋 → 세연 원본 GT와 원자료 대조 | 3 후속 |
| 은아 | `final_ground_truth.csv`, `gt_reviewer_comparison.csv`, `scts_formula_comparison.csv` 커밋 | 3 |
| 은아 | 런타임 근거 플래그 갱신 (수치 변경 없음) | — |
| 은아 | E5 `run_02` SCTS를 `crg_findings_18.csv` 기준으로 통일 가능한지 확인 | — |
| 은아 | $R$을 결합한 개선 산식 구현·비교, 또는 "7주차 과제"로 명시적 이관 | 2 |
| 민서 | `llm_explainer.py` 3개 수정 (`think:false`, `num_ctx`, 출력 배열 지시) | 5 |
| 민서 | LLM 입력에 세연 런타임 블록 병합 | 5 |
| 민서 | E6 실행 로그 커밋 또는 "미검증" 상태 확정, `integration_table.csv` 커밋 | 6 |
| 세연 | `ollama pull qwen3.5:4b` 후 기준 모델로 15개 프롬프트 추론 | 5 |
| 세연 | 7주차 새 제어 영향 사례·E13 실행, 비교 영상 촬영 | 7주차 |
| 공통 | 7주차 추가 실험 명세를 실행 **전에** 고정 | 7주차 |

Qwen 추론은 **세연 PC에서 맡는다.** 민서 PC는 메모리가 부족하고 세연 PC는 충분하다.
단 민서가 코드 3개를 먼저 고쳐야 기준 모델 추론이 의미 있다.

2번은 계획서의 지연 방지 규칙에 따라 **개선 산식을 최종 시스템의 필수 의존성으로 만들지 않는다.**
7주차로 이관하더라도 일정 위험은 없다. 다만 이관 결정을 문서에 남겨야 한다.

## 7. 범위와 한계

### 실험 설계의 한계

- E1~E5는 5개 조건·조건당 3회의 **탐색 실험**이다. 실제 제어 영향이 관측된 조건은 E3 하나이므로,
  구조적 도달성과 제어 영향의 분리를 일반적으로 입증한 것이 아니라 **분리가 발생하는 사례**를 확보한 것이다.
- 모든 실행이 Nav2·TurtleBot3·Gazebo의 동일 구성이다. 다른 주행 과제나 로봇 구성에서는 확인하지 않았다.
- E2·E3는 같은 과거 Nav2 런타임 그래프를 CRG 입력으로 쓴다. run마다 독립 수집한 그래프가 아니다.
- 제어 변화 지표는 **속도 단일 축**이다. 지연·누락은 측정하지 않았고 7주차 E14 과제다.
- E3의 제어 변화는 설정 값을 직접 바꾼 통제 조건의 결과다. 실제 공격자가 이 경로로
  침해에 성공했다는 뜻이 아니다. 구조적 `REACHABLE`도 공격 성공을 뜻하지 않는다.

### 측정·판정의 한계

- GT 일치율 100%와 κ 1.000은 같은 런타임 증거에 대한 두 검토자의 **판정 일관성**이며
  SCTS 탐지 정확도가 아니다. 세연은 실험 수행 당사자여서 완전한 블라인드 검토가 아니다.
- 임계값별 F1은 5개 조건에서 속도 지표를 살펴본 **탐색 결과**다. 성능 지표로 제시하지 않는다.
- `CHANGED` 판정 임계값 0.05 m/s와 `UNCHANGED` 허용 0.02 m/s는 5주차 사전 고정값이다.
  관측된 차이가 0.182 m/s라 임계값 선택에 둔감하지만, 작은 변화의 구분 가능성은 확인하지 않았다(7주차 E7).
- E5의 `scoped_complete`는 지정한 관측 범위에 대한 확인이며 **시스템 전체 그래프의 완전성 증명이 아니다.**
- E1·E4의 SCTS 1.0은 `partial/no_findings` 상태의 값이며 "가장 신뢰할 수 있음"을 뜻하지 않는다.
- E5의 SCTS 0.608이 E2·E3의 0.03176보다 높은 것은 Impact Trust가 1.0이기 때문이며,
  **변경이 더 안전하다는 뜻이 아니라 제어 경로 도달성이 낮다는 뜻이다.**

### 모델·파이프라인의 한계

- SCTS 개선 산식($R$ 결합)은 구현·검증하지 않았다. 기하평균을 포함한 대안 4종에서도
  E2와 E3의 점수는 동일하므로, **가중치나 집계 방식 변경만으로는 이 한계를 해결할 수 없다.**
- GNN은 탐색적 PoC다. F1 0.5333이 MLP 0.8000보다 낮고, 적용된 데이터 분할이
  시나리오 단위가 아니어서 일반화 성능을 입증하지 못한다.
- LLM은 스키마·입력·프롬프트까지만 확보했다. **실제 모델 추론과 응답 검증은 수행하지 않았다.**
  출력 검증기 PASS는 샘플 JSON 검증이다.
- E6 XZ Utils는 메타데이터 기반 분석이며 백도어 탐지 성공이 아니다.
  파이프라인 실행 로그가 저장소에 없어 **민서 보고서에서도 "미검증"으로 기록돼 있다.**
- `modified_known_package`, `hash_mismatch`라는 finding 이름과 심각도는 Stage 4 규칙의 출력이다.
  주석 변경이나 통제 실험을 악성 침해로 판정한 Ground Truth가 아니다.
