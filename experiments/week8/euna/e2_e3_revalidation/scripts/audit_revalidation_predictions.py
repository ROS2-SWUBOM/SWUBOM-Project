import csv
import json
import hashlib
from pathlib import Path
from collections import Counter

BASE = Path(__file__).resolve().parents[1]
RESULTS = BASE / "results/model_comparison_v2"

def load(path):
    return json.loads(path.read_text())

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def legacy_path(path):
    if path is None:
        return None

    result = {
        k: v for k, v in path.items()
        if k not in ("edges", "evidence_status")
    }

    result["edges"] = [
        {
            k: v for k, v in edge.items()
            if k not in (
                "evidence",
                "verification_status",
                "observation_status",
            )
        }
        for edge in path.get("edges", [])
    ]

    return result

with (
    BASE / "ground_truth/revalidation_finding_gt.csv"
).open() as f:
    gt_rows = list(csv.DictReader(f))

gt = {
    (r["scenario"], r["run"], r["report_id"]): r
    for r in gt_rows
}

assert len(gt_rows) == len(gt) == 12

manifest = BASE / "docs/input_freeze_manifest_v2.json"
manifest_hash = sha(manifest)

records = []
comparisons = []
errors = []

for condition in ("R0", "R1", "R2", "R3", "R4"):
    for scenario in ("E2", "E3"):
        for i in range(1, 4):
            run = f"run_{i:02d}"
            predictions = {}

            expected_ids = {
                key[2] for key in gt
                if key[:2] == (scenario, run)
            }

            for model in ("B2", "B3"):
                out = (
                    RESULTS / condition /
                    scenario / run / model
                )

                execution = load(out / "execution.json")
                stage5 = load(out / "stage5.json")

                assert execution["status"] == "PASS"
                assert execution["input_manifest_sha256"] == manifest_hash
                assert sha(out / "stage5.json") == execution["stage5_sha256"]
                assert sha(out / "graph.json") == execution["graph_sha256"]

                findings = stage5["packages"]["nav2_bringup"]

                assert len(findings) == 2

                by_id = {
                    f["report_id"]: f for f in findings
                }

                assert set(by_id) == expected_ids
                predictions[model] = by_id

                for report_id, finding in by_id.items():
                    truth = gt[(scenario, run, report_id)]
                    best = finding.get("best_path") or {}

                    assert truth["gt_reachability"] == "REACHABLE"

                    records.append({
                        "condition": condition,
                        "scenario": scenario,
                        "run": run,
                        "model": model,
                        "report_id": report_id,
                        "gt_reachability": truth["gt_reachability"],
                        "gt_behavior": truth["gt_behavior"],
                        "impact_status": finding["impact_status"],
                        "impact_score": finding["impact_score"],
                        "evidence_status": finding.get("evidence_status"),
                        "target_interface": best.get("target_interface"),
                    })

            for report_id in sorted(expected_ids):
                a = predictions["B2"][report_id]
                b = predictions["B3"][report_id]

                checks = {
                    "status_equal": (
                        a["impact_status"] == b["impact_status"]
                    ),
                    "score_equal": (
                        a["impact_score"] == b["impact_score"]
                    ),
                    "risk_band_equal": (
                        a["risk_band"] == b["risk_band"]
                    ),
                    "factor_equal": (
                        a.get("factor") == b.get("factor")
                    ),
                    "best_path_equal": (
                        legacy_path(a.get("best_path"))
                        == legacy_path(b.get("best_path"))
                    ),
                    "alternative_paths_equal": (
                        [
                            legacy_path(p)
                            for p in a.get("alternative_paths", [])
                        ]
                        ==
                        [
                            legacy_path(p)
                            for p in b.get("alternative_paths", [])
                        ]
                    ),
                }

                row = {
                    "condition": condition,
                    "scenario": scenario,
                    "run": run,
                    "report_id": report_id,
                    **checks,
                    "passed": all(checks.values()),
                }

                comparisons.append(row)

                if not row["passed"]:
                    errors.append(row)

assert len(records) == 120
assert len(comparisons) == 60

for name, rows in (
    ("prediction_gt_audit.csv", records),
    ("b2_b3_prediction_comparison.csv", comparisons),
):
    with (RESULTS / name).open("x") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(rows[0])
        )
        writer.writeheader()
        writer.writerows(rows)

summary = {
    "unique_gt_findings": len(gt),
    "predictions": len(records),
    "b2_b3_pairs": len(comparisons),
    "matched_pairs": sum(r["passed"] for r in comparisons),
    "errors": errors,
    "status": "PASS" if not errors else "FAIL",
}

with (RESULTS / "prediction_audit_summary.json").open("x") as f:
    json.dump(summary, f, indent=2)
    f.write("\n")

print("===== PREDICTION AUDIT =====")
print(json.dumps(summary, indent=2))

for condition in ("R0", "R1", "R2", "R3", "R4"):
    rows = [
        r for r in comparisons
        if r["condition"] == condition
    ]

    print(
        condition,
        sum(r["passed"] for r in rows),
        "/",
        len(rows),
        "MATCHED"
    )

raise SystemExit(0 if not errors else 1)
