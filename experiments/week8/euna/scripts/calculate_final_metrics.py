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


def load(name):
    with (BATCH / name).open() as f:
        return list(csv.DictReader(f))


metrics = []


def add(section, metric, numerator, denominator):
    value = (
        round(numerator / denominator * 100, 6)
        if denominator else None
    )

    metrics.append({
        "section": section,
        "metric": metric,
        "numerator": numerator,
        "denominator": denominator,
        "value_percent": value,
    })

    display = f"{value:.4f}%" if value is not None else "N/A"

    print(
        f"{metric}: {numerator}/{denominator}"
        f" = {display}"
    )


def is_true(value):
    return str(value).lower() in {"true", "1", "yes"}


graphs = load("graph_comparison.csv")
findings = load("finding_comparison.csv")
locators = load("full_locator_audit.csv")
runtime = load("full_runtime_relation_audit.csv")
stage4 = load("full_stage4_relation_audit.csv")
edges = load("full_edge_status_audit.csv")
paths = load("full_path_aggregation_audit.csv")
finding_status = load("full_finding_status_audit.csv")
path_edges = load("full_graph_path_evidence_audit.csv")
execution = load("execution_summary.csv")

assert len(graphs) == 33
assert len(findings) == 42
assert len(execution) == 66
assert len(finding_status) == len(findings)

print("=== EXECUTION ===")

add(
    "Execution",
    "execution_success",
    sum(r["status"] == "PASS" for r in execution),
    len(execution)
)

print("\n=== LEGACY PRESERVATION ===")

for field in (
    "nodes_identical",
    "legacy_edges_identical",
):
    add(
        "Preservation", field,
        sum(is_true(r[field]) for r in graphs),
        len(graphs)
    )

for field in (
    "status_preserved",
    "score_preserved",
    "best_path_preserved",
    "alternative_paths_preserved",
    "legacy_result_preserved",
):
    add(
        "Preservation", field,
        sum(is_true(r[field]) for r in findings),
        len(findings)
    )

print("\n=== EVIDENCE QUALITY ===")

total_edges = sum(int(r["b3_edges"]) for r in graphs)
with_evidence = sum(
    int(r["edges_with_evidence"]) for r in graphs
)

assert len(edges) == total_edges

add(
    "Evidence",
    "edge_evidence_completeness",
    with_evidence,
    total_edges
)

for field, expected in (
    ("locator_status", "RESOLVED"),
    ("manifest_binding", "MANIFEST_BOUND"),
    ("source_hash_status", "MATCH"),
):
    add(
        "Evidence", field,
        sum(r[field] == expected for r in locators),
        len(locators)
    )

verified = [
    r for r in locators
    if r["model_validation"] == "VERIFIED"
]

verified_audits = [
    r for r in runtime + stage4
    if r["model_validation"] == "VERIFIED"
]


def evidence_key(r):
    return tuple(r[k] for k in (
        "dataset", "scenario", "run",
        "src", "dst", "kind",
        "evidence_id", "artifact", "locator"
    ))


expected_records = Counter(
    evidence_key(r) for r in verified
)

audited_records = Counter(
    evidence_key(r) for r in verified_audits
)

matched_records = Counter(
    evidence_key(r)
    for r in verified_audits
    if r["relation_audit_status"] == "MATCH"
)

assert not (audited_records - expected_records)

add(
    "Evidence",
    "verified_relation_audit_coverage",
    sum((expected_records & audited_records).values()),
    len(verified)
)

add(
    "Evidence",
    "verified_relation_source_match",
    sum((expected_records & matched_records).values()),
    len(verified)
)

add(
    "Evidence",
    "runtime_relation_match",
    sum(
        r["relation_audit_status"] == "MATCH"
        for r in runtime
    ),
    len(runtime)
)

add(
    "Evidence",
    "stage4_relation_match",
    sum(
        r["relation_audit_status"] == "MATCH"
        for r in stage4
    ),
    len(stage4)
)

best_edges = sum(
    int(r["best_path_edges"] or 0)
    for r in findings
)

best_with_evidence = sum(
    int(r["best_path_edges_with_evidence"] or 0)
    for r in findings
)

add(
    "Evidence",
    "best_path_evidence_completeness",
    best_with_evidence,
    best_edges
)

print("\n=== STATUS CONSISTENCY ===")

for label, rows in (
    ("edge_status_invariants", edges),
    ("path_status_aggregation", paths),
    ("finding_status_aggregation", finding_status),
):
    add(
        "Consistency", label,
        sum(r["audit_status"] == "PASS" for r in rows),
        len(rows)
    )

