# ROS2 SBOM Project — Architecture

`unknown-injection` 브랜치 기준 (커밋 `901c11e`, 2026-07-16). 실질적으로 main 역할을 하는 개발 트렁크.

> **2026-11-28 갱신 (최종 통합):** 아래 본문은 7월 기준이다. 이후 바뀐 큰 줄기는 다음과 같다.
> - **Stage 5 → CRG v3** (`ros2_sbom/impact/vd_graph.py`, `models/impact.py`, `scripts/run_stage5.py`): 경로의 관계마다 근거 기록(출처·위치·관측 여부·검증 상태)과 근거 수준 `CONFIRMED / POSSIBLE / UNRESOLVED` 를 남긴다. 입력은 CVE 트랙과 **무결성 트랙**(Stage 4 `hash_mismatch` · `modified_known_package` → 영향 파일)이며, 런타임 ROS 그래프·설정 소비 매핑(consumer map)·process binding 을 근거로 쓴다. 평가·재검증: `experiments/week8/euna/`.
> - **대시보드**: `dashboard/` (React + Vite, 정적 JSON). 파이프라인 결과는 `scripts/export_dashboard.py --ws <id>`, CRG v3 재검증 결과는 `scripts/export_crg_v3_dashboard.py` 로 변환. 설명: `dashboard/README.md`.
> - 파이프라인 그림: `image/pipeline.svg`(원본) · `image/pipeline.png`.

---

## 1. 프로젝트가 하는 일 (한 문단)

ROS2 로봇 워크스페이스를 입력받아 **① 이종 의존성(ROS/apt/pip)을 자동 분류**해 CycloneDX SBOM을 만들고, **② CVE를 매핑**하고, **③ 취약점이 실제 로봇 제어(예: `/cmd_vel`)에 얼마나 도달할 수 있는지**를 정적/동적으로 추적한다. 최종 산출물은 SBOM(JSON) + Security Analysis Report(PDF/JSON) + SCTS 점수.

핵심 실험 대상은 **Nav2 (ROS2 Humble)** 이고, `experiments/workspaces/nav2_injected/`에 fixture 주입 워크스페이스가 있다.

---

## 2. 6-Stage 파이프라인

`README.md`와 각 모듈의 docstring, `scripts/run_stage*.py`의 실제 입출력 흐름을 종합.

