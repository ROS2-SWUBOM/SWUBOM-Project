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
│   ├── analyzer/                 # Stage 3.5: SCTS and baseline comparison
│   ├── vulns/                    # Stage 4: CVE mapping
│   ├── impact/                   # Stage 5: static/dynamic NTR analysis
│   ├── services/                 # Pipeline orchestration
│   ├── models/                   # Shared data models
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
├── output/                       # Experiment outputs (.gitignore)
├── Dockerfile
├── entrypoint.sh
├── pyproject.toml
└── requirements.txt
```

Stage mapping:

| Stage | Directory |
|---|---|
| Stage 1 | `ros2_sbom/collectors` |
| Stage 2 | `ros2_sbom/resolver` |
| Stage 3 | `ros2_sbom/sbom` |
| Stage 3.5 | `ros2_sbom/analyzer` |
| Stage 4 | `ros2_sbom/vulns` |
| Stage 5 | `ros2_sbom/impact` |

| Stage | Directory | Core Contribution |
|---|---|---|
| Stage 1 | `collectors/` | Heterogeneous metadata collection |
| Stage 2 | `resolver/` | Algorithm 1, purl |
| Stage 3 | `sbom/` | CycloneDX generation |
| Stage 3.5 | `analyzer/` | SCTS |
| Stage 4 | `vulns/` | CVE mapping |
| Stage 5 | `impact/` | NTR |
| Common | `parsers/`, `services/`, `models/`, `utils/` | Support modules |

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
git clone https://github.com/banda59/SWUBOM-Project.git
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
