# Code Inventory

`unknown-injection` 브랜치 기준. 파일별 한 줄 요약 + 라인 수 + 상태 라벨.

**상태 라벨:**
- ✅ **완성** — 실제 파이프라인에서 동작하고 테스트가 붙어 있거나 실사용 중
- 🟡 **부분구현** — 동작하지만 TODO 있거나 일부 케이스 미커버
- ⚫ **스텁** — 함수/클래스 껍데기만 있고 실제 로직 없음
- 🗑 **정리 대상** — 삭제/이동/중복 제거 필요 (`CLEANUP_TASKS.md` 참조)

---

## 최상위 (루트)

| 파일 | 라인 | 상태 | 요약 |
|---|---:|:---:|---|
| `README.md` | — | ✅ | 프로젝트 개요, 팀원, 구조, Quick Start |
| `Makefile` | 23 | ✅ | install/test/lint/format/clean 타깃 |
| `Dockerfile` | 88 | ✅ | 5-stage 빌드 (ROS Humble + Grype/Syft/Trivy + Nav2 소스 빌드까지) |
| `entrypoint.sh` | 6 | ✅ | ROS + venv source 후 CMD 실행 |
| `pyproject.toml` | 30 | ✅ | 패키지 메타/의존성/pytest 옵션 |
| `requirements.txt` | — | ✅ | pip 의존성 |
| `.gitignore` | 20 | ✅ | output/, venv, 스캔 결과 등 |
| `.envrc` | 4 | ✅ | direnv: venv + ROS 소스 |
| `.envrc.backup` | 4 | 🗑 | `.envrc`와 동일 |
| `.envrc.backupp` | 4 | 🗑 | `.envrc`와 동일 (오타 파일명) |
| `.envrc_back` | 0 | 🗑 | **빈 파일** |
| `.envrc_backupp` | 4 | 🗑 | `.envrc`와 동일 (오타 파일명) |
| `test_classifier.py` | 22 | 🗑 | 루트에 있는 임시 테스트 — `tests/unit/`으로 이동 or 삭제 |
| `syft_result.json` | — | 🗑 | `.gitignore`에 있으나 커밋됨 (`git rm --cached`) |
| `trivy_result.json` | — | 🗑 | `.gitignore`에 있으나 커밋됨 (`git rm --cached`) |

---

## `ros2_sbom/` — 코어 도메인 (8,335 LOC)

### `collectors/` — Stage 1: 메타데이터 수집

| 파일 | 라인 | 상태 | 요약 |
|---|---:|:---:|---|
| `__init__.py` | 1 | ✅ | docstring만 |
| `collector_service.py` | 271 | ✅ | **Stage 1의 오케스트레이터.** package/install/rosdep 수집 → merge → security enrich → purl enrich. Stage 2 purl 처리도 여기서. |
| `package_parser.py` | 192 | ✅ | `package.xml` 파서 (catkin_pkg 사용). buildtool/build/exec/test 분리. |
| `install_collector.py` | 169 | ✅ | `install/` 디렉토리 스캔. colcon 산출물, executables, libraries, msg 정의 판별. |
| `rosdep_parser.py` | 326 | ✅ | rosdep key → apt/pip/ros 해석. `base.yaml`/`python.yaml` 파싱 + rosdistro Humble 조회. |
| `runtime_surface_collector.py` | 288 | ✅ | 패키지의 실행 표면(executables, libraries, launch, plugin XML, python, msg) 수집. |
| `hash_collector.py` | 198 | ✅ | 파일 SHA256 계산 + baseline 비교. `FileHashEntry` 생성. |
| `baseline_collector.py` | 15 | ⚫ | **스텁.** `load_apt_baseline`이 항상 `None`. TODO 주석 있음. |
| `static_ros_interface_extractor.py` | 179 | ✅ | Python AST 기반 pub/sub/service/action 추출. Stage 5 도달성 근거. |
| `cpp_ros_interface_extractor.py` | 519 | ✅ | **C++ 정규식 기반 인터페이스 추출.** 파일 최대 크기. Nav2가 C++이라 중요. |
| `runtime_graph_collector.py` | 174 | ✅ | 실행 중 ROS graph에서 `ros2 node info` 파싱 → runtime_graph.json |
| `package_url.py` | 170 | ✅ | purl 유틸의 얇은 래퍼. `resolver/purl.py`로 위임. |

