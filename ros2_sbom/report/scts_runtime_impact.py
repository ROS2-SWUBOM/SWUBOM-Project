"""Exploratory observed runtime-effect metric for SWUBOM week 6.

This is NOT a malware detector, trust score, or predictive model.
Inputs are scenario-level aggregates, not independent per-run measurements.
"""
from __future__ import annotations
import argparse
import csv
import json
import math
from pathlib import Path


def impact_fraction(observed: float | None, baseline: float | None) -> float | None:
    """Absolute fractional deviation from a positive baseline, clipped to [0, 1]."""
    if observed is None or baseline is None:
        return None
    if not all(math.isfinite(v) for v in (observed, baseline)) or baseline <= 0 or observed < 0:
        return None
    return min(1.0, abs(observed - baseline) / baseline)


def parse_optional_number(value: str | None) -> float | None:
    if value is None or not str(value).strip():
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def build_rows(runtime_csv: Path, baseline_csv: Path) -> list[dict]:
    with runtime_csv.open(newline='', encoding='utf-8-sig') as f:
        runtime = list(csv.DictReader(f))
    with baseline_csv.open(newline='', encoding='utf-8-sig') as f:
        baseline_rows = list(csv.DictReader(f))
    reference = next((r for r in runtime if r.get('experiment') == 'E1'), None)
    if reference is None:
        raise ValueError('E1 reference scenario missing')
    ref_speed = parse_optional_number(reference.get('speed_p95_mps'))
    baseline_by_scenario: dict[str, set[str]] = {}
    for row in baseline_rows:
        baseline_by_scenario.setdefault(row['scenario'], set()).add(row.get('final_scts', ''))
    output = []
    for r in runtime:
        scenario = r['experiment']
        observed = parse_optional_number(r.get('speed_p95_mps'))
        effect = impact_fraction(observed, ref_speed)
        legacy_values = baseline_by_scenario.get(scenario, set())
        legacy = next(iter(legacy_values)) if len(legacy_values) == 1 else ''
        output.append({
            'scenario': scenario,
            'crg_reachability': r.get('crg_reachability', ''),
            'speed_p95_mps': '' if observed is None else observed,
            'baseline_speed_p95_mps': '' if ref_speed is None else ref_speed,
            'runtime_impact_score': '' if effect is None else round(effect, 6),
            'runtime_effect_status': 'UNAVAILABLE' if effect is None else 'MEASURED_DEVIATION',
            'legacy_final_scts_reference': legacy,
            'evidence_scope': 'scenario_aggregate_user_reported_not_independent_run_measurement',
        })
    return output


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--runtime', type=Path, required=True, help='runtime_effect_review.csv')
    parser.add_argument('--baseline', type=Path, required=True, help='baseline_scores.csv')
    parser.add_argument('--output', type=Path, required=True, help='output directory')
    args = parser.parse_args()
    rows = build_rows(args.runtime, args.baseline)
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / 'runtime_impact_scores.csv').open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (args.output / 'runtime_impact_metadata.json').write_text(json.dumps({
        'metric': 'min(1, abs(speed_p95 - E1_speed_p95) / E1_speed_p95)',
        'purpose': 'descriptive observed runtime deviation only',
        'baseline_scenario': 'E1',
        'not_a_prediction': True,
        'not_independent_validation': True,
        'limitations': ['scenario aggregate values are user-reported', 'speed-only metric',
                        'cannot establish maliciousness or generalization',
                        'no automatic CHANGED/UNCHANGED classification threshold'],
    }, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'scenarios': len(rows), 'output': str(args.output)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
