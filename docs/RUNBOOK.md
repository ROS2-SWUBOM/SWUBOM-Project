# Runbook

파이프라인을 처음부터 끝까지 실행해 SBOM과 Security Analysis Report를 재현하는 절차. 심사위원·새 팀원·개발자 모두 이 문서만으로 재현할 수 있도록 작성.

**소요 시간:** 최초 설정 30~60분 + 파이프라인 실행 5~10분 (Nav2 워크스페이스 기준)

---

## 1. 사전 요구사항

| 항목 | 버전 | 확인 명령 |
|---|---|---|
| OS | Ubuntu 22.04 LTS | `lsb_release -a` |
| ROS 2 | Humble | `printenv ROS_DISTRO` |
| Python | 3.10+ | `python3 --version` |
| Grype | 0.110.0 | `grype version` |
| Syft | 1.42.4 | `syft version` |
| Trivy | 0.69.3 | `trivy --version` |

이 조건이 안 맞으면 두 가지 옵션:

- **A. Dev Container 사용 (권장)** — 아래 §2 참조
- **B. 로컬 설치** — 각 도구 공식 설치 문서 참조

---

## 2. 환경 준비

### 옵션 A — Dev Container (권장)

VS Code에 Remote-Containers 확장 설치 후:

```bash
git clone git@github.com:ROS2-SWUBOM/SWUBOM-Project.git
cd SWUBOM-Project
code .
```

VS Code 좌하단 `><` → `Reopen in Container`. 첫 빌드는 5~10분.

컨테이너 안에서는 §3으로 바로 진행.

### 옵션 B — 로컬 설치

```bash
git clone git@github.com:ROS2-SWUBOM/SWUBOM-Project.git
cd SWUBOM-Project
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
pip install -e .
```

`direnv` 사용 시 저장소 진입 시 자동으로 활성화된다.

---

## 3. ROS 2 워크스페이스 준비

파이프라인은 `~/ros2_ws/` 아래 colcon 워크스페이스를 대상으로 한다. Nav2를 사용하는 표준 준비:

```bash
mkdir -p ~/ros2_ws/src
cd ~/ros2_ws/src
git clone https://github.com/ros-navigation/navigation2.git --branch humble --depth 1

cd ~/ros2_ws
source /opt/ros/humble/setup.bash
rosdep update
rosdep install --from-paths src --ignore-src -r -y

# 빌드 (메모리 4GB+ 권장)
# 주의: --packages-up-to 로 일부만 빌드하면 나머지 패키지는 install 에
#       산출물이 없어 runtime_surface·무결성·행위 분석이 수행되지 않는다.
#       파이프라인 결과에는 '파일 0개'로 정직하게 표시된다.
#       전체 분석이 필요하면 --packages-up-to 없이 40개 전체를 빌드한다.
#
# (a) 전체 빌드 — 권장. 메모리 4GB 환경 기준 약 1시간 30분
colcon build --symlink-install --executor sequential --parallel-workers 1

# (b) 최소 빌드 — 빠른 확인용
colcon build --symlink-install --executor sequential \
  --packages-up-to \
    nav2_amcl nav2_planner nav2_controller \
    nav2_lifecycle_manager nav2_map_server nav2_bt_navigator

source install/setup.bash
```

Dev Container를 사용하면 이 단계가 이미 완료된 상태.

---

## 4. rosdep 데이터베이스 준비 (최초 1회)

`data/base.yaml`, `data/python.yaml`, `data/rosdistro_humble.json`을 공식 소스에서 받아온다. gitignore되어 있어 각 환경에서 재생성.

```bash
cd ~/SWUBOM-Project
python3 scripts/fetch_rosdep.py
```

**기대 출력:** 세 파일 생성 확인.
**실행 시간:** 30~60초.

---

## 5. 파이프라인 실행

각 스테이지는 이전 스테이지 산출물을 `output/` 아래에서 자동 탐색. 표준 순서는 다음과 같다.

