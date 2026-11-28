# 세연 남은 작업 준비 자료 (대시보드 · 다이어그램 · README · 시연)

- 작성: 2026-11-28
- 범위: ① 대시보드 CRG v3 반영, ② 다이어그램 수정, ③ README·실행 가이드, ④ 시연 준비
- GitHub 브랜치 정리는 이 문서 범위에서 뺐다.
- 이 폴더의 데이터는 은아 브랜치 `origin/feature/e2-e3-runtime-revalidation` (`2f8de0c`)에서 그대로 추출했다. 내용은 고치지 않았다.

```
docs/week8_seyeon_prep/
├── PREP.md                               ← 이 문서
└── crg_v3_r4_b3/                         ← 대시보드 입력 원본 (CRG v3 최종 출력)
    ├── E2/run_0{1,2,3}/{stage5,graph}.json
    ├── E3/run_0{1,2,3}/{stage5,graph}.json
    ├── final_revalidation_metrics.json   ← R0~R4 조건별 지표, 평가 A/B/C
    ├── historical_vs_revalidation.csv    ← Recall 60% → 100% 표
    └── revalidation_status_summary.json  ← 엣지·경로 상태 집계
```

---

## 역할 경계 (팀 분담표 기준)

| 작업 | 담당 | 비고 |
|---|---|---|
| 대시보드 CRG v3 UI·데이터 연결 | **세연** | |
| 다이어그램 수정 | **세연** | 11/29 |
| README·실행 가이드 | **세연** | 내용은 지금 작성하고, 어느 브랜치에 넣을지는 GitHub 정리 때 정함 |
| 대시보드 시연 마무리 (직접 실행까지 확인) | **세연** | |
| GitHub 브랜치 정리 | 세연 | 이 문서 범위에서는 뺌 |
| E2/E3 SCTS 점수 계산 | 민서 (SCTS 통합 담당) | 세연은 요청만 하고 받아서 표시 |
| PiCar 연동 | 민서 | 시연 리허설은 같이 |
| PPT | 공동 (12/1~) | |
| 발표 자료·논문 문구 | 민서·은아 | 세연은 아래 "표현 규칙"만 대시보드·README에 똑같이 적용 |

## 표현 규칙 (은아 최종 보고서 기준, 대시보드·README에 그대로 적용)

- 기존 전체 평가 Recall **60%는 그대로 둔다.** 100%는 "입력 근거를 보완한 재검증·대체 평가" 결과라고 반드시 같이 적는다.
- **"CRG v3로 성능이 올랐다"고 쓰지 않는다.** B2와 B3의 결과가 같다. v3의 기여는 기존 결과 보존, 근거 추적성, 증거 수준 구분이다.
- **"CRG가 E2와 E3의 동작 차이를 구분했다"고 쓰지 않는다.** 둘 다 구조적으로 도달 가능하다. 실제 동작 차이(p95 70% 감소)는 Gazebo 측정 결과다.
- 경로 전체는 **POSSIBLE**이다. 개별 엣지가 CONFIRMED여도 경로가 확정됐다고 쓰지 않는다.
- Consumer map은 **평가자가 제공한 입력**이다. 자동 매핑이나 실제 공격 가능성을 검증한 것이 아니다.
- Evidence locator 100%는 "근거의 위치를 추적·검증할 수 있었다"는 뜻이지, "모든 근거가 사실로 확정됐다"는 뜻이 아니다.
- 강조할 문장 (은아 제안): 기존 공급망 분석이 *어떤 구성요소에* 문제가 있는지 식별한다면, 본 연구는 그 문제가 *로봇의 어떤 제어 기능과* 연결될 수 있는지, 그리고 *그 판단이 어떤 근거에* 기반하는지까지 설명한다.

## 재희 LLM 결과 (`experiments/week8/seyeon/SWUBOM_E2_E3_R4_LLM_2f8de0c copy.zip`) 확인 결과

