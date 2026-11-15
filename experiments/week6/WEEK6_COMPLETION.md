# SWUBOM 6주차 완료 판정 — 2026-11-15

6주차 계획의 완료 체크리스트 7항목을 네 사람의 실제 산출물로 판정한다.
작성은 세연이 맡았고, 각 판정의 근거 파일을 모두 저장소 경로로 연결했다.

통합 브랜치: `feature/euna-scts` (세연 week5 → 재희 CRG v2 → 은아 week6 → 민서 통합 머지)

## 1. 체크리스트 판정 — 6/7 완료

| # | 항목 | 판정 | 근거 |
| --- | --- | :-: | --- |
| 1 | CRG — 보완 전후 결과와 재실행 증거 범위 확정 | **부분** | 판정 18개 finding은 확정. 다만 `crg-v2-week5` 전체 결과가 저장소에 없음 (§3) |
| 2 | SCTS — 기존·개선 후보 비교 및 민감도 분석 | **완료** | [euna/results/](euna/results/), [euna/threshold_results/](euna/threshold_results/), 대안 산식 4종 비교 |
| 3 | GT — 세연·재희 독립 라벨 검토 및 평가 기준 정리 | **완료** | 15/15 일치, Cohen's κ 1.000. [seyeon GT 프로토콜](gt_review/SEYEON_GT_REVIEW_PROTOCOL.md) |
| 4 | GNN — 입력 그래프 샘플·특징·라벨·데이터 분할안 | **완료** | 그래프 15개, 노드 1,035, 엣지 1,746, finding 18 (positive 12 / negative 6) |
| 5 | LLM — 입출력 JSON 스키마 확정 및 최소 연결 테스트 | **완료** | [LLM_IO_SPEC.json](minseo/LLM_IO_SPEC.json), 입력 15개, 프롬프트 15개, 출력 검증기 PASS |
| 6 | 통합 — E1~E6 통합표와 이중 출력 구조 정리 | **완료** | [WEEK6_EVIDENCE_RECONCILIATION.md](minseo/WEEK6_EVIDENCE_RECONCILIATION.md), 공급망 위험 / 제어 영향 분리 |
| 7 | 의사결정 — GNN Go/No-Go 문서화 | **완료** | §4 |

실제 LLM 추론(Qwen 3.5 4B)은 메모리 부족으로 미수행이다. 체크리스트 5번은
"스키마 확정 + 최소 연결 테스트"를 범위로 하므로 완료로 판정하되, 추론 미수행을 함께 기록한다.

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

finding 단위 4분면 (18개): `REACHABLE+CHANGED` 6, `REACHABLE+UNCHANGED` 6,
`VERIFIED_NOT_REACHABLE+UNCHANGED` 4, `GRAPH_EVIDENCE_MISSING+UNCHANGED` 2,
`NOT_REACHABLE+CHANGED` **0**.

E2와 E3는 CRG 경로·`impact_score`·SCTS가 전부 같은데 제어 출력은 E3만 바뀌었다.
이것이 6주차에 확보한 가장 중요한 사례다. 기존 SCTS가 두 조건을 구분하지 못하는 이유는
가중치가 아니라 **입력 지표에 실제 제어 관측이 없기 때문**이다.
은아의 대안 산식 4종에서도 두 조건의 점수는 모두 동일했다.

## 3. 저장소에 없는 산출물 — 요청 사항

### 재희에게

`crg-v2-week5` 전체 결과가 커밋되지 않았다. 커밋된 것은 엔진 코드와 설정
(`config/week5_artifact_consumers.json`, `week5_artifact_regions.json`,
`ros2_sbom/impact/vd_graph.py` 등)뿐이다.

지금 저장소에 없으면서 다른 사람의 산출물이 경로로 참조하는 것:

