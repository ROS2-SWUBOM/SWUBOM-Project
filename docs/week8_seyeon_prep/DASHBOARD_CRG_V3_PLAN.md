# 대시보드 CRG v3 연결 계획서

- 작성: 2026-11-28 · 담당: 세연
- 목표 시점: P0 11/29(일), P1 12/1(월), 시연 확정 12/2(화)
- 입력: `docs/week8_seyeon_prep/crg_v3_r4_b3/` (은아 `origin/feature/e2-e3-runtime-revalidation` `2f8de0c`, R4·B3, 모델 커밋 `4974eae`)

---

## 1. 목표와 완료 기준

**목표:** CRG v3의 실제 분석 결과를 대시보드에 연결한다. 기존 지표(`impact_status`, `impact_score`, SCTS)는 유지하고, v3에서 새로 생긴 `verification_status`, `observation_status`, Evidence 출처를 보여준다. 표현은 은아 최종 보고서의 결론을 넘지 않는다.

**완료 기준 (P0 전부 충족 시 완료):**

| # | 기준 | 확인 방법 |
|---|---|---|
| C1 | 화면의 모든 수치가 stage5/graph 원본 값과 같다 | 변환기 검증 단계(5-4)와 수동 대조표(9-2) |
| C2 | 경로·엣지 상태를 대시보드에서 다시 계산하지 않고, CRG 출력 필드를 그대로 표시한다 | 코드 리뷰: 상태 계산 로직 0 |
| C3 | 기존 워크스페이스 7개의 화면이 바뀌지 않는다 (예시 배지만 추가) | 스모크 테스트와 변경 전후 스크린샷 |
| C4 | 다른 워크스페이스의 값(특히 SCTS)이 새 워크스페이스에 섞이지 않는다 | 9-2 대조표 |
| C5 | 표현 규칙(7장)을 어기는 문구가 없다 | 문구 체크리스트 |
| C6 | `npm run build`와 `npm run test:smoke`가 통과한다 | 실행 결과 |

---

## 2. 현황 (코드에서 확인한 사실)

| # | 사실 | 근거 |
|---|---|---|
| F1 | Impact 화면은 `impact.json` 하나만 읽는다. 데이터 구조는 `stats / focus / graph{layers,nodes,edges} / paths` | `dashboard/src/pages/Impact.tsx:114`, `src/api/types.ts:125-160` |
| F2 | 모든 워크스페이스의 `impact.json`은 손으로 만든 PyYAML CVE 데모를 복사한 것이다 | `scripts/export_dashboard.py:557-559` (TODO 주석) |
| F3 | 그래프 노드 좌표는 880×470 목업 좌표계에 직접 넣고, 화면에서 1200×560으로 확대한다 | `Impact.tsx:28` `SX, SY` |
| F4 | 엣지는 `paths: number[]`로 어느 경로에 속하는지만 갖는다. 상태·근거 필드가 없다 | `types.ts:137-141` |
| F5 | SCTS(`summary.trust`)는 6곳에서 숫자로 바로 쓴다. 값이 없으면 `export_workspace`가 템플릿(Nav2) 값을 그대로 남긴다 | Scts·Overview·Sidebar·Ticker·Telemetry·Reports, `export_dashboard.py:427-441` |
| F6 | 대시보드 SCTS는 behavior/impact 2요소 가중합 모델이다. 민서의 SCTS v2.1은 6요소 가중합(`weighted_total`)이라 **구조가 다르다** | `types.ts:30-37`, 민서 `scts_report.json` |
| F7 | `export_workspace`는 `stage2.package_count`, `install_dir`가 필요하다. 그런데 실험 run의 stage2(`scan_integrity`)에는 이 필드가 없고 패키지도 1개(nav2_bringup)뿐이다 | `export_dashboard.py:356-358`, run stage2 |
| F8 | 워크스페이스 목록은 `experiments/workspaces/*/summary.json`으로 만든다. 정렬 규칙은 상세 데이터가 있는 것 먼저, 그다음 패키지 수 내림차순이고, 첫 항목이 기본값이다 | `export_dashboard.py:481-515`, `WorkspaceContext.tsx:7` |
| F9 | `nis.json`과 `reports.json`이 없어도 화면은 깨지지 않는다(설계 기준 표시, PDF 없음) | `NisCompliance.tsx:67-68`, `Reports.tsx:47` |
| F10 | Assistant 화면은 PyYAML 시나리오를 하드코딩한 스크립트이고, "런타임 증거로 확인되었다"고 단정한다 | `src/pages/assistantScript.ts:28,46` |
| F11 | CRG v3 R4·B3 출력 6개 run은 판정·점수·경로·상태가 같다 | PREP.md 1-2 |
| F12 | v3 상태값 종류: verification = CONFIRMED·POSSIBLE·UNRESOLVED, observation = RUNTIME_ONLY·STATIC_ONLY·BOTH·NOT_ASSESSED, evidence validation = VERIFIED·UNVERIFIED, impact_status 5종 | `origin/CRG-v3:ros2_sbom/models/impact.py:30-39`, `vd_graph.py` 리터럴 |
| F13 | 그래프의 파일 경로가 절대경로(`/home/swubom/...`)다 | stage5 `best_path.nodes[1]` |

