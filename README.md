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
├── .devcontainer/          # Dev Container entrypoint
├── .github/workflows/      # CI/CD
├── ros2_sbom/              # Core Python package
├── viz/                    # Streamlit visualization
├── api/                    # FastAPI backend
├── frontend/               # Web UI
├── scripts/                # Reproducibility scripts
├── config/                 # Pipeline config
├── data/                   # Ground truth
├── tests/                  # Test suite
├── output/                 # Experiment outputs (.gitignore)
├── Dockerfile
├── entrypoint.sh
├── pyproject.toml
└── requirements.txt
```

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
