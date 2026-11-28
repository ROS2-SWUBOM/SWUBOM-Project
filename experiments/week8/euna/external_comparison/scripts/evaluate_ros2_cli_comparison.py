import csv
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(
    "experiments/week8/euna/external_comparison/"
    "results/ros2_cli"
)

SECTIONS = {
    "Publishers:": "publishers",
    "Subscribers:": "subscribers",
    "Service Servers:": "services",
    "Service Clients:": "service_clients",
    "Action Servers:": "action_servers",
    "Action Clients:": "action_clients",
}

RULES = {
    "publishers": ("topic", "node_publishes_topic"),
    "subscribers": ("topic", "node_subscribes_topic"),
    "services": ("service", "node_provides_service"),
    "service_clients": ("service", "node_calls_service"),
    "action_servers": ("action", "node_provides_action"),
    "action_clients": ("action", "node_calls_action"),
}

INFRA_TOPICS = {
    "/parameter_events",
    "/rosout",
}

INFRA_SUFFIXES = (
    "/describe_parameters",
    "/get_parameter_types",
    "/get_parameters",
    "/list_parameters",
    "/set_parameters",
    "/set_parameters_atomically",
)

EXPECTED = {
    "R1": {
        ("/talker", "publishers", "/chatter"),
        ("/listener", "subscribers", "/chatter"),
    },
    "R2": {
        ("/add_two_ints_server", "services", "/add_two_ints"),
        ("/external_service_client", "service_clients", "/add_two_ints"),
    },
    "R3": {
        ("/minimal_action_server", "action_servers", "/fibonacci"),
        ("/external_action_client", "action_clients", "/fibonacci"),
    },
}

DUMPS = {
    "R1": ["talker.txt", "listener.txt"],
    "R2": [
        "add_two_ints_server.txt",
        "external_service_client.txt",
    ],
    "R3": [
        "minimal_action_server.txt",
        "external_action_client.txt",
    ],
}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path):
    return json.loads(path.read_text())


def parse_cli(path):
    lines = path.read_text().splitlines()
    node = lines[0].strip()
    field = None
    relations = set()

    for line in lines[1:]:
        text = line.strip()

        if text in SECTIONS:
            field = SECTIONS[text]
            continue

        if not field or not text.startswith("/"):
            continue

        name = text.split(":", 1)[0].strip()

        if name in INFRA_TOPICS:
            continue

        if field in ("services", "service_clients"):
            if name.endswith(INFRA_SUFFIXES):
                continue

        relations.add((node, field, name))

    return relations


def relation_edges(relations):
    edges = {}

    for node, field, interface in relations:
        kind, edge_type = RULES[field]

        key = (
            f"node:{node}",
            f"{kind}:{interface}",
            edge_type,
        )

        edges[key] = (node, field, interface)

        if field == "subscribers":
            reverse = (
                f"topic:{interface}",
                f"node:{node}",
                "topic_subscribed_by_node",
            )

            edges[reverse] = (node, field, interface)

    return edges


def check_evidence(ev, relation, runtime_path, runtime):
    node, field, interface = relation

    if Path(ev["artifact"]).resolve() != runtime_path.resolve():
        return False

    match = re.fullmatch(
        r"\$\.nodes\[(\d+)\]\.(\w+)\[(\d+)\]",
        ev["locator"],
    )

    if not match:
        return False

    i, actual_field, j = match.groups()

    try:
        entry = runtime["nodes"][int(i)]
        value = entry[actual_field][int(j)]
    except (KeyError, IndexError, TypeError):
        return False

    return (
        entry["node"] == node
        and actual_field == field
        and value == interface
        and ev["type"] == "RUNTIME_ROS_GRAPH"
        and ev["observed"] is True
        and ev["validation"] == "VERIFIED"
    )


summary = []
details = []