---

## 3. 설계 결정

F1~F13과 부딪히지 않는 쪽으로 정했다. ★ 표시는 팀 확인이 필요하지만, 확인 전에도 기본값으로 진행할 수 있는 결정이다.

| ID | 결정 | 이유 (충돌 방지) |
|---|---|---|
| **D1** | 기존 `nav2` 워크스페이스를 덮어쓰지 않는다. 새 워크스페이스 **`nav2-e3`** ("Nav2 · E3 변조 재검증")를 추가한다 | `nav2`의 findings는 8월 스캔(미검증 패키지 6건)이고 E3는 nav2_bringup 변조 2건이다. 한 워크스페이스에 섞으면 Findings 화면과 Impact 화면이 서로 다른 사건을 보여주게 된다 |
| **D2** | 대표 입력은 **E3 run_01**로 하고, 변환기가 나머지 5개 run과 의미 필드가 같은지 확인한 뒤 `source.identicalRuns`에 기록한다 | F11. 다르면 변환을 중단한다(조용히 하나만 고르지 않기 위해) |
| **D3** | `nav2-e3`의 SBOM은 **무결성 검사 범위(nav2_bringup 1개)만** 넣고, "검사 범위" 배너를 단다 | F7. 8월 Nav2 SBOM(40개)을 섞으면 출처가 다른 두 스캔을 하나처럼 보이게 된다 |
| **D4** | SCTS 값이 없으면 **"미산출"로 표시한다**(`trust.status = "pending"`). 템플릿 값은 쓰지 않는다 | F5. 다른 워크스페이스 값이 섞이면 C4 위반 |
| **D5** ★ | 어떤 SCTS 버전을 표시할지(2요소 vs v2.1 6요소)는 민서·팀이 정한다. 정해질 때까지 D4 상태로 둔다 | F6. 구조가 다른 점수를 기존 게이지에 그대로 넣으면 공식이 틀어진다 |
| **D6** | `impact.json`에 `kind` 필드를 추가한다(`"demo"` / `"crg_v3"`). 값이 없으면 demo로 본다. demo면 "예시 데이터" 배지를 표시한다 | F2. 다른 워크스페이스의 PyYAML 그래프가 실측처럼 보이지 않게 하면서, 기존 화면 구조는 그대로 둔다(C3) |
| **D7** | 상태는 **CRG 출력 필드를 그대로 쓴다.** 경로 상태 = `path.evidence_status`, 엣지 = `verification_status`/`observation_status`. 대시보드에서 다시 계산하지 않는다 | C2. 은아가 집계 일관성(72/72, 60/60)을 검증한 값과 달라질 위험을 없앤다 |
| **D8** | 그림에는 **경로에 쓰인 노드만** 그린다(9개). 전체 그래프(195/347)는 숫자로만 보여준다 | 기존 화면도 경로 부분 그래프 방식이다. 195개 노드는 880폭 캔버스에 들어가지 않는다 |
| **D9** ★ | `/bond`를 지나는 대안 경로도 **CRG 출력 그대로** 보여준다. 필터링하지 않는다 | 대시보드가 분석 결과를 바꾸면 안 된다. 재희에게 해석을 확인한 뒤 툴팁 문구만 추가한다 |
| **D10** | 경로 번호: finding 순서(stage5 순서) × [best, alt0, alt1] → P-1~P-6. 각 경로에 `finding` 필드를 붙인다 | 기존 `P-{k}` UI를 그대로 쓰면서 finding별로 묶을 수 있다 |
| **D11** | 화면용 경로는 변환기에서 프로젝트 루트를 잘라낸다(`_strip_root` 재사용). 원본 절대경로는 Evidence 상세에만 남긴다 | F13 |
| **D12** | Assistant 화면은 `nav2-e3`에서 PyYAML 스크립트를 쓰지 않는다. P0에서는 "이 워크스페이스는 스크립트 데모를 지원하지 않음" 안내를 띄우고, P1에서 재희 LLM 결과 `summary`를 읽기 전용 카드로 보여준다(라벨: LLM 생성 · 6건 중 1건 검증 실패) | F10과 표현 규칙이 충돌하기 때문 |
| **D13** | 변환기는 별도 스크립트로 만든다(`scripts/export_crg_v3_dashboard.py`). `export_dashboard.py`의 TODO 교체는 발표 이후에 한다 | 다른 워크스페이스 export 경로를 건드리지 않아야 C3를 지킬 수 있다 |
| **D14** | 알 수 없는 상태값이나 스키마 불일치가 나오면 변환기는 **실패한다**(기본값으로 채우지 않는다) | 조용한 오표시 방지 |

