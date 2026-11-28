import argparse
import csv
import json
from pathlib import Path
from collections import Counter

ROOT = Path("experiments/week8/euna")

parser = argparse.ArgumentParser()
parser.add_argument("--batch-id", required=True)
args = parser.parse_args()

BATCH = ROOT / "results/model_comparison" / args.batch_id
MODEL = BATCH / "B3"

VALID_EDGE = {
    "CONFIRMED", "POSSIBLE", "UNRESOLVED"
}

VALID_OBSERVATION = {
    "STATIC_ONLY", "RUNTIME_ONLY",
    "BOTH", "NOT_ASSESSED"
}

RUNTIME_KINDS = {
    "node_publishes_topic",
    "node_subscribes_topic",
    "topic_subscribed_by_node",
    "node_provides_service",
    "node_calls_service",
    "node_provides_action",
    "node_calls_action",
}

edge_rows = []
finding_rows = []
path_rows = []


def expected_path_status(path):
    statuses = [
        e.get("verification_status")
        for e in path.get("edges", [])
    ]

    if not statuses:
        return "UNRESOLVED"

    if any(s not in VALID_EDGE for s in statuses):
        return "UNRESOLVED"

    if "UNRESOLVED" in statuses:
        return "UNRESOLVED"

    if "POSSIBLE" in statuses:
        return "POSSIBLE"

    return "CONFIRMED"


def expected_finding_status(statuses):
    if not statuses:
        return None

    if "CONFIRMED" in statuses:
        return "CONFIRMED"

    if "POSSIBLE" in statuses:
        return "POSSIBLE"

    return "UNRESOLVED"


graphs = sorted(MODEL.glob("*/*/*/graph.json"))
assert graphs, "No graphs found"

for graph_path in graphs:
    dataset, scenario, run = (
        graph_path.relative_to(MODEL).parts[:3]
    )

    graph = json.loads(graph_path.read_text())

    for edge in graph["edges"]:
        evidence = edge.get("evidence") or []
        verification = edge.get("verification_status")
        observation = edge.get("observation_status")

        validations = {
            e.get("validation") for e in evidence
        }

        ids = [
            e.get("evidence_id") for e in evidence
        ]

        errors = []

        if verification not in VALID_EDGE:
            errors.append("INVALID_VERIFICATION_STATUS")

        if observation not in VALID_OBSERVATION:
            errors.append("INVALID_OBSERVATION_STATUS")

        if None in ids or "" in ids:
            errors.append("MISSING_EVIDENCE_ID")

        if len(ids) != len(set(ids)):
            errors.append("DUPLICATE_EVIDENCE_ID")

        if (
            "CONTRADICTED" in validations
            and verification != "UNRESOLVED"
        ):
            errors.append("CONTRADICTION_NOT_UNRESOLVED")

        if (
            verification == "CONFIRMED"
            and "VERIFIED" not in validations
        ):
            errors.append("UNSUPPORTED_CONFIRMED")

        if observation == "RUNTIME_ONLY":
            if not any(
                e.get("type") == "RUNTIME_ROS_GRAPH"
                and e.get("observed") is True
                for e in evidence
            ):
                errors.append("RUNTIME_OBSERVATION_MISSING")

        if (
            edge["kind"] in RUNTIME_KINDS
            and verification == "CONFIRMED"
        ):
            if not any(
                e.get("type") == "RUNTIME_ROS_GRAPH"
                and e.get("validation") == "VERIFIED"
                and e.get("observed") is True
                for e in evidence
            ):
                errors.append("RUNTIME_CONFIRMATION_MISSING")

        if observation == "BOTH":
            both_check = "SCOPE_REVIEW_REQUIRED"
        else:
            both_check = "NOT_APPLICABLE"

        edge_rows.append({
            "dataset": dataset,
            "scenario": scenario,
            "run": run,
            "src": edge["src"],
            "dst": edge["dst"],
            "kind": edge["kind"],
            "verification_status": verification,
            "observation_status": observation,
            "evidence_count": len(evidence),
            "both_scope_check": both_check,
            "audit_status": "FAIL" if errors else "PASS",
            "errors": ";".join(errors),
        })

    report = json.loads(
        (graph_path.parent / "stage5.json").read_text()
    )

    findings = [
        f
        for group in report.get("packages", {}).values()
        for f in group
    ]

    findings.extend(
        report.get("unmapped_findings", [])
    )

    for finding in findings:
        paths = []

        if finding.get("best_path") is not None:
            paths.append(("BEST", finding["best_path"]))

        for i, path in enumerate(
            finding.get("alternative_paths") or [], 1
        ):
            paths.append((f"ALT_{i}", path))

        expected_statuses = []

        for label, path in paths:
            expected = expected_path_status(path)
            actual = path.get("evidence_status")

            expected_statuses.append(expected)

            path_rows.append({
                "dataset": dataset,
                "scenario": scenario,
                "run": run,
                "report_id": finding["report_id"],
                "path": label,
                "expected_status": expected,
                "actual_status": actual,
                "audit_status": (
                    "PASS" if expected == actual else "FAIL"
                ),
            })

        expected = expected_finding_status(
            expected_statuses
        )
        actual = finding.get("evidence_status")

        finding_rows.append({
            "dataset": dataset,
            "scenario": scenario,
            "run": run,
            "report_id": finding["report_id"],
            "path_count": len(paths),
            "expected_status": expected,
            "actual_status": actual,
            "audit_status": (
                "PASS" if expected == actual else "FAIL"
            ),
        })


def save(name, rows):
    assert rows, f"No rows for {name}"

    with (BATCH / name).open("w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(rows[0])
        )
        writer.writeheader()
        writer.writerows(rows)


save("full_edge_status_audit.csv", edge_rows)
save("full_path_aggregation_audit.csv", path_rows)
save("full_finding_status_audit.csv", finding_rows)

print("=== FULL STATUS AUDIT ===")
print("Runs:", len(graphs))

for label, rows in (
    ("EDGE", edge_rows),
    ("PATH", path_rows),
    ("FINDING", finding_rows),
):
    print(f"\n=== {label} ===")
    print("Records:", len(rows))
    print(dict(Counter(
        r["audit_status"] for r in rows
    )))

    for row in rows:
        if row["audit_status"] != "PASS":
            print(row)

print("\n=== FINDING STATUS DISTRIBUTION ===")
print(dict(Counter(
    r["actual_status"] for r in finding_rows
)))

print("\n=== OBSERVATION STATUS DISTRIBUTION ===")
print(dict(Counter(
    r["observation_status"] for r in edge_rows
)))

print("\n=== BOTH SCOPE REVIEW ===")
print(dict(Counter(
    r["both_scope_check"] for r in edge_rows
)))

print("\n=== FINAL AUDIT RESULT ===")

failed = sum(
    r["audit_status"] != "PASS"
    for rows in (edge_rows, path_rows, finding_rows)
    for r in rows
)

pending_scope = sum(
    r["both_scope_check"] == "SCOPE_REVIEW_REQUIRED"
    for r in edge_rows
)

print("Failed checks:", failed)
print("Pending BOTH scope reviews:", pending_scope)

print(
    "PASS" if failed == 0 and pending_scope == 0
    else "REVIEW_REQUIRED"
)
