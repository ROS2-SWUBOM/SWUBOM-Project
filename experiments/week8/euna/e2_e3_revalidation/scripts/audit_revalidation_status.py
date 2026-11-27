import csv
import json
import hashlib
import subprocess
import sys
from pathlib import Path
from collections import Counter

BASE = Path(__file__).resolve().parents[1]
RESULTS = BASE / "results/model_comparison_v2"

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

def load(path):
    return json.loads(path.read_text())

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def verify():
    subprocess.run(
        ["sha256sum", "-c", "input_freeze_manifest_v2.sha256"],
        cwd=BASE / "docs",
        check=True,
    )

    subprocess.run(
        [
            sys.executable,
            str(BASE / "scripts/verify_revalidation_input_freeze_v2.py"),
        ],
        check=True,
    )

def edge_key(edge):
    return (
        edge["src"],
        edge["dst"],
        edge["kind"],
    )

def normalized_evidence(items):
    return sorted(
        json.dumps(item, sort_keys=True, ensure_ascii=False)
        for item in items
    )

def expected_path_status(edges):
    statuses = [
        edge.get("verification_status")
        for edge in edges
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

verify()

manifest_path = BASE / "docs/input_freeze_manifest_v2.json"
manifest = load(manifest_path)

locator_summary = load(
    RESULTS / "revalidation_locator_summary.json"
)

process_summary = load(
    RESULTS / "revalidation_process_binding_audit.json"
)

assert locator_summary["status"] == "PASS"
assert locator_summary["evidence_records"] == 6324

assert process_summary["status"] == "PASS"
assert process_summary["passed_cases"] == 6
assert process_summary["remaining_process_audits"] == 0

edge_rows = []
path_edge_rows = []
path_rows = []
finding_rows = []

for entry in manifest["rows"]:
    condition = entry["condition"]
    scenario = entry["scenario"]
    run = entry["run"]

    folder = RESULTS / condition / scenario / run / "B3"

    graph = load(folder / "graph.json")
    report = load(folder / "stage5.json")
    execution = load(folder / "execution.json")

    assert execution["status"] == "PASS"

    assert execution["model_commit"] == (
        manifest["models"]["B3"]["commit"]
    )

    assert execution["input_manifest_sha256"] == sha(manifest_path)
    assert execution["graph_sha256"] == sha(folder / "graph.json")
    assert execution["stage5_sha256"] == sha(folder / "stage5.json")

    context = {
        "condition": condition,
        "scenario": scenario,
        "run": run,
    }

    graph_edges = {
        edge_key(edge): edge
        for edge in graph["edges"]
    }

    assert len(graph_edges) == len(graph["edges"])

    for edge in graph["edges"]:
        evidence = edge.get("evidence") or []
        verification = edge.get("verification_status")
        observation = edge.get("observation_status")

        validations = {
            ev.get("validation")
            for ev in evidence
        }

        ids = [
            ev.get("evidence_id")
            for ev in evidence
        ]

        errors = []

        if not evidence:
            errors.append("MISSING_EVIDENCE")

        if verification not in VALID_EDGE:
            errors.append("INVALID_VERIFICATION")

        if observation not in VALID_OBSERVATION:
            errors.append("INVALID_OBSERVATION")

        if any(not x for x in ids):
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
                ev.get("type") == "RUNTIME_ROS_GRAPH"
                and ev.get("observed") is True
                for ev in evidence
            ):
                errors.append("RUNTIME_OBSERVATION_MISSING")

        if (
            edge["kind"] in RUNTIME_KINDS
            and verification == "CONFIRMED"
        ):
            if not any(
                ev.get("type") == "RUNTIME_ROS_GRAPH"
                and ev.get("validation") == "VERIFIED"
                and ev.get("observed") is True
                for ev in evidence
            ):
                errors.append("RUNTIME_CONFIRMATION_MISSING")

        if observation == "BOTH":
            errors.append("BOTH_SCOPE_REVIEW_REQUIRED")

        if edge["kind"] == "configuration_consumed_by_node":
            if verification != "POSSIBLE":
                errors.append("UNEXPECTED_CONSUMER_CONFIRMATION")

            if observation != "STATIC_ONLY":
                errors.append("UNEXPECTED_CONSUMER_OBSERVATION")

        edge_rows.append({
            **context,
            "src": edge["src"],
            "dst": edge["dst"],
            "kind": edge["kind"],
            "verification_status": verification,
            "observation_status": observation,
            "evidence_count": len(evidence),
            "audit_status": "FAIL" if errors else "PASS",
            "errors": ";".join(errors),
        })

    findings = [
        finding
        for group in report["packages"].values()
        for finding in group
    ]

    findings.extend(
        report.get("unmapped_findings", [])
    )

    assert len(findings) == 2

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
            path_errors = []
            edges = path["edges"]

            if not edges:
                path_errors.append("EMPTY_PATH")

            for i, edge in enumerate(edges):
                original = graph_edges.get(edge_key(edge))
                errors = []

                if original is None:
                    errors.append("GRAPH_EDGE_NOT_FOUND")
                else:
                    for field in (
                        "confidence",
                        "evidence_source",
                        "inference_method",
                        "verification_status",
                        "observation_status",
                        "evidence",
                    ):
                        if field not in edge or field not in original:
                            errors.append(field + "_MISSING")
                            continue

                        a = edge[field]
                        b = original[field]

                        if field == "evidence":
                            a = normalized_evidence(a)
                            b = normalized_evidence(b)

                        if a != b:
                            errors.append(field + "_MISMATCH")

                if i > 0 and edges[i-1]["dst"] != edge["src"]:
                    errors.append("PATH_DISCONNECTED")

                path_edge_rows.append({
                    **context,
                    "report_id": finding["report_id"],
                    "path": label,
                    "edge_index": i,
                    "src": edge["src"],
                    "dst": edge["dst"],
                    "kind": edge["kind"],
                    "audit_status": "FAIL" if errors else "PASS",
                    "errors": ";".join(errors),
                })

                if errors:
                    path_errors.extend(errors)

            expected = expected_path_status(edges)
            actual = path.get("evidence_status")

            expected_statuses.append(expected)

            if expected != actual:
                path_errors.append("PATH_STATUS_MISMATCH")

            path_rows.append({
                **context,
                "report_id": finding["report_id"],
                "path": label,
                "edge_count": len(edges),
                "expected_status": expected,
                "actual_status": actual,
                "audit_status": (
                    "FAIL" if path_errors else "PASS"
                ),
                "errors": ";".join(path_errors),
            })

        expected = expected_finding_status(
            expected_statuses
        )

        actual = finding.get("evidence_status")
        errors = []

        if expected != actual:
            errors.append("FINDING_STATUS_MISMATCH")

        if condition in {"R0", "R1", "R2"}:
            if paths or actual is not None:
                errors.append("UNEXPECTED_PATH_OR_STATUS")

        if condition in {"R3", "R4"}:
            if not paths or actual != "POSSIBLE":
                errors.append("UNEXPECTED_REACHABLE_EVIDENCE_STATUS")

        finding_rows.append({
            **context,
            "report_id": finding["report_id"],
            "path_count": len(paths),
            "expected_status": expected,
            "actual_status": actual,
            "audit_status": "FAIL" if errors else "PASS",
            "errors": ";".join(errors),
        })

    print(condition, scenario, run, "AUDITED")

