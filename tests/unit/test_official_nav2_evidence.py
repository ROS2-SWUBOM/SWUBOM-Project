"""The shipped apt sample must demonstrate movement, and reject false success."""
import json
from pathlib import Path
import shutil

import pytest
import yaml

from scripts.official_nav2_observer import seal
from scripts.verify_official_nav2 import verify


SAMPLE = Path(__file__).resolve().parents[2] / "evidence/nav2_official_apt/2026-10-16_run09"


def test_official_apt_sample_passes_independent_acceptance():
    result = verify(SAMPLE)
    nav = result["scenarios"]["nav2_navigating"]
    assert nav["cmd_vel_nonzero_messages"] > 0
    assert nav["navigation_feedback_span_seconds"] >= 30
    assert nav["simulated_max_displacement_metres"] > 0.1


def test_capture_seal_rejects_tampered_evidence(tmp_path):
    sample = tmp_path / "sample"
    shutil.copytree(SAMPLE, sample)
    path = sample / "completion.json"
    path.write_text(path.read_text() + " ")
    with pytest.raises(ValueError, match="Hash mismatch: completion.json"):
        verify(sample)


def test_resealed_failed_run_is_not_accepted(tmp_path):
    sample = tmp_path / "sample"
    shutil.copytree(SAMPLE, sample)
    path = sample / "completion.json"
    data = json.loads(path.read_text())
    data["scenario_contrast_valid"] = False
    path.write_text(json.dumps(data))
    seal(sample)
    with pytest.raises(ValueError, match="Scenario contrast incomplete"):
        verify(sample)


def test_endpoint_snapshot_without_accepted_goal_is_rejected(tmp_path):
    sample = tmp_path / "sample"
    shutil.copytree(SAMPLE, sample)
    path = sample / "nav2_navigating/metadata.yaml"
    data = yaml.safe_load(path.read_text())
    data["navigation_goal"]["accepted"] = False
    path.write_text(yaml.safe_dump(data))
    seal(sample)
    with pytest.raises(ValueError, match="Navigation goal/feedback missing"):
        verify(sample)
