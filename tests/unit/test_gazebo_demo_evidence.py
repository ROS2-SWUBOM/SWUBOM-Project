"""The presentation demo must show real motion and retain sealed media."""
from pathlib import Path
import shutil

import pytest

from scripts.verify_seyeon_week4 import verify_demo

SAMPLE = Path(__file__).resolve().parents[2] / "evidence/week4_seyeon/gazebo_demo/2026-11-01_run01"


def test_demo_media_and_motion_pass_verification():
    result = verify_demo(SAMPLE)
    assert result["screenshots_captured"] == 2
    assert result["video"]["frames"] == 176
    assert result["maximum_simulated_displacement_metres"] > 0.2
    assert result["completed_goals"] >= 1


def test_tampered_demo_screenshot_is_rejected(tmp_path):
    copy = tmp_path / "demo"
    shutil.copytree(SAMPLE, copy)
    screenshot = copy / "gazebo_navigation_01.png"
    with screenshot.open("ab") as stream:
        stream.write(b"tampered")
    with pytest.raises(ValueError, match="Demo hash mismatch: gazebo_navigation_01.png"):
        verify_demo(copy)
