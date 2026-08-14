# Cleanup Tasks

`unknown-injection` 브랜치 정리 작업 목록. 우선순위별로 분류.

**진행 상황:**
- P0 (즉시 정리) — ✅ 완료 (2026-07-19)
- P1 (확인 후 결정) — 진행 중
- P2 (리팩토링) — 예정
- P3 (개선) — 예정

---

## P0 — 즉시 정리 ✅ 완료

모든 항목 `unknown-injection` 브랜치에 커밋 완료.

### ✅ P0-1: `.envrc` 백업 파일 4개 삭제

- **커밋:** `874e631`
- **대상:** `.envrc.backup`, `.envrc.backupp`, `.envrc_back`, `.envrc_backupp`
- **확인:** `diff`로 4개 파일 모두 `.envrc`와 내용 100% 일치 검증
- **결과:** 4 files changed, 16 deletions

### ✅ P0-2: 커밋된 스캐너 결과물 untrack

- **커밋:** `d0444fa`
- **대상:** `syft_result.json`, `trivy_result.json`
- **방법:** `git rm --cached` — git tracking만 해제, 로컬 파일 유지
- **결과:** 이제 `.gitignore`가 정상 작동. 로컬에서 스캔 실행해도 실수로 커밋 안 됨.

### ✅ P0-3: 루트의 `test_classifier.py` 삭제

- **커밋:** `d5838ff`
- **확인:** `grep -rn "PackageClassifier"`로 이 파일 밖에서 미사용 확인
- **참고:** `resolver/classifier.py`의 `PackageClassifier` 클래스 자체는 P1-3에서 처리 예정

### ✅ P0-4: `input_contract.py` 중복 함수 정의 제거

- **커밋:** `0938ec8`
- **대상:** `ros2_sbom/impact/input_contract.py`
- **변경:** `load_json`, `load_yaml` 각각 완전 동일한 두 정의 중 뒤쪽 8줄 삭제
- **검증:**
  - Python `ast.parse` 통과
  - 세 함수 (`load_json`, `load_yaml`, `extract_findings`) import 정상
- **결과:** 1 file changed, 8 deletions

---

## P1 — 확인 후 결정 (담당자에게 물어볼 것들)

### P1-1: `resolver/purl_factory.py` — alias만 있는 파일

내용:
```python
from ros2_sbom.resolver.purl import attach_purl, enrich_stage2_purls, make_purl
__all__ = ["make_purl", "attach_purl", "enrich_stage2_purls"]
```

전부. `purl.py`에서 직접 import하도록 통일할지, 아니면 이 파일이 안정적인 공용 API 표면 역할을 하는지 결정.

**확인 명령:**
```bash
grep -rn "from ros2_sbom.resolver.purl_factory" --include='*.py'
grep -rn "import purl_factory" --include='*.py'
```

- 사용처 있으면 → 유지 + 상단 docstring으로 "안정 API 표면" 명시
- 없으면 → 삭제

### P1-2: `report/__init__.py`가 빈 파일

내용 0바이트. 다른 서브패키지의 `__init__.py`는 최소 docstring이라도 있음. docstring 추가하거나 유지.

### P1-3: `resolver/classifier.py`의 `PackageClassifier`

`grep -rn "PackageClassifier"` 결과 저장소 내 다른 곳에서 사용 안 됨. 실제 분류 로직은 `collectors/collector_service.py` + `resolver/purl.py`가 담당.

**두 선택지:**
- 삭제 (dead code 정리)
- 유지 (재희가 나중에 대체 로직으로 사용할 계획 확인)

담당자 확인 후 결정.

### P1-4: `analyzer/scts.py`의 최상단 `calculate_scts()` 함수

같은 파일의 `SCTSAggregator` 클래스가 실제 로직을 담고 있고, 이 함수는 상수 dict만 반환하는 미사용 함수. 삭제 대상.

```python
def calculate_scts() -> dict[str, str]:
    return {"stage": "3.5", "status": "available"}
```

### P1-5: `tests/integration/`, `tests/api/` 빈 폴더

두 폴더 모두 `.gitkeep`도 없이 빈 상태로 확인됨. 두 선택지:
- 빈 폴더 유지 이유가 없다면 삭제 후 tests 구조를 flat하게
- 나중에 채울 예정이면 `.gitkeep` 추가로 명시적 자리표화

### P1-6: `api/`, `frontend/`, `viz/` 스캐폴딩

세 폴더 모두 `.gitkeep` 파일만 있고 실체 없음. `feature/dashboard` 브랜치에서 채워지고 있을 것으로 추정.

**확인:**
```bash
git log origin/feature/dashboard --oneline -20
git diff origin/unknown-injection origin/feature/dashboard --stat -- api/ frontend/ viz/
```