### Stage 1 + 2: 메타데이터 수집 + Algorithm 1

```bash
python3 scripts/run_stage1.py
```

**입력:** `~/ros2_ws/src`, `~/ros2_ws/install`, `data/base.yaml`, `data/python.yaml`
**산출물:** `output/stage1_metadata.json`, `output/stage2_metadata.json` (동일 내용)
**소요:** 30~60초 (Nav2 40+ 패키지 기준)

### Stage 2 데이터 품질 교정

플러그인 XML 경로 오염을 교정.

```bash
python3 scripts/fix_stage2_plugin_contamination.py
```

**입력·출력:** `output/stage2_metadata.json` (in-place 갱신)

### Stage 3.5: LLM 재분류 (선택, unknown 패키지가 있을 때)

Colab에서 Qwen으로 unknown 패키지 재분류 결과가 있을 때:

```bash
python3 scripts/extract_unknown_packages.py
# → Colab 노트북 실행 → output/llm_classification_result.json 저장
python3 scripts/run_stage3_5.py
```

Ollama 로컬 실행 시:

```bash
export USE_OLLAMA=true
# CollectorService가 unknown 패키지를 자동으로 재분류하며 실행됨
```

### Stage 3: CycloneDX SBOM 생성 + CVE 보강

```bash
python3 scripts/run_stage3.py
```

**입력:** `output/stage2_metadata.json`
**산출물:** `output/ros2_sbom.cdx.json` (CycloneDX 1.5 형식)
**소요:** OSV.dev 조회 포함 1~2분 (캐시 있으면 즉시)

### Stage 4: 행위 기반 finding 생성

```bash
python3 scripts/run_stage4.py
```

**입력:** `output/stage2_metadata.json`, `config/finding_rules.yaml`, `config/allowlist.yaml`
**산출물:** `output/stage4_findings.json`
**소요:** 10~30초
**출력 예시:** severity/finding_id/package별 요약이 콘솔에 출력됨

### Stage 4 (CVE 트랙): pip 패키지 CVE 매칭

```bash
python3 scripts/run_stage_cve.py
```

**입력:** `output/stage2_metadata.json` (pip 패키지만)
**산출물:** `output/cve_matches.json`
**소요:** OSV.dev 조회 포함 30초~1분

### Stage 4.5: SCTS 6차원 집계

```bash
python3 scripts/run_stage4_5.py
```

**입력:** `output/stage2_metadata.json`, 선택적으로 `output/stage5_impact.json`
**산출물:** `output/scts_report.json`

### Stage 5: 영향 분석 (정적)

```bash
python3 scripts/run_stage5.py --mode static
```

**입력:** `output/stage2_metadata.json`, `output/stage4_findings.json`, `config/critical_interfaces.yaml`
**산출물:** `output/stage5_impact.json`
**소요:** 1~3분 (finding 수에 따라)

**하이브리드 모드 (실제 로봇 실행 그래프 결합):**

```bash
# 별도 터미널에서 노드 실행 후
python3 scripts/collect_runtime_graph.py --output output/runtime_graph.json

python3 scripts/run_stage5.py --mode hybrid \
  --runtime-graph output/runtime_graph.json
```

### 최종 리포트: SBOM + Security Analysis Report

```bash
python3 scripts/generate_pdf_report.py
```

**산출물:**
- `output/reports/sbom.cdx.json` — CycloneDX SBOM
- `output/reports/security_analysis.md` — Security Analysis Report (Markdown)
- `output/reports/security_analysis.pdf` — 위의 PDF 렌더링

---

## 6. 실행 요약 (한 번에)

전체 파이프라인을 한 번에 돌리려면:

