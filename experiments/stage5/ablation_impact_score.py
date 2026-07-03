#!/usr/bin/env python3
"""
experiments/stage5/ablation_impact_score.py

impact_score 가중치 ablation — 세연 담당(점수모델 "임의값·미검증" 한계 대응).

문제:
    severity/criticality weight, distance_decay=1/d 등은 "합리적이지만 임의"다.
    절대 정답이 없으니, 최소한 이 선택들이 **랭킹에 얼마나 영향을 주는지(민감도)**를
    측정해 어떤 요소가 결과를 좌우하는지 보여준다.

방법(비침습):
    재희의 모델(vd_graph/static)은 건드리지 않는다. 각 reachable finding 의
    ImpactFactor(계산 요소)를 꺼내, 아래 변형으로 impact_score 를 **외부에서**
    재계산하고 랭킹이 얼마나 흔들리는지(Kendall tau) 본다.

변형:
    - baseline        : 현재 공식 (decay = 1/max(d,1))
    - no_decay        : distance 감쇠 제거 (decay = 1)
    - gentle_decay    : 완만한 감쇠 (1/(1+0.5d))
    - no_criticality  : criticality_weight = 1 (모든 interface 동급)
    - exclude_keyword : keyword-only(inferred_only) 경로 제외

사용법:
    python experiments/stage5/ablation_impact_score.py [--report PATH]
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ros2_sbom.impact.input_contract import load_yaml  # noqa: E402
from ros2_sbom.models.impact import ImpactStatus  # noqa: E402
from tests.evaluation.eval_stage5_runner import (  # noqa: E402
    DEFAULT_CONFIG,
    DEFAULT_SCENARIOS,
    Stage5EvaluationRunner,
)

DEFAULT_REPORT = PROJECT_ROOT / "experiments" / "stage5" / "ablation_report.md"


def _score(factor, decay_fn, use_criticality: bool) -> float:
    decay = decay_fn(factor.distance)
    crit = factor.criticality_weight if use_criticality else 1.0
    exposure = crit * factor.path_confidence * decay
    return min(1.0, factor.severity_weight * factor.finding_confidence * exposure)


VARIANTS = {
    "baseline":       (lambda d: 1.0 / max(d, 1), True,  False),
    "no_decay":       (lambda d: 1.0,             True,  False),
    "gentle_decay":   (lambda d: 1.0 / (1.0 + 0.5 * max(d, 0)), True, False),
    "no_criticality": (lambda d: 1.0 / max(d, 1), False, False),
    "exclude_keyword":(lambda d: 1.0 / max(d, 1), True,  True),
}


def collect_reachable() -> list[dict]:
    runner = Stage5EvaluationRunner(load_yaml(DEFAULT_CONFIG))
    rows = []
    for scenario in runner.load_scenarios(DEFAULT_SCENARIOS):
        report = runner.build_report(scenario)
        for results in report.packages.values():
            for r in results:
                if r.impact_status == ImpactStatus.CRITICAL_INTERFACE_REACHABLE and r.factor:
                    rows.append({
                        "id": r.report_id,
                        "factor": r.factor,
                        "inferred_only": bool(r.best_path and r.best_path.inferred_only),
                    })
    return rows


def rank(rows: list[dict], variant: str) -> list[tuple[str, float]]:
    decay_fn, use_crit, excl_kw = VARIANTS[variant]
    scored = []
    for row in rows:
        if excl_kw and row["inferred_only"]:
            continue
        scored.append((row["id"], round(_score(row["factor"], decay_fn, use_crit), 6)))
    scored.sort(key=lambda kv: (-kv[1], kv[0]))
    return scored


def kendall_tau(order_a: list[str], order_b: list[str]) -> float | None:
    common = [x for x in order_a if x in order_b]
    idx_b = {x: i for i, x in enumerate(order_b)}
    n = len(common)
    if n < 2:
        return None
    con = dis = 0
    for i in range(n):
        for j in range(i + 1, n):
            a_order = i < j  # common 은 order_a 순
            b_order = idx_b[common[i]] < idx_b[common[j]]
            if a_order == b_order:
                con += 1
            else:
                dis += 1
    total = con + dis
    return round((con - dis) / total, 3) if total else None


def render(rows: list[dict], results: dict) -> str:
    base_order = [rid for rid, _ in results["baseline"]]
    lines = [
        "# Stage 5 — impact_score Ablation 리포트",
        "",
        "> `ablation_impact_score.py` 자동 생성. reachable finding 랭킹이 점수 공식의 "
        "임의 선택(감쇠형태/criticality/keyword)에 얼마나 민감한지 측정.",
        f"- 대상 reachable finding: {len(rows)}개",
        "",
        "## 변형별 랭킹(내림차순) & baseline 대비 Kendall tau",
        "",
        "| 변형 | Kendall τ vs baseline | Top-3 (id:score) |",
        "|---|---|---|",
    ]
    for name, ordering in results.items():
        order_ids = [rid for rid, _ in ordering]
        tau = "1.0 (기준)" if name == "baseline" else str(kendall_tau(base_order, order_ids))
        top3 = ", ".join(f"{rid}:{sc}" for rid, sc in ordering[:3])
        lines.append(f"| {name} | {tau} | {top3} |")
    lines += [
        "",
        "## 해석",
        "- τ=1.0 이면 그 변형이 랭킹을 안 바꿈(그 요소는 순위에 영향 적음).",
        "- τ<1.0 이면 그 임의 선택이 순위를 바꿈 = 결과가 그 가정에 의존적 → 정당화(또는 고정) 필요.",
        "- `exclude_keyword` 로 순위/집합이 크게 바뀌면, 현재 점수의 상당분이 약한 keyword 추론에 "
        "기대고 있다는 뜻(문서 #12 공백과 직결).",
        "",
        "> 결론: 절대 점수의 정답은 없으나, 이 표로 **어떤 임의 가정이 랭킹을 좌우하는지**를 "
        "명시할 수 있다. 향후 real Ground Truth 랭킹이 생기면 τ 가 가장 높은(=안정적) 공식을 택한다.",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="impact_score weighting ablation.")
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    args = parser.parse_args()

    rows = collect_reachable()
    results = {name: rank(rows, name) for name in VARIANTS}
    args.report.write_text(render(rows, results), encoding="utf-8")

    base_order = [rid for rid, _ in results["baseline"]]
    print("=== impact_score ablation ===")
    print(f"  reachable finding: {len(rows)}개")
    for name, ordering in results.items():
        order_ids = [rid for rid, _ in ordering]
        tau = "기준" if name == "baseline" else kendall_tau(base_order, order_ids)
        print(f"  {name:16s} τ={tau}  top={order_ids[:3]}")
    print(f"  리포트 저장: {args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
