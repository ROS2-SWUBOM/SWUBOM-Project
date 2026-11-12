import csv
import json
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "experiments/week5/_handoff/jaehee"
GRAPH_BASE = BASE / "02_full_results"
TABLE = BASE / "06_documents/integration_table.csv"
OUT = ROOT / "gnn_poc/data"

NODE_TYPES = [
    "action", "artifact_region", "file", "finding",
    "node", "package", "service", "topic"
]

EDGE_TYPES = [
    "artifact_region_loaded_by_node",
    "configuration_consumed_by_node",
    "file_belongs_to_package",
    "file_contains_affected_region",
    "finding_affects_file",
    "node_calls_action",
    "node_calls_service",
    "node_provides_action",
    "node_provides_service",
    "node_publishes_topic",
    "node_subscribes_topic",
    "package_runs_node",
    "topic_subscribed_by_node"
]

RUNTIME_SOURCES = {
    "runtime_ros_graph",
    "runtime/applied_config.json",
    "week5_run02_recorded_node_info",
    "week5_recorded_imu_graph"
}

SEVERITY_WEIGHT = {
    "high": 0.8,
    "critical": 1.0
}

LABEL_MAP = {
    "REACHABLE": 1,
    "NOT_REACHABLE": 0
}


def load_labels():
    with open(TABLE, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    return {
        row["experiment"]: LABEL_MAP.get(
            row["manual_reachability_gt"]
        )
        for row in rows
    }


def convert(graph_path, scenario, run, label):
    with open(graph_path, encoding="utf-8") as f:
        graph = json.load(f)

    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])

    node_ids = [n["id"] for n in nodes]

    if len(node_ids) != len(set(node_ids)):
        raise ValueError("중복 node ID: " + str(graph_path))

    index = {node_id: i for i, node_id in enumerate(node_ids)}

    in_degree = [0] * len(nodes)
    out_degree = [0] * len(nodes)

    for edge in edges:
        if edge["src"] not in index or edge["dst"] not in index:
            raise ValueError("엣지 endpoint 누락: " + str(graph_path))

        out_degree[index[edge["src"]]] += 1
        in_degree[index[edge["dst"]]] += 1

    x = []

    for i, node in enumerate(nodes):
        kind = node["kind"]

        if kind not in NODE_TYPES:
            raise ValueError("미등록 노드 종류: " + kind)

        meta = node.get("meta", {})

        one_hot = [
            1.0 if kind == t else 0.0
            for t in NODE_TYPES
        ]

        numeric = [
            float(bool(meta.get("runtime", False))),
            float(bool(meta.get("actuator", False))),
            float(
                kind == "topic"
                and meta.get("name") == "/cmd_vel"
            ),
            float(meta.get("confidence", 0.0))
                if kind == "finding" else 0.0,
            float(
                SEVERITY_WEIGHT.get(
                    str(meta.get("severity", "")).lower(), 0.0
                )
            ) if kind == "finding" else 0.0,
            float(in_degree[i]),
            float(out_degree[i])
        ]

        x.append(one_hot + numeric)

    edge_index = [[], []]
    edge_attr = []

    for edge in edges:
        kind = edge["kind"]

        if kind not in EDGE_TYPES:
            raise ValueError("미등록 엣지 종류: " + kind)

        edge_index[0].append(index[edge["src"]])
        edge_index[1].append(index[edge["dst"]])

        one_hot = [
            1.0 if kind == t else 0.0
            for t in EDGE_TYPES
        ]

        numeric = [
            float(edge.get("confidence", 0.0)),
            float(edge.get("inference_method") == "explicit"),
            float(edge.get("evidence_source") in RUNTIME_SOURCES)
        ]

        edge_attr.append(one_hot + numeric)

    targets = []

    for i, node in enumerate(nodes):
        if node["kind"] == "finding":
            if label is None:
                raise ValueError("Finding 라벨 누락: " + scenario)

            targets.append({
                "node_index": i,
                "node_id": node["id"],
                "label": label,
                "label_name": (
                    "REACHABLE" if label == 1
                    else "NOT_REACHABLE"
                )
            })

    return {
        "schema": "swubom-crg-gnn-input-1.0",
        "graph_id": scenario + "_" + run,
        "metadata": {
            "scenario": scenario,
            "run": run,
            "node_count": len(nodes),
            "edge_count": len(edges),
            "finding_count": len(targets),
            "label_source": "integration_table.csv:manual_reachability_gt",
            "target_definition": "structural reachability to /cmd_vel"
        },
        "feature_schema": {
            "node_type_order": NODE_TYPES,
            "node_numeric_order": [
                "is_runtime", "is_actuator",
                "is_critical_interface", "finding_confidence",
                "severity_weight", "in_degree", "out_degree"
            ],
            "edge_type_order": EDGE_TYPES,
            "edge_numeric_order": [
                "confidence", "is_explicit", "is_runtime_evidence"
            ],
            "node_feature_dim": 15,
            "edge_feature_dim": 16
        },
        "node_ids": node_ids,
        "x": x,
        "edge_index": edge_index,
        "edge_attr": edge_attr,
        "targets": targets
    }


def main():
    labels = load_labels()
    OUT.mkdir(parents=True, exist_ok=True)

    totals = Counter()
    outputs = []

    for scenario in ["E1", "E2", "E3", "E4", "E5"]:
        paths = sorted(
            (GRAPH_BASE / scenario).glob("run_*/graph.json")
        )

        for graph_path in paths:
            run = graph_path.parent.name

            result = convert(
                graph_path, scenario, run, labels.get(scenario)
            )

            output_path = OUT / (scenario + "_" + run + ".json")

            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)

            outputs.append(output_path.name)

            totals["graphs"] += 1
            totals["nodes"] += len(result["x"])
            totals["edges"] += len(result["edge_attr"])
            totals["targets"] += len(result["targets"])

            for target in result["targets"]:
                totals["label_" + str(target["label"])] += 1

    print("===== GNN 변환 결과 =====")

    for name in outputs:
        print(name)

    print("그래프:", totals["graphs"])
    print("노드:", totals["nodes"])
    print("엣지:", totals["edges"])
    print("Finding:", totals["targets"])
    print("Positive:", totals["label_1"])
    print("Negative:", totals["label_0"])

    assert totals["graphs"] == 15
    assert totals["targets"] == 18
    assert totals["label_1"] == 12
    assert totals["label_0"] == 6

    print("CONVERSION_PASS")


if __name__ == "__main__":
    main()
