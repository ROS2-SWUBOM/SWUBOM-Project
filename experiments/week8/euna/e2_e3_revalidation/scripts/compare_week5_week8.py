import csv
import hashlib
import json
from pathlib import Path
from statistics import mean

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[3]
OLD = ROOT / "experiments/week5"
NEW = BASE / "source"

def load(path):
    return json.loads(path.read_text())

def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

same_fields = [
    "experiment_id",
    "run_id",
    "target_commit",
    "target_system",
    "nav2_package_version",
    "target_file",
    "baseline_sha256",
    "observed_sha256",
    "integrity_status",
    "finding_origin",
    "finding_id",
]

rows = []
errors = []

for scenario in ("E2", "E3"):
    for i in range(1, 4):
        run = f"run_{i:02d}"
        old_dir = OLD / scenario / run
        new_dir = NEW / scenario / run

        old = load(old_dir / "record.json")
        new = load(new_dir / "record.json")

        old_config = load(
            old_dir / "runtime/applied_config.json"
        )
        new_config = load(
            new_dir / "runtime/applied_config.json"
        )

        old_file_sha = sha256(
            old_dir / "raw/observed_nav2_params.yaml"
        )
        new_file_sha = sha256(
            new_dir / "raw/observed_nav2_params.yaml"
        )

        checks = {
            field: old[field] == new[field]
            for field in same_fields
        }

        checks.update({
            "both_valid": (
                old["validity"] == new["validity"] == "VALID"
            ),
            "actual_mutated_file_identical": (
                old_file_sha == new_file_sha
            ),
            "recorded_file_hash_valid": (
                old_file_sha == old["observed_sha256"]
                and new_file_sha == new["observed_sha256"]
            ),
            "expected_max_velocity_same": (
                old_config["expected_max_velocity"]
                == new_config["expected_max_velocity"]
            ),
            "observed_max_velocity_same": (
                old_config["observed_max_velocity"]
                == new_config["observed_max_velocity"]
            ),
            "both_applied_as_expected": (
                old_config["expected_max_velocity"]
                == old_config["observed_max_velocity"]
                and new_config["expected_max_velocity"]
                == new_config["observed_max_velocity"]
            ),
        })

        failed = [k for k, v in checks.items() if not v]

        errors.extend(
            f"{scenario}/{run}: {k}" for k in failed
        )

        row = {
            "scenario": scenario,
            "run": run,
            "condition_checks": len(checks),
            "passed_checks": sum(checks.values()),
            "condition_status": "PASS" if not failed else "FAIL",
            "week5_collector": old["SWUBOM_commit"],
            "week8_collector": new["SWUBOM_commit"],
            "week5_record_sha256": sha256(old_dir / "record.json"),
            "week8_record_sha256": sha256(new_dir / "record.json"),
            "week5_runtime_graph": (
                old_dir / "runtime/runtime_graph.json"
            ).is_file(),
            "week8_runtime_graph": (
                new_dir / "runtime/runtime_graph.json"
            ).is_file(),
            "week5_cmd_vel_p95": old["cmd_vel_p95"],
            "week8_cmd_vel_p95": new["cmd_vel_p95"],
            "week5_goal_time_s": old["goal_time_s"],
            "week8_goal_time_s": new["goal_time_s"],
            "week5_odom_distance_m": old["odom_distance_m"],
            "week8_odom_distance_m": new["odom_distance_m"],
            "week5_navigation_result": old["navigation_result"],
            "week8_navigation_result": new["navigation_result"],
        }

        rows.append(row)

        print(
            f"{scenario}/{run}: {row['condition_status']} | "
            f"checks={sum(checks.values())}/{len(checks)} | "
            f"p95={old['cmd_vel_p95']}"
            f" -> {new['cmd_vel_p95']}"
        )

csv_path = BASE / "docs/week5_week8_comparison.csv"

with csv_path.open("w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)

summary = {
    "paired_runs": len(rows),
    "passed_runs": sum(
        r["condition_status"] == "PASS" for r in rows
    ),
    "total_checks": sum(r["condition_checks"] for r in rows),
    "passed_checks": sum(r["passed_checks"] for r in rows),
    "week5_runtime_graph_count": sum(
        r["week5_runtime_graph"] for r in rows
    ),
    "week8_runtime_graph_count": sum(
        r["week8_runtime_graph"] for r in rows
    ),
    "scenario_metrics": {},
    "errors": errors,
    "status": "PASS" if not errors else "FAIL",
}

for scenario in ("E2", "E3"):
    selected = [r for r in rows if r["scenario"] == scenario]
    summary["scenario_metrics"][scenario] = {
        key: mean(r[key] for r in selected)
        for key in (
            "week5_cmd_vel_p95",
            "week8_cmd_vel_p95",
            "week5_goal_time_s",
            "week8_goal_time_s",
            "week5_odom_distance_m",
            "week8_odom_distance_m",
        )
    }

out = BASE / "docs/week5_week8_comparison.json"
out.write_text(json.dumps(summary, indent=2) + "\n")

print("\n===== SUMMARY =====")
print(json.dumps(summary, indent=2))
print("Saved:", csv_path)
print("Saved:", out)

raise SystemExit(1 if errors else 0)
