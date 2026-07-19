# Cleanup Tasks

`unknown-injection` 브랜치 정리 작업 목록. 우선순위별로 분류.

**중요:** 스텁 파일들 중 일부는 로드맵상 나중에 채울 계획이 있는 것일 수 있어요. **삭제 전에 담당 팀원에게 확인**하는 걸 권장합니다.

---

## P0 — 지금 바로 (안전, 손실 없음)

### 1. `.envrc` 백업 파일 4개 삭제

```bash
cd ~/ros2_sbom_project
rm .envrc.backup .envrc.backupp .envrc_back .envrc_backupp
git add -A
git commit -m "chore: remove duplicate .envrc backup files"
```

- `.envrc.backup`, `.envrc.backupp`, `.envrc_backupp` — `.envrc`와 내용 완전 동일 (4줄)
- `.envrc_back` — 빈 파일 (0 bytes)
- direnv는 `.envrc` 하나만 로드하므로 백업 파일은 기능상 무용

### 2. 커밋된 스캔 결과물 제거

`.gitignore`에 이미 등록되어 있지만 예전에 커밋되어 저장소에 남아 있음. 삭제 후 gitignore로 새로 추적 안 되게:

```bash
git rm --cached syft_result.json trivy_result.json
git commit -m "chore: untrack scanner output files (already in .gitignore)"
```

로컬 파일은 유지되고, 원격에서만 사라짐.

### 3. `test_classifier.py` 처리

루트에 있는 22줄짜리 임시 테스트 스크립트. 두 가지 선택지:

**옵션 A — pytest 스타일로 옮기기** (`PackageClassifier`가 실제 쓰이는 경우):
```bash
mv test_classifier.py tests/unit/test_package_classifier.py
# 파일 내용을 def test_* 형태로 리팩토링 필요
```

**옵션 B — 삭제** (실사용 없으면):
```bash
git rm test_classifier.py
git commit -m "chore: remove ad-hoc classifier test script"
```

먼저 확인:
```bash
grep -r "PackageClassifier" --include='*.py' | grep -v test_classifier.py
```
결과가 없으면 옵션 B, 있으면 옵션 A.

### 4. `impact/input_contract.py`의 중복 함수 정의 제거

같은 함수가 두 번 정의됨 (파이썬은 두 번째 정의로 덮어씀 — 지금은 문제없이 돌지만 잠재 버그):

```python
# 279-281 라인
def load_json(path: str | Path) -> dict: ...
# 283-285 라인
def load_yaml(path: str | Path) -> dict: ...
# 287-289 라인  (중복)
def load_json(path: str | Path) -> dict: ...
# 291-293 라인  (중복)
def load_yaml(path: str | Path) -> dict: ...
```

두 번째 쌍을 삭제하거나, 실제로 다르다면 이름을 구분해서 정리. 파일 열어서 실제 확인:

```bash
sed -n '275,300p' ros2_sbom/impact/input_contract.py
```

---

## P1 — 확인 후 결정 (담당자에게 물어볼 것들)

### 5. 스텁 파일 처리

아래 파일들은 껍데기만 있음. 두 갈래:

- **곧 채워질 예정** → 상단에 `# TODO(name): implement in phase X` 명시하고 유지
- **더 이상 필요 없음** → 삭제하고 `__init__.py` 또는 참조하는 곳에서 import 제거

| 파일 | 현재 반환 | 확인 대상 |
|---|---|---|
| `ros2_sbom/analyzer/baseline.py` | `{"status": "scaffolded"}` | Syft/Trivy 대비 baseline 비교 로직이 실제로 다른 곳(예: `experiments/`)에 구현되어 있지 않은지 |
| `ros2_sbom/analyzer/completeness.py` | `{"status": "scaffolded"}` | SBOM completeness 지표를 어디서 계산하는지 확인 |
| `ros2_sbom/impact/dynamic.py` | `{"status": "scaffolded"}` | Stage 5 `--mode runtime`은 어떻게 처리되는지 (실제로는 `static.py`에 runtime_graph 파라미터로 통합되어 있음) |
| `ros2_sbom/services/pipeline.py` | `{"status": "scaffolded"}` | 파이프라인 오케스트레이션을 `scripts/run_stage*.py`로 분산해서 처리하는 지금 구조가 최종안인지 |
| `ros2_sbom/collectors/baseline_collector.py` | `load_apt_baseline`이 `None` 반환 | 실제 baseline 비교는 `hash_collector`에서 이미 처리하고 있어서 이 파일은 미사용일 가능성 |
| `ros2_sbom/resolver/algorithm1.py` | `{"status": "scaffolded"}` | Algorithm 1(의존성 분류)은 실제로 `collectors/collector_service.py` + `resolver/purl.py`에 분산 구현됨. 이 파일은 README와의 매핑을 유지하려는 문서용 스텁으로 보임 — 확인 후 삭제 또는 실제 로직 이관 |
| `ros2_sbom/analyzer/scts.py`의 `calculate_scts()` 함수 (33-34줄) | `{"stage": "3.5", "status": "available"}` | 같은 파일의 `SCTSAggregator`가 실제 로직. 이 top-level 함수는 미사용 — 삭제 대상 |
| `ros2_sbom/schemas/ros2_sbom_schema.json` | 빈 파일 (0 bytes) | JSON 스키마를 채울 계획이 있는지, 아니면 폴더째 삭제할지 |
| `ros2_sbom/parsers/` | 빈 폴더 | Syft/Trivy 결과 파서 예정지. 실제 파싱 로직이 어디에 있는지 확인 |
| `ros2_sbom/report/__init__.py` | 빈 파일 | docstring 추가하거나 삭제 |

