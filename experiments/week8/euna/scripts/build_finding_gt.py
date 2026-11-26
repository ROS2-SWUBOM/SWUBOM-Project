from pathlib import Path
from collections import Counter
import csv
import json
import hashlib

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parents[2]
GT = ROOT / "ground_truth"

with (GT / "combined_run_gt.csv").open(
    encoding="utf-8-sig"
) as f:
    run_rows = list(csv.DictReader(f))

assert len(run_rows) == 33

EXPECTED_TYPES = {
    "hash_mismatch",
    "modified_known_package",
}

finding_rows = []
inventory = []

for r in run_rows:
    dataset = r["dataset"]
    scenario = r["scenario"]
    run = r["run"]

    if dataset == "week5":
        base = PROJECT / "experiments/week5"
    elif dataset == "week7":
        base = PROJECT / "experiments/week7/seyeon/runs"
    else:
        raise ValueError(dataset)

    path = (
        base / scenario / run
        / "integrity/scan_run/stage4_findings.json"
    )

    assert path.is_file(), path

    raw = path.read_bytes()
    data = json.loads(raw)
    findings = data["findings"]

    assert data["total_findings"] == len(findings)

    digest = hashlib.sha256(raw).hexdigest()

    is_control = (
        r["gt_reachability"] == "NOT_APPLICABLE"
    )

    if is_control:
        assert len(findings) == 0, path
    else:
        assert len(findings) == 2, path
        assert {
            f["finding_id"] for f in findings
        } == EXPECTED_TYPES, path

    inventory.append({
        "dataset": dataset,
        "scenario": scenario,
        "run": run,
        "stage4_path": str(path.relative_to(PROJECT)),
        "stage4_sha256": digest,
        "finding_count": len(findings),
        "evaluation_role": (
            "NO_FINDING_CONTROL"
            if is_control else "FINDING_EVALUATION"
        ),
    })

    for f in findings:
        expected_file = (
            "waffle.model"
            if scenario == "E5"
            else "nav2_params.yaml"
        )

        affected = f["affected_files"]

        assert len(affected) == 1, path
        assert Path(affected[0]).name == expected_file
        assert f["package_name"] == "nav2_bringup"

        report_id = f["report_id"]
        assert report_id

        key = "|".join([
            dataset, scenario, run, report_id
        ])

        row = dict(r)

        row.update({
            "finding_key": key,
            "report_id": report_id,
            "finding_id": f["finding_id"],
            "package_name": f["package_name"],
            "affected_file": affected[0],
            "severity": f["severity"],
            "stage4_path": str(
                path.relative_to(PROJECT)
            ),
            "stage4_sha256": digest,
            "gt_label_unit": "INTERVENTION",
            "gt_label_inherited": "YES",
            "region_binding_required": (
                "YES" if scenario == "E5" else "NO"
            ),
            "matching_status": "ARTIFACT_MATCHED",
        })

        finding_rows.append(row)

keys = [r["finding_key"] for r in finding_rows]

assert len(keys) == len(set(keys))
assert len(finding_rows) == 42
assert len(inventory) == 33

def save(name, rows):
    path = GT / name

    with path.open(
        "w", encoding="utf-8", newline=""
    ) as f:
        writer = csv.DictWriter(
            f, fieldnames=list(rows[0])
        )
        writer.writeheader()
        writer.writerows(rows)

    print("Saved:", path)

save("combined_finding_gt.csv", finding_rows)
save("stage4_input_inventory.csv", inventory)

print("Total runs:", len(inventory))
print("Total findings:", len(finding_rows))
print("Unique finding keys:", len(set(keys)))

print("Reachability:", dict(Counter(
    r["gt_reachability"] for r in finding_rows
)))

print("Datasets:", dict(Counter(
    r["dataset"] for r in finding_rows
)))

print("Finding types:", dict(Counter(
    r["finding_id"] for r in finding_rows
)))

print("Region binding required:", dict(Counter(
    r["region_binding_required"]
    for r in finding_rows
)))
