import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from ros2_sbom.impact.vd_graph import VDGraph
from scripts.run_stage5 import _load_recorded_imu_evidence


IMU = "/turtlebot3_imu"
DRIVE = "/turtlebot3_diff_drive"
SOURCE = "week5_recorded_imu_graph"


def write_payload(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(payload).encode("utf-8")
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def build_inputs(root, run):
    raw_path = root / "experiments/week5/E5" / run / "runtime/imu_graph.json"
    raw = {
        "imu_publishers": [
            ["/imu", ["sensor_msgs/msg/Imu"]],
            ["/parameter_events", ["rcl_interfaces/msg/ParameterEvent"]],
            ["/rosout", ["rcl_interfaces/msg/Log"]],
        ],
        "diff_drive_subscribers": [
            ["/clock", ["rosgraph_msgs/msg/Clock"]],
            ["/cmd_vel", ["geometry_msgs/msg/Twist"]],
            ["/parameter_events", ["rcl_interfaces/msg/ParameterEvent"]],
        ],
        "imu_subscriber_endpoints": [],
    }
    scoped_path = root / "handoff/E5" / run / "inputs/runtime_graph_scoped_complete.json"
    scoped = {
        "source": SOURCE,
        "capture": {
            "coverage": "scoped_complete",
            "scope": {"nodes": [IMU, DRIVE], "interfaces": ["/imu", "/cmd_vel"]},
        },
        "nodes": [
            {"node": IMU, "package": "gazebo_plugins", "publishers": [row[0] for row in raw["imu_publishers"]]},
            {"node": DRIVE, "package": "gazebo_plugins", "subscribers": [row[0] for row in raw["diff_drive_subscribers"]]},
        ],
    }
    manifest = {
        "schema_version": "crg-v2.1-week5-inputs-1.0",
        "source_imu_graph": raw_path.as_posix(),
        "source_imu_graph_sha256": write_payload(raw_path, raw),
        "runtime_output": scoped_path.as_posix(),
        "runtime_output_sha256": write_payload(scoped_path, scoped),
    }
    write_payload(scoped_path.with_name("manifest.json"), manifest)
    return raw_path, scoped_path, scoped, manifest


def graph_edges(scoped, scoped_path, proof=None):
    graph = VDGraph({"_recorded_imu_evidence": proof})
    graph.add_runtime_graph(scoped, artifact=scoped_path.as_posix())
    return {
        (edge["src"], edge["dst"], edge["kind"]): edge for edge in graph.to_dict()["edges"]
    }


def assert_run_provenance(run):
    with TemporaryDirectory() as temp:
        root = Path(temp)
        raw, scoped_path, scoped, _ = build_inputs(root, run)
        proof = _load_recorded_imu_evidence(scoped_path, scoped, root)
        assert proof is not None
        edges = graph_edges(scoped, scoped_path, proof)
        observed = [edge for edge in edges.values() if edge["observation_status"] == "RUNTIME_ONLY"]
        assert len(observed) == 9
        for edge in observed:
            assert edge["verification_status"] == "CONFIRMED"
            assert {record["artifact"] for record in edge["evidence"]} == {
                scoped_path.as_posix(), raw.resolve().as_posix(),
            }
            assert all(record["run_id"] is None for record in edge["evidence"])

        imu = edges[f"node:{IMU}", "topic:/imu", "node_publishes_topic"]
        assert [record["locator"] for record in imu["evidence"]] == [
            "$.nodes[0].publishers[0]", "$.imu_publishers[0][0]"
        ]
        subscriber = edges[f"node:{DRIVE}", "topic:/cmd_vel", "node_subscribes_topic"]
        reverse = edges["topic:/cmd_vel", f"node:{DRIVE}", "topic_subscribed_by_node"]
        assert subscriber["evidence"] == reverse["evidence"]
        assert [record["locator"] for record in reverse["evidence"]] == [
            "$.nodes[1].subscribers[1]", "$.diff_drive_subscribers[1][0]"
        ]


def test_e5_run_04_records_original_and_scoped_runtime_evidence():
    assert_run_provenance("run_04")


def test_e5_run_05_records_original_and_scoped_runtime_evidence():
    assert_run_provenance("run_05")


def test_e5_source_label_without_verified_origin_is_only_a_candidate():
    with TemporaryDirectory() as temp:
        root = Path(temp)
        raw, scoped_path, scoped, _ = build_inputs(root, "run_04")
        raw.unlink()
        assert _load_recorded_imu_evidence(scoped_path, scoped, root) is None
        edge = graph_edges(scoped, scoped_path)[f"node:{IMU}", "topic:/imu", "node_publishes_topic"]
        assert edge["verification_status"] == "POSSIBLE"
        assert edge["observation_status"] == "NOT_ASSESSED"
        record, = edge["evidence"]
        assert record["locator"] == "$.nodes[0].publishers[0]"
        assert record["validation"] == "UNVERIFIED"
        assert record["observed"] is False


def test_e5_manifest_rejects_hash_mismatch_in_either_artifact():
    for tampered_input in ("raw", "scoped"):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            raw, scoped_path, scoped, _ = build_inputs(root, "run_04")
            path = raw if tampered_input == "raw" else scoped_path
            path.write_bytes(path.read_bytes() + b"\n")
            assert _load_recorded_imu_evidence(scoped_path, scoped, root) is None


def test_e5_same_hash_does_not_accept_wrong_run_or_wrong_input_graph():
    with TemporaryDirectory() as temp:
        root = Path(temp)
        _, path_04, scoped_04, manifest_04 = build_inputs(root, "run_04")
        _, path_05, scoped_05, manifest_05 = build_inputs(root, "run_05")
        assert manifest_04["source_imu_graph_sha256"] == manifest_05["source_imu_graph_sha256"]
        assert manifest_04["runtime_output_sha256"] == manifest_05["runtime_output_sha256"]

        write_payload(path_05.with_name("manifest.json"), manifest_04)
        assert _load_recorded_imu_evidence(path_05, scoped_05, root) is None
        assert _load_recorded_imu_evidence(path_04, {**scoped_04, "remappings": [{}]}, root) is None


def test_e5_confirmation_requires_matching_node_direction_name_and_scope():
    with TemporaryDirectory() as temp:
        root = Path(temp)
        _, scoped_path, scoped, manifest = build_inputs(root, "run_05")
        scoped["nodes"][0]["publishers"].append("/unrecorded")
        scoped["nodes"][0]["subscribers"] = ["/cmd_vel"]
        scoped["capture"]["scope"]["nodes"] = [IMU]
        manifest["runtime_output_sha256"] = write_payload(scoped_path, scoped)
        write_payload(scoped_path.with_name("manifest.json"), manifest)
        proof = _load_recorded_imu_evidence(scoped_path, scoped, root)
        assert proof is not None
        edges = graph_edges(scoped, scoped_path, proof)

        assert edges[f"node:{IMU}", "topic:/imu", "node_publishes_topic"]["verification_status"] == "CONFIRMED"
        unobserved = [
            edges[f"node:{IMU}", "topic:/unrecorded", "node_publishes_topic"],
            edges[f"node:{IMU}", "topic:/cmd_vel", "node_subscribes_topic"],
            edges[f"node:{DRIVE}", "topic:/cmd_vel", "node_subscribes_topic"],
        ]
        for edge in unobserved:
            assert edge["verification_status"] in {"POSSIBLE", "UNRESOLVED"}
            assert edge["observation_status"] == "NOT_ASSESSED"
            assert all(record["observed"] is False for record in edge["evidence"])