### 6. `resolver/purl_factory.py` — alias만 있는 파일

```python
from ros2_sbom.resolver.purl import attach_purl, enrich_stage2_purls, make_purl
__all__ = ["make_purl", "attach_purl", "enrich_stage2_purls"]
```

내용이 이게 전부. `purl.py`에서 직접 import하도록 통일할지, 아니면 이 파일이 안정적인 공용 API 표면 역할을 하는지 결정:

```bash
grep -rn "from ros2_sbom.resolver.purl_factory" --include='*.py'
```

- 사용처가 있으면 → 유지 + 상단 docstring으로 "안정 API 표면" 명시
- 없으면 → 삭제

### 7. `resolver/classifier.py`의 `PackageClassifier`

`test_classifier.py`에서만 쓰이는 것으로 보임. 실제 파이프라인 사용처가 있는지:

```bash
grep -rn "PackageClassifier" --include='*.py' | grep -v test_classifier.py | grep -v resolver/classifier.py
```

- 없으면 → 삭제 (실제 분류는 collector_service + rosdep_parser에서 처리)
- 있으면 → 유지 및 문서화

### 8. `tests/integration/`, `tests/api/` 빈 폴더

`.gitkeep`도 없이 빈 폴더인 것 같음. 확인:

```bash
ls -la tests/integration tests/api
```

- 빈 폴더 유지 이유가 없다면 삭제 후 tests 구조를 flat하게
- 나중에 채울 예정이면 `.gitkeep` 추가

### 9. `api/`, `frontend/`, `viz/` 스캐폴딩

세 폴더 모두 `.gitkeep` 파일만 있고 실체 없음. `feature/dashboard` 브랜치에서 채워지고 있을 것으로 추정.

**확인:**
```bash
git log origin/feature/dashboard --oneline -20
git diff origin/unknown-injection origin/feature/dashboard --stat -- api/ frontend/ viz/
```

두 브랜치를 비교해서:
- `feature/dashboard`에서만 파일이 있으면 → 그 브랜치가 진행되면 자연스레 채워짐 (여기서 손대지 않기)
- 두 브랜치 모두 비어 있으면 → 어느 브랜치에서 채울지 정하기

---

## P2 — 리팩토링 (기능 유지, 코드 품질)

### 10. `scripts/run_stage*.py`의 스타일 통일

일부는 `#!/usr/bin/env python3` shebang이 있고 일부는 없음:

| 있음 | 없음 |
|---|---|
| `run_stage1.py`, `run_stage4.py`, `run_stage4_5.py`, `run_stage_cve.py`, `run_d2_overlay.py`, `fetch_rosdep.py`, `grade_cve_fixture.py`, `generate_pdf_report.py`, `collect_runtime_graph.py`, `extract_static_interfaces.py` | `run_stage3.py`, `run_stage3_5.py`, `run_stage5.py`, `extract_unknown_packages.py`, `fix_stage2_plugin_contamination.py` |

전부 `#!/usr/bin/env python3` 붙이는 방향으로 통일하고 실행 권한(`chmod +x`)도 맞추는 게 깔끔.

또한 `argparse` 사용 여부도 섞여 있음:
- argparse 사용: `run_stage3.py`, `run_stage4.py`, `run_stage4_5.py`, `run_stage5.py`, `run_stage_cve.py`, `run_d2_overlay.py`, `generate_pdf_report.py`, `collect_runtime_graph.py`, `extract_static_interfaces.py`, `grade_cve_fixture.py`
- 하드코드 경로: `run_stage1.py`, `run_stage3_5.py`, `extract_unknown_packages.py`, `fix_stage2_plugin_contamination.py`, `fetch_rosdep.py`

전부 argparse로 통일하면 재현성 향상 (예: 다른 워크스페이스로 돌리기 쉬움).

### 11. 로깅 스타일 통일

두 가지가 섞여 있음:

- `logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")` — `collector_service.py`, `run_stage4.py`
- `print(...)` — 다른 대부분

`logging` 방향으로 통일하고, `scripts/run_stage*.py`에서만 `print`로 사용자용 요약을 유지하는 게 좋음. 파이프라인 재사용 시(예: API에서 호출) print가 stdout을 오염시킴.

