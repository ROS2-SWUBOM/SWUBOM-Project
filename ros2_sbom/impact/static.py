from __future__ import annotations

from typing import Any

from ros2_sbom.impact.vd_graph import VDGraph


def analyze_static_impact(stage2_data: dict[str, Any], findings: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    graph = VDGraph()
    graph.build_from_stage2(stage2_data)
    graph.add_findings(findings)

    results: dict[str, list[dict[str, Any]]] = {}
    for finding in findings:
        pkg_name = str(finding.get("package_name") or "").strip()
        if not pkg_name:
            continue

        distances = graph.distance_to_critical_topic(f"pkg:{pkg_name}")
        score = graph.impact_score(finding, distances)
        results.setdefault(pkg_name, []).append(
            {
                "finding_id": finding.get("finding_id", "unknown_finding"),
                "impact_score": score,
                "critical_topic_paths": distances,
                "analysis_limitation": "static analysis only",
            }
        )

    return results