```bash
cd ~/SWUBOM-Project
python3 scripts/fetch_rosdep.py                             # 최초 1회만
python3 scripts/run_stage1.py                               # Stage 1 + 2
python3 scripts/fix_stage2_plugin_contamination.py          # 데이터 품질
python3 scripts/run_stage3.py                               # SBOM + CVE
python3 scripts/run_stage4.py                               # 행위 finding
python3 scripts/run_stage_cve.py                            # pip CVE
python3 scripts/run_stage4_5.py                             # SCTS
python3 scripts/run_stage5.py --mode static                 # 영향 분석
python3 scripts/generate_pdf_report.py                      # 최종 리포트
```

**총 소요 시간:** 5~10분 (첫 실행 기준, OSV 캐시 있으면 이후 3~5분)

---

## 7. 산출물 위치 요약

```
output/
├── stage1_metadata.json          # Stage 1 결과 (원본)
├── stage2_metadata.json          # Stage 2 결과 (동일 내용, 편의 복사)
├── ros2_sbom.cdx.json            # Stage 3: CycloneDX SBOM
├── stage4_findings.json          # Stage 4: 행위 finding
├── cve_matches.json              # Stage 4 CVE 트랙
├── scts_report.json              # Stage 4.5: SCTS 집계
├── stage5_impact.json            # Stage 5: 영향 경로
└── reports/
    ├── sbom.cdx.json             # 최종 SBOM
    ├── security_analysis.md      # Security Analysis Report (MD)
    └── security_analysis.pdf     # Security Analysis Report (PDF)
```

---

## 8. 검증

파이프라인이 정상 동작하는지 검증하려면 pytest 실행:

```bash
pytest -q
```

**기대 결과:** 112 passed.

Stage 5 시나리오 평가만 별도 실행:

```bash
pytest tests/evaluation/ -v
```

---

## 9. 자주 만나는 문제

### "rosdep 데이터 파일이 없습니다"

`scripts/fetch_rosdep.py`를 먼저 실행. 결과 파일은 `.gitignore`로 관리되어 저장소 clone 직후에는 없다.

### "Stage 2 metadata not found"

이전 스테이지가 실패했거나 실행되지 않음. `output/stage2_metadata.json` 존재 확인 후 Stage 1부터 다시.

### OSV.dev 응답 지연

첫 실행 시 CVE 조회로 시간이 걸릴 수 있음. `ros2_sbom/vulns/osv_client.py`에 캐시가 있어 두 번째부터는 빠르다. 오프라인 시연 시 `output/_cache/osv/` 아래 캐시를 유지.

### `ModuleNotFoundError: No module named 'em'` (colcon 빌드 시)

프로젝트 가상환경(`.venv`)이 활성화된 상태로 `colcon build` 를 실행하면
ROS 메시지 생성기가 시스템 `empy` 를 찾지 못해 실패한다. direnv 가
저장소 진입 시 자동 활성화하므로 주의.

```bash
cd ~/ros2_ws
deactivate 2>/dev/null
unset VIRTUAL_ENV
which python3   # /usr/bin/python3 여야 함
```

파이프라인 스크립트(`run_stage*.py`)는 반대로 `.venv` 안에서 실행해야 한다.

### `--symlink-install` 로 빌드한 경우 `build/` 삭제 금지

`install/` 의 파일이 `build/` 를 가리키는 심볼릭 링크이므로,
용량 확보 목적으로 `build/` 를 지우면 `install/` 이 통째로 깨진다.

### colcon 빌드 메모리 부족

`--executor sequential` 옵션으로 순차 빌드. Nav2 전체 대신 `--packages-up-to`로 필요한 것만.

### Ollama 연결 실패 (Stage 2 LLM 재분류)

`USE_OLLAMA=false` 또는 환경변수 제거. Stage 3.5의 Colab 결과 병합 경로로 대체 가능.

---

## 10. 데모 실행

실제 심사·발표 시나리오는 별도 문서 `docs/DEMO_SCENARIOS.md` 참조. 취약점 fixture 주입부터 영향 경로 확인까지의 시나리오 3가지가 정리되어 있다.