---

## 4. 데이터 계약 (기존 계약과 호환되는 확장)

`dashboard/src/api/types.ts`. **기존 필드는 그대로 두고 새 필드는 전부 optional로 추가한다.** 그래서 demo `impact.json` 7개는 수정 없이 동작한다.

```ts
export type GraphNodeType = "comp" | "exe" | "node" | "topic" | "crit" | "finding" | "file";   // +2

export type VerificationStatus = "CONFIRMED" | "POSSIBLE" | "UNRESOLVED";
export type ObservationStatus  = "RUNTIME_ONLY" | "STATIC_ONLY" | "BOTH" | "NOT_ASSESSED";

export interface EvidenceRef {
  type: string;                 // STAGE4_FINDING | STATIC_LAUNCH_CONFIG | RUNTIME_ROS_GRAPH | …
  artifact: string;             // 프로젝트 루트 기준 상대경로 (D11)
  locator: string;              // JSONPath
  observed: boolean;
  validation: "VERIFIED" | "UNVERIFIED";
  runId: string | null;
  collectedAt: string | null;
}

export interface GraphEdge {
  from: string; to: string; paths: number[];          // 기존
  kind?: string;                                        // finding_affects_file, configuration_consumed_by_node, …
  verification?: VerificationStatus;
  observation?: ObservationStatus;
  confidence?: number;
  evidence?: EvidenceRef[];
}

export interface ImpactPath {
  k: number; confidence: number; verdict: {...}; route: string; steps: {...};   // 기존
  finding?: string;              // report_id
  role?: "best" | "alternative";
  evidenceStatus?: VerificationStatus;   // path.evidence_status 그대로 (D7)
  distance?: number;
  target?: string;
}

export interface ImpactFinding {           // 신규: 기존 지표 유지
  reportId: string; findingId: string; pkg: string; severity: string;
  impactStatus: string; impactScore: number; riskBand: string;
  evidenceStatus: VerificationStatus;
  factor: Record<string, number>;
  file: string;
}

export interface ImpactData {
  stats: {...}; focus: { pkg: string; cve: string }; graph: {...}; paths: ImpactPath[];   // 기존
  kind?: "demo" | "crg_v3";                // D6
  findings?: ImpactFinding[];
  edgeSummary?: { verification: Record<string, number>; observation: Record<string, number>; validation: Record<string, number> };
  analysisMode?: string;                   // runtime_observed_only
  runtimeCapture?: { coverage: string; phase: string; startedAt: string; finishedAt: string };
  limitations?: string[];                  // analysis_limitations 원문
  source?: { branch: string; commit: string; modelCommit: string; stage5Sha256: string; graphSha256: string; run: string; identicalRuns: number };
}

export interface TrustScores { …기존…; status?: "measured" | "pending" }   // D4
```

`focus`는 필수 필드라서 v3에서는 이렇게 채운다: `{ pkg: "nav2_bringup", cve: "hash_mismatch · modified_known_package" }`. 화면 라벨은 `kind === "crg_v3"`일 때 "Finding"으로 바꾼다.

---

## 5. 변환기 명세 (`scripts/export_crg_v3_dashboard.py`)

### 5-1. 입력과 출력

| 입력 | 경로 |
|---|---|
| stage5, graph (6 run) | `docs/week8_seyeon_prep/crg_v3_r4_b3/{E2,E3}/run_0{1,2,3}/` |
| stage2, stage4 (대표 run) | `experiments/week8/seyeon/e2_e3_runtime_revalidation/E3/run_01/integrity/scan_run/` |
| critical interfaces | `config/critical_interfaces.yaml` |
| 출처 메타 | 명령행 인자 `--branch`, `--commit` (기본값: 은아 브랜치, `2f8de0c`) |

| 출력 | 경로 |
|---|---|
| impact / findings / summary / sbom | `dashboard/public/data/ws/nav2-e3/{impact,findings,summary,sbom}.json` |
| 워크스페이스 등록 원천 | `experiments/workspaces/nav2-e3/summary.json` (F8 형식) |