```
[ROS2 워크스페이스 (~/ros2_ws/src, install)]
             │
             ▼
┌─────────────────────────────────────────────────────────────────┐
│ Stage 1 : collectors/                                          │
│   package.xml + install/ 스캔 + rosdep 해석 + runtime surface   │
│   + file hash + security_status                                 │
│   출력: output/stage1_metadata.json                              │
│         output/stage2_metadata.json (같은 파일, 편의상 복사)      │
└─────────────────────────────────────────────────────────────────┘
             │
             ▼
┌─────────────────────────────────────────────────────────────────┐
│ Stage 2 : collectors/ + resolver/                              │
│   CollectorService 안에서 Algorithm 1이 오케스트레이션됨:        │
│     rosdep 해석 → ecosystem 분류 → purl 생성                     │
│     unknown 패키지는 LLM(Qwen via Ollama)로 재분류               │
│   실제 파일: collectors/collector_service.py 가 흐름을 잡고     │
│              resolver/purl.py, resolver/unknown_classifier.py    │
│              가 각 단계를 담당                                    │
│   출력: stage2_metadata.json 갱신 (in-place)                     │
└─────────────────────────────────────────────────────────────────┘
             │
             ▼
┌─────────────────────────────────────────────────────────────────┐
│ Stage 3 : sbom/                                                │
│   SBOMGenerator → CycloneDX 기본 SBOM                            │
│   CVEEnricher   → OSV.dev 조회 후 vulnerabilities 필드 채움      │
│   출력: output/ros2_sbom.cdx.json                                │
└─────────────────────────────────────────────────────────────────┘
             │
             ▼
┌─────────────────────────────────────────────────────────────────┐
│ Stage 3.5 : LLM 결과 병합 (선택)                                │
│   Colab에서 돌린 LLM 분류 결과를 stage2에 합쳐 넣기               │
│   scripts/run_stage3_5.py                                        │
└─────────────────────────────────────────────────────────────────┘
             │
             ▼
┌─────────────────────────────────────────────────────────────────┐
│ Stage 4 : analyzer/ + vulns/                                   │
│   StaticEvidenceExtractor → 소스에서 evidence 추출              │
│   IntegrityFindingGenerator → 무결성 finding                     │
│   BehaviorFindingGenerator → ContextRuleEngine 통해              │
│                              config/finding_rules.yaml로 판정    │
│   출력: output/stage4_findings.json                              │
│                                                                 │
│   별도 트랙 (CVE): vulns/matcher.py + osv_client.py             │
│     pip 패키지에 대해 OSV.dev로 CVE 매칭                         │
│     scripts/run_stage_cve.py                                     │
└─────────────────────────────────────────────────────────────────┘
             │
             ▼
┌─────────────────────────────────────────────────────────────────┐
│ Stage 4.5 : analyzer/scts.py                                   │
│   6개 차원 가중 평균으로 SCTS 산출                               │
│   (provenance/integrity/runtime_surface/behavior_evidence/      │
│    dependency_completeness/impact_exposure)                     │
│   출력: output/scts_report.json                                  │
└─────────────────────────────────────────────────────────────────┘
             │
             ▼
┌─────────────────────────────────────────────────────────────────┐
│ Stage 5 : impact/                                              │
│   input_contract.validate_all → 입력 3종 계약 검증               │
│   VDGraph.build_from_stage2 → 패키지·인터페이스·finding 그래프   │
│   analyze_static_impact → Top-K 영향 경로 탐색                   │
│                                                                 │
│   critical interface (예: /cmd_vel) 는                          │
│     config/critical_interfaces.yaml로 정의                       │
│   출력: output/stage5_impact.json                                │
└─────────────────────────────────────────────────────────────────┘
             │
             ▼
┌─────────────────────────────────────────────────────────────────┐
│ Report : report/                                               │
│   SCTSCalculator → behavior_trust × impact_trust → 최종 SCTS    │
│   SecurityReportGenerator → Security Analysis Report             │
│   generate_pdf_report.py → PDF/Markdown 산출                     │
└─────────────────────────────────────────────────────────────────┘
```

각 스테이지의 실행 스크립트는 `scripts/run_stage*.py`로 통일되어 있고, 모두 argparse 기반이며 이전 스테이지 출력물을 `output/`에서 자동으로 찾는다. 표준 순서는:

```bash
python3 scripts/fetch_rosdep.py            # 최초 1회
python3 scripts/run_stage1.py              # Stage 1 + 2 (CollectorService가 함께 처리)
python3 scripts/fix_stage2_plugin_contamination.py   # 데이터 품질 교정
python3 scripts/run_stage3.py              # SBOM + CVE 보강
python3 scripts/run_stage3_5.py            # (선택) LLM 결과 병합
python3 scripts/run_stage4.py              # finding 생성
python3 scripts/run_stage_cve.py           # (별도) pip CVE 매칭
python3 scripts/run_stage4_5.py            # SCTS 6차원 집계
python3 scripts/run_stage5.py --mode static   # 영향 분석
python3 scripts/generate_pdf_report.py     # 최종 리포트
```

---

## 3. 데이터 흐름 요약

**입력**
- `~/ros2_ws/src/` — ROS2 워크스페이스 소스
- `~/ros2_ws/install/` — colcon 빌드 산출물
- `data/base.yaml`, `data/python.yaml` — rosdep 매핑 (fetch_rosdep으로 다운로드)
- `data/rosdistro_humble.json` — ROS Humble 패키지 목록
- `data/nav2_humble_gt.json` — Ground truth
- `config/*.yaml` — 파이프라인 설정 (finding rules, critical interfaces, allowlist)

