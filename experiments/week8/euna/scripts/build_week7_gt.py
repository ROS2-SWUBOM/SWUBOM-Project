import csv
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "ground_truth/source/week7_structural_gt.csv"
OUTPUT = ROOT / "ground_truth/week7_run_gt.csv"

LABEL_MAP = {
    "REACHABLE_IN_OBSERVED_LAUNCH": "REACHABLE",
    "NO_ACTIVE_CONSUMER_IN_OBSERVED_LAUNCH": "UNKNOWN",
    "NO_FINDING": "NOT_APPLICABLE",
}

with SOURCE.open(encoding="utf-8-sig", newline="") as f:
    source_rows = list(csv.DictReader(f))

rows = []

for r in source_rows:
    original = r["independent_structural_gt"]

    assert r["crg_output_used"] == "NO"
    assert r["runtime_speed_gt_used"] == "NO"

    rows.append({
        "dataset": "week7",
        "scenario": r["condition"],
        "run": r["run"],
        "finding_scope": r["finding_scope"],
        "expected_consumer": r["expected_consumer"],
        "gt_reachability": LABEL_MAP[original],
        "gt_observed_launch": original,
        "gt_evidence_validity": "UNKNOWN",
        "gt_behavior": "UNKNOWN",
        "graph_coverage": r["graph_coverage"],
        "gt_source": str(SOURCE.relative_to(ROOT)),
        "evidence_reference": r["evidence"],
        "limitation": r["limitation"],
        "source_reviewer": "Jaehee",
        "independent_audit_status": "PENDING",
    })

assert len(rows) == 18
assert len({
    (r["dataset"], r["scenario"], r["run"])
    for r in rows
}) == 18

with OUTPUT.open("w", encoding="utf-8", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)

print("Saved:", OUTPUT)
print("Total runs:", len(rows))
print("Reachability:", dict(
    Counter(r["gt_reachability"] for r in rows)
))
