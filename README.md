# ROS2 로봇 소프트웨어 공급망 보안을 위한 이종 의존성 기반 SBOM 통합 관리 플랫폼

[PBL SWUBOM Team] ROS2 워크스페이스의 이종 의존성(ROS/apt/pip)을 자동 분류하여 CycloneDX SBOM을 생성하고,
CVE 매핑부터 영향 노드 추적까지 수행하는 공급망 보안 파이프라인 제작 프로젝트.

## Members

| 김민서 | 문은아 | 한재희 | 방세연 |
|---|---|---|---|

## Overview

![Pipeline](image/pipeline.png)

## Structure

```text
SWUBOM-Project/
├── .devcontainer/                # Dev Container entrypoint
├── .github/workflows/            # CI/CD
├── ros2_sbom/                    # Core domain logic
│   ├── collectors/               # Stage 1: metadata collection
│   ├── resolver/                 # Stage 2: Algorithm 1, purl generation
│   ├── parsers/                  # Scan/manifests result parsers
│   ├── sbom/                     # Stage 3: CycloneDX generation
│   ├── analyzer/                 # Stage 3.5 / 4 / 4.5: rules, SCTS
│   ├── vulns/                    # Stage 4 (CVE track): OSV-based matching
│   ├── impact/                   # Stage 5: static/dynamic NTR analysis
│   ├── report/                   # Report: SCTS calculator, PDF report
│   ├── services/                 # Pipeline orchestration
│   ├── models/                   # Shared data models
│   ├── llm/                      # LLM client (Qwen via Ollama/API)
│   └── utils/                    # Config/path helpers
├── api/                          # FastAPI backend
│   ├── routers/
│   ├── schemas/
│   └── dependencies/
├── frontend/                     # Web UI
│   └── src/
│       ├── components/
│       ├── pages/
│       └── lib/
├── viz/                          # Streamlit visualization
│   ├── pages/
│   ├── components/
│   └── data_access/
├── scripts/                      # Reproducibility scripts
├── config/                       # Pipeline config
├── data/                         # Ground truth
├── tests/                        # unit / integration / api
├── docs/                         # Architecture & cleanup notes
├── output/                       # Experiment outputs (.gitignore)
├── Dockerfile
├── entrypoint.sh
├── pyproject.toml
└── requirements.txt
```

Stage mapping:

| Stage | Directory | Core Contribution |
|---|---|---|
| Stage 1 | `collectors/` | Heterogeneous metadata collection |
| Stage 2 | `collectors/` + `resolver/` | Algorithm 1, purl (orchestrated by `CollectorService`) |
| Stage 3 | `sbom/` | CycloneDX generation + CVE enrichment |
| Stage 3.5 | (LLM merge script) | Merge Colab LLM classification into Stage 2 |
| Stage 4 | `analyzer/` + `vulns/` | Rule-based findings + OSV CVE matching |
| Stage 4.5 | `analyzer/scts.py` | SCTS six-dimension aggregation |
| Stage 5 | `impact/` | NTR (Node-to-Reach) impact analysis |
| Report | `report/` | Final SCTS + Security Analysis Report |
| Common | `models/`, `llm/`, `services/`, `utils/`, `parsers/` | Support modules |

> **Stage 2 배치 참고:** README 초기에는 Stage 2를 `resolver/`로만 표시했으나, 실제로 Algorithm 1(의존성 분류) + purl enrich는 `collectors/collector_service.py`에서 rosdep 해석 직후 함께 처리된다. `resolver/purl.py`, `resolver/unknown_classifier.py` 등이 여기서 호출되는 구조.

## Environment

| Item | Version |
|---|---|
| OS | Ubuntu 22.04 LTS |
| ROS2 | Humble |
| Python | 3.10 |

Tools used in the project:

| Tool | Version |
|---|---|
| Grype | 0.110.0 |
| Syft | 1.42.4 |
| Trivy | 0.69.3 |

## Quick Start

### Dev Container

```bash
git clone git@github.com:ROS2-SWUBOM/SWUBOM-Project.git
cd SWUBOM-Project
```

VS Code에서 저장소를 연 뒤 `Reopen in Container`를 선택하면 된다.

### Local

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
pip install -e .
```

ROS2 Humble, Grype, Syft, Trivy는 로컬 환경에 별도 설치가 필요하다.

## Test

```bash
pytest -q
```

## Documentation

프로젝트 구조와 정리 계획은 `docs/` 폴더 참조:

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — 파이프라인 흐름, 모듈 지도, 데이터 모델
- [`docs/CODE_INVENTORY.md`](docs/CODE_INVENTORY.md) — 파일별 상태 라벨
- [`docs/CLEANUP_TASKS.md`](docs/CLEANUP_TASKS.md) — 우선순위별 정리 작업 목록
