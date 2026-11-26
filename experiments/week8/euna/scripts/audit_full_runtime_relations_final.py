import argparse
import csv
import json
import re
from pathlib import Path
from collections import Counter

ROOT = Path("experiments/week8/euna")
parser = argparse.ArgumentParser()
parser.add_argument("--batch-id", required=True)
args = parser.parse_args()

BATCH = ROOT / "results/model_comparison" / args.batch_id
source = BATCH / "full_locator_audit.csv"

rules = {
    "node_publishes_topic": ("publishers", False, "topic"),
    "node_subscribes_topic": ("subscribers", False, "topic"),
    "topic_subscribed_by_node": ("subscribers", True, "topic"),
    "node_provides_service": ("services", False, "service"),
    "node_calls_service": ("service_clients", False, "service"),
    "node_provides_action": ("action_servers", False, "action"),
    "node_calls_action": ("action_clients", False, "action"),
}

rows = []
cache = {}

with source.open() as f:
    for row in csv.DictReader(f):
        if row["evidence_type"] != "RUNTIME_ROS_GRAPH":
            continue

        if row["kind"] not in rules:
            continue

        field, reverse, interface_kind = rules[row["kind"]]

        node_id = row["dst"] if reverse else row["src"]
        interface_id = row["src"] if reverse else row["dst"]

        status = "NOT_ASSESSED"
        detail = ""

        match = re.fullmatch(
            r"\$\.nodes\[(\d+)\]\.([a-z_]+)\[(\d+)\]",
            row["locator"]
        )

        if (
            match
            and row["locator_status"] == "RESOLVED"
            and row["manifest_binding"] == "MANIFEST_BOUND"
            and row["source_hash_status"] == "MATCH"
        ):
            path = row["resolved_source"]

            if path not in cache:
                cache[path] = json.loads(
                    Path(path).read_text()
                )

            node = cache[path]["nodes"][int(match.group(1))]
            actual_field = match.group(2)
            actual_value = node[actual_field][int(match.group(3))]

            expected_node = node_id.removeprefix("node:")
            expected_interface = interface_id.removeprefix(
                interface_kind + ":"
            )

            actual_node = node.get("node")

            if isinstance(actual_value, str):
                actual_interface = actual_value
            elif isinstance(actual_value, (list, tuple)):
                actual_interface = actual_value[0] if actual_value else None
            elif isinstance(actual_value, dict):
                actual_interface = actual_value.get("name")
            else:
                actual_interface = None

            if actual_node is None or actual_interface is None:
                status = "NOT_ASSESSED"
            elif (
                actual_node == expected_node
                and actual_interface == expected_interface
                and actual_field == field
            ):
                status = "MATCH"
            else:
                status = "MISMATCH"

            detail = json.dumps({
                "expected_node": expected_node,
                "actual_node": actual_node,
                "expected_interface": expected_interface,
                "actual_interface": actual_interface,
                "expected_field": field,
                "actual_field": actual_field,
            }, ensure_ascii=False)


        elif (
            row["locator_status"] == "RESOLVED"
            and row["manifest_binding"] == "MANIFEST_BOUND"
            and row["source_hash_status"] == "MATCH"
        ):
            raw_match = re.fullmatch(
                r"\$\.(imu_publishers|diff_drive_subscribers)\[(\d+)\]\[0\]",
                row["locator"]
            )

            if raw_match:
                raw_field = raw_match.group(1)
                index = int(raw_match.group(2))

                raw_rules = {
                    "imu_publishers": (
                        "/turtlebot3_imu",
                        "publishers"
                    ),
                    "diff_drive_subscribers": (
                        "/turtlebot3_diff_drive",
                        "subscribers"
                    ),
                }

                actual_node, actual_field = raw_rules[raw_field]

                expected_node = node_id.removeprefix("node:")
                expected_interface = interface_id.removeprefix(
                    interface_kind + ":"
                )

                path = Path(row["resolved_source"]).resolve()

                expected_path = Path(
                    "experiments/week5/E5"
                ) / row["run"] / "runtime/imu_graph.json"

                expected_path = expected_path.resolve()

                valid_scope = (
                    row["dataset"] == "week5"
                    and row["scenario"] == "E5"
                    and row["run"] in {"run_04", "run_05"}
                    and path == expected_path
                )

                key = str(path)

                if key not in cache:
                    cache[key] = json.loads(path.read_text())

                record = cache[key][raw_field][index]

                valid_record = (
                    isinstance(record, list)
                    and len(record) == 2
                    and isinstance(record[0], str)
                    and isinstance(record[1], list)
                    and any(
                        isinstance(t, str) and t.strip()
                        for t in record[1]
                    )
                )

                actual_interface = (
                    record[0] if valid_record else None
                )

                if (
                    valid_scope
                    and valid_record
                    and interface_kind == "topic"
                    and actual_node == expected_node
                    and actual_field == field
                    and actual_interface == expected_interface
                ):
                    status = "MATCH"
                else:
                    status = "MISMATCH"

                detail = json.dumps({
                    "source_format": "RECORDED_IMU_GRAPH",
                    "expected_node": expected_node,
                    "actual_node": actual_node,
                    "expected_interface": expected_interface,
                    "actual_interface": actual_interface,
                    "expected_field": field,
                    "actual_field": actual_field,
                    "valid_scope": valid_scope,
                    "valid_record": valid_record,
                }, ensure_ascii=False)

        rows.append({
            **row,
            "relation_audit_status": status,
            "relation_audit_detail": detail,
        })

assert rows, "No runtime relations selected"

output = BATCH / "full_runtime_relation_audit.csv"

with output.open("w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)

print("=== RUNTIME RELATION AUDIT ===")
print("Records:", len(rows))
print(Counter(r["relation_audit_status"] for r in rows))

print("Match rate:", round(
    sum(r["relation_audit_status"] == "MATCH" for r in rows)
    / len(rows) * 100, 4
))

print("\n=== BY MODEL VALIDATION ===")
for key, count in sorted(Counter(
    (r["model_validation"], r["relation_audit_status"])
    for r in rows
).items()):
    print(key, count)

print("\n=== BY RELATION ===")
for key, count in sorted(Counter(
    (r["kind"], r["relation_audit_status"])
    for r in rows
).items()):
    print(key, count)

print("\n=== NON-MATCH RECORDS ===")
for r in rows:
    if r["relation_audit_status"] != "MATCH":
        print(
            r["scenario"],
            r["kind"],
            r["locator"],
            r["relation_audit_status"],
            r["relation_audit_detail"]
        )

print("\nSaved:", output)
