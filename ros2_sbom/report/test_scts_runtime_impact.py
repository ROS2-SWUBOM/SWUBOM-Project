from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from scts_runtime_impact import impact_fraction, build_rows


def test_unchanged():
    assert impact_fraction(.26, .26) == 0


def test_reduced_70_percent():
    assert abs(impact_fraction(.078, .26) - .7) < 1e-12


def test_missing_or_bad_baseline():
    assert impact_fraction(None, .26) is None
    assert impact_fraction(.1, 0) is None
    assert impact_fraction(float('nan'), .26) is None


def test_clip():
    assert impact_fraction(.9, .26) == 1


def test_scenarios():
    root = Path(__file__).resolve().parents[2]

    rows = build_rows(
        root / "experiments/week6/euna/runtime_effect_review.csv",
        root / "experiments/week6/euna/results/baseline_scores.csv",
    )

    d = {r["scenario"]: r for r in rows}

    assert len(rows) == 5
    assert d["E2"]["runtime_impact_score"] == 0
    assert d["E3"]["runtime_impact_score"] == 0.7
    assert (
        d["E2"]["legacy_final_scts_reference"]
        == d["E3"]["legacy_final_scts_reference"]
    )