### 5-2. 변환 규칙

1. **경로 열거 (D10):** `packages[pkg][i]`마다 `[best_path, *alternative_paths]`로 k를 1부터 매긴다.
2. **노드 집합 (D8):** 모든 경로의 `nodes`를 합친다. 노드 타입은 id 접두어로 정한다. `finding:`→finding, `file:`→file, `node:`→node. `topic:`/`service:`/`action:`은 critical interface 목록에 있으면 crit, 없으면 topic이다.
3. **열 배치:** 열 번호 = 모든 경로에서 그 노드가 나오는 위치 중 가장 큰 값. 단 crit 노드는 항상 마지막 열이다. 결과는 6열이다: FINDING · ARTIFACT · ROS NODE · TOPIC · ROS NODE · CRITICAL IF. x = 70 + 열 × 148 (목업 좌표 880폭 기준). y는 열 안에서 균등 분배한다.
4. **라벨:** finding은 `finding_id`, file은 basename, node·topic은 이름 그대로. 18자를 넘으면 자르고 `…`를 붙이며, 전체 이름은 `sub`/툴팁에 둔다. 칩이 겹치지 않게 하기 위해서다(목업 열 간격 148 기준).
5. **엣지:** 경로의 `edges`에서 `(src,dst,kind)`가 같은 것을 하나로 합치고 `paths`에 k를 모은다. v3 필드는 **경로 엣지 원문에서 그대로 복사**한다(D7).
6. **verdict:** `impact_status`를 매핑한다. critical_interface_reachable → crit "도달 가능", verified_not_reachable → ok "도달 불가(검증)", graph_evidence_missing → med "판단 유보", no_critical_interface_configured / package_not_in_graph → low "판정 불가" (기존 `BadgeCls` 범위 안에서만 사용). 경로 근거 수준(`evidenceStatus`)은 별도 배지로 표시한다.
7. **steps:** 엣지마다 `[kind 한글명, "verification · observation · 근거 type(validation)"]`. 한글명 표는 변환기 상수로 둔다(아래).
8. **findings[]:** stage5 값을 그대로 넣는다. 반올림은 화면에서만 한다.
9. **edgeSummary:** `graph.json` 전체 엣지(347개)의 상태별 개수와 evidence validation 개수.
10. **findings.json / summary.json / sbom.json:**
    - findings.json: `build_findings(stage4, None, stage5)` 재사용.
    - summary.json: 템플릿을 복사하지 않고 **필요한 필드를 직접 만든다**(D4, C4). KPI 패키지 수 1, severity는 stage4 기준, reachability는 stage5 기준, `trust = {scts:0, behavior:0, impact:0, weights, delta:0, status:"pending"}`, `sctsEvidence = {behavior: [], impact: []}`, trend는 1포인트. 숫자 0은 화면에 나오지 않는다(6장 pending 처리가 먼저 걸리기 때문). 타입 호환을 위한 자리 채움일 뿐이다.
    - sbom.json: stage2의 nav2_bringup 1행, `integrity: "tampered"` (D3).

| kind | 표시 이름 (ko / en) |
|---|---|
| finding_affects_file | 변조 파일 / affects file |
| configuration_consumed_by_node | 설정 소비 / config consumed by |
| node_publishes_topic | 발행 / publishes |
| node_subscribes_topic, topic_subscribed_by_node | 구독 / subscribes |
| package_runs_node | 실행 / runs |
| 그 밖의 kind | 원문 그대로 + 경고 로그 |

### 5-3. 결정성
- 같은 입력이면 출력 바이트가 같아야 한다. 정렬 키를 고정하고, `generated_at`은 stage5 값을 쓴다(현재 시각 쓰지 않음).

### 5-4. 변환기 자체 검증 (실패 시 종료 코드 1, D14)
1. 6개 run의 `packages`(경로·점수·상태)가 서로 같다 → `identicalRuns = 6`
2. 경로의 모든 엣지가 `graph.json`에 같은 `(src,dst,kind)`로 있고, v3 필드가 같다
3. 모든 상태값이 F12 목록 안에 있다
4. 출력 `stats.nodes/edges` = `graph_summary`, `findings[].impactScore` = stage5
5. 모든 그래프 엣지의 `from`/`to`가 노드 집합에 있다
6. 원본 stage5·graph의 sha256을 `source`에 기록한다

---

## 6. UI 변경 목록

