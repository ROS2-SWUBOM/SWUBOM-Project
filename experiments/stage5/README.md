# Stage 5 평가 데이터셋 — 세연 담당

Stage 5(VDGraph 영향 경로 분석)의 **평가/Ground Truth** 자산.
Stage 4 탐지 평가(`tests/evaluation/eval_scenario_runner.py`)와 **분리**되어 있다.

- Stage 4 평가 = "무엇이 위험한가"를 잘 찾는가 (finding_id precision/recall)
- **Stage 5 평가 = 그 위험이 critical interface 까지 도달하는 경로를 맞게 그리는가**

## 왜 JSON 시나리오인가

평가기는 원본 ROS 소스가 아니라 `stage2_metadata` + `stage4_findings` (+ optional
`runtime_graph`) **JSON 을 입력으로** `analyze_static_impact` 를 호출한다. 따라서
Nav2 를 실제로 빌드하지 않아도 각 시나리오를 self-contained JSON fixture 로 만들어
전 상태(reachable / not_reachable / unknown)를 채점할 수 있다.

현재 Nav2 는 clean → Stage 4 finding 0개 → Stage 5 출력이 비어 있어 실제 파이프라인
출력만으로는 채점이 불가능하다. 그래서 injected/synthetic fixture 기반으로 평가한다.

## 디렉터리

```
experiments/stage5/
├── README.md                    # 이 파일
├── build_d2_dataset.py          # D2 실측: 실제 소스 → 진짜 Stage4 → S9 시나리오 생성
├── make_labeling_worksheet.py   # GT 2인 라벨링 워크시트(CSV) 생성기
├── ground_truth_labeling.csv    # (생성물) 세연 라벨 채워짐, 팀원 라벨 대기
└── scenarios/                   # 시나리오 (self-contained + ground_truth)
    ├── s1_direct_cmd_vel.json ... s8_cycle_dependency.json   # 합성 시나리오
    └── s9_d2_realscan.json      # (생성물) D2 실측 — 진짜 Stage4 finding 기반

experiments/workspaces/nav2_injected/          # D2 overlay (Navigation2 원본 미수정)
├── src/sbom_fixtures/fixture_*/               # 실제 악성패턴 소스 + package.xml
└── output/{stage2_metadata,stage4_findings}.json   # (생성물) 실측 파이프라인 산출
```

- **합성 시나리오(S1~S8)**: 손으로 만든 stage2 로 설계상 기대를 채점(빠르고 통제됨).
- **실측 시나리오(S9)**: 실제 소스를 진짜 Stage 4 AST 스캐너로 돌려 만든 finding
  (affected_files 실측)으로 채점. "합성→실측" 간극을 닫는다.

## 시나리오 스키마

```jsonc
{
  "scenario_id": "S1",
  "name": "...",
  "description": "...",
  "mode": "static | hybrid | runtime",     // runtime_graph 사용 여부 결정
  "stage2":   { "packages": [ ... ] },       // Stage 2 metadata 입력
  "findings": [ { report_id, finding_id, package_name, severity, confidence, ... } ],
  "runtime_graph": null | { nodes, remappings, source },
  "ground_truth": [
    {
      "report_id": "...",                      // 평가 단위 키
      "expected_status": "critical_interface_reachable",   // ImpactStatus enum 값
      "expected_critical_interface": "/cmd_vel",           // null 이면 도달 없음 기대
      "expected_interface_kind": "topic",                  // topic|service|action
      "score_is_none": false,                  // None(분석불가) 기대 여부
      "expected_score": 0.0,                   // (선택) 정확값 채점
      "min_impact_score": 0.0,                 // (선택) 하한(초과) 채점
      "expected_inferred_only": false,         // (선택) best_path keyword-only 여부
      "expect_inferred_alternative": true,     // (선택) alt 에 keyword 경로 존재
      "expected_path_contains_kind": "topic_remapped_to",  // (선택) 근거 edge 존재
      "expected_rank": 1                        // (선택) 위험 순위(1=최고) ranking 채점
    }
  ]
}
```