두 브랜치 비교로:
- `feature/dashboard`에서만 파일이 있으면 → 그 브랜치가 진행되면 자연스레 채워짐 (여기서 손대지 않기)
- 두 브랜치 모두 비어 있으면 → 어느 브랜치에서 채울지 정하기

### P1-7: 자리표(placeholder) 파일들에 상단 마킹 주석 추가

아래 파일들은 **삭제 대상이 아님**. README의 Stage 매핑 유지 또는 향후 확장 여지를 남긴 의도적 자리표. 다만 지금은 자리표라는 사실이 명시되어 있지 않아 팀원이 오해할 수 있음.

각 파일 상단에 짧은 코멘트 추가하면 해결:

```python
"""
<원래 docstring>

STATUS: Placeholder. Not called at runtime. Kept for future extension.
"""
```

**대상 파일 6개:**
- `ros2_sbom/analyzer/baseline.py` — Syft/Trivy 대비 baseline 비교 예정지
- `ros2_sbom/analyzer/completeness.py` — SBOM completeness 지표 예정지
- `ros2_sbom/impact/dynamic.py` — Stage 5 `--mode dynamic` 확장 여지
- `ros2_sbom/services/pipeline.py` — 상위 오케스트레이션 예정지
- `ros2_sbom/resolver/algorithm1.py` — Algorithm 1의 README-코드 매핑 유지용
- ~~`ros2_sbom/collectors/baseline_collector.py`~~ — **자리표 아님. 2026-08-13 구현 완료**
  (커밋 `eeece8e`). self-baseline(TOFU) 방식으로 해시 기록·조회 구현.
  apt 공식 저장소 연동은 향후 과제로 남음.

**진행 방식:** 이건 주석 정리 라운드(P2 이후)에 다른 파일 주석 다듬을 때 함께 처리.

---

## P2 — 리팩토링 (기능 유지, 코드 품질)

### P2-1: `scripts/run_stage*.py`의 스타일 통일

일부는 `#!/usr/bin/env python3` shebang이 있고 일부는 없음:

| 있음 | 없음 |
|---|---|
| `run_stage1.py`, `run_stage4.py`, `run_stage4_5.py`, `run_stage_cve.py`, `run_d2_overlay.py`, `fetch_rosdep.py`, `grade_cve_fixture.py`, `generate_pdf_report.py`, `collect_runtime_graph.py`, `extract_static_interfaces.py` | `run_stage3.py`, `run_stage3_5.py`, `run_stage5.py`, `extract_unknown_packages.py`, `fix_stage2_plugin_contamination.py` |

전부 `#!/usr/bin/env python3` 붙이는 방향으로 통일하고 실행 권한(`chmod +x`)도 맞추는 게 깔끔.

또한 `argparse` 사용 여부도 섞여 있음:
- argparse 사용: `run_stage3.py`, `run_stage4.py`, `run_stage4_5.py`, `run_stage5.py`, `run_stage_cve.py`, `run_d2_overlay.py`, `generate_pdf_report.py`, `collect_runtime_graph.py`, `extract_static_interfaces.py`, `grade_cve_fixture.py`
- 하드코드 경로: `run_stage1.py`, `run_stage3_5.py`, `extract_unknown_packages.py`, `fix_stage2_plugin_contamination.py`, `fetch_rosdep.py`

전부 argparse로 통일하면 재현성 향상 (예: 다른 워크스페이스로 돌리기 쉬움).

### P2-2: 로깅 스타일 통일

두 가지가 섞여 있음:

- `logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")` — `collector_service.py`, `run_stage4.py`
- `print(...)` — 다른 대부분

`logging` 방향으로 통일하고, `scripts/run_stage*.py`에서만 `print`로 사용자용 요약을 유지하는 게 좋음. 파이프라인 재사용 시(예: API에서 호출) print가 stdout을 오염시킴.

### P2-3: 스테이지 번호 표기 통일

파일명은 어쩔 수 없이 `run_stage3_5.py` (점 못 씀). 하지만 docstring/주석에서 표기가 섞여 있음:
- 일부는 "Stage 3.5"
- 일부는 "Stage 3_5"

docstring/주석 안에서는 **"Stage 3.5", "Stage 4.5"로 통일**.

### P2-4: 주석 언어 혼용

한국어 주석과 영어 주석이 섞여 있음:

- **한국어 주로 사용**: `README.md`, `collector_service.py`, `rosdep_parser.py`, `run_stage1.py`, 대부분의 스크립트, `models/finding.py`, `models/package.py`
- **영어 주로 사용**: `sbom_generator.py`, `runtime_surface_collector.py`, `hash_collector.py`, `resolver/purl.py`, `resolver/security_enricher.py`, 모델 대부분의 docstring 헤더

**권장 컨벤션:** docstring은 영어, 인라인 주석은 한국어 유지.
- docstring은 오픈소스 공개 시 국제적 노출 대비
- 인라인 주석은 팀 내부 이해용이라 익숙한 언어가 나음