for case in ("R1", "R2", "R3"):
    directory = ROOT / case

    runtime_path = directory / "runtime_graph.json"
    runtime = read_json(runtime_path)
    graph = read_json(directory / "crg/graph.json")

    cli = set()

    for filename in DUMPS[case]:
        cli.update(parse_cli(directory / "raw" / filename))

    collected = {
        (node["node"], field, interface)
        for node in runtime["nodes"]
        for field in RULES
        for interface in node[field]
    }

    expected_edges = relation_edges(cli)

    runtime_kinds = {
        rule[1] for rule in RULES.values()
    } | {"topic_subscribed_by_node"}

    actual_list = [
        edge for edge in graph["edges"]
        if edge["kind"] in runtime_kinds
    ]

    actual_edges = {
        (e["src"], e["dst"], e["kind"]): e
        for e in actual_list
    }

    missing = set(expected_edges) - set(actual_edges)
    extra = set(actual_edges) - set(expected_edges)

    evidence_pass = 0
    confirmed = 0
    runtime_only = 0

    for key, relation in sorted(expected_edges.items()):
        edge = actual_edges.get(key)

        records = edge["evidence"] if edge else []

        valid = bool(records) and all(
            check_evidence(
                ev, relation, runtime_path, runtime
            )
            for ev in records
        )

        is_confirmed = (
            edge is not None
            and edge["verification_status"] == "CONFIRMED"
        )

        is_runtime_only = (
            edge is not None
            and edge["observation_status"] == "RUNTIME_ONLY"
        )

        evidence_pass += int(valid)
        confirmed += int(is_confirmed)
        runtime_only += int(is_runtime_only)

        details.append({
            "case": case,
            "src": key[0],
            "dst": key[1],
            "kind": key[2],
            "edge_present": edge is not None,
            "evidence_count": len(records),
            "evidence_valid": valid,
            "confirmed": is_confirmed,
            "runtime_only": is_runtime_only,
        })

    bindings = [
        e for e in graph["edges"]
        if e["kind"] == "package_runs_node"
    ]

    expected_bindings = {
        (f'pkg:{n["package"]}', f'node:{n["node"]}')
        for n in runtime["nodes"]
    }

    actual_bindings = {
        (e["src"], e["dst"]) for e in bindings
    }

    binding_pass = (
        expected_bindings == actual_bindings
        and len(bindings) == len(expected_bindings)
        and all(
            e["verification_status"] == "POSSIBLE"
            for e in bindings
        )
    )

    provenance = graph["input_provenance"]
    inputs = directory / "stage5_inputs"

    hash_checks = {
        "runtime_graph_sha256": runtime_path,
        "stage2_sha256": inputs / "stage2_metadata.json",
        "stage4_sha256": inputs / "stage4_findings.json",
        "critical_config_sha256":
            inputs / "critical_interfaces.yaml",
    }

    hash_pass = all(
        provenance.get(key) == sha256(path)
        for key, path in hash_checks.items()
    )

    shutdown_pass = not (
        directory / "shutdown_nodes.txt"
    ).read_text().strip()

    execution_pass = (
        directory / "crg/exit_code.txt"
    ).read_text().strip() == "0"

    passed = all([
        cli == EXPECTED[case],
        cli == collected,
        not missing,
        not extra,
        len(actual_list) == len(actual_edges),
        evidence_pass == len(expected_edges),
        confirmed == len(expected_edges),
        runtime_only == len(expected_edges),
        binding_pass,
        hash_pass,
        shutdown_pass,
        execution_pass,
    ])

    row = {
        "case": case,
        "cli_relations": len(cli),
        "collector_relations": len(collected),
        "cli_collector_matched": len(cli & collected),
        "collector_missing": len(cli - collected),
        "collector_extra": len(collected - cli),
        "expected_crg_edges": len(expected_edges),
        "actual_crg_edges": len(actual_edges),
        "matched_crg_edges": len(
            set(expected_edges) & set(actual_edges)
        ),
        "missing_crg_edges": len(missing),
        "extra_crg_edges": len(extra),
        "evidence_pass": evidence_pass,
        "confirmed": confirmed,
        "runtime_only": runtime_only,
        "package_bindings": len(bindings),
        "binding_pass": binding_pass,
        "input_hash_pass": hash_pass,
        "shutdown_pass": shutdown_pass,
        "execution_pass": execution_pass,
        "result": "PASS" if passed else "FAIL",
    }

    summary.append(row)

    print(f"\n=== {case} ===")
    print(json.dumps(row, indent=2))

    if missing or extra:
        print("Missing:", sorted(missing))
        print("Extra:", sorted(extra))


def write_csv(path, rows):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(rows[0])
        )
        writer.writeheader()
        writer.writerows(rows)


write_csv(ROOT / "comparison_summary.csv", summary)
write_csv(ROOT / "comparison_details.csv", details)

metrics = {
    "case_count": len(summary),
    "passed_cases": sum(
        r["result"] == "PASS" for r in summary
    ),
    "cli_relations": sum(r["cli_relations"] for r in summary),
    "cli_collector_matched": sum(
        r["cli_collector_matched"] for r in summary
    ),
    "expected_crg_edges": sum(
        r["expected_crg_edges"] for r in summary
    ),
    "matched_crg_edges": sum(
        r["matched_crg_edges"] for r in summary
    ),
    "missing_crg_edges": sum(
        r["missing_crg_edges"] for r in summary
    ),
    "extra_crg_edges": sum(
        r["extra_crg_edges"] for r in summary
    ),
    "evidence_pass": sum(r["evidence_pass"] for r in summary),
    "confirmed": sum(r["confirmed"] for r in summary),
    "runtime_only": sum(r["runtime_only"] for r in summary),
    "package_bindings": sum(
        r["package_bindings"] for r in summary
    ),
    "binding_pass_cases": sum(
        r["binding_pass"] for r in summary
    ),
    "input_hash_pass_cases": sum(
        r["input_hash_pass"] for r in summary
    ),
    "independent_detection_benchmark": False,
    "limitations": [
        "Shared ROS2 CLI observation source",
        "Three small controlled communication scenarios",
        "One capture per scenario",
        "Infrastructure interfaces excluded",
        "Researcher-supplied package mapping",
        "Minimal Stage2 fixture and empty findings",
        "No robot control impact validation",
        "Reverse subscription edge is derived",
    ],
}

(ROOT / "comparison_metrics.json").write_text(
    json.dumps(metrics, indent=2) + "\n"
)

print("\n=== FINAL METRICS ===")
print(json.dumps(metrics, indent=2))

if metrics["passed_cases"] != metrics["case_count"]:
    raise SystemExit(1)

print("\nALL COMPARISONS PASS")