### 12. Stage 매핑 문서화 개선

README의 Stage 매핑이 코드 실상과 약간 어긋남:

- README: "Stage 2 = `resolver/`"
- 실제: Algorithm 1은 `resolver/algorithm1.py`가 스텁이고, 실제 로직은 `collectors/collector_service.py`에 있음

이 gap을 없애려면:
- **A안:** `collector_service`의 Stage 2 관련 코드를 `resolver/`로 옮기기
- **B안:** README에 "Stage 1과 2는 CollectorService에서 함께 처리됨"이라고 명시

기능상은 문제없지만, 새로 합류하는 팀원이 헷갈릴 지점.

### 13. 스테이지 번호 붙임 방식

파일 이름의 스테이지 표기가 두 가지:
- 소문자 언더스코어: `run_stage3_5.py`, `run_stage4_5.py`
- 점: 존재하지 않음 (파일명에 점 못 씀)

이건 그대로 두고, 대신 docstring에서 표기를 통일:
- 일부는 "Stage 3.5"
- 일부는 "Stage 4.5"
- 일부는 "Stage 3_5"

전부 "Stage 3.5", "Stage 4.5"로 통일 (docstring/주석 안에서만).

### 14. 주석 언어 혼용

한국어 주석과 영어 주석이 섞여 있음. 논문/발표는 영어일 가능성이 크지만 팀 내부는 한국어가 편할 수 있음. 팀 컨벤션을 정하고 통일 필요:

- **한국어 주로 사용**: `README.md`, `collector_service.py`, `rosdep_parser.py`, `run_stage1.py`, 대부분의 스크립트, `models/finding.py`, `models/package.py`
- **영어 주로 사용**: `sbom_generator.py`, `runtime_surface_collector.py`, `hash_collector.py`, `resolver/purl.py`, `resolver/security_enricher.py`, 모델 대부분의 docstring 헤더

권장: **docstring은 영어로 통일, 인라인 주석은 한국어 유지**. 이유:
- docstring은 오픈소스 공개 시 국제적 노출 (외부 기여자)
- 인라인 주석은 팀 내부 이해를 위한 것이라 익숙한 언어가 나음

---

## P3 — 개선 (여유 있을 때)

### 15. Type hint 완결성

파일별로 type hint 스타일이 조금씩 다름:

- 최신 스타일 (`X | None`, `list[X]`): `input_contract.py`, `vd_graph.py`, `run_stage3.py` 등
- 옛 스타일 (`Optional[X]`, `List[X]`): `vulns/models.py`
- 부분적: 일부 파일에 return type 누락

`pyproject.toml`에 `mypy` 추가하고 점진적으로 strict 모드로 갈 것을 권장.

### 16. `Makefile`에 스테이지 실행 타깃 추가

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

### 17. CI 강화

`.github/workflows/ci.yml`을 확인해서:
- `ruff check`, `black --check` 실행되는지
- pytest 실행되는지
- coverage 리포트 나오는지

필요하면 mypy도 추가.

### 18. 실험 브랜치 컨벤션

`0713_LimitAdjustment`, `feature/cpp-interface`, `feature/dashboard`, `unknown-injection`, `cve-matching` 등 브랜치 이름 패턴이 뒤섞임:
- `feature/*`: 기능 추가 (권장)
- `fix/*`: 버그 수정
- `experiment/*` 또는 `exp/*`: 일회성 실험
- 날짜 접두어 (`0713_...`): 개인 작업 브랜치 (지양)

팀에서 컨벤션 정하고 오래된 브랜치 정리.

---

## 정리 진행 체크리스트

내가 이 저장소에서 직접 파일을 만들거나 지울 수 있는 위치가 아니라서, 위 작업을 실행하시는 건 로컬에서 하셔야 해요. 각 항목 실행하실 때 참고:

- [ ] P0-1: `.envrc` 백업 4개 삭제
- [ ] P0-2: `syft_result.json`, `trivy_result.json` untrack
- [ ] P0-3: `test_classifier.py` 이동 또는 삭제
- [ ] P0-4: `input_contract.py`의 중복 함수 정의 제거
- [ ] P1-5: 스텁 파일 팀 확인
- [ ] P1-6: `purl_factory.py` 사용처 확인
- [ ] P1-7: `PackageClassifier` 사용처 확인
- [ ] P1-8: `tests/integration`, `tests/api` 처리
- [ ] P1-9: `feature/dashboard`와 diff 확인
- [ ] P2-10~14: 스타일/컨벤션 정리
- [ ] P3-15~18: 장기 개선

각 항목 진행할 때마다 별도로 브랜치 파서 커밋하면 리뷰가 편해요:
```bash
git checkout -b chore/cleanup-envrc-backups
# 작업
git commit -m "chore: remove duplicate .envrc backup files"
```
