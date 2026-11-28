import json

from ros2_sbom.impact.static import analyze_static_impact
from ros2_sbom.impact.vd_graph import VDGraph
from ros2_sbom.models.impact import ImpactPath, ImpactReport, ImpactResult, ImpactStatus


PACKAGE = "drive_pkg"
NODE = "/robot/controller"
TOPIC = "/cmd_vel"
RUN_ID = "demo-run"
LAUNCH_PROFILE = "simulation"


def _config(**settings):
    return {
        "interfaces": [
            {"name": TOPIC, "kind": "topic", "criticality": "critical", "weight": 1.0}
        ],
        **settings,
    }


def _snapshot(*, run_id=RUN_ID, launch_profile=LAUNCH_PROFILE, node=NODE):
    return {
        "source": "runtime_ros_graph",
        "capture": {
            "coverage": "partial",
            "run_id": run_id,
            "launch_profile": launch_profile,
        },
        "nodes": [{"package": PACKAGE, "node": node, "publishers": [TOPIC]}],
    }


def _scope_graph(*, snapshot=None, runtime_first=False):
    graph = VDGraph(_config(node_package_map={NODE: PACKAGE}))
    stage2 = {
        "packages": [
            {
                "name": PACKAGE,
                "runtime_surface": {
                    "cpp_interfaces": [
                        {
                            "kind": "topic",
                            "direction": "publish",
                            "topic": TOPIC,
                            "tier": "literal",
                            "node": NODE,
                            "run_id": RUN_ID,
                            "launch_profile": LAUNCH_PROFILE,
                        }
                    ]
                },
            }
        ]
    }
    inputs = [
        (graph.build_from_stage2, stage2, "stage2.json"),
        (graph.add_runtime_graph, snapshot or _snapshot(), "runtime.json"),
    ]
    for load, data, artifact in reversed(inputs) if runtime_first else inputs:
        load(data, artifact=artifact)
    return graph


def _edge(graph, src, dst, kind):
    return next(
        edge
        for edge in graph.to_dict()["edges"]
        if (edge["src"], edge["dst"], edge["kind"]) == (src, dst, kind)
    )


def test_keyword_evidence_merges_without_changing_scores_or_path_order():
    graph = VDGraph(_config())
    stage2 = {
        "packages": [
            {"name": PACKAGE, "runtime_surface": {"executables": ["controller"]}}
        ]
    }
    graph.build_from_stage2(stage2, artifact="first.json")
    graph.add_findings([{"report_id": "keyword", "package_name": PACKAGE}])
    original_paths = [
        (path.nodes, graph.path_score(path))
        for path in graph.top_k_paths("finding:keyword")
    ]
    assert original_paths
    original_edge_count = len(graph.edges)

    graph.build_from_stage2(stage2, artifact="second.json")
    graph.build_from_stage2(stage2, artifact="second.json")

    publisher = _edge(
        graph, f"node:{PACKAGE}:controller", f"topic:{TOPIC}", "node_publishes_topic"
    )
    assert len(graph.edges) == original_edge_count
    assert [record["artifact"] for record in publisher["evidence"]] == [
        "first.json",
        "second.json",
    ]
    assert {record["type"] for record in publisher["evidence"]} == {"INFERRED"}
    assert publisher["verification_status"] == "POSSIBLE"
    assert publisher["confidence"] == 0.25
    assert [
        (path.nodes, graph.path_score(path))
        for path in graph.top_k_paths("finding:keyword")
    ] == original_paths


def test_runtime_topic_observation_keeps_package_attribution_separate():
    graph = VDGraph(_config())
    graph.add_runtime_graph(_snapshot(), artifact="runtime.json")

    publisher = _edge(graph, f"node:{NODE}", f"topic:{TOPIC}", "node_publishes_topic")
    binding = _edge(graph, f"pkg:{PACKAGE}", f"node:{NODE}", "package_runs_node")

    assert publisher["verification_status"] == "CONFIRMED"
    assert publisher["observation_status"] == "RUNTIME_ONLY"
    assert publisher["evidence"][0]["locator"] == "$.nodes[0].publishers[0]"
    assert publisher["evidence"][0]["run_id"] == RUN_ID
    assert binding["verification_status"] == "POSSIBLE"
    record, = binding["evidence"]
    assert record["locator"] == "$.nodes[0].package"
    assert record["validation"] == "UNVERIFIED"
    assert record["observed"] is False


