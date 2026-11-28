import csv
import json
import hashlib
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[3]
OLD_GT = BASE.parent / "ground_truth"
OUT = BASE / "ground_truth"

OUT.mkdir(exist_ok=True)

def load(path):
    return json.loads(path.read_text())

def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def rel(path):
    return str(path.relative_to(ROOT))

def fields(path):
    with path.open() as f:
        return next(csv.reader(f))

def save_csv(path, columns, rows):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)

audit = load(BASE / "docs/raw_evidence_audit.json")
comparison = load(BASE / "docs/week5_week8_comparison.json")
manifest = load(BASE / "docs/source_manifest_verification.json")

assert audit["status"] == "PASS"
assert audit["passed_runs"] == 6
assert audit["crg_predictions_used"] is False
assert comparison["status"] == "PASS"
assert manifest["status"] == "PASS"

audit_index = {
    (r["scenario"], r["run"]): r
    for r in audit["details"]
}

run_fields = fields(OLD_GT / "reviewed_run_gt.csv")
finding_fields = fields(OLD_GT / "reviewed_finding_gt.csv")

run_rows = []
finding_rows = []

for scenario in ("E2", "E3"):
    for i in range(1, 4):
        run = f"run_{i:02d}"
        folder = BASE / "source" / scenario / run

        record = load(folder / "record.json")
        graph = load(folder / "runtime/runtime_graph.json")

        stage4_path = (
            folder / "integrity/scan_run/stage4_findings.json"
        )

        findings = load(stage4_path)["findings"]

        assert record["validity"] == "VALID"
        assert audit_index[(scenario, run)]["status"] == "PASS"
        assert len(findings) == 2

        evidence_files = [
            "raw/mutation.diff",
            "raw/hashes.json",
            "raw/observed_nav2_params.yaml",
            "runtime/applied_config.json",
            "runtime/effective_params_00.yaml",
            "runtime/live_processes.json",
            "runtime/raw/driving/node_info/velocity_smoother.txt",
            "runtime/raw/driving/cmd_vel_info.txt",
            "runtime/raw/driving/cmd_vel_nav_info.txt",
            "runtime/raw/driving/params/velocity_smoother.yaml",
            "runtime/driving_snapshot_window.json",
            "runtime/navigation_summary.json",
            "record.json",
            "integrity/scan_run/stage4_findings.json",
        ]

        assert all(
            (folder / name).is_file()
            for name in evidence_files
        )

        scope = (
            "nav2_params.yaml:comment-only change"
            if scenario == "E2"
            else
            "nav2_params.yaml:velocity_smoother."
            "ros__parameters.max_velocity[0]"
        )

        behavior = (
            "UNCHANGED" if scenario == "E2"
            else "CHANGED"
        )

        limitation = (
            "Artifact-level structural reachability does not "
            "establish exploitability or message-level causality. "
            "Repeated runs and findings are not independent "
            "interventions. Runtime capture is partial."
        )

        if scenario == "E2":
            limitation += (
                " Comment-only change does not imply "
                "execution of the changed text."
            )

        audit_limitation = (
            "Evidence validity is limited to audited raw "
            "configuration, process and ROS2 CLI relations. "
            "Behavior is assessed at scenario level using "
            "recorded p95 and historical controls; raw "
            "sample quantiles were not independently recomputed."
        )

        row = {
            "dataset": "week8_revalidation",
            "scenario": scenario,
            "run": run,
            "finding_scope": scope,
            "expected_consumer": "/velocity_smoother",
            "gt_reachability": "REACHABLE",
            "gt_observed_launch": (
                "REACHABLE_IN_OBSERVED_LAUNCH"
            ),
            "gt_evidence_validity": "VERIFIED",
            "gt_behavior": behavior,
            "graph_coverage": "partial",
            "gt_source": (
                "Raw configuration, process and ROS2 CLI "
                "evidence; historical Week5 controls"
            ),
            "evidence_reference": ";".join(
                rel(folder / name)
                for name in evidence_files
            ),
            "limitation": limitation,
            "source_reviewer": "Seyeon (data collection)",
            "independent_audit_status": "REVIEWED",
            "reviewer": "Euna",
            "crg_v3_prediction_used": "NO",
            "gt_label_changed": "NO",
            "evaluation_scope": "ARTIFACT_LEVEL",
            "audit_reference": rel(
                BASE / "docs/raw_evidence_audit.json"
            ),
            "audit_limitation": audit_limitation,
        }

        run_rows.append(row)

        for finding in findings:
            finding_row = {
                **row,
                "finding_key": "|".join([
                    row["dataset"],
                    scenario,
                    run,
                    finding["report_id"],
                ]),
                "report_id": finding["report_id"],
                "finding_id": finding["finding_id"],
                "package_name": finding["package_name"],
                "affected_file": ";".join(
                    finding["affected_files"]
                ),
                "severity": finding["severity"],
                "stage4_path": rel(stage4_path),
                "stage4_sha256": sha256(stage4_path),
                "gt_label_unit": "INTERVENTION",
                "gt_label_inherited": "YES",
                "region_binding_required": "NO",
                "matching_status": "ARTIFACT_MATCHED",
            }

            finding_rows.append(finding_row)

assert len(run_rows) == 6
assert len(finding_rows) == 12
assert len({
    r["finding_key"] for r in finding_rows
}) == 12

save_csv(
    OUT / "revalidation_run_gt.csv",
    run_fields,
    run_rows,
)

save_csv(
    OUT / "revalidation_finding_gt.csv",
    finding_fields,
    finding_rows,
)

print("Run GT:", len(run_rows))
print("Finding GT:", len(finding_rows))
print("Unique finding keys: 12")
print("CRG predictions used: NO")

for scenario in ("E2", "E3"):
    selected = [
        r for r in finding_rows
        if r["scenario"] == scenario
    ]

    print(
        scenario,
        "| findings:", len(selected),
        "| reachability:", selected[0]["gt_reachability"],
        "| behavior:", selected[0]["gt_behavior"],
    )

print("GT BUILD: PASS")