| 참조하는 쪽 | 없는 경로 |
| --- | --- |
| 은아 [e5_scts_provenance_check.csv](euna/paper_results/e5_scts_provenance_check.csv) | `experiments/week6/week5_crg_v2_week5/02_full_results/...` |
| 민서 [llm_inputs/*.json](minseo/llm_inputs/) `provenance` | `experiments/week5/_handoff/jaehee/02_full_results/...` |

그 결과 E5 run_02의 판정이 자료마다 다르다.

| 자료 | E5 run_02 판정 |
| --- | --- |
| 커밋된 [validation/euna/E5/run_02](../week5/validation/euna/E5/run_02/stage5_result.json) | `graph_evidence_missing` (partial 그래프 입력) |
| 은아 provenance CSV | `verified_not_reachable` / `scoped_complete` |
| 민서 LLM 입력 | `verified_not_reachable` |

세연이 run_02의 `scoped_complete` 주장 3개를 실행 당시 `ros2` CLI 원문으로 직접 확인했고
**3/3 OK**다 ([검증 결과](seyeon/crg_crosscheck/e5_scope_assertion_verification.json)).
즉 `verified_not_reachable`이 맞고, 커밋본은 입력이 다른 과거 결과다.
**전체 결과를 커밋해 경로 참조를 맞춰 주셈.**

### 은아에게

1. 11월 11일 산출물 4개 중 3개가 git에 없다. 논문 핵심 근거이므로 커밋 부탁함.
   - `ground_truth/final_ground_truth.csv`
   - `ground_truth/gt_reviewer_comparison.csv`
   - `paper_results/scts_formula_comparison.csv`
   - (`e5_scts_provenance_check.csv`는 커밋돼 있음)
2. [runtime_results/runtime_impact_scores.csv](euna/runtime_results/runtime_impact_scores.csv)의
   `scenario aggregate values are user-reported`, `not_independent_run_measurement` 플래그를
   [seyeon/for_euna/runtime_impact_input.csv](seyeon/for_euna/runtime_impact_input.csv) 기준으로
   갱신 부탁함. 기존 run 단위 값과 45/45 일치하므로 수치 변경은 없고 근거 표기만 바뀐다.

### 민서에게

[LLM_IO_SPEC.json](minseo/LLM_IO_SPEC.json)은 `control_impact` 안에
`runtime_confirmation`, `runtime_effect`, `evidence`를 정의하는데,
생성된 [llm_inputs/*.json](minseo/llm_inputs/)에는 세 항목이 없다. CRG `graph.json` 덤프만 있어
**런타임 관측 축이 비어 있다.**

명세의 필드명 그대로 run별 블록을 만들어 두었다.

- [seyeon/for_minseo/runtime_block/](seyeon/for_minseo/runtime_block/) — 15개
- [seyeon/for_minseo/runtime_block_index.json](seyeon/for_minseo/runtime_block_index.json)

`build_llm_inputs.py`에서 각 run의 `control_impact`에 병합하면 된다.
`runtime_confirmation` 분포는 `CONFIRMED` 3, `NOT_CONFIRMED` 3, `CONSISTENT_NOT_REACHABLE` 2,
`UNKNOWN` 1, `NOT_APPLICABLE` 6이다.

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
| E5 범위 주장 ↔ 원본 ROS 증거 | 3/3 × 3 run OK |
| 재현 실행 | `pass`, lifecycle 9/9 |

민서 보고의 186 passed와 차이 나는 10개는 재희의
`tests/unit/test_crg_v2_1_week5.py`가 민서 브랜치에 없었기 때문이다. 머지 후 196개가 모두 통과한다.

## 6. 남은 일

| 담당 | 항목 |
| --- | --- |
| 재희 | `crg-v2-week5` 전체 결과 커밋 |
| 은아 | GT·산식 비교 CSV 3개 커밋, 런타임 근거 플래그 갱신 |
| 민서 | LLM 입력에 런타임 블록 병합, 메모리 확보 후 Qwen 3.5 4B 실제 추론 |
| 세연 | 7주차 새 제어 영향 사례·E13 실행, 비교 영상 촬영 |
| 공통 | 7주차 추가 실험 명세를 실행 전에 고정 |

## 7. 범위와 한계

- E1~E5는 5개 조건·조건당 3회의 **탐색 실험**이다. 실제 제어 영향이 관측된 조건은 E3 하나다.
- GT 일치율 100%와 κ 1.000은 같은 런타임 증거에 대한 두 검토자의 **판정 일관성**이며
  SCTS 탐지 정확도가 아니다. 세연은 실험 수행 당사자여서 완전한 블라인드 검토가 아니다.
- 제어 변화 지표는 속도 단일 축이다. 지연·누락은 7주차 E14 과제다.
- E6 XZ Utils는 메타데이터 기반 파이프라인 실행 확인이며 백도어 탐지 성공이 아니다.
- 구조적 `REACHABLE`은 공격 성공을 뜻하지 않는다.
