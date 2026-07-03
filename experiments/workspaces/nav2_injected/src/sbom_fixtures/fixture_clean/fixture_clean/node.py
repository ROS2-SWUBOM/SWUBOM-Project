"""
fixture_clean — 정상 대조군.

의도적 취약 행동 없음. Stage 4 에서 어떤 finding 도 나오면 안 됨(오탐 baseline).
Stage 5 에는 finding 이 없으므로 등장하지 않아야 한다.
"""


def add(a: float, b: float) -> float:
    return a + b


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(value, high))