add(
    "Consistency",
    "graph_path_evidence_match",
    sum(r["status"] == "MATCH" for r in path_edges),
    len(path_edges)
)

print("\n=== REACHABILITY ===")

reachability_summary = {}

for model in ("b2", "b3"):
    counts = Counter()

    for r in findings:
        gt = r["gt_reachability"]
        status = r[f"{model}_status"]

        if status == "critical_interface_reachable":
            pred = "REACHABLE"
        elif status == "verified_not_reachable":
            pred = "NOT_REACHABLE"
        else:
            pred = "UNKNOWN"

        counts[(gt, pred)] += 1

    tp = counts[("REACHABLE", "REACHABLE")]
    tn = counts[("NOT_REACHABLE", "NOT_REACHABLE")]
    fp = counts[("NOT_REACHABLE", "REACHABLE")]
    fn = counts[("REACHABLE", "NOT_REACHABLE")]

    positive_abstain = counts[("REACHABLE", "UNKNOWN")]
    negative_abstain = counts[("NOT_REACHABLE", "UNKNOWN")]

    known = tp + tn + fp + fn + positive_abstain + negative_abstain
    decided = tp + tn + fp + fn

    unknown = sum(
        n for (gt, pred), n in counts.items()
        if pred == "UNKNOWN"
    )

    print(f"\n--- {model.upper()} ---")

    for key, count in sorted(counts.items()):
        print(key, count)

    section = f"Reachability_{model.upper()}"

    add(section, "precision", tp, tp + fp)

    add(
        section, "recall_including_positive_abstention",
        tp, tp + fn + positive_abstain
    )

    add(
        section, "f1_including_positive_abstention",
        2 * tp,
        2 * tp + fp + fn + positive_abstain
    )

    add(section, "selective_accuracy", tp + tn, decided)
    add(section, "decision_coverage_known_gt", decided, known)
    add(section, "unknown_rate_all_findings", unknown, len(findings))

    reachability_summary[model] = {
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "explicit_fn": fn,
        "positive_abstention": positive_abstain,
        "negative_abstention": negative_abstain,
        "known_gt": known,
        "decided_known_gt": decided,
        "confusion_counts": [
            {"gt": gt, "prediction": pred, "count": n}
            for (gt, pred), n in sorted(counts.items())
        ],
    }

print("\n=== CONFIRMED REACHABILITY ===")

reachable = [
    r for r in findings
    if r["b3_status"] == "critical_interface_reachable"
]

confirmed = [
    r for r in reachable
    if r["b3_evidence_status"] == "CONFIRMED"
]

confirmed_known = [
    r for r in confirmed
    if r["gt_reachability"] in {
        "REACHABLE", "NOT_REACHABLE"
    }
]

add(
    "Confirmed",
    "confirmed_reachable_finding_coverage",
    len(confirmed),
    len(reachable)
)

add(
    "Confirmed",
    "confirmed_precision_known_gt",
    sum(
        r["gt_reachability"] == "REACHABLE"
        for r in confirmed_known
    ),
    len(confirmed_known)
)

print("\n=== DISTRIBUTIONS ===")

distributions = {
    "edge_verification": dict(Counter(
        r["verification_status"] for r in edges
    )),
    "edge_observation": dict(Counter(
        r["observation_status"] for r in edges
    )),
    "evidence_validation": dict(Counter(
        r["model_validation"] for r in locators
    )),
    "finding_evidence_status": dict(Counter(
        r["actual_status"] or "NO_PATH"
        for r in finding_status
    )),
}

for key, value in distributions.items():
    print(key, value)

output = BATCH / "final_metrics.csv"

with output.open("w", newline="") as f:
    writer = csv.DictWriter(
        f, fieldnames=list(metrics[0])
    )
    writer.writeheader()
    writer.writerows(metrics)

summary = {
    "batch_id": args.batch_id,
    "run_count": len(graphs),
    "finding_count": len(findings),
    "metrics": metrics,
    "reachability": reachability_summary,
    "distributions": distributions,
    "limitations": [
        "Finding records are not independent interventions.",
        "E5 negative GT is scoped to the annotated region.",
        "UNKNOWN GT is excluded from binary accuracy metrics.",
        "Positive abstentions reduce retrieval recall.",
        "Evidence source match is not causal validation.",
        "Consumer and region mappings are supplied inputs.",
        "BOTH scope validation requires separate cases.",
        "CLI elapsed time is not isolated graph build time."
    ],
}

json_output = BATCH / "final_metrics.json"

json_output.write_text(
    json.dumps(summary, indent=2, ensure_ascii=False)
)

print("\nSaved:", output)
print("Saved:", json_output)