**평가 단위 = `(report_id, expected_critical_interface)` 쌍.** finding_id 집합
비교는 하지 않는다(문서 #19).

## 시나리오 매핑

| ID | 시나리오 | 검증 포인트 | 기대 status |
|----|---------|-----------|------------|
| S1 | 직접 /cmd_vel | explicit topic 도달 | reachable, inferred_only=false |
| S2 | 비critical utility | 도달 없음(다른 곳엔 근거 有) | **verified_not_reachable** (score 0.0) |
| S3 | transitive dependency | dep→pkg→node→topic 전파 | reachable, finding_affects_dependency edge |
| S4 | namespace remapping | /robot1/cmd_vel → /cmd_vel | reachable, topic_remapped_to edge |
| S5 | multiple paths | runtime explicit > keyword | reachable, best inferred_only=false + keyword alt |
| S6 | coverage 부족 | interface 근거 전무 | **graph_evidence_missing** (score=None) |
| S7 | action 영향 | action_clients 구분 | reachable, kind=action |
| S8 | cycle/shared dep | cross-package + 재방문 종료 | reachable, dependency_used_by edge |

S2 vs S6 이 핵심: 둘 다 "경로 없음"이지만 **없는 것(검증됨, 0.0)** 과
**못 찾은 것(근거 부족, None)** 은 다르게 채점된다.

## 실행

```bash
source .venv/bin/activate

# (선택) D2 실측 데이터셋 재생성 — 실제 소스를 진짜 Stage4 로 스캔해 S9 갱신
python experiments/stage5/build_d2_dataset.py

# 평가 리포트 생성 (S1~S9 전체 채점)
python tests/evaluation/eval_stage5_runner.py \
  --scenarios experiments/stage5/scenarios \
  --critical-config config/critical_interfaces.yaml \
  --output output/stage5_evaluation_report.json

# 회귀 테스트(pytest)
pytest tests/evaluation/test_stage5_eval.py -q

# GT 라벨링 워크시트 생성(2인 라벨링용)
python experiments/stage5/make_labeling_worksheet.py
```

### runtime_graph 실측 수집 (문서 #12 보완)

```bash
source /opt/ros/humble/setup.bash          # 로컬 ROS 2 환경
# 실행 중인 노드 스냅샷 → runtime_graph.json
python scripts/collect_runtime_graph.py --output output/runtime_graph.json
# node -> package 매핑을 주면 finding 과 정확히 상관
python scripts/collect_runtime_graph.py --package-map node_pkg.json --output output/runtime_graph.json

# 그 뒤 Stage 5 를 hybrid 로 (topic 도달 confidence 상승)
python scripts/run_stage5.py --mode hybrid --runtime-graph output/runtime_graph.json ...
```

파서는 `ros2_sbom/collectors/runtime_graph_collector.py` 에 순수 함수로 있어 실행 중
ROS 없이도 `tests/unit/test_runtime_graph_collector.py` 로 검증된다.

## 평가 지표 (`output/stage5_evaluation_report.json` → metrics)

| 지표 | 의미 |
|------|------|
| `path_reachability_precision/recall` | 도달 판정(+interface 일치) 정밀도/재현율 |
| `critical_interface_recall` | 도달 기대 case 중 best_path interface 정확 비율 |
| `topk_path_recall` | best+alternatives 안에 기대 interface 포함 비율 |
| `status_exact_accuracy` | 5-status 정확 일치율 |
| `none_vs_zero_discrimination` | None vs 0.0 구분 정확도 |
| `impact_ranking_accuracy` | expected_rank 대비 impact_score 순위 concordance |
| `unmapped_finding_rate` | 그래프에 못 붙은 finding 비율 |
| `explicit_edge_ratio / inferred_edge_ratio` | interface edge 중 명시/추론 비율 |

## Ground Truth 라벨링 정책

**현재: 단일 저자(construction-based) 라벨로 확정.**
S1~S9 는 주입/합성 시나리오라 정답이 fixture 설계와 문서 규칙(severity/criticality
weight, `ImpactStatus` 정의)에서 **연역적으로 결정**된다. 이런 construction-based
라벨은 단일 저자 구성이 표준이며, 지금 `scenarios/*.json` 의 `ground_truth` 가 그것이다.

> 라벨 기준: reachable 은 "runtime observation / explicit source call / launch /
> plugin / keyword" 중 **어떤 근거로** 도달하는지까지 적는다. keyword-only 도달은
> `expected_inferred_only: true` 로 표시해 explicit 도달과 구분한다.

**향후(real-world 확장 시): 2인 독립 라벨 + 합의 (문서 #F).**
주입하지 않은 실제 프로젝트의 finding 은 도달 여부가 판단에 달려 있어 객관성을
inter-annotator agreement 로 확보한다. 이때 `make_labeling_worksheet.py` 로 워크시트를
만들고 → 팀원이 `labeler2_*` 를 독립적으로 채운 뒤 → 불일치를 `consensus_*` 로 합의한다.

## 진행 현황 / 남은 것

**완료:**
- ✅ Stage 5 평가 러너 + S1~S8 합성 시나리오 + 지표
- ✅ **D2 실측 파이프라인**: 실제 소스 → 진짜 Stage 4 AST 스캔 → S9 시나리오
  (finding/affected_files 실측). `build_d2_dataset.py`.
- ✅ **runtime_graph 실측 collector**(문서 #12 보완): `ros2 node info` → runtime_graph.json.
  `scripts/collect_runtime_graph.py`. S4/S5/S7 스텁을 실측으로 교체할 경로 확보.
- ✅ GT 라벨링 워크시트 + 세연 본인 라벨(1열).

**남은 것 (팀/환경 의존, real-world 확장 단계):**
- ⏳ **GT 2인 합의**: 현재 합성 세트는 단일 저자 라벨로 확정. real 프로젝트 확장 시
  워크시트(`ground_truth_labeling.csv`)의 `labeler2_*` 를 팀원이 채워 합의로 고정.
- ⏳ **explicit interface 실측화**: S9 의 published_topics 는 아직 authored(Stage 1 에
  publisher 추출 collector 가 없어서). runtime_graph collector 를 실제 실행 노드에
  붙이거나 Stage 1 에 publisher 추출이 생기면 이 부분도 실측으로 전환.
- ⏳ **D2 full Stage 1 실측**: 현재는 Stage 4 만 실측(빌드 불필요). fixture 를 colcon
  빌드해 Stage 1 부터 돌리면 dependency/ecosystem/purl 까지 실측 → S3 형태 dependency
  경로도 실측 가능.
- ⏳ **D4 PyYAML CVE 통합**: `experiments/vulnerability_fixtures/pyyaml_cve_2020_14343/`
  의 CVE→dependency finding 이 S3 형태 경로로 이어지는지 검증.
