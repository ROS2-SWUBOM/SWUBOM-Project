from pathlib import Path
from collections import Counter
import csv
import json

ROOT = Path(__file__).resolve().parents[1]
GT = ROOT / "ground_truth"
SOURCE = GT / "source"

with (SOURCE / "week5_structural_gt.json").open(
    encoding="utf-8"
) as f:
    structural = json.load(f)

with (SOURCE / "week5_behavior_gt.csv").open(
    encoding="utf-8-sig"
) as f:
    behavior_rows = list(csv.DictReader(f))

behavior = {
    (r["scenario"], r["run"]): r
    for r in behavior_rows
}

assert len(behavior_rows) == len(behavior) == 15

expected_runs = {
    "E1": {"run_01", "run_02", "run_03"},
    "E2": {"run_01", "run_02", "run_03"},
    "E3": {"run_01", "run_02", "run_03"},
    "E4": {"run_01", "run_02", "run_03"},
    "E5": {"run_02", "run_04", "run_05"},
}

scope = {
    "E1": "",
    "E2": "nav2_params.yaml:comment-only change",
    "E3": "nav2_params.yaml:max_velocity",
    "E4": "",
    "E5": "waffle.model:IMU z-noise region",
}

consumer = {
    "E1": "",
    "E2": "/velocity_smoother",
    "E3": "/velocity_smoother",
    "E4": "",
    "E5": "/turtlebot3_imu",
}

observed_launch = {
    "E1": "NO_FINDING",
    "E2": "REACHABLE_IN_OBSERVED_LAUNCH",
    "E3": "REACHABLE_IN_OBSERVED_LAUNCH",
    "E4": "NO_FINDING",
    "E5": "NOT_REACHABLE_IN_OBSERVED_LAUNCH",
}

rows = []

for scenario, runs in expected_runs.items():
    decision = structural["decisions"][scenario]
    aggregate = structural["aggregates"][scenario]

    actual_runs = {
        r["run_id"] for r in aggregate["runs"]
    }

    assert actual_runs == runs, scenario
    assert aggregate["valid_run_count"] == 3

    for item in aggregate["runs"]:
        run = item["run_id"]
        record = item["record"]

        assert record["validity"] == "VALID"

        b = behavior[(scenario, run)]

        assert b["agreement"] == "1"
        assert b["final_gt"] in {"0", "1"}
        assert (
            b["final_gt"]
            == b["jaehee_gt"]
            == b["seyeon_gt"]
        )

        behavior_label = {
            "0": "UNCHANGED",
            "1": "CHANGED",
        }[b["final_gt"]]

        reachability = decision[
            "manual_reachability_gt"
        ]

        base = f"experiments/week5/{scenario}/{run}"

        references = [
            f"{base}/record.json",
            f"{base}/integrity/scan_run/stage4_findings.json",
            f"{base}/runtime/applied_config.json",
            f"{base}/runtime/navigation_summary.json",
        ]

        limitation = (
            "Scenario-level structural GT inherited "
            "by valid repeated runs; "
            "runtime equivalence assessed at scenario level; "
            "graph coverage pending validation."
        )

        if scenario in {"E1", "E4"}:
            limitation += (
                " No finding; not a reachability TN."
            )

        if scenario == "E1":
            limitation += (
                " Behavior label uses consensus CSV; "
                "structural source runtime label is N/A."
            )

        if scenario == "E2":
            limitation += (
                " Artifact-level structural reachability "
                "does not imply comment execution."
            )

        if scenario == "E5":
            references.extend([
                f"{base}/raw/observed_waffle.model",
                f"{base}/runtime/imu_idle_summary.json",
                f"{base}/runtime/turtlebot3_imu_node_info.txt",
                f"{base}/runtime/turtlebot3_diff_drive_node_info.txt",
            ])

            limitation += (
                " Negative label restricted to modified "
                "IMU region and observed control scope; "
                "IMU output itself changed; "
                "not global nonreachability."
            )

        rows.append({
            "dataset": "week5",
            "scenario": scenario,
            "run": run,
            "finding_scope": scope[scenario],
            "expected_consumer": consumer[scenario],
            "gt_reachability": reachability,
            "gt_observed_launch": observed_launch[scenario],
            "gt_evidence_validity": "UNKNOWN",
            "gt_behavior": behavior_label,
            "graph_coverage": "UNKNOWN",
            "gt_source": (
                "ground_truth/source/week5_structural_gt.json;"
                "ground_truth/source/week5_behavior_gt.csv"
            ),
            "evidence_reference": ";".join(references),
            "limitation": limitation,
            "source_reviewer": (
                "Jaehee (structural); "
                "Jaehee+Seyeon (behavior)"
            ),
            "independent_audit_status": "PENDING",
        })

rows.sort(key=lambda r: (r["scenario"], r["run"]))

assert len(rows) == 15
assert {
    (r["scenario"], r["run"]) for r in rows
} == set(behavior)

output = GT / "week5_run_gt.csv"

with output.open("w", encoding="utf-8", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)

print("Saved:", output)
print("Total runs:", len(rows))
print("Reachability:", dict(Counter(
    r["gt_reachability"] for r in rows
)))
print("Behavior:", dict(Counter(
    r["gt_behavior"] for r in rows
)))
