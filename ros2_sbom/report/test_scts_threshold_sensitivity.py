import csv
from pathlib import Path
import pytest
from ros2_sbom.report.scts_threshold_sensitivity import analyze


def sample_rows():
    return [{'scenario': s, 'runtime_effect_status': 'MEASURED_DEVIATION',
             'runtime_impact_score': str(v)} for s, v in
            [('E1', 0), ('E2', 0), ('E3', .7), ('E4', 0), ('E5', 0)]]


def test_threshold_boundary():
    summary, predictions = analyze(sample_rows())
    assert len(summary) == 8
    assert all(r['tp'] == 1 and r['fp'] == 0 for r in summary[:7])
    assert summary[-1]['fn'] == 1 and summary[-1]['tp'] == 0
    assert next(r for r in predictions if r['threshold'] == .7 and r['scenario'] == 'E3')['threshold_flag'] == 1


def test_missing_scenario():
    with pytest.raises(ValueError):
        analyze(sample_rows()[:-1])


def test_duplicate_scenario():
    with pytest.raises(ValueError):
        analyze(sample_rows() + sample_rows()[:1])


def test_invalid_score():
    rows = sample_rows()
    rows[0]['runtime_impact_score'] = '1.2'
    with pytest.raises(ValueError):
        analyze(rows)


def test_unknown_measurement():
    rows = sample_rows()
    rows[0]['runtime_effect_status'] = 'UNKNOWN'
    with pytest.raises(ValueError):
        analyze(rows)