- `SHA256SUMS.txt`의 56개 파일 해시 모두 일치.
- zip 안의 `source/*/stage5.json`, `graph.json` 12개는 이 폴더의 `crg_v3_r4_b3/` (은아 `2f8de0c`)와 **바이트 단위로 같다.** 대시보드와 LLM이 같은 입력을 쓴다.
- 결과: 5/6 통과 (E2run03 실패. 모델이 Best Path를 대안 목록에 섞어서 후처리가 거부함). 원본 응답 기준 최상위 28/32, 대안 16/26. 후처리 통과 5건 기준 최상위 35/35, 대안 20/20. 재희 카톡 수치와 같다.
- 모델: qwen3.5:4b, temperature 0, seed 42.
- **prepared 입력의 SCTS가 `null`이다.** 0장 #4와 같은 공백으로, E2/E3 SCTS는 아직 아무도 계산하지 않았다.
- 대시보드 활용(선택): `linked/E3run01.linked.result.json`의 `summary`를 "AI 설명" 칸에 보여줄 수 있다. 쓴다면 "LLM 생성 · 후처리 근거 연결 · 6건 중 1건 실패"를 같이 표시한다.

---

## 0. 먼저 알아야 할 사실 (직접 확인한 것)

| # | 사실 | 작업에 미치는 영향 |
|---|---|---|
| 1 | 대시보드 코드는 **9/5(`e4c2b67`) 이후 수정된 적이 없다.** feature 브랜치들의 `dashboard/src`는 모두 같고, `main`에는 dashboard가 없다 | v3 반영은 처음부터 해야 한다 |
| 2 | Impact 화면의 그래프는 **손으로 만든 데모**(PyYAML CVE-2020-14343)다. `scripts/export_dashboard.py:557`에 `TODO: stage5 → 그래프 뷰 변환`이라고 적혀 있고, 모든 워크스페이스가 이 데모 `impact.json`을 복사해서 쓴다 | **stage5 → impact.json 변환기**가 1번 작업의 핵심이다 |
| 3 | CRG v3 출력 6개 run(E2 3회, E3 3회)은 **판정·점수·경로가 모두 같다.** E2와 E3의 차이는 CRG가 아니라 실제 동작(/cmd_vel p95 0.26 vs 0.078)에서만 드러난다 | 화면에는 대표 run 1개(E3 run_01)를 쓰고, E2/E3 차이는 동작 근거 패널로 보여준다 |
| 4 | E2/E3에 대한 **v3 기준 SCTS 점수는 아무도 계산하지 않았다.** 민서는 E7 1건만 SCTS v2.1로 계산했다(`origin/feature/week7-minseo-final-upload:experiments/week7/minseo/crg_v3_integration/E7/run_01_with_consumer/scts_report.json`, weighted_total 0.452) | **민서에게 E3 run_01의 SCTS를 요청하거나 직접 계산해야 한다.** 이게 없으면 "SCTS 유지" 요구를 채울 수 없다 |
| 5 | SCTS 명칭이 코드와 문서에서 다르다. 대부분 "Transparency"(2곳)이고 "Trust"가 1곳 있다. 다이어그램은 "Supply Chain Transparency Score"다 | 다이어그램·README·발표에서 쓸 명칭을 팀과 하나로 정해야 한다 |
| 6 | `dashboard/node_modules`가 없다(Node v20.20.2는 설치되어 있음). `dashboard/README.md`는 Vite 템플릿 그대로다 | 시작 전에 `npm ci`를 하고, README는 새로 써야 한다 |
| 7 | 그래프 JSON의 경로가 절대경로(`/home/swubom/...`)다 | 화면에 표시하기 전에 프로젝트 루트를 잘라내야 한다(`export_dashboard.py`의 `_strip_root` 재사용) |

---

## ① 대시보드 CRG v3 반영

### 1-1. 입력: CRG v3 stage5 구조 (E3 run_01 기준)

