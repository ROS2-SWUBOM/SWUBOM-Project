import csv
import json
import hashlib
import subprocess
from pathlib import Path

BASE = Path("experiments/week8/euna/external_comparison")
RESULTS = BASE / "results"
DOCS = BASE / "docs"

DOCS.mkdir(exist_ok=True)

SOURCES = {
    "apt_original":
        RESULTS / "apt_dpkg/dependency_comparison_metrics.json",
    "apt_scope_aligned":
        RESULTS / "apt_dpkg/scope_aligned_metrics.json",
    "dpkg_installed":
        RESULTS / "dpkg_integrity/integrity_metrics.json",
    "dpkg_controlled":
        RESULTS / "dpkg_integrity/controlled_comparison/comparison_metrics.json",
    "ros2_cli":
        RESULTS / "ros2_cli/comparison_metrics.json",
}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args):
    return subprocess.check_output(
        ["git", *args], text=True
    ).strip()


data = {
    key: json.loads(path.read_text())
    for key, path in SOURCES.items()
}

apt = data["apt_original"]["totals"]
aligned = data["apt_scope_aligned"]
installed = data["dpkg_installed"]
dpkg = data["dpkg_controlled"]
ros = data["ros2_cli"]

model = "4974eae02fcc3262eac1390f836a533f440aefa1"

code_diff = git(
    "diff", "--stat", model, "HEAD",
    "--", "ros2_sbom", "scripts/run_stage5.py"
)

assert not code_diff, "B3 model code differs"

assert not git(
    "status", "--short", "--untracked-files=no"
), "Tracked files changed"

assert data["apt_original"]["reference_sha256_verified"]
assert not data["apt_original"]["reference_baseline_eligible"]

assert apt["matched_count"] + apt["stage2_only_count"] == apt["stage2_count"]
assert apt["matched_count"] + apt["apt_only_count"] == apt["apt_count"]

assert aligned["matched_count"] + aligned["stage2_only_count"] == aligned["stage2_count"]
assert aligned["matched_count"] + aligned["apt_only_count"] == aligned["apt_count"]

assert dpkg["passed_conditions"] == dpkg["condition_count"]
assert dpkg["host_target_unchanged"]
assert dpkg["sandbox_target_restored"]

assert ros["passed_cases"] == ros["case_count"]
assert ros["missing_crg_edges"] == 0
assert ros["extra_crg_edges"] == 0
assert ros["matched_crg_edges"] == ros["expected_crg_edges"]
assert ros["evidence_pass"] == ros["expected_crg_edges"]

rows = []


def add(group, metric, numerator, denominator, interpretation):
    rows.append({
        "group": group,
        "metric": metric,
        "numerator": numerator,
        "denominator": denominator,
        "percentage": round(
            numerator / denominator * 100, 6
        ) if denominator else None,
        "interpretation": interpretation,
    })


add(
    "APT", "stage2_agreement_original",
    apt["matched_count"], apt["stage2_count"],
    "Cross-version metadata agreement"
)

add(
    "APT", "jaccard_original",
    apt["matched_count"],
    apt["stage2_count"] + apt["apt_count"] - apt["matched_count"],
    "Dependency set similarity"
)

add(
    "APT", "stage2_agreement_scope_aligned",
    aligned["matched_count"], aligned["stage2_count"],
    "Post-hoc scope alignment"
)

add(
    "APT", "jaccard_scope_aligned",
    aligned["matched_count"], aligned["aligned_union_count"],
    "Post-hoc dependency set similarity"
)

add(
    "dpkg", "installed_packages_without_discrepancy",
    installed["packages_without_reported_discrepancy"],
    installed["package_count"],
    "No discrepancy reported; not detection accuracy"
)

add(
    "dpkg", "controlled_dpkg_correct",
    dpkg["dpkg_correct_conditions"], dpkg["condition_count"],
    "Single-file controlled conditions"
)

add(
    "SWUBOM", "controlled_swubom_correct",
    dpkg["swubom_correct_conditions"], dpkg["condition_count"],
    "Single-file controlled conditions"
)

add(
    "ROS2 CLI", "collector_relation_agreement",
    ros["cli_collector_matched"], ros["cli_relations"],
    "Shared observation source"
)

add(
    "CRG", "runtime_edge_agreement",
    ros["matched_crg_edges"], ros["expected_crg_edges"],
    "Includes derived reverse subscription edge"
)

add(
    "CRG", "runtime_evidence_validity",
    ros["evidence_pass"], ros["expected_crg_edges"],
    "Artifact and locator match"
)

add(
    "CRG", "runtime_confirmed_status",
    ros["confirmed"], ros["expected_crg_edges"],
    "Expected status consistency"
)

add(
    "CRG", "runtime_only_status",
    ros["runtime_only"], ros["expected_crg_edges"],
    "Expected observation status"
)

add(
    "CRG", "binding_status_case_pass",
    ros["binding_pass_cases"], ros["case_count"],
    "Supplied package mapping; POSSIBLE status"
)

add(
    "CRG", "input_hash_case_pass",
    ros["input_hash_pass_cases"], ros["case_count"],
    "Four input hashes checked per case"
)

summary_path = RESULTS / "external_comparison_summary.csv"

with summary_path.open("w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)

integrated = {
    "evaluation": "external_tool_complementary_validation",
    "project_commit": git("rev-parse", "HEAD"),
    "branch": git("branch", "--show-current"),
    "b3_model_commit": model,
    "b3_code_difference": False,
    "independent_detection_benchmark": False,
    "source_files": {
        key: {
            "path": str(path),
            "sha256": sha256(path),
        }
        for key, path in SOURCES.items()
    },
    "results": data,
    "summary_metrics": rows,
}

metrics_path = RESULTS / "external_comparison_metrics.json"

metrics_path.write_text(
    json.dumps(integrated, indent=2) + "\n",
    encoding="utf-8"
)

print("=== INTEGRATED METRICS ===")

for row in rows:
    print(
        f'{row["group"]:10s} '
        f'{row["metric"]:40s} '
        f'{row["numerator"]}/{row["denominator"]} '
        f'({row["percentage"]:.2f}%)'
    )

print("\nSummary:", summary_path)
print("Metrics:", metrics_path)
print("B3 code consistency: PASS")
print("Tracked file consistency: PASS")
print("ALL INTEGRATION CHECKS PASS")
