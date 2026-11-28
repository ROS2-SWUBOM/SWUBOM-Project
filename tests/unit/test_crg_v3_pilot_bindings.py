from copy import deepcopy

from ros2_sbom.impact.static import analyze_static_impact
from ros2_sbom.impact.vd_graph import VDGraph


PACKAGE = "drive_pkg"
NODE = "/robot/controller"
FILE = "/workspace/config.yaml"
CRITICAL_TOPIC = "/cmd_vel"
RUN_ID = "one-run"


def snapshot(source="week5_live_ros_graph", **node_metadata):
    return {
        "source": source,
        "capture": {"coverage": "partial", "run_id": RUN_ID},
        "nodes": [
            {
                "node": NODE,
                "package": PACKAGE,
                "publishers": [CRITICAL_TOPIC],
                "subscribers": ["/stop"],
                "services": ["/control/reset"],
                "service_clients": ["/clock/read"],
                "action_servers": ["/follow"],
                "action_clients": ["/navigate"],
                **node_metadata,
            }
        ],
    }


def find_edge(graph, kind, *, src=None, dst=None):
    return next(
        edge for edge in graph.to_dict()["edges"]
        if edge["kind"] == kind
        and (src is None or edge["src"] == src)
        and (dst is None or edge["dst"] == dst)
    )


def consumer_config(**mapping_fields):
    return {
        "interfaces": [{"name": CRITICAL_TOPIC, "kind": "topic", "weight": 1.0}],
        "artifact_consumer_map": {
            "mappings": [
                None,
                {
                    "basename": "config.yaml",
                    "consumer_node": NODE,
                    "consumer_package": PACKAGE,
                    **mapping_fields,
                },
            ]
        },
        "_evidence_artifacts": {"artifact_consumer_map": "inputs/consumer_map.json"},
    }


def finding(path=FILE, **extra):
    return {
        "report_id": "finding-1",
        "finding_id": "hash_mismatch",
        "package_name": PACKAGE,
        "severity": "high",
        "confidence": 0.8,
        "affected_files": [path],
        **extra,
    }


def test_known_runtime_capture_sources_keep_exact_endpoint_evidence_and_direction():
    expected = {
        "node_publishes_topic": ("publishers", "topic:/cmd_vel"),
        "node_subscribes_topic": ("subscribers", "topic:/stop"),
        "node_provides_service": ("services", "service:/control/reset"),
        "node_calls_service": ("service_clients", "service:/clock/read"),
        "node_provides_action": ("action_servers", "action:/follow"),
        "node_calls_action": ("action_clients", "action:/navigate"),
    }
    for source in ("runtime_ros_graph", "week5_live_ros_graph", "week5_run02_recorded_node_info"):
        graph = VDGraph()
        graph.add_runtime_graph(snapshot(source), artifact="inputs/runtime_graph.json")
        for kind, (field, interface) in expected.items():
            edge = find_edge(graph, kind)
            assert (edge["src"], edge["dst"]) == (f"node:{NODE}", interface)
            assert edge["verification_status"] == "CONFIRMED"
            assert edge["observation_status"] == "RUNTIME_ONLY"
            record, = edge["evidence"]
            assert record["locator"] == f"$.nodes[0].{field}[0]"
            assert record["artifact"] == "inputs/runtime_graph.json"
            assert record["run_id"] == RUN_ID
            assert record["validation"] == "VERIFIED" and record["observed"] is True

        reverse = find_edge(graph, "topic_subscribed_by_node")
        assert (reverse["src"], reverse["dst"]) == ("topic:/stop", f"node:{NODE}")
        assert reverse["evidence"] == find_edge(graph, "node_subscribes_topic")["evidence"]


def test_inferred_remapping_and_static_sources_do_not_create_runtime_observations():
    raw = snapshot()
    raw["remappings"] = [{"from": CRITICAL_TOPIC, "to": "/alias"}]
    graph = VDGraph()
    graph.add_runtime_graph(raw, artifact="runtime_graph.json")
    edge = find_edge(graph, "node_publishes_topic")
    assert edge["dst"] == "topic:/alias"
    assert edge["verification_status"] == "POSSIBLE"
    assert edge["observation_status"] == "NOT_ASSESSED"
    assert [record["locator"] for record in edge["evidence"]] == [
        "$.nodes[0].publishers[0]", "$.remappings[0]"
    ]
    assert all(not record["observed"] for record in edge["evidence"])

    for source in ("static_source_call", "unrecognized_adapter"):
        graph = VDGraph()
        graph.add_runtime_graph(snapshot(source))
        edge = find_edge(graph, "node_publishes_topic")
        assert edge["evidence"] == []
        assert edge["observation_status"] == "NOT_ASSESSED"