assert len(manifest["rows"]) == 30
assert len(edge_rows) == 6288
assert len(finding_rows) == 60

assert sum(
    row["path_count"] > 0
    for row in finding_rows
) == 24

assert sum(
    row["path_count"] == 0
    for row in finding_rows
) == 36

assert sum(
    row["path"] == "BEST"
    for row in path_rows
) == 24

groups = {
    "edge": edge_rows,
    "graph_path_edge": path_edge_rows,
    "path": path_rows,
    "finding": finding_rows,
}

summary = {
    "graphs": 30,
    "audits": {},
    "conditions": {},
}

for name, rows in groups.items():
    assert rows

    path = RESULTS / f"revalidation_{name}_status_audit.csv"

    with path.open("x", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(rows[0])
        )
        writer.writeheader()
        writer.writerows(rows)

    counts = Counter(
        row["audit_status"] for row in rows
    )

    summary["audits"][name] = {
        "records": len(rows),
        "passed": counts["PASS"],
        "failed": counts["FAIL"],
    }

    for row in rows:
        if row["audit_status"] != "PASS":
            print("FAILED:", row)

for condition in ("R0", "R1", "R2", "R3", "R4"):
    edges = [
        r for r in edge_rows
        if r["condition"] == condition
    ]

    paths = [
        r for r in path_rows
        if r["condition"] == condition
    ]

    findings = [
        r for r in finding_rows
        if r["condition"] == condition
    ]

    summary["conditions"][condition] = {
        "edge_status": dict(Counter(
            r["verification_status"] for r in edges
        )),
        "observation_status": dict(Counter(
            r["observation_status"] for r in edges
        )),
        "path_status": dict(Counter(
            r["actual_status"] for r in paths
        )),
        "finding_status": dict(Counter(
            r["actual_status"] or "NO_PATH"
            for r in findings
        )),
    }

summary["failed_checks"] = sum(
    item["failed"]
    for item in summary["audits"].values()
)

summary["findings_with_paths"] = 24
summary["findings_without_paths"] = 36

summary["confirmed_findings"] = sum(
    r["actual_status"] == "CONFIRMED"
    for r in finding_rows
)

summary["possible_findings"] = sum(
    r["actual_status"] == "POSSIBLE"
    for r in finding_rows
)

summary["status"] = (
    "PASS"
    if summary["failed_checks"] == 0
    else "FAIL"
)

verify()

with (RESULTS / "revalidation_status_summary.json").open("x") as f:
    json.dump(summary, f, indent=2)
    f.write("\n")

print("\n===== FINAL STATUS AUDIT =====")
print(json.dumps(summary, indent=2))

sys.exit(0 if summary["status"] == "PASS" else 1)
