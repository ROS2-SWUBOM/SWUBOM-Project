from ros2_sbom.analyzer.scts import calculate_scts
from ros2_sbom.impact.dynamic import analyze_dynamic_impact
from ros2_sbom.resolver.algorithm1 import classify_dependency


def test_stage_modules_are_exposed() -> None:
    assert classify_dependency("rosdep")["stage"] == "2"
    assert calculate_scts()["stage"] == "3.5"
    assert analyze_dynamic_impact()["stage"] == "5"