```
stage5.json
├── analysis_mode: "runtime_observed_only"
├── input_provenance.runtime_capture: {coverage: "partial", phase: "driving", started_at, finished_at}
├── coverage: {total_findings: 2, runtime_nodes_observed: 26, explicit_interface_edges: 13, ...}
├── graph_summary: {node_count: 195, edge_count: 347}
├── analysis_limitations: ["runtime graph capture is partial; absent paths are inconclusive"]
└── packages.nav2_bringup[]               ← finding 2건
    ├── finding_id: hash_mismatch | modified_known_package
    ├── impact_status: "critical_interface_reachable"      ← 기존 필드(유지)
    ├── impact_score: 0.722 | 0.9604                        ← 기존 필드(유지)
    ├── risk_band: "critical"
    ├── factor: {severity_weight, finding_confidence, criticality_weight, path_confidence, distance, distance_decay}
    ├── evidence_status: "POSSIBLE"                          ← v3 신규 (finding 단위)
    ├── best_path / alternative_paths[2]
    │   ├── nodes[], target_interface: "/cmd_vel", distance, path_confidence
    │   ├── evidence_status: "POSSIBLE"                      ← v3 신규 (경로 단위)
    │   └── edges[]
    │       ├── src, dst, kind, confidence
    │       ├── verification_status: CONFIRMED|POSSIBLE|UNRESOLVED   ← v3 신규
    │       ├── observation_status: RUNTIME_ONLY|STATIC_ONLY|NOT_ASSESSED|…  ← v3 신규
    │       └── evidence[]: {type, artifact, locator, observed, run_id, collected_at, validation: VERIFIED|UNVERIFIED}
```

`graph.json`은 전체 그래프다(nodes 195, edges 347). 엣지마다 위와 같은 v3 필드가 붙어 있다.

### 1-2. 대표 경로 (화면에 그릴 것)

**Best Path (두 finding 공통, distance 3):**

| # | 엣지 | kind | verification | observation | 근거 type / validation |
|---|---|---|---|---|---|
| 1 | finding → `nav2_params.yaml` | finding_affects_file | **CONFIRMED** | NOT_ASSESSED | STAGE4_FINDING / VERIFIED |
| 2 | `nav2_params.yaml` → `/velocity_smoother` | configuration_consumed_by_node | **POSSIBLE** | STATIC_ONLY | STATIC_LAUNCH_CONFIG (consumer map) / UNVERIFIED |
| 3 | `/velocity_smoother` → `/cmd_vel` | node_publishes_topic | **CONFIRMED** | RUNTIME_ONLY | RUNTIME_ROS_GRAPH / VERIFIED |

→ 2번 엣지가 POSSIBLE이라서 **경로 전체가 POSSIBLE**이다(가장 약한 고리 규칙). 이게 은아 보고서의 핵심 한계다. 노드가 원본 YAML을 직접 읽었다는 증거가 없고, launch가 만든 임시 파일을 읽는다. 화면에서 이 엣지를 강조해야 한다.

**대안 경로 2개 (distance 5, POSSIBLE):**
- `… → /velocity_smoother → /bond → /behavior_server → /cmd_vel`
- `… → /velocity_smoother → /bond → /controller_server → /cmd_vel_nav`

⚠️ `/bond`는 Nav2 lifecycle 생존 신호 토픽이라 실제 제어 전파 경로로 보기 어렵다. 발표 질문에 대비해서, 재희에게 이 경로를 대안으로 보여줄지 아니면 화면에서 "인프라 경로"로 표시할지 확인하는 게 좋다.

**그래프 전체 상태 (6 run 모두 같음):** 엣지 347개 중 CONFIRMED 320 / POSSIBLE 27. observation은 RUNTIME_ONLY 318 / NOT_ASSESSED 28 / STATIC_ONLY 1. Evidence는 VERIFIED 320 / UNVERIFIED 29.

### 1-3. 현재 대시보드 계약 (`dashboard/src/api/types.ts`)

```ts
ImpactData {
  stats: { nodes, edges, coverage, candidatePaths, target }
  focus: { pkg, cve }                       // ← CVE 전제. 변조 finding용 필드가 없다
  graph: { layers[{label,x}], nodes: GraphNode[], edges: GraphEdge[] }
  paths: ImpactPath[]                        // {k, confidence, verdict, route, steps}
}
GraphNode { id, x, y, type: "comp"|"exe"|"node"|"topic"|"crit", label, sub?, vuln? }
GraphEdge { from, to, paths: number[] }      // ← 엣지 상태·근거 필드가 없다
```

