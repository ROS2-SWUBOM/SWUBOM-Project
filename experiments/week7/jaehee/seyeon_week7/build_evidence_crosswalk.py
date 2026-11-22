"""Join structural evidence and Se-yeon's independently recorded runtime labels."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HANDOFF = next(p for p in (Path.home() / "Downloads").iterdir() if p.is_dir() and p.name.startswith("handoff_") and (p / "재희/crg_inputs/E7").is_dir())

def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

gt = {(r["condition"], r["run"]): r for r in rows(ROOT / "independent_structural_gt.csv")}
summary = {(r["condition"], r["run"]): r for r in rows(ROOT / "run_summary.csv")}
crg = {}
for r in rows(ROOT / "crg_vs_dependency_baseline.csv"):
    crg.setdefault((r["condition"], r["run"]), r)

out = []
for r in rows(HANDOFF / "공통/gt/e7_gt_seyeon.csv"):
    key = (r["scenario"], r["run"])
    s = summary[key]
    c = crg.get(key, {})
    out.append({
        "condition": r["scenario"], "run": r["run"],
        "independent_structural_gt": gt[key]["independent_structural_gt"],
        "crg_status": c.get("crg_status", "NO_FINDING"),
        "crg_target_interface": c.get("crg_target_interface", ""),
        "stage4_findings": s["n_stage4_findings"],
        "runtime_effect": r["measured_effect"],
        "runtime_speed_gt": r["reviewer_gt"],
        "cmd_vel_nav_positive_p95": r["cmd_vel_nav_positive_p95"],
        "cmd_vel_positive_p95": r["cmd_vel_positive_p95"],
        "runtime_label_source": "Se-yeon e7_gt_seyeon.csv; prior to CRG review",
        "runtime_label_is_crg_gt": "NO",
    })

with (ROOT / "structure_runtime_crosswalk.csv").open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(out[0]))
    writer.writeheader()
    writer.writerows(out)
print("joined", len(out))