def test_package_attribution_needs_observed_executable_or_verified_mapping():
    binding = {
        "node": NODE,
        "package": PACKAGE,
        "executable": "/opt/swubom/lib/drive_pkg/controller",
        "observed": True,
        "run_id": RUN_ID,
    }
    for attribution, expected in (
        (None, "POSSIBLE"),
        ({**binding, "observed": False}, "POSSIBLE"),
        ({**binding, "executable": "/opt/swubom/lib/another_pkg/controller"}, "POSSIBLE"),
        ({**binding, "run_id": "another-run"}, "POSSIBLE"),
        (binding, "CONFIRMED"),
    ):
        graph = VDGraph()
        graph.add_runtime_graph(snapshot(package_binding=attribution))
        edge = find_edge(graph, "package_runs_node")
        assert edge["verification_status"] == expected
        declaration = edge["evidence"][0]
        assert declaration["locator"] == "$.nodes[0].package"
        assert declaration["observed"] is False
        assert declaration["validation"] == "UNVERIFIED"
        if expected == "CONFIRMED":
            observed = edge["evidence"][1]
            assert observed["locator"] == "$.nodes[0].package_binding"
            assert observed["observed"] is True and observed["validation"] == "VERIFIED"

    graph = VDGraph({"node_package_map": {"mappings": [{
        "node": NODE, "package": PACKAGE, "run_id": RUN_ID, "validation": "VERIFIED",
    }]}})
    graph.add_runtime_graph(snapshot())
    edge = find_edge(graph, "package_runs_node")
    assert edge["verification_status"] == "CONFIRMED"
    assert edge["observation_status"] == "NOT_ASSESSED"
    assert edge["evidence"][1]["type"] == "APPROVED_NODE_PACKAGE_MAP"
    assert edge["evidence"][1]["observed"] is False


def test_supplied_consumer_mapping_is_traceable_without_being_marked_verified():
    graph = VDGraph(consumer_config(evidence="verified by configuration text", validation="VERIFIED"))
    graph.add_findings([finding()])
    edge = find_edge(graph, "configuration_consumed_by_node")
    binding = find_edge(graph, "package_runs_node")
    for supplied in (edge, binding):
        assert supplied["verification_status"] == "POSSIBLE"
        assert supplied["observation_status"] == "STATIC_ONLY"
        record, = supplied["evidence"]
        assert record["artifact"] == "inputs/consumer_map.json"
        assert record["locator"] == "$.mappings[1]"
        assert record["validation"] == "UNVERIFIED"
        assert record["observed"] is False


def test_consumer_verification_requires_an_independent_exact_path_and_run():
    for bound_path, observed, stage4_run_id, mapping_run_id, expected in (
        (FILE, True, RUN_ID, RUN_ID, "CONFIRMED"),
        ("/other/config.yaml", True, RUN_ID, RUN_ID, "POSSIBLE"),
        (FILE, False, RUN_ID, RUN_ID, "POSSIBLE"),
        (FILE, True, "another-run", RUN_ID, "POSSIBLE"),
        (FILE, True, RUN_ID, "another-run", "POSSIBLE"),
    ):
        graph = VDGraph(consumer_config(run_id=mapping_run_id))
        graph.add_runtime_graph(
            snapshot(artifact_bindings=[{"path": bound_path, "observed": observed}]),
            artifact="inputs/runtime_graph.json",
        )
        graph.add_findings([finding(run_id=stage4_run_id)])
        edge = find_edge(graph, "configuration_consumed_by_node")
        assert edge["verification_status"] == expected
        if expected == "CONFIRMED":
            assert [record["locator"] for record in edge["evidence"]] == [
                "$.mappings[1]", "$.nodes[0].artifact_bindings[0]"
            ]
            assert [record["observed"] for record in edge["evidence"]] == [False, True]
        else:
            assert len(edge["evidence"]) == 1