### `resolver/` — Stage 2: 분류 + purl

| 파일 | 라인 | 상태 | 요약 |
|---|---:|:---:|---|
| `__init__.py` | 1 | ✅ | docstring만 |
| `purl.py` | 237 | ✅ | **purl 생성 핵심.** ecosystem 매핑, name/version 정규화, stage2 데이터 enrich. |
| `unknown_classifier.py` | 106 | ✅ | Unknown 패키지 요약 생성 + LLM(Qwen) 분류 호출. |
| `security_enricher.py` | 100 | ✅ | `SecurityStatus` 생성 (provenance/integrity/runtime_surface/behavior_evidence 판단). |
| `graph_builder.py` | 60 | ✅ | 의존성 그래프 엣지 생성 (Stage 5의 VDGraph와 별개). |
| `classifier.py` | ~60 | 🟡 | `PackageClassifier` 클래스. 실사용은 `test_classifier.py`뿐 — 정말 필요한지 확인 필요. |
| `algorithm1.py` | 4 | ⚫ | **스텁.** 함수 하나가 `{"status": "scaffolded"}`만 반환. 실제 로직은 `collector_service`에 분산되어 있음. |
| `purl_factory.py` | 3 | 🟡 | `purl.py`의 심볼 re-export만. 사실상 alias 파일. |

### `sbom/` — Stage 3: CycloneDX 생성

| 파일 | 라인 | 상태 | 요약 |
|---|---:|:---:|---|
| `__init__.py` | 1 | ✅ | docstring만 |
| `sbom_generator.py` | ~90 | ✅ | Stage 2 metadata → CycloneDXBOM (재희 담당) |
| `cve_enricher.py` | 170 | ✅ | 각 component의 purl로 OSV 조회 → vulnerabilities 필드 채움 (은아 담당) |
| `supply_chain_mapper.py` | ~100 | ✅ | Stage 2 supply-chain 메타 → CycloneDX properties |
| `ros2_property_mapper.py` | ~90 | ✅ | ROS2 runtime surface 메타 → CycloneDX properties |

### `analyzer/` — Stage 3.5 / 4 / 4.5: 분석

| 파일 | 라인 | 상태 | 요약 |
|---|---:|:---:|---|
| `__init__.py` | 1 | ✅ | docstring만 |
| `static_evidence_extractor.py` | 234 | ✅ | 패키지 dict → `EvidenceItem[]` (network keyword, subprocess, launch pattern 등). finding 판정은 안 함. |
| `context_rule_engine.py` | 251 | ✅ | `finding_rules.yaml` 룰 평가 → `FindingReport[]`. Stage 4의 핵심 엔진. |
| `behavior_findings.py` | ~40 | ✅ | `ContextRuleEngine`을 감싼 얇은 wrapper. Stage 4 진입점. |
| `integrity_findings.py` | ~50 | ✅ | 무결성(hash mismatch 등) finding 생성. |
| `scts.py` | 127 | 🟡 | `SCTSAggregator`가 6차원 가중 평균으로 SCTS 산출. 최상단 `calculate_scts()` 함수 1개는 스텁 (실제 안 쓰임 — 삭제 대상). |
| `baseline.py` | 5 | ⚫ | **스텁.** `compare_baselines()`가 상수 dict만 반환. |
| `completeness.py` | 5 | ⚫ | **스텁.** 위와 동일. |

### `vulns/` — Stage 4 CVE 트랙