**중간 산출물** (모두 `output/` 아래, gitignore)
- `stage1_metadata.json` / `stage2_metadata.json` (동일 내용)
- `ros2_sbom.cdx.json`
- `stage4_findings.json`
- `stage5_impact.json`
- `scts_report.json`
- `llm_classification_result.json` (Colab에서 받아옴)
- `unknown_packages.json` (Colab에 올릴 요약)
- `runtime_graph.json` (선택 — 실제 로봇 실행 시)

**최종 산출물**
- CycloneDX SBOM (JSON)
- Security Analysis Report (PDF/Markdown)

---

## 4. 디렉토리 지도

### `ros2_sbom/` — 코어 도메인 로직 (8,335 LOC, 60 파일)

| 서브패키지 | 스테이지 | 역할 |
|---|---|---|
| `collectors/` | Stage 1 + Stage 2 | 이종 메타데이터 수집(package.xml, install/, rosdep, runtime surface, file hash) 및 Stage 2 오케스트레이션 |
| `resolver/` | Stage 2 | purl 생성, 미상 패키지 LLM 분류 (Algorithm 1의 세부 단계) |
| `sbom/` | Stage 3 | CycloneDX SBOM 생성 + CVE 보강 |
| `analyzer/` | Stage 3.5 / 4 / 4.5 | evidence 추출, 룰 엔진, SCTS 6차원 집계 |
| `vulns/` | Stage 4 (CVE 트랙) | OSV 클라이언트 + CVE 매처 |
| `impact/` | Stage 5 | VDGraph + 정적/동적 NTR 분석 + 입력 계약 검증 |
| `report/` | Report | Security Analysis Report, PDF, 최종 SCTS |
| `models/` | 공통 | 스테이지 간 데이터 계약 (Package, FindingReport, ImpactPath 등) |
| `llm/` | 공통 | Qwen 클라이언트 (Ollama / API 두 모드) |
| `parsers/` | 공통 | 스캐너 결과 파서 (Syft/Trivy) — 현재 빈 폴더 (자리표) |
| `services/` | 공통 | 파이프라인 오케스트레이션 — 현재 자리표 |
| `utils/` | 공통 | 설정 파일 로더 |
| `schemas/` | 공통 | JSON 스키마 — 현재 빈 파일 (자리표) |

### 기타 최상위 폴더

| 폴더 | 용도 | 상태 |
|---|---|---|
| `scripts/` | Stage별 실행 CLI 15개 | 활발히 개발 중 |
| `config/` | 파이프라인/룰/인터페이스 YAML | 완성 |
| `data/` | rosdep DB, ground truth, rosdistro | 완성 (다수는 fetch_rosdep로 재생성) |
| `docs/` | 프로젝트 분석 문서 (이 파일 포함) | 진행 중 |
| `tests/` | pytest 스위트 | unit 13개, evaluation 4개, integration/api는 빈 폴더 |
| `experiments/` | 논문/평가용 실험 코드 | 활발 (Stage 5 관련이 대부분) |
| `api/` | FastAPI 백엔드 | **스캐폴딩만** — 실제 API 는 `scripts/dashboard_api.py` |
| `frontend/` | 웹 UI | **스캐폴딩만** — 실제 UI 는 `dashboard/` |
| `viz/` | Streamlit 시각화 | **스캐폴딩만** |
| `dashboard/` | React 대시보드 (시연용) | 완성 — `dashboard/README.md` |
| `demo/` | PiCar-B 변조 시연, 부스 설치·실행 스크립트 | 완성 — `docs/DEMO_SCRIPT.md` |
| `.devcontainer/` | Dev Container 설정 | 완성 |
| `.github/workflows/` | CI (ci.yml, publish.yml) | 완성 |
| `image/` | 파이프라인 그림 (`pipeline.svg` 원본, `pipeline.png`) | 완성 (11/28 CRG v3 반영) |

---

## 5. 파일별 담당자

각 파일의 담당자는 해당 파일의 **docstring 헤더**에 명시되어 있다. 예를 들어:

- `ros2_sbom/models/finding.py`의 docstring에는 "A(민서)·C(세연)가 이 파일의 EvidenceItem, FindingReport를 import해서 사용한다"라고 명시
- `ros2_sbom/models/security_status.py`에는 "재희(security_enricher.py)가 채움" 명시
- `ros2_sbom/impact/input_contract.py`에는 "Stage 5 입력 계약 검증 (은아 담당)" 명시

여러 사람이 함께 쓰는 데이터 모델(`models/`)에는 "채우는 주체" 코멘트로 각 필드의 담당이 표시되어 있다. 협업 구조가 시간에 따라 바뀔 수 있으므로, 최신 담당 정보는 각 파일의 docstring을 참조.

---

## 6. 핵심 데이터 모델 (`ros2_sbom/models/`)

스테이지 간 계약이므로 이 파일들만 이해해도 파이프라인의 뼈대가 잡힌다.

| 파일 | 핵심 dataclass | 어디서 채우고 어디서 쓰는지 |
|---|---|---|
| `package.py` | `Package`, `DependencyEntry`, `ResolvedDependency`, `MaintainerEntry` | Stage 1 (package_parser) → Stage 2 이후 전부 |
| `runtime_surface.py` | `RuntimeSurface`, `RuntimeSurfaceDiff` | runtime_surface_collector → security_enricher, static_evidence_extractor |
| `baseline.py` | `FileHashEntry`, `BaselineInfo` | hash_collector → security_enricher |
| `security_status.py` | `SecurityStatus` | security_enricher → SBOM 생성, finding 판정 |
| `sbom.py` | `CycloneDXBOM`, `CycloneDXComponent`, `CycloneDXVulnerability` 등 | SBOMGenerator → CVEEnricher → JSON 출력 |
| `finding.py` | `EvidenceItem`, `FindingReport`, `FindingCollection` | static_evidence_extractor → behavior/integrity generator → Stage 5 |
| `impact.py` | `ImpactStatus`, `RiskBand`, `PathEdge`, `ImpactPath`, `ImpactFactor`, `ImpactResult`, `CoverageReport`, `GraphSummary` | VDGraph + analyze_static_impact → SCTSCalculator, SecurityReport |
| `project.py` | `ProjectContext` | 현재 거의 사용 안 됨 (자리표) |

---

## 7. 설정 파일 (`config/`)

| 파일 | 무엇을 정의하는가 |
|---|---|
| `pipeline.yaml` | 워크스페이스/출력 경로, 스캐너 경로, API 설정 (Docker/컨테이너 기본값) |
| `finding_rules.yaml` | Stage 4 룰 엔진의 rule 정의 (7개 rule: network/subprocess/launch/obfuscation/native/plugin mismatch/runtime surface changed) |
| `allowlist.yaml` | 각 rule의 예외 패키지 목록 (rosbridge_server 등 정상 네트워크 사용 패키지) |
| `critical_interfaces.yaml` | Stage 5의 critical 인터페이스 (예: `/cmd_vel`은 criticality=critical, weight=1.0) |
| `test_mutation/*.py` | Stage 4 탐지율 검증용 mutation 스크립트 (README.md 있음) |

---

## 8. 외부 도구 의존성

Dockerfile에서 정리:

| 도구 | 용도 | 파이프라인 상 위치 |
|---|---|---|
| ROS2 Humble | 워크스페이스 실행/빌드 | Stage 1 (colcon), Stage 5 (선택적 runtime graph 수집) |
| Grype 0.110.0 | 취약점 스캔 (baseline) | 비교용 |
| Syft 1.42.4 | SBOM 생성 (baseline) | 비교용 (`syft_result.json`) |
| Trivy 0.69.3 | 취약점 스캔 (baseline) | 비교용 (`trivy_result.json`) |
| OSV.dev API | CVE 조회 | Stage 3 (CVEEnricher), Stage 4 (CVE 트랙) — 캐시 지원 |
| Ollama (Qwen) | Unknown 패키지 분류 | Stage 2 (선택) — `USE_OLLAMA=true` 환경변수로 활성화 |