def test_region_evidence_separates_stage4_affected_region_from_scoped_consumer():
    path = "/workspace/simulation.model"
    region_id = "sensor.noise.mean"
    regions = {
        "mappings": [{
            "basename": "simulation.model",
            "owner_package": PACKAGE,
            "regions": [
                None,
                {"region_id": region_id, "consumer_node": NODE, "consumer_package": PACKAGE},
            ],
        }]
    }
    config = {
        "artifact_region_map": regions,
        "_evidence_artifacts": {"artifact_region_map": "inputs/artifact_region_map.json"},
    }
    rows = [finding(path, affected_regions=[{"file": path, "region_id": region_id}])]
    scoped = snapshot(
        "week5_run02_recorded_node_info",
        artifact_bindings=[{"path": path, "region_id": region_id, "observed": True}],
    )
    scoped["capture"] = {
        "coverage": "scoped_complete",
        "scope": {"nodes": ["/another_node"], "interfaces": [CRITICAL_TOPIC]},
    }
    original_scope = deepcopy(scoped["capture"])

    graph = VDGraph(config)
    graph.add_runtime_graph(scoped, artifact="inputs/runtime_graph.json")
    graph.add_findings(rows, artifact="inputs/stage4_findings.json")
    containment = find_edge(graph, "file_contains_affected_region")
    consumer = find_edge(graph, "artifact_region_loaded_by_node")

    assert containment["verification_status"] == "CONFIRMED"
    assert [(record["artifact"], record["locator"]) for record in containment["evidence"]] == [
        ("inputs/stage4_findings.json", "$.findings[0].affected_regions[0]"),
        ("inputs/artifact_region_map.json", "$.mappings[0].regions[1]"),
    ]
    assert consumer["verification_status"] == "POSSIBLE"
    assert consumer["evidence"][0]["locator"] == "$.mappings[0].regions[1]"
    assert not graph.can_verify_not_reachable(rows[0])
    assert scoped["capture"] == original_scope

    scoped["capture"]["scope"]["nodes"] = [NODE]
    graph = VDGraph(config)
    graph.add_runtime_graph(scoped, artifact="inputs/runtime_graph.json")
    graph.add_findings(rows, artifact="inputs/stage4_findings.json")
    observed_consumer = find_edge(graph, "artifact_region_loaded_by_node")
    assert observed_consumer["verification_status"] == "CONFIRMED"
    assert observed_consumer["evidence"][1]["locator"] == "$.nodes[0].artifact_bindings[0]"
    assert graph.can_verify_not_reachable(rows[0])


def test_region_basename_fallback_does_not_verify_changed_file_identity():
    graph = VDGraph({"artifact_region_map": {"mappings": [{
        "basename": "simulation.model",
        "regions": [{"region_id": "sensor", "consumer_node": NODE, "consumer_package": PACKAGE}],
    }]}})
    graph.add_findings([finding(
        "/workspace/simulation.model",
        affected_regions=[{"file": "/other/simulation.model", "region_id": "sensor"}],
    )])
    edge = find_edge(graph, "file_contains_affected_region")
    assert edge["verification_status"] == "POSSIBLE"
    assert {record["validation"] for record in edge["evidence"]} == {"UNVERIFIED"}


def test_stage5_path_serializes_same_evidence_as_graph_edge():
    config = consumer_config()
    stage2 = {"packages": [{"name": PACKAGE}]}
    rows = [finding()]
    runtime = snapshot()
    graph = VDGraph(config)
    graph.build_from_stage2(stage2)
    graph.add_runtime_graph(runtime)
    graph.add_findings(rows)

    report = analyze_static_impact(stage2, rows, config, runtime_graph=runtime).to_dict()
    result, = report["packages"][PACKAGE]
    best = result["best_path"]
    assert result["impact_status"] == "critical_interface_reachable"
    assert result["evidence_status"] == "POSSIBLE"
    assert [edge["kind"] for edge in best["edges"]] == [
        "finding_affects_file", "configuration_consumed_by_node", "node_publishes_topic",
    ]
    confidence_before = best["path_confidence"]
    assert confidence_before == 0.8
    for path in [best, *result["alternative_paths"]]:
        for edge in path["edges"]:
            source = find_edge(graph, edge["kind"], src=edge["src"], dst=edge["dst"])
            for field in ("evidence", "verification_status", "observation_status"):
                assert source[field] == edge[field]
