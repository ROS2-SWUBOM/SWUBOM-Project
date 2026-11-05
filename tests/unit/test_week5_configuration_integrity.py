from pathlib import Path

import pytest

from ros2_sbom.collectors.hash_collector import compute_sha256
from ros2_sbom.collectors.runtime_surface_collector import collect_runtime_surface
from tools_week5.scan_integrity import scan


def test_configuration_collection_is_package_scoped(tmp_path):
    for name in ["demo", "other"]:
        folder = tmp_path / "share" / name
        folder.mkdir(parents=True)
        (folder / "params.yaml").write_text("x: 1\n")
    (tmp_path / "share/demo/start.launch.yaml").write_text("launch: []\n")
    surface = collect_runtime_surface(tmp_path, "demo")
    assert surface.configuration_files == ["share/demo/params.yaml"]
    assert surface.launch_files == ["share/demo/start.launch.yaml"]


def test_real_yaml_comment_edit_and_restore_reach_stage4(tmp_path):
    baseline = tmp_path / "baseline.yaml"
    target = tmp_path / "params.yaml"
    baseline.write_text("velocity_smoother:\n  ros__parameters:\n    max_velocity: [0.26, 0.0, 1.0]\n")
    original = baseline.read_bytes()
    expected = compute_sha256(baseline)
    for name, data, status in [("normal", original, "MATCH"),
                               ("comment", original + b"# controlled change\n", "MISMATCH"),
                               ("restored", original, "MATCH")]:
        target.write_bytes(data)
        result = scan(target, baseline, expected, "demo", "1.0", tmp_path / name)
        assert result["finding_origin"] == "REAL"
        assert result["integrity_status"] == status
        assert ("hash_mismatch" in result["finding_ids"]) == (status == "MISMATCH")
    import json
    findings = json.loads((tmp_path / "comment/stage4_findings.json").read_text())["findings"]
    finding = next(f for f in findings if f["finding_id"] == "hash_mismatch")
    assert finding["affected_files"] == [str(target)]
    assert finding["evidence"][0]["source"] == str(target)
    assert expected in finding["evidence"][0]["detail"]
    assert "recorded baseline" in finding["description"]


def test_scan_rejects_changed_baseline_and_missing_target(tmp_path):
    baseline, target = tmp_path / "baseline.yaml", tmp_path / "params.yaml"
    baseline.write_text("x: 1\n")
    target.write_text("x: 2\n")
    expected = compute_sha256(baseline)
    baseline.write_text("x: 2\n")
    with pytest.raises(ValueError, match="Baseline differs"):
        scan(target, baseline, expected, "demo", "1.0", tmp_path / "bad")
    target.unlink()
    with pytest.raises(FileNotFoundError):
        scan(target, baseline, expected, "demo", "1.0", tmp_path / "missing")