| 파일 | 라인 | 상태 | 요약 |
|---|---:|:---:|---|
| `__init__.py` | 1 | ✅ | docstring만 |
| `matcher.py` | 214 | ✅ | pip 패키지 → OSV.dev → `VulnerabilityMatch[]`. requirements.txt와 stage2 metadata 두 입력 지원. |
| `osv_client.py` | 124 | ✅ | OSV.dev 조회 + 로컬 캐시 (표준 라이브러리만). |
| `models.py` | 222 | ✅ | `VulnerabilityMatch`, `VulnerabilityReport` + OSV 응답 정규화 헬퍼. |

### `impact/` — Stage 5: 영향 분석

| 파일 | 라인 | 상태 | 요약 |
|---|---:|:---:|---|
| `__init__.py` | 3 | ✅ | `VDGraph`, `analyze_static_impact` re-export |
| `vd_graph.py` | 806 | ✅ | **파일 최대 크기.** Vehicle Dependency Graph 구축, Dijkstra 유사 경로 탐색, critical interface 매칭. |
| `input_contract.py` | 300 | 🟡 | 입력 3종 계약 검증 (fail-fast). **`load_json`, `load_yaml`이 각각 2번 정의됨** (279/287, 283/291) — 중복 제거 필요. |
| `static.py` | 194 | ✅ | `analyze_static_impact` — VDGraph를 이용한 Top-K 경로 분석. |
| `dynamic.py` | 5 | ⚫ | **스텁.** `analyze_dynamic_impact()`가 상수 dict만 반환. |

### `report/` — 최종 리포트

| 파일 | 라인 | 상태 | 요약 |
|---|---:|:---:|---|
| `__init__.py` | 0 | 🟡 | 빈 파일. docstring 추가 권장. |
| `scts_calculator.py` | 223 | ✅ | Stage 4 behavior_trust × Stage 5 impact_trust → 최종 SCTS. 가중치 튜닝 대상 (`experiments/scripts/sensitivity_check.py`에서 사용). |
| `security_report_generator.py` | 457 | ✅ | Security Analysis Report 생성 (Executive summary, findings, critical reach, SCTS, 권고). |

### `models/` — 데이터 계약

| 파일 | 라인 | 상태 | 요약 |
|---|---:|:---:|---|
| `__init__.py` | 1 | ✅ | docstring만 |
| `package.py` | 216 | ✅ | `Package`, `DependencyEntry`, `MaintainerEntry`, `ResolvedDependency` — Stage 1/2 계약 |
| `runtime_surface.py` | 117 | ✅ | `RuntimeSurface`, `RuntimeSurfaceDiff` — 세연이 채움 |
| `baseline.py` | 30 | ✅ | `FileHashEntry`, `BaselineInfo` |
| `security_status.py` | ~80 | ✅ | 재희가 채우는 보안 상태 스키마 (LLM 결과 포함) |
| `sbom.py` | 132 | ✅ | CycloneDX BOM/Component/Vulnerability 등 |
| `finding.py` | 289 | ✅ | `EvidenceItem`, `FindingReport`, `FindingCollection` — Stage 4 공용 계약 |
| `impact.py` | 435 | ✅ | Stage 5 전 모델 — `ImpactPath`, `ImpactFactor`, `ImpactResult`, `CoverageReport`, `GraphSummary` 등 (은아 스키마) |
| `project.py` | 10 | 🟡 | `ProjectContext` 하나뿐, 실사용 여부 불명. |

### 기타 서브패키지

| 파일 | 라인 | 상태 | 요약 |
|---|---:|:---:|---|
| `__init__.py` | 3 | ✅ | 버전 정보 |
| `llm/qwen_client.py` | 117 | ✅ | Ollama/API 두 모드 지원. `USE_OLLAMA=true`로 로컬. |
| `parsers/` | — | ⚫ | **빈 폴더** — Syft/Trivy 결과 파서 예정지. 현재 미구현. |
| `services/pipeline.py` | 6 | ⚫ | **스텁.** `get_pipeline_status()`가 상수만 반환. |
| `services/__init__.py` | 1 | ✅ | docstring만 |
| `schemas/ros2_sbom_schema.json` | 0 | ⚫ | **빈 파일.** |
| `utils/config.py` | ~20 | ✅ | `load_pipeline_config` YAML 로더. |
| `utils/__init__.py` | 1 | ✅ | docstring만 |