| 파일 | 변경 | 단계 |
|---|---|---|
| `src/api/types.ts` | 4장 계약 | P0 |
| `src/pages/Impact.tsx` | ① 엣지 스타일: CONFIRMED 기본색, POSSIBLE 보라(`--high`) + "?" 표시, UNRESOLVED 회색 + "?" 표시 (구현 중 변경: 점선은 기존 경로 강조 애니메이션이 이미 쓰고 있고, `--med`는 강조색과 같은 파랑이라 구분이 안 됨) ② 범례를 데이터에 있는 타입·상태로만 동적 생성 ③ 경로 칩에 `evidenceStatus` 배지 추가 ④ finding 카드: impact_status, impact_score, risk_band, evidence_status ⑤ 한계 배너 ⑥ `kind==="demo"`면 "예시 데이터" 배지 ⑦ 증거 체인 Drawer: 엣지별 verification·observation·evidence 목록(type, artifact, locator, validation) | P0 |
| `src/i18n/dict.ts` | 새 문구 ko/en (7장) | P0 |
| `src/styles/swubom.css` | `.g-edge.v-possible`, `.v-unresolved`, 상태 배지 색 (기존 토큰 `--crit/--med/--good` 재사용, 다크·라이트 확인) | P0 |
| `Scts.tsx`, `Overview.tsx`, `Sidebar.tsx`, `Ticker.tsx`, `Telemetry.tsx`, `Reports.tsx` | `trust.status === "pending"`이면 숫자 대신 "미산출" 표시, 게이지 숨김, delta 숨김 (D4) | P0 |
| `src/pages/Assistant.tsx` | `nav2-e3`이면 안내 문구 (D12) | P0 |
| `src/pages/Overview.tsx` | (구현 중 추가) `kind==="crg_v3"`이면 요약 문구를 finding 단위로 세고 경로 근거 수준을 밝힌다. 기존 문구는 "검증된 경로"라고 단정하고 패키지 수를 finding 수처럼 써서 표현 규칙과 맞지 않음. 기존 워크스페이스 문구는 그대로 둠(C3) | P0 |
| `Assistant.tsx` | 재희 LLM `summary` 읽기 전용 카드 (D12) | P1 |
| `Impact.tsx` | 동작 근거 패널: E2 vs E3 p95, 목표 도달 시간 (출처: 세연 REPORT.md) + "동작 차이는 Gazebo 측정 결과" 문구 | P1 |
| `Impact.tsx` 또는 `Scts.tsx` | 검증 지표 패널: R0~R4, 평가 A/B/C (출처 명시) | P1 (선택) |
| `tests/smoke.mjs` | `nav2-e3` 선택 후 `/impact` 렌더 확인, 점선 엣지 존재 확인, 콘솔 에러 0 | P0 |

---

## 7. 화면 문구 (표현 규칙 적용)

| 위치 | ko | en | 지키는 규칙 |
|---|---|---|---|
| 경로 배지 (POSSIBLE) | 근거 수준: 가능 (POSSIBLE) | Evidence: POSSIBLE | 경로를 확정적으로 쓰지 않음 |
| 한계 배너 | 런타임 관측은 부분(partial) 캡처입니다. 관측되지 않은 경로는 판단할 수 없습니다. 전체 경로의 근거 수준은 POSSIBLE이며, 미검증 근거 {n}건이 남아 있습니다. | Runtime capture is partial; absent paths are inconclusive. All paths are POSSIBLE with {n} unverified evidence records. | 한계 명시 |
| POSSIBLE 엣지 툴팁 | 평가자가 제공한 소비 매핑입니다. 노드가 이 파일을 직접 읽었다는 관측 근거는 없습니다. | Evaluator-supplied consumer mapping; no observation that the node read this file directly. | consumer map 한계 |
| 동작 패널 (P1) | 실제 동작 차이(E3 p95 70% 감소)는 Gazebo 주행 측정 결과입니다. CRG는 E2·E3 모두 구조적으로 도달 가능하다고 판정합니다. | … | CRG가 동작 차이를 구분했다고 쓰지 않음 |
| 지표 패널 (P1) | Recall 60% (기존 평가) → 100% (입력 근거 보완 재검증). 알고리즘 성능 향상이 아닙니다. | … | 60% 유지, 원인 명시 |
| SCTS 미산출 | 이 워크스페이스의 SCTS는 아직 산출되지 않았습니다. | SCTS not yet computed for this workspace. | 다른 값 섞지 않음 |
| 예시 배지 | 예시 데이터 | Sample data | demo를 실측처럼 보이지 않게 |

금지 문구 (코드·문구 리뷰에서 검색): "확인되었다/확정", "성능 향상", "CRG가 … 구분", "공격 가능".

---