def test_both_preserves_both_records_on_separate_node_ids():
    for runtime_first in (False, True):
        graph = _scope_graph(runtime_first=runtime_first)
        edge_ids = {f"node:{PACKAGE}:{NODE.lstrip('/')}", f"node:{NODE}"}
        for src in edge_ids:
            edge = _edge(graph, src, f"topic:{TOPIC}", "node_publishes_topic")
            assert edge["observation_status"] == "BOTH"
            assert len(edge["evidence"]) == 2
            assert {record["type"] for record in edge["evidence"]} == {
                "SBOM_METADATA",
                "RUNTIME_ROS_GRAPH",
            }
            assert {record["run_id"] for record in edge["evidence"]} == {RUN_ID}


def test_both_requires_matching_run_profile_and_qualified_node_name():
    for snapshot in (
        _snapshot(run_id=None),
        _snapshot(run_id="another-run"),
        _snapshot(launch_profile="hardware"),
        _snapshot(node="/another/controller"),
    ):
        graph = _scope_graph(snapshot=snapshot)
        publishers = [
            edge for edge in graph.to_dict()["edges"]
            if edge["kind"] == "node_publishes_topic"
        ]
        assert {edge["observation_status"] for edge in publishers} == {
            "STATIC_ONLY",
            "RUNTIME_ONLY",
        }


def test_graph_round_trip_restores_v3_evidence_and_defaults_for_v2():
    config = _config(node_package_map={NODE: PACKAGE})
    graph = _scope_graph()
    graph.add_findings([{"report_id": "round-trip", "package_name": PACKAGE}])
    payload = json.loads(json.dumps(graph.to_dict()))

    restored = VDGraph.from_dict(payload, config)
    assert restored.to_dict() == payload
    assert [p.to_dict() for p in restored.top_k_paths("finding:round-trip")] == [
        p.to_dict() for p in graph.top_k_paths("finding:round-trip")
    ]
    assert not restored.can_verify_not_reachable({"report_id": "round-trip"})

    legacy = {
        "nodes": payload["nodes"],
        "edges": [
            {
                key: value for key, value in edge.items()
                if key not in {"evidence", "verification_status", "observation_status"}
            }
            for edge in payload["edges"]
        ],
    }
    for edge in VDGraph.from_dict(legacy, config).to_dict()["edges"]:
        assert edge["evidence"] == []
        assert edge["verification_status"] == "UNRESOLVED"
        assert edge["observation_status"] == "NOT_ASSESSED"


def test_stage5_serializes_a_confirmed_path_and_keeps_missing_score_null():
    config = _config(
        node_package_map={
            "mappings": [
                {
                    "package": PACKAGE,
                    "node": NODE,
                    "run_id": RUN_ID,
                    "launch_profile": LAUNCH_PROFILE,
                    "validation": "VERIFIED",
                }
            ]
        }
    )
    stage2 = {"packages": [{"name": PACKAGE}]}
    findings = [
        {
            "report_id": "verified",
            "finding_id": "demo",
            "package_name": PACKAGE,
            "severity": "high",
            "confidence": 0.8,
        }
    ]
    snapshot = _snapshot()
    report = analyze_static_impact(stage2, findings, config, runtime_graph=snapshot)
    payload = report.to_dict()
    result = payload["packages"][PACKAGE][0]

    assert result["impact_status"] == "critical_interface_reachable"
    assert result["evidence_status"] == "CONFIRMED"
    assert result["best_path"]["evidence_status"] == "CONFIRMED"
    assert {
        record["type"]
        for edge in result["best_path"]["edges"]
        for record in edge["evidence"]
    } == {"STAGE4_FINDING", "APPROVED_NODE_PACKAGE_MAP", "RUNTIME_ROS_GRAPH"}
    assert ImpactReport.from_dict(payload).to_dict() == payload

    snapshot["nodes"] = []
    report = analyze_static_impact(stage2, findings, config, runtime_graph=snapshot)
    result = report.to_dict()["packages"][PACKAGE][0]
    assert result["impact_status"] == "graph_evidence_missing"
    assert result["impact_score"] is None
    assert result["evidence_status"] is None


def test_top_k_evidence_summary_preserves_the_score_ranked_best_path():
    best_path = ImpactPath(TOPIC, path_confidence=0.9, evidence_status="POSSIBLE")
    confirmed_path = ImpactPath(
        "/drive", path_confidence=0.4, evidence_status="CONFIRMED"
    )
    result = ImpactResult(
        report_id="top-k",
        finding_id="demo",
        package_name=PACKAGE,
        severity="high",
        finding_confidence=0.8,
        impact_status=ImpactStatus.CRITICAL_INTERFACE_REACHABLE,
        impact_score=0.42,
        best_path=best_path,
        alternative_paths=[confirmed_path],
    )

    assert result.evidence_status == "CONFIRMED"
    assert result.best_path is best_path
    assert result.impact_score == 0.42