### 1-4. 매핑안 (v3 → 대시보드)

| 대시보드 | v3 출처 | 비고 |
|---|---|---|
| `stats.nodes/edges` | `graph_summary.node_count/edge_count` | 195 / 347 |
| `stats.coverage` | `coverage.findings_mapped_to_file / total_findings` | 기존 export 규칙과 같음 |
| `stats.candidatePaths` | `1 + len(alternative_paths)` | 3 |
| `stats.target` | `best_path.target_interface` | `/cmd_vel` |
| `focus` | **확장 필요**: `{pkg, finding, file}` | CVE 대신 `nav2_bringup · hash_mismatch · nav2_params.yaml` |
| `graph.layers` | node id 접두어로 분류: `finding:` / `file:` / `node:` / `topic:` + critical interface | 기존 5열(COMPONENT…CRITICAL IF)을 FINDING · ARTIFACT · ROS NODE · TOPIC · CRITICAL IF로 바꾸는 안 |
| `graph.nodes` | 경로 위 노드만 (전체 195개는 너무 많다) | x/y는 layer 기준으로 자동 배치 |
| `GraphEdge` **추가 필드** | `verification`, `observation`, `kind`, `evidence[]` | 색상: CONFIRMED 실선, POSSIBLE 점선, UNRESOLVED 회색 |
| `paths[].confidence` | `path_confidence` | |
| `paths[].verdict` | `impact_status` + `evidence_status` | 예: "Reachable · POSSIBLE" |
| `paths[].steps` | 엣지별 `kind` + 근거 요약 | |
| **신규** `findings[]` | `finding_id, impact_status, impact_score, risk_band, factor, evidence_status` | 기존 지표 유지 요구 |
| **신규** `limitations[]` | `analysis_limitations` + runtime_capture coverage | "partial 관측 · 부재 경로는 판단 불가" |
| **신규** `scts` | 민서에게 요청 (0장 #4) | |

### 1-5. 화면 요구사항 체크리스트

- [ ] `npm ci` 후 기존 화면이 그대로 뜨는지 확인 (`cd dashboard && npm run dev`)
- [ ] 변환기 `scripts/export_crg_v3_dashboard.py` 작성: stage5 + graph → `dashboard/public/data/ws/<ws>/impact.json`
- [ ] `types.ts` 확장 (위 매핑안)
- [ ] Impact 화면: 기존 `impact_status`, `impact_score` 유지 + finding별 `evidence_status` 배지
- [ ] **CRG 그래프 탭**: 엣지를 verification 상태별로 색/선 스타일 구분. 클릭하면 Evidence 패널(type, artifact, locator, validation, observed) 열기
- [ ] POSSIBLE 엣지(`nav2_params.yaml → /velocity_smoother`)에 "원본 파일 직접 소비 증거 없음" 툴팁
- [ ] 한계 배너: "런타임 관측 partial · 전체 경로 POSSIBLE · UNVERIFIED 근거 29건"
- [ ] SCTS 카드 유지 (값은 민서에게 받은 뒤 반영)
- [ ] (선택) 검증 지표 패널: Recall 60% → 100%, R0~R4 조건별 결과 (아래 표)
- [ ] 다크/라이트 모드와 i18n(ko/en) 둘 다 확인. 기존 디자인 방향(쿨톤·플랫·미션컨트롤)을 지킬 것

### 1-6. 검증 지표 (패널 또는 발표용, 출처: `final_revalidation_metrics.json`, `historical_vs_revalidation.csv`)

| 평가 | runs | findings | Recall | F1 | Decision Coverage | Precision |
|---|---|---|---|---|---|---|
| A 기존 | 33 | 42 | 60% | 75% | 66.7% | 100% |
| B 재검증 (R4) | 6 | 12 | 100% | 100% | 100% | 100% |
| C 보완 통합 | 33 | 42 | 100% | 100% | 100% | 100% |

입력 조건별 결과 (B3, E2·E3 12 findings):

| 조건 | Runtime | Consumer map | Process binding | TP | 판단 유보 | Recall |
|---|---|---|---|---|---|---|
| R0 | – | – | – | 0 | 12 | 0% |
| R1 | ✓ | – | – | 0 | 12 | 0% |
| R2 | – | ✓ | – | 0 | 12 | 0% |
| R3 | ✓ | ✓ | – | 12 | 0 | 100% |
| R4 | ✓ | ✓ | ✓ | 12 | 0 | 100% |

→ **런타임 그래프와 consumer map이 둘 다 있어야** 판정이 복원된다. R4의 process binding은 판정은 그대로 두고 velocity_smoother 관계의 근거 수준을 POSSIBLE에서 CONFIRMED로 올렸다.
→ 은아가 강조한 대로 "알고리즘 성능 향상이 아니라 입력 근거 보완에 따른 판정 복원"이라고 표기해야 한다.

---

## ② 다이어그램 수정 (`image/pipeline.png`)

- **원본 편집 파일이 저장소에 없다**(drawio/mmd/svg 없음, PNG만 있음). 처음 만든 도구의 원본을 찾거나, 새로 그려야 한다.
- 현재 그림에서 바꿔야 할 곳:

| 위치 | 현재 | 수정안 |
|---|---|---|
| Stage 5 제목 | "ROS 노드 영향 분석" | "CRG v3 — 근거 기반 제어 도달성 분석" |
| Stage 5 하단 | `CVE → Package → Node → Topic` | 두 입력 트랙 표시: **CVE 트랙**(취약 패키지)과 **무결성 트랙**(Stage 4 변조 finding → 파일 → 소비 노드 → 토픽 → critical interface) |
| Stage 5 내부 3박스 | 정적 / 동적 / 영향 추적 | 유지하고 **Evidence 계층** 박스 추가: 관계마다 출처·관측 여부·검증 상태, `CONFIRMED / POSSIBLE / UNRESOLVED` |
| Stage 4 | "SBOM 기반 CVE 매핑"만 있음 | **무결성 검증**(hash_mismatch, modified_known_package) 추가. 이번 실험의 입력이 이것이다 |
| 평가 지표 | SCTS · NTR · DL | SCTS 명칭 통일(0장 #5). 필요하면 "Evidence Completeness / Decision Coverage" 추가 |
| 출력 | 리포트 · cdx.json | **대시보드**(CRG 그래프 탭) 추가 |
| 부제 | "Node-level Impact Analysis" | "Evidence-Aware Control Reachability" 같은 표현 (팀 차별성 문구와 맞추기) |

- 팀 차별성 문구 (팀 메모에서): "기존 SCA 연구와 ROS2 보안 연구가 다루는 두 영역을 **제어 영향 분석**이라는 문제로 연결하고, 그 관계의 **근거까지 관리**한다." 다이어그램의 강조점도 이것으로 잡으면 된다.
- 결과물은 README·PPT·대시보드에서 공통으로 쓴다. 편집 가능한 원본(svg 또는 drawio)도 저장소에 함께 넣을 것.

---

## ③ README · 실행 가이드

### 현재 상태
- 루트 `README.md`(126줄): 제목, 멤버, `pipeline.png`, 디렉터리 구조. CRG v3, 결과, 실행 방법은 없다.
- `dashboard/README.md`: Vite 템플릿 그대로. 전부 새로 써야 한다.
- `docs/ARCHITECTURE.md`(282줄): 다이어그램 수정에 맞춰 Stage 5 부분을 갱신해야 한다.

### 루트 README 목차안
1. 한 줄 소개와 차별성 3가지 (은아 제안: 차별성 3가지 → 각각 어떻게 증명했는지)
2. 파이프라인 그림 (②의 수정본)
3. CRG v3 개념: 그래프 + 관계별 근거 + CONFIRMED/POSSIBLE/UNRESOLVED
4. 주요 결과 (아래 숫자만, 모두 출처 있음)
5. 빠른 실행: 파이프라인 / 대시보드 / 실험 재현
6. 저장소 구조
7. 한계 (은아 보고서 14장에서 핵심 3~4개)
8. 팀·역할

### README에 쓸 검증된 숫자와 출처

| 내용 | 값 | 출처 |
|---|---|---|
| 기존 분석 결과 보존 | Finding 42/42 (Status·Score·Top-K 경로·순위) | 재희 카톡 공유 (`CRG-v3` `4974eae` 기준), 은아 독립 재검증 |
| Evidence Completeness | 21,365/21,365 | 같음 (E5 수정 후) |
| 재검증 Evidence audit | locator 6324/6324, 원본 해시 6324/6324, graph-path 일관성 312/312 | 은아 `final_revalidation_report.md` 11장 |
| Recall | 60% → 100% (입력 보완, 알고리즘 변경 없음) | 1-6 표 |
| 실제 동작 | E3 /cmd_vel p95 70% 감소 (0.26 → 0.078), E2 변화 없음 | `experiments/week8/seyeon/e2_e3_runtime_revalidation/REPORT.md` |
| LLM 설명 근거 일치 | 후처리 통과 5/6건에서 최상위 35/35, 대안 경로 20/20 (E2run03 실패 기록) | 재희 11/27 공유 (`SWUBOM_E2_E3_R4_LLM_2f8de0c.zip`) |

### 실행 가이드에 넣을 명령 (확인된 것)
```bash
# 대시보드
cd dashboard && npm ci && npm run dev        # 정적 JSON 모드 (/data)
npm run api                                   # FastAPI 백엔드 (port 8000, .venv 필요)
npm run build && npm run test:smoke

# Gazebo 재검증 실험 1회 (E2/E3)
source /opt/ros/humble/setup.bash
python3 tools_week5/run_nav2_experiment.py E3 01 --out-root <출력 폴더>

# PiCar-B 시연
bash demo/baseline.sh   # 기준선
bash demo/tamper.sh     # 변조
bash demo/analyze.sh    # 분석 → 대시보드 picar 워크스페이스로 export (PICAR_WS 필요)
bash demo/restore.sh    # 복원
```

---

## ④ 시연 준비

- [ ] 대시보드에 워크스페이스 7개가 있다: `nav2, picar-b, linorobot2, ros2_control_demos, smart_diffbot, tortoisebot, turtlebot4`. **CRG v3 데이터는 E2/E3(Nav2)만 있다.** 그래서 v3 화면은 nav2 워크스페이스(또는 `nav2-crg-v3`를 새로 추가)에 연결하고, 나머지는 기존 화면으로 둔다
- [ ] PiCar-B 흐름 확인: `demo/*.sh`와 `integrations/picar_b/{pi_gateway,ros2,demo}`. 민서가 연동을 맡았으니, 변조 → analyze → 대시보드 갱신까지 둘이 같이 한 번 돌려보기
- [ ] 주의: PiCar 분석 결과의 `impact.json`도 지금은 데모 그래프를 복사한 것이다(0장 #2). 변환기를 만든 뒤 PiCar stage5에도 적용되는지, 아니면 PiCar는 기존 화면을 유지할지 결정해야 한다
- [ ] 시연 대본: ① 변조 탐지(Stage 4) → ② CRG 그래프에서 `/cmd_vel`까지의 경로 → ③ 엣지 클릭으로 근거 확인 → ④ POSSIBLE이 왜 POSSIBLE인지 설명 → ⑤ 실제 주행 영상(`experiments/week7/seyeon/video/E1_vs_E3_side_by_side.mp4`)으로 동작 변화 보여주기
- [ ] 12/3 오후 6시 이후 부스 노트북 설치: 오프라인 실행 확인(`npm run build` → `npm run preview`), 영상 파일 로컬 복사

---

## 팀에 물어볼 것 (막히는 지점)

| 누구 | 질문 |
|---|---|
| 민서 | E3 run_01 (R4 B3) 기준 SCTS 점수를 계산해 줄 수 있는지, 아니면 내가 계산할 방법 |
| 재희 | `/bond` 경유 대안 경로를 대시보드에 그대로 보여줘도 되는지 |
| 팀 전체 | SCTS 명칭 (Transparency vs Trust), 다이어그램 부제·차별성 문구 |
| 팀 전체 | 다이어그램 원본 파일(누가 무엇으로 그렸는지) |