팀 합의 후 진행.

### P2-5: 파일별 주석 정리 (원래 목적)

큰 파일부터 순서대로:

1. `ros2_sbom/impact/vd_graph.py` (806 LOC)
2. `ros2_sbom/collectors/cpp_ros_interface_extractor.py` (519 LOC)
3. `ros2_sbom/report/security_report_generator.py` (457 LOC)
4. `ros2_sbom/models/impact.py` (435 LOC)
5. `ros2_sbom/collectors/rosdep_parser.py` (326 LOC)

각 파일마다:
- 모호한 주석 명확화
- 오래된 주석 (`TODO`, `FIXME`) 검토 및 처리
- 없어도 될 주석 (자명한 코드 설명) 제거
- 필요하지만 없는 주석 (복잡한 로직 설명) 추가

P1-7의 자리표 마킹도 이 라운드에 함께.

---

## P3 — 개선 (여유 있을 때)

### P3-1: Type hint 완결성

파일별로 type hint 스타일이 조금씩 다름:

- 최신 스타일 (`X | None`, `list[X]`): `input_contract.py`, `vd_graph.py`, `run_stage3.py` 등
- 옛 스타일 (`Optional[X]`, `List[X]`): `vulns/models.py`
- 부분적: 일부 파일에 return type 누락

`pyproject.toml`에 `mypy` 추가하고 점진적으로 strict 모드로 갈 것을 권장.

### P3-2: `Makefile`에 스테이지 실행 타깃 추가

지금은 `install/test/lint/format/clean`뿐. 전체 파이프라인 실행이 여러 명령이라 새 팀원이 온보딩할 때 헷갈림:

```makefile
pipeline: stage1 stage3 stage4 stage5

stage1:
	python3 scripts/run_stage1.py
	python3 scripts/fix_stage2_plugin_contamination.py

stage3:
	python3 scripts/run_stage3.py

stage4:
	python3 scripts/run_stage4.py
	python3 scripts/run_stage_cve.py
	python3 scripts/run_stage4_5.py

stage5:
	python3 scripts/run_stage5.py --mode static

report:
	python3 scripts/generate_pdf_report.py
```

### P3-3: CI 강화

`.github/workflows/ci.yml`을 확인해서:
- `ruff check`, `black --check` 실행되는지
- pytest 실행되는지
- coverage 리포트 나오는지

필요하면 mypy도 추가.

### P3-4: 실험 브랜치 컨벤션

`0713_LimitAdjustment`, `feature/cpp-interface`, `feature/dashboard`, `unknown-injection`, `cve-matching` 등 브랜치 이름 패턴이 뒤섞임:
- `feature/*`: 기능 추가 (권장)
- `fix/*`: 버그 수정
- `experiment/*` 또는 `exp/*`: 일회성 실험
- 날짜 접두어 (`0713_...`): 개인 작업 브랜치 (지양)

팀에서 컨벤션 정하고 오래된 브랜치 정리.

---

## 정리 진행 체크리스트

- [x] **P0-1**: `.envrc` 백업 4개 삭제 (`874e631`)
- [x] **P0-2**: `syft_result.json`, `trivy_result.json` untrack (`d0444fa`)
- [x] **P0-3**: `test_classifier.py` 삭제 (`d5838ff`)
- [x] **P0-4**: `input_contract.py` 중복 함수 정의 제거 (`0938ec8`)
- [ ] **P1-1**: `purl_factory.py` 사용처 확인
- [ ] **P1-2**: `report/__init__.py` docstring 추가
- [ ] **P1-3**: `PackageClassifier` 처리 (담당자 확인)
- [ ] **P1-4**: `analyzer/scts.py`의 미사용 `calculate_scts()` 함수 삭제
- [ ] **P1-5**: `tests/integration`, `tests/api` 처리
- [ ] **P1-6**: `feature/dashboard`와 diff 확인
- [ ] **P1-7**: 자리표 6개 파일에 마킹 주석 추가 (P2-5와 함께)
- [ ] **P2-1**: 스크립트 shebang/argparse 통일
- [ ] **P2-2**: 로깅 스타일 통일
- [ ] **P2-3**: 스테이지 번호 표기 통일
- [ ] **P2-4**: 주석 언어 컨벤션 팀 합의
- [ ] **P2-5**: 큰 파일 주석 정리 (5개 파일)
- [ ] **P3-1**: mypy 도입
- [ ] **P3-2**: Makefile 스테이지 타깃 추가
- [ ] **P3-3**: CI 강화
- [ ] **P3-4**: 브랜치 컨벤션 정하기

각 항목 진행할 때 별도 브랜치 파서 커밋하면 리뷰 편함:
```bash
git checkout -b chore/cleanup-purl-factory
# 작업
git commit -m "chore(resolver): remove unused purl_factory alias"
```
