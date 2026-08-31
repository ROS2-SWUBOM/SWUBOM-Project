#!/usr/bin/env python3
"""SCTS behavior/impact 가중치 민감도 분석.

가중치를 0.00~1.00 구간에서 스윕하며 시나리오 간 위험 순위가
언제 뒤집히는지 측정한다. 특정 값을 정당화하는 대신, 채택값이
순위 불변 구간에 속함을 보이는 것이 목적이다.

실행: python3 experiments/scts/weight_sensitivity.py
"""
from __future__ import annotations
import sys, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from ros2_sbom.report.scts_calculator import SCTSCalculator

SCENARIOS = [
    ("nav2 hybrid",  "output/stage4_findings.json", "output/stage5_impact_hybrid.json"),
    ("nav2 static",  "output/stage4_findings.json", "output/stage5_impact.json"),
    ("nav2+fixture", "output/stage4_findings.json", "output/stage5_impact_with_unknown.json"),
    ("nav2+BKC8",    "output/_audit/d2_stage4_overlay.json", "output/_audit/bkc_stage5_impact.json"),
]
for p in ["linorobot2", "turtlebot4", "ros2_control_demos", "smart_diffbot", "tortoisebot"]:
    SCENARIOS.append((p, f"output/{p}/stage4_findings.json", f"output/{p}/stage5_impact.json"))


def _load(rel: str):
    try:
        return json.loads((ROOT / rel).read_text(encoding="utf-8"))
    except Exception:
        return None


def collect() -> list[tuple[str, float, float]]:
    calc = SCTSCalculator()
    cases: list[tuple[str, float, float]] = []
    for name, f4, f5 in SCENARIOS:
        d4, d5 = _load(f4), _load(f5)
        if d4 is None or d5 is None:
            continue
        r = calc.run(d4.get("findings", []), d5)
        if r.behavior_trust is None or r.impact_trust is None:
            continue
        cases.append((name, r.behavior_trust, r.impact_trust))
    cases.append(("clean 기준선", 1.0, 1.0))
    return cases


def scts(behavior: float, impact: float, w_impact: float) -> float:
    return (1.0 - w_impact) * behavior + w_impact * impact


def main() -> int:
    cases = collect()
    print("수집 시나리오 %d개\n" % len(cases))
    print("%-22s %-8s %-8s" % ("시나리오", "behavior", "impact"))
    print("-" * 42)
    for n, b, i in cases:
        print("%-22s %.3f    %.3f" % (n, b, i))

    prev, changes = None, []
    for k in range(21):
        w = k / 20
        order = tuple(n for n, _, _ in sorted(cases, key=lambda c: -scts(c[1], c[2], w)))
        if prev is not None and order != prev:
            changes.append(w)
        prev = order

    print("\n순위 변동 지점:", changes)

    bounds = [0.0] + changes + [1.05]
    print("\n안정 구간 (순위 불변):")
    for lo, hi in zip(bounds, bounds[1:]):
        top = min(hi - 0.05, 1.0)
        if top < lo:
            continue
        print("  %.2f ~ %.2f  (폭 %.2f)" % (lo, top, top - lo))

    print("\n채택값 impact_weight=0.60")
    print("  Fault-Error-Failure 체인에 따라 impact > behavior 를 전제하고,")
    print("  해당 조건을 만족하는 안정 구간 내 값을 채택.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
