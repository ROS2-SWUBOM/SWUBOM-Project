from ros2_sbom.impact.static import analyze_static_impact
from ros2_sbom.impact.vd_graph import VDGraph


def test_bfs_distance_to_critical_topic_from_explicit_topic():
    graph = VDGraph()
    graph.build_from_stage2(
        {
            "packages": [
                {
                    "name": "drive_pkg",
                    "runtime_surface": {
                        "executables": ["drive_node"],
                        "published_topics": ["/cmd_vel"],
                    },
                }
            ]
        }
    )

    distances = graph.distance_to_critical_topic("pkg:drive_pkg")

    assert distances[0]["topic"] == "/cmd_vel"
    assert distances[0]["distance"] == 3
    assert distances[0]["criticality"] == "critical"
    assert distances[0]["confidence"] > 0


def test_impact_score_uses_severity_distance_and_topic_weight():
    graph = VDGraph()
    score = graph.impact_score(
        {"severity": "high", "confidence": 0.5},
        [{"distance": 2, "criticality": "critical", "confidence": 0.5}],
    )

    assert score == 0.1


def test_static_impact_groups_findings_by_package():
    stage2 = {
        "packages": [
            {
                "name": "nav2_controller",
                "runtime_surface": {"executables": ["controller_server"]},
                "depends": {"exec": [{"name": "geometry_msgs"}]},
            }
        ]
    }
    findings = [{"finding_id": "runtime_surface_changed", "package_name": "nav2_controller", "severity": "medium"}]

    result = analyze_static_impact(stage2, findings)

    assert "nav2_controller" in result
    assert result["nav2_controller"][0]["impact_score"] > 0
    assert result["nav2_controller"][0]["critical_topic_paths"]