---

## 9. 실험 계층 (`experiments/`)

논문/평가용이라 파이프라인 본체와 분리.

- `d2/fixtures/` — Synthetic unknown 주입 fixture (Python/C++)
- `stage5/` — Stage 5의 정확도 측정, ablation, C++ vs runtime 비교 (가장 큰 서브폴더)
- `paper_metrics/cve_validation_metrics.py` — CVE 매칭 정확도 측정
- `vulnerability_fixtures/pyyaml_cve_2020_14343/` — 재현용 취약점 fixture
- `workspaces/nav2_injected/` — fixture 주입된 Nav2 워크스페이스

`scripts/run_d2_overlay.py`가 실험 러너다.

---

## 10. 지금 알아둘 만한 특이사항

- **Stage 2가 `resolver/` 단독이 아니라 `collectors/` + `resolver/` 걸침.** `CollectorService.collect_all_metadata()`가 rosdep 해석 직후 이어서 `resolver/purl.py`의 `enrich_stage2_purls`와 `resolver/unknown_classifier.py`의 LLM 분류를 함께 호출한다. Algorithm 1은 하나의 파일이 아니라 이 오케스트레이션 흐름 자체다. `resolver/algorithm1.py`는 스텁으로 남아 있음(자리표).
- **Stage 1과 Stage 2의 파일 산출물이 사실상 같다.** `stage1_metadata.json`과 `stage2_metadata.json`은 동일 내용이 두 파일로 저장된다(편의상 복사). `run_stage2.py`는 존재하지 않고, 대신 `fix_stage2_plugin_contamination.py`로 데이터 품질 교정만 한다.
- **CVE는 두 곳에서 처리된다.** Stage 3의 `CVEEnricher`는 SBOM 컴포넌트에 vulnerability를 얹고, Stage 4의 `vulns/matcher.py`는 pip 패키지에 대해 별도 CVE 매칭 트랙을 돌린다.
- **정적 인터페이스 추출이 두 언어로 나뉜다.** `static_ros_interface_extractor.py`는 Python AST, `cpp_ros_interface_extractor.py`는 C++ 정규식. C++ 파일이 큼 (519 LOC) — 실제 Nav2가 대부분 C++이라 정확도가 파이프라인 신뢰성에 크게 기여.
- **Stage 5 입력 계약 검증이 명시적이다.** `input_contract.validate_all`이 fail-fast로 stage2/stage4/critical_config/runtime_graph 4종을 모두 검증한다. `SHA256`도 리포트에 기록.
- **API/Frontend/Viz는 실체 없음.** `feature/dashboard` 브랜치에서 개발 중일 것으로 보인다.
- **자리표(placeholder) 파일들이 있다.** `analyzer/baseline.py`, `analyzer/completeness.py`, `impact/dynamic.py`, `services/pipeline.py`, `resolver/algorithm1.py`, `collectors/baseline_collector.py`는 README의 Stage 매핑과 코드 구조 대응을 유지하기 위한 자리표. 파이썬 실행 시 호출되지 않는다. 상세 목록은 `CODE_INVENTORY.md` 참조.

---

## 11. 정리 · 리팩토링 우선순위 (요약)

자세한 목록은 `CLEANUP_TASKS.md` 참조.

**완료된 P0** (2026-07-19):
1. ✅ `.envrc.backup*` 4종 삭제
2. ✅ `syft_result.json`, `trivy_result.json` untrack
3. ✅ 루트의 `test_classifier.py` 삭제
4. ✅ `impact/input_contract.py`의 중복 함수 정의 제거

**남은 항목:**
5. 자리표 파일들에 "placeholder" 표시 주석 추가 (주석 정리 라운드에 함께)
6. 파일별 주석 정리 (큰 파일부터: `vd_graph.py`, `cpp_ros_interface_extractor.py`)
7. 스크립트 스타일 통일 (shebang, argparse, 로깅)
8. Type hint 일관성 (mypy 도입 검토)