---

## `scripts/` — Stage 실행 CLI (1,954 LOC)

| 파일 | 라인 | 상태 | 요약 |
|---|---:|:---:|---|
| `fetch_rosdep.py` | ~150 | ✅ | rosdep DB + rosdistro 다운로드. 최초 1회. |
| `run_stage1.py` | 43 | ✅ | Stage 1 (실제로는 1+2 함께). |
| `fix_stage2_plugin_contamination.py` | ~200 | ✅ | plugin XML 경로 오염 교정 (데이터 품질). |
| `run_stage3.py` | 95 | ✅ | SBOM + CVE 보강. argparse. |
| `run_stage3_5.py` | 60 | ✅ | Colab LLM 결과 병합. |
| `extract_unknown_packages.py` | ~80 | ✅ | Unknown 패키지 요약 → Colab 업로드용 JSON. |
| `run_stage4.py` | 207 | ✅ | Stage 4 finding 생성 + severity/finding_id/package별 요약 출력. |
| `run_stage_cve.py` | ~120 | ✅ | pip CVE 매칭 (별도 트랙). |
| `run_stage4_5.py` | 86 | ✅ | SCTS 6차원 집계 → `scts_report.json` |
| `run_stage5.py` | 102 | ✅ | Stage 5 impact 분석 (mode=static/runtime/hybrid). |
| `collect_runtime_graph.py` | ~130 | ✅ | 실행 중 ROS graph 캡쳐 → runtime_graph.json |
| `extract_static_interfaces.py` | ~250 | ✅ | Python 소스에서 정적 인터페이스 추출 → runtime_graph.json |
| `run_d2_overlay.py` | ~400 | ✅ | **D2 실험 러너.** Synthetic unknown overlay. |
| `grade_cve_fixture.py` | ~100 | ✅ | CVE fixture 자동 채점. |
| `generate_pdf_report.py` | ~230 | ✅ | 최종 리포트 CLI (SBOM + Security Analysis). |

---

## `tests/` — 테스트 (2,438 LOC, 18 파일)

| 폴더 | 파일 수 | 상태 | 비고 |
|---|---:|:---:|---|
| `tests/unit/` | 13 | ✅ | 대부분의 코어 모듈 커버 |
| `tests/evaluation/` | 4 | ✅ | Stage 5 시나리오 러너 + 양성/음성 평가 |
| `tests/integration/` | 0 | ⚫ | **빈 폴더** |
| `tests/api/` | 0 | ⚫ | **빈 폴더** |
| `tests/conftest.py` | — | ✅ | pytest fixture 공용 |

### `tests/unit/` 개별

| 파일 | 테스트 대상 |
|---|---|
| `test_config.py` | `utils/config.py` |
| `test_package_import.py` | 패키지 import 스모크 테스트 |
| `test_pipeline_structure.py` | 파이프라인 스캐폴딩 검증 |
| `test_package_url.py` | `collectors/package_url.py` |
| `test_hash_collector.py` | `collectors/hash_collector.py` |
| `test_runtime_surface_collector.py` | `collectors/runtime_surface_collector.py` |
| `test_runtime_graph_collector.py` | `collectors/runtime_graph_collector.py` |
| `test_static_ros_interface_extractor.py` | Python 인터페이스 추출 |
| `test_cpp_ros_interface_extractor.py` | C++ 인터페이스 추출 |
| `test_static_evidence_extractor.py` | Stage 4 evidence |
| `test_ros2_property_mapper.py` | SBOM property 매퍼 |
| `test_vd_graph.py` | Stage 5 그래프 |
| `test_d2_overlay_scoring.py` | D2 실험 채점 |

### `tests/evaluation/` 개별

