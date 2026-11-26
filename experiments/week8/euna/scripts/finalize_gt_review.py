from pathlib import Path
from collections import Counter
import csv

ROOT = Path(__file__).resolve().parents[1]
GT = ROOT / "ground_truth"

def load(p):
    with p.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def save(p, rows):
    with p.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(rows[0])
        )
        writer.writeheader()
        writer.writerows(rows)

def review(r):
    r = dict(r)

    dataset = r["dataset"]
    scenario = r["scenario"]
    run = r["run"]

    r["reviewer"] = "Euna"
    r["crg_v3_prediction_used"] = "NO"
    r["gt_label_changed"] = "NO"

    if r["gt_reachability"] == "NOT_APPLICABLE":
        status = "CONTROL_INVENTORY_CHECKED"
        scope = "NO_FINDING_CONTROL"
        basis = "stage4_input_inventory.csv"
        limitation = "Not a true negative finding"

    elif dataset == "week5" and scenario in {"E2", "E3"}:
        status = "REVIEWED_LIMITED"
        scope = "ARTIFACT_LEVEL"
        basis = "week5_e2_e3_relation_audit.csv"
        limitation = (
            "Artifact and applied parameter verified; "
            "same-run direct runtime graph unavailable"
        )

    elif dataset == "week5" and scenario == "E5":
        status = "REVIEWED_SCOPED"
        scope = "MODIFIED_REGION_OBSERVED_LAUNCH"
        basis = "week5_e5_relation_audit.csv"

        if run == "run_02":
            limitation = (
                "Original ROS CLI evidence available; "
                "global nonreachability not established"
            )
        else:
            basis += ";week5_e5_imu_graph_audit.csv"
            limitation = (
                "Recorded IMU graph and hashes verified; "
                "original CLI and independent capture "
                "identity unavailable"
            )

    elif dataset == "week7" and scenario == "E13B1":
        status = "REVIEWED_UNKNOWN"
        scope = "OBSERVED_LAUNCH"
        basis = "week7_relation_audit.csv"
        limitation = (
            "Consumer not launched in observed profile; "
            "global reachability remains unknown"
        )

    elif dataset == "week7":
        status = "REVIEWED_SCOPED"
        scope = "NODE_NAME_LEVEL_OBSERVED_LAUNCH"
        basis = "week7_relation_audit.csv"
        limitation = (
            "Partial runtime graph; "
            "instance identity not established; "
            "consumer binding supplied"
        )

    else:
        raise ValueError((dataset, scenario, run))

    r["independent_audit_status"] = status
    r["evaluation_scope"] = scope
    r["audit_reference"] = basis
    r["audit_limitation"] = limitation

    r["gt_evidence_validity"] = "UNKNOWN"

    return r

run_rows = [
    review(r)
    for r in load(GT / "combined_run_gt.csv")
]

finding_rows = [
    review(r)
    for r in load(GT / "combined_finding_gt.csv")
]

assert len(run_rows) == 33
assert len(finding_rows) == 42

assert len({
    (r["dataset"], r["scenario"], r["run"])
    for r in run_rows
}) == 33

assert len({
    r["finding_key"] for r in finding_rows
}) == 42

assert Counter(
    r["gt_reachability"] for r in finding_rows
) == {
    "REACHABLE": 30,
    "NOT_REACHABLE": 6,
    "UNKNOWN": 6,
}

save(GT / "reviewed_run_gt.csv", run_rows)
save(GT / "reviewed_finding_gt.csv", finding_rows)

print("Run GT:", len(run_rows))
print("Finding GT:", len(finding_rows))

print("\nRUN REVIEW STATUS:")
print(dict(Counter(
    r["independent_audit_status"]
    for r in run_rows
)))

print("\nFINDING REVIEW STATUS:")
print(dict(Counter(
    r["independent_audit_status"]
    for r in finding_rows
)))

print("\nGT labels preserved.")
print("CRG v3 predictions not used by this script.")