## 8. 작업 순서와 일정

| 순서 | 작업 | 산출물 | 시점 | 의존 |
|---|---|---|---|---|
| 0 | 작업 브랜치 생성, `cd dashboard && npm ci`, 기존 화면 스크린샷 7개 저장(C3 비교 기준) | 기준 스크린샷 | 11/28 | – |
| 1 | 변환기 + 자체 검증(5-4) + 단위 테스트(`tests/unit/test_export_crg_v3_dashboard.py`) | `ws/nav2-e3/*.json` | 11/28~29 | 0 |
| 2 | 워크스페이스 등록: `experiments/workspaces/nav2-e3/summary.json` 생성 → `export_dashboard.py --workspaces` 실행 → **기존 항목 diff가 0인지 확인**. diff가 생기면(원천 summary가 마지막 export 이후 바뀐 경우) 재생성 결과를 버리고 `workspaces.json`에 `nav2-e3` 항목만 추가한다. `nav2-e3`는 패키지 1개라 정렬상 `nav2` 뒤에 오므로 기본 워크스페이스는 바뀌지 않는다(F8) | `workspaces.json` | 11/29 | 1 |
| 3 | `types.ts` 확장 → `npm run build` 통과(기존 화면 무변화) | | 11/29 | 0 |
| 4 | Impact.tsx v3 표시 + css + dict | | 11/29 | 1, 3 |
| 5 | SCTS pending 처리 6곳 + demo 배지 + Assistant 안내 | | 11/29 | 3 |
| 6 | 스모크 테스트 확장·통과, 9-2 대조표 작성 | 검증 기록 | 11/29 | 4, 5 |
| — | **P0 완료 체크포인트 (11/29 밤)** | | | |
| 7 | 민서 SCTS 회신 반영 (D5 결정에 따라 값 넣기 또는 pending 유지) | | 회신 후 | 민서 |
| 8 | P1: 동작 패널, LLM 카드, 지표 패널 | | 11/30~12/1 | 6 |
| 9 | 시연 리허설 (민서 PiCar 흐름과 워크스페이스 전환 확인), 오프라인 `npm run build && npm run preview` | | 12/2 | 8 |

P0 범위를 못 끝내면 줄이는 순서: 지표 패널 → LLM 카드 → 동작 패널. **P0(데이터 연결, 상태 표시, SCTS 오염 방지)는 줄이지 않는다.**

---

## 9. 검증 계획

### 9-1. 자동
- 변환기 자체 검증(5-4)과 단위 테스트: 경로 6개, 노드 9개, 6열 배치, 엣지 병합, 알 수 없는 상태값이면 실패, 출력 결정성(두 번 실행해 바이트 비교)
- `npm run build` (타입 검사 포함)
- `npm run test:smoke` (확장분 포함)
- `export_dashboard.py --workspaces` 실행 전후 기존 항목 diff 0

### 9-2. 수동 대조표 (화면 값 ↔ 원본, 증빙으로 남김)

| 화면 항목 | 기대값 | 원본 위치 |
|---|---|---|
| 노드/엣지 | 195 / 347 | `stage5.graph_summary` |
| 후보 경로 | 6 (finding 2 × 3) | `packages.nav2_bringup[*]` |
| finding 점수 | 0.722 / 0.9604 | `impact_score` |
| impact_status | critical_interface_reachable ×2 | |
| 경로 근거 수준 | 6개 모두 POSSIBLE | `evidence_status` |
| Best path 엣지 상태 | CONFIRMED / POSSIBLE / CONFIRMED | `best_path.edges[*].verification_status` |
| 엣지 상태 집계 | CONFIRMED 320 · POSSIBLE 27 | `graph.json` |
| 미검증 근거 | 29 | `graph.json` evidence validation |
| 분석 모드·캡처 | runtime_observed_only · partial · driving | `analysis_mode`, `input_provenance.runtime_capture` |
| SCTS | 미산출 (Nav2 값 0.65가 아님) | D4 |

### 9-3. 시각 확인
다크/라이트 × ko/en × 1440/1100/700px. 점선 엣지 구분, 칩 겹침 없음, 배지 대비.

---

## 10. 위험과 대응