| 파일 | 역할 |
|---|---|
| `test_stage5_eval.py` | Stage 5 양성 시나리오 |
| `test_stage5_eval_negative.py` | Stage 5 음성 시나리오 |
| `eval_scenario_runner.py` | 시나리오 러너 헬퍼 |
| `eval_stage5_runner.py` | Stage 5 배치 러너 |

---

## `experiments/` — 논문/평가 코드 (2,163 LOC, 19 파일)

| 폴더/파일 | 상태 | 비고 |
|---|:---:|---|
| `experiments/d2/fixtures/` | ✅ | Synthetic unknown 주입 (Python `.py`, C++ `.cpp`) + ground truth JSON |
| `experiments/paper_metrics/cve_validation_metrics.py` | ✅ | CVE 매칭 정확도 지표 (6,640 bytes) |
| `experiments/vulnerability_fixtures/pyyaml_cve_2020_14343/` | ✅ | 재현용 취약점 fixture |
| `experiments/workspaces/nav2_injected/` | ✅ | Fixture 주입된 Nav2 워크스페이스 |
| `experiments/stage5/README.md` | ✅ | 문서 (11,582 bytes) |
| `experiments/stage5/ablation_impact_score.py` | ✅ | Impact 점수 ablation |
| `experiments/stage5/build_d2_dataset.py` | ✅ | D2 데이터셋 구축 |
| `experiments/stage5/compare_cpp_vs_runtime.py` | ✅ | C++ vs runtime 비교 |
| `experiments/stage5/label_cpp_precision.py` | ✅ | C++ topic precision 라벨링 |
| `experiments/stage5/make_cpp_precision_worksheet.py` | ✅ | 라벨링 워크시트 생성 |
| `experiments/stage5/make_labeling_worksheet.py` | ✅ | 일반 라벨링 워크시트 |
| `experiments/stage5/measure_cpp_extraction.py` | ✅ | C++ 추출 성능 측정 (17,119 bytes) |
| `experiments/stage5/measure_real_nav2.py` | ✅ | 실제 Nav2 측정 |
| `experiments/stage5/verify_ground_truth.py` | ✅ | GT 검증 |
| `experiments/stage5/ablation_report.md` | ✅ | 결과 문서 |
| `experiments/stage5/real_nav2_report.md` | ✅ | 결과 문서 |
| `experiments/stage5/*.csv` | ✅ | 라벨링 데이터 |

---

## 프론트/API/시각화

| 폴더 | 상태 | 비고 |
|---|:---:|---|
| `api/app.py` | ⚫ | 스텁 (`{"app": "api scaffold"}` 반환) |
| `api/routers/` | ⚫ | 빈 폴더 (`.gitkeep`만) |
| `api/schemas/` | ⚫ | 빈 폴더 (`.gitkeep`만) |
| `api/dependencies/` | ⚫ | 빈 폴더 (`.gitkeep`만) |
| `frontend/src/components/` | ⚫ | 빈 폴더 |
| `frontend/src/pages/` | ⚫ | 빈 폴더 |
| `frontend/src/lib/` | ⚫ | 빈 폴더 |
| `viz/pages/` | ⚫ | 빈 폴더 (`.gitkeep`만) |
| `viz/components/` | ⚫ | 빈 폴더 (`.gitkeep`만) |
| `viz/data_access/` | ⚫ | 빈 폴더 (`.gitkeep`만) |

> **모두 `feature/dashboard` 브랜치에서 개발 중일 것으로 추정.** 그 브랜치 zip을 받아서 비교하면 됨.

---

## 정리 대상 요약

`CLEANUP_TASKS.md`에서 상세히 다룸. 여기선 개수만:

- 🗑 **정리 대상 (즉시)**: 8건 (백업 4 + envrc 백업들 + 루트 test + 커밋된 스캔 결과 2)
- ⚫ **스텁 (검토 후 삭제 또는 구현)**: 11건
- 🟡 **부분구현/불명확 (리팩토링)**: 6건
