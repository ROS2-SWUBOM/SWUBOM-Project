import csv
import json
from pathlib import Path

root = Path(__file__).resolve().parent
case = root / "results/E7/run_01"
reports = {
    "actual_consumer_binding": json.loads((case / "stage5.json").read_text(encoding="utf-8")),
    "consumer_binding_removed": json.loads((case / "ablation_no_consumer_stage5.json").read_text(encoding="utf-8")),
}
rows = []
for variant, report in reports.items():
    for fs in report["packages"].values():
        for f in fs:
            best = f.get("best_path") or {}
            rows.append({
                "condition": "E7", "run": "run_01", "variant": variant,
                "finding_id": f["report_id"], "status": f["impact_status"],
                "impact_score": f["impact_score"],
                "target": best.get("target_interface", ""),
                "path": " -> ".join(best.get("nodes", [])),
            })
with (root / "e7_binding_ablation.csv").open("w", encoding="utf-8-sig", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
print(len(rows))