| 위험 | 대응 |
|---|---|
| 민서 SCTS 회신이 늦거나, v2.1이라 게이지와 맞지 않음 (F6) | pending 상태로 시연한다. v2.1을 쓰기로 하면 P1에서 6요소 막대 표시를 별도로 추가한다(기존 게이지에 넣지 않음) |
| 칩·라벨 겹침 (열 6개) | 라벨 18자 제한, 열 간격 148. 그래도 겹치면 y 간격을 늘리고 캔버스 높이를 조정 |
| 스모크 테스트용 playwright 브라우저 미설치 | `npx playwright install chromium`. 오프라인 부스에서는 실행하지 않아도 됨 |
| 은아·재희가 CRG 결과를 다시 내보냄 | 변환기를 다시 실행하고 9-2를 다시 대조. 출처 커밋이 `source.commit`에 남는다 |
| `/bond` 경로 해석 질문 (D9) | 재희 답을 받기 전에는 툴팁 없이 원문 그대로 표시 |
| 기존 워크스페이스 회귀 | 단계 0의 기준 스크린샷과 비교, 데모 배지 외 변화 0 |
| 되돌리기 | 모든 변경은 새 필드 optional + 새 워크스페이스 추가라서, `ws/nav2-e3/`와 workspaces 항목만 지우면 원래 상태로 돌아간다 |

---

## 11. 팀 확인 필요 (기본값으로 진행 중)

| 대상 | 질문 | 기본값 |
|---|---|---|
| 민서 | E3 run_01(R4 B3) SCTS 계산, 그리고 표시할 SCTS 버전 | pending (D4, D5) |
| 재희 | `/bond` 경유 대안 경로의 해석 | 원문 그대로 표시 (D9) |
| 팀 | 새 워크스페이스 이름 "Nav2 · E3 변조 재검증" | 그대로 |
| 팀 | Assistant 화면의 LLM 카드를 시연에 쓸지 | P1에서 만들고 시연 여부는 리허설 때 결정 |

---

## 12. 진행 결과 (2026-11-28)

| 단계 | 상태 | 커밋 |
|---|---|---|
| P0 (단계 0~6) | 완료 | `e29b274` |
| P1 (동작 패널·LLM 카드·지표 패널) | 완료 | 이 문서와 같은 커밋 |
| 단계 7 (민서 SCTS 반영) | 대기: 회신 전까지 pending 표시 | – |
| 단계 9 (시연 리허설) | 12/2 예정 | – |

**완료 기준 확인**

| # | 결과 |
|---|---|
| C1 | 변환기 자체 검증과 단위 테스트 6개 통과. 노드 195/엣지 347, 점수 0.722/0.9604, 경로 6개 모두 POSSIBLE, 엣지 CONFIRMED 320·POSSIBLE 27, 미검증 근거 29/349가 화면과 원본에서 같음 |
| C2 | 상태 계산 로직 없음. 엣지·경로 상태는 `paths[].edges`와 `evidence_status`를 그대로 복사 |
| C3 | 기존 워크스페이스 7개 × 화면 6개 = 42장 비교. 35장은 상단 티커를 빼면 픽셀이 같고, Impact 7장은 "예시 데이터" 배지만 다름(7장 모두 차이 픽셀 35,111로 같음) |
| C4 | `nav2-e3` 화면에 SCTS 숫자 없음, Nav2 값 0.65 미노출 (스모크 테스트로 확인) |
| C5 | Overview 요약을 v3 전용으로 분리("검증된 경로" 단정 제거). B2≠B3이면 변환기가 실패하도록 해서 지표 설명 문구와 데이터가 어긋나지 않게 함 |
| C6 | `npm run build`, `npm run test:smoke`([4] nav2-e3 항목 포함) 통과. 다크/한국어, 라이트/영어, 1440/1100/700px 확인 |

**구현 중 바뀐 점**
- POSSIBLE 표시: 점선 대신 보라(`--high`) + "?" 표시 (6장 참고)
- P1 데이터(behavior/llm/validation)는 `impact.json` 안에 넣음. 별도 파일로 두면 다른 워크스페이스에서 404가 콘솔 오류로 찍힘
- LLM 원본 5개 파일을 `docs/week8_seyeon_prep/llm_r4/`로 복사 (재희 zip의 SHA256SUMS로 확인)
- Overview 요약 v3 분기 추가 (6장 표)

**남은 확인 (11장)**: 민서 SCTS, 재희 `/bond` 해석, 워크스페이스 이름.

**재생성 방법**
```bash
python3 scripts/export_crg_v3_dashboard.py          # 입력 → dashboard/public/data/ws/nav2-e3/
python3 -m pytest -q tests/unit/test_export_crg_v3_dashboard.py
cd dashboard && npm run build && npm run test:smoke
node tests/capture_ws.mjs <폴더>                    # 회귀 비교용 스크린샷
```

## 13. 시연 전 점검 수정 (11/28, P1 이후)

시연 중 모순·오작동 점검에서 나온 A~D 항목을 수정했다. 스모크 테스트에 항목별 확인을 추가했다 (A·B·C·D 접두어).

