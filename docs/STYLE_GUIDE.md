# Style Guide

파이썬 코드 컨벤션. `black` + `ruff`가 처리하는 포맷 규칙은 생략하고, 사람이 판단해야 하는 것만 정리한다.

## Language

- **Docstrings, file headers, identifiers**: English
- **Inline comments (`# ...`)**: Korean

Docstrings는 외부 문서화 대상이므로 영어. 인라인 주석은 팀 내부 설명이라 한국어가 뉘앙스 전달에 유리.

## Docstrings

Google 스타일. 첫 줄은 명령형 한 문장, 마침표로 끝맺음.

```python
def enrich_stage2_purls(stage2_data: dict[str, Any]) -> dict[str, Any]:
    """Attach purl fields to every package and dependency in Stage 2 data.

    Mutates ``stage2_data`` in place and also returns it for chaining.

    Args:
        stage2_data: Stage 2 metadata dict loaded from
            ``output/stage2_metadata.json``.

    Returns:
        The same dict with ``purl`` fields populated.
    """
```

짧은 함수는 한 줄로:

```python
def _clamp_confidence(value: Any) -> float:
    """Clamp a confidence value to [0.0, 1.0], returning 0.0 on invalid input."""
```

## File headers

```python
"""One-line summary of what this file does.

Optional 1-2 sentences on design intent when the summary isn't enough.

Stage: <pipeline stage(s)>
Depends on: <upstream modules or data>
Called by: <downstream scripts or modules>
"""
```

Owner는 남기지 않는다 (git history가 정확). 파일 경로나 저작권도 남기지 않는다.

## Placeholder files

의도적으로 미구현인 파일(자리표)은 첫 줄에 `[Placeholder]` 접두어.

```python
"""[Placeholder] Baseline comparison against Syft/Trivy outputs.

Reserved for future extension. Not called at runtime.
"""
```

`grep -r "\[Placeholder\]"`로 자리표 파일 목록을 즉시 확인 가능.

## Inline comments

**"왜"만 설명한다.** "무엇"은 코드가 이미 말한다.

```python
# 나쁨
i += 1  # i를 1 증가

# 좋음
# rosdep이 apt/pip 어느 쪽에도 매핑을 못 주면 unknown으로 취급하고
# Stage 3.5에서 LLM 재분류 대상 큐에 넣는다.
if not resolved.get("apt") and not resolved.get("pip"):
    pkg["ecosystem"] = "unknown"
```

## Magic values

인라인 주석으로 근거를 남긴다. 여러 곳에서 반복되면 상수로 승격.

```python
_PROVENANCE_SCORES: dict[str, float] = {
    "official": 1.0,   # apt/pypi 공식 저장소 확인
    "local": 0.5,      # 워크스페이스 로컬 소스
    "unknown": 0.0,    # 판단 불가
}
```

## Type hints

Python 3.10+ 스타일 (`X | None`, `list[X]`). `typing.Optional`, `typing.List`는 사용하지 않는다.

공개 함수/메서드의 파라미터와 반환값에는 반드시 붙인다. private 헬퍼는 자명하면 생략 가능.

## Logging vs print

- `ros2_sbom/` 아래 로직 파일: `logging` (`logger = logging.getLogger(__name__)`)
- `scripts/` 아래 CLI: `print` (사용자 요약이 목적)

`logger.info(f"...")` 대신 `logger.info("... %s", value)` — 로거 최적화 때문.

## Commits

[Conventional Commits](https://www.conventionalcommits.org/):

```
<type>(<scope>): <summary>
```

Types: `feat`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`.
Scope는 서브패키지 또는 스테이지 (`impact`, `stage4`, `ci`).

```
fix(impact): remove duplicated load_json and load_yaml definitions
chore: remove duplicate .envrc backup files
refactor(scts): extract provenance scores as module-level constant
```

## Tooling

포맷/린트는 `Makefile` 타깃으로 통일:

```bash
make format   # black + ruff --fix
make lint     # black --check + ruff check
```

커밋 전에 `make format && make lint` 통과 확인.
