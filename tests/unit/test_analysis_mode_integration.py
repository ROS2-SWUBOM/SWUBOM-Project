"""Four-mode Stage 5 CLI output and compatibility with model readers."""
import json

import pytest

from ros2_sbom.models.impact import AnalysisMode, ImpactReport
from scripts.analysis_mode import classify
from scripts.run_stage5 import main


@pytest.mark.parametrize("mode", [
    "static_metadata_only", "static_source_enriched",
    "runtime_observed_only", "hybrid_static_runtime",
])
def test_four_mode_report_roundtrip(mode):
    report = ImpactReport(analysis_mode=AnalysisMode(mode), analysis_mode_legacy="hybrid")
    report.analysis_mode_evidence = {"recommended_analysis_mode": mode}
    data = report.to_dict()
    assert ImpactReport.from_dict(data).to_dict() == data


@pytest.mark.parametrize("mode", ["static", "runtime", "hybrid"])
def test_legacy_report_roundtrip_is_unchanged(mode):
    data = ImpactReport(analysis_mode=AnalysisMode(mode)).to_dict()
    assert "analysis_mode_legacy" not in data
    assert ImpactReport.from_dict(data).to_dict() == data


@pytest.mark.parametrize("input_source,expected,legacy", [
    (None, "static_metadata_only", "static"),
    ("runtime_ros_graph", "runtime_observed_only", "hybrid"),
    ("static_source_call+cpp", "static_source_enriched", "hybrid"),
])
def test_real_cli_classifies_input_without_changing_findings(tmp_path, input_source, expected, legacy):
    stage2 = {"packages": [{"name": "demo_pkg", "runtime_surface": {"executables": ["demo"]}}]}
    stage4 = {"findings": [{"report_id": "demo:r", "finding_id": "r", "package_name": "demo_pkg", "severity": "high", "confidence": 0.9}]}
    config = {"interfaces": [{"name": "/cmd_vel", "kind": "topic", "criticality": "critical", "weight": 1.0}]}
    paths = {}
    for name, data in [("stage2", stage2), ("stage4", stage4), ("config", config)]:
        path = tmp_path / (name + ".json")
        path.write_text(json.dumps(data))
        paths[name] = path
    output = tmp_path / "report.json"
    args = ["--stage2", str(paths["stage2"]), "--findings", str(paths["stage4"]),
            "--critical-config", str(paths["config"]), "--output", str(output)]
    if input_source:
        runtime = tmp_path / "runtime.json"
        runtime.write_text(json.dumps({"source": input_source, "nodes": [{"package": "demo_pkg", "node": "/demo", "publishers": ["/cmd_vel"]}]}))
        args += ["--mode", "hybrid", "--runtime-graph", str(runtime)]
    assert main(args) == 0
    data = json.loads(output.read_text())
    assert data["analysis_mode"] == expected
    assert data["analysis_mode_legacy"] == legacy
    assert data["coverage"]["total_findings"] == 1
    assert data["analysis_mode_evidence"]["consistent"] is True
    assert ImpactReport.from_dict(data).to_dict() == data
    assert classify(data)["recommended_analysis_mode"] == expected