| 묶음 | 내용 |
|---|---|
| A 주장 모순 | 예시 그래프 안내·실측 숫자 줄(A1), 어시스턴트 "예시 대본" 표시(A2), "검증된 경로"→"도달 가능한 경로"·격리 0건이면 완화 문구 숨김·리포트 요약에 POSSIBLE/SCTS 미산출 반영(A3), NIS 리포트 없는 워크스페이스는 "NIS · 미산출"(A4), 경로 칩 "구조적 도달"(A5), finding 카드에 Stage 4 심각도 행(A6) |
| B 숫자 불일치 | 사이드바 핵심 인터페이스 = 등록 인터페이스 수(B3), 설정 스냅샷은 현재 스캔만(B4), scannedAt 을 KST 로 변환(B6, nav2-e3 03:59Z→12:59 KST), 추이 차트 x축 스캔 번호·y축 자동·"12주" 제거(B7), 스캔 칩 "LIVE" 제거(B8) |
| C 동작 실패 | SBOM 내보내기가 CycloneDX JSON 인지 검사(C1, SPA 폴백 HTML 저장 방지), PDF 정적 대체는 정상 안내·실패 원인 구분·PDF 없는 워크스페이스는 버튼 비활성(C2), 연결 안 된 설정 컨트롤 비활성(C4). C3(⌘K PyYAML 검색 없음)은 A1·A2 로 모순이 사라져 수정하지 않음 |
| D 화면 | 동작 표 run 별 세로 표시(D1), 조치 카드 제목에 finding 종류(D2, 변환기 `_distinct_action_titles`), 실행 표면 "범위 밖" 안내(D3, `runtimeSurfaceMeasured: false`), 영어 공백(D4) |

참고: 이 VM 에는 `.venv`·uvicorn 이 없어 실시간 PDF API(`npm run api`)를 실행할 수 없다. 시연에서는 미리 만든 PDF 가 제공된다.

## 14. 남은 개발 1~5 (11/28)

| # | 내용 | 확인 |
|---|---|---|
| 1 | `export_dashboard.py --ws <id>` 는 **export 한 워크스페이스 행만 갱신**하고 나머지 행은 기존 `workspaces.json` 그대로 둔다(`merge_workspace_rows`). 전에는 `demo/analyze.sh` 를 돌릴 때마다 오래된 `experiments/workspaces/*/summary.json` 으로 목록 전체를 다시 만들어 nav2 진단 6→4, NIS 99.1→94.3, `nav2-e3` 이름 소실이 생겼다 | 단위 테스트 2개, 실제 PiCar 흐름에서 다른 행 8개 모두 동일 |
| 2 | PiCar 시연 흐름 실행: `baseline.sh → tamper.sh → analyze.sh → restore.sh` (이 VM 의 `~/picar_ros2_ws`). 진단 1→3, SCTS 0.71→0.47, 화면 에러 0. 같은 패키지 finding 2건이 같은 제목의 조치 카드로 나오던 문제는 공용 `build_actions` 에서 수정(패키지당 1건이면 제목 그대로). 실행 후 PiCar 워크스페이스는 재빌드로 복구, 생성 데이터는 되돌림 | 스크린샷 확인 |
| 2-결정 | **PiCar 영향 경로는 예시 그래프("예시" 표시)로 둔다.** PiCar stage5 는 CRG v2 형식(schema 1.0, 엣지에 verification/evidence 없음)이라 v3 변환기를 쓰려면 대시보드가 근거 상태를 만들어내야 한다(C2 위반) | — |
| 3 | 그래프 엣지 클릭(또는 Enter) → 그 엣지 하나의 근거 서랍 + 그 엣지가 포함된 경로 목록 | 스모크 |
| 4 | 민서 SCTS 회신 반영 경로: `--scts-json <파일>` (형식 `scts_input_template.json`). `2factor` 는 기존 화면, `v2.1` 은 요소별 막대 화면(종합 현황·SCTS). 값은 그대로 옮기고 형식 오류는 실패 | 단위 테스트, 스모크(fixture) |
| 5 | 동작 패널에 E1 vs E3 주행 영상(7주차 RViz 녹화, 측정 실행 아님). 변환기가 README 의 SHA-256 을 확인하고 `public/media/` 로 복사, 15초 프레임을 포스터로 생성 | 스모크(파일 제공) |

주의: 영상은 H.264 다. 시연 브라우저는 Chrome/Edge 를 쓴다(Playwright 기본 Chromium 은 H.264 재생 불가라 스모크는 파일 제공까지만 확인).
