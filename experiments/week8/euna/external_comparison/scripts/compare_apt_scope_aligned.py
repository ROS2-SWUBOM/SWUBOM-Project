import csv
import json
import subprocess
from pathlib import Path

BASE = Path("experiments/week8/euna/external_comparison")
OUT = BASE / "results" / "apt_dpkg"

with (OUT / "dependency_comparison_details.csv").open() as f:
    rows = list(csv.DictReader(f))

aligned = []
excluded = []
classification = {}

for row in rows:
    dep = row["dependency"]
    apt_name = "ros-humble-" + dep.replace("_", "-")

    if dep not in classification:
        result = subprocess.run(
            ["apt-cache", "show", apt_name],
            capture_output=True,
            text=True
        )

        exists = any(
            line.strip() == f"Package: {apt_name}"
            for line in result.stdout.splitlines()
        )

        classification[dep] = {
            "apt_package": apt_name,
            "returncode": result.returncode,
            "package_record_found": exists,
            "stderr": result.stderr.strip(),
        }

    info = classification[dep]

    record = {
        **row,
        "queried_apt_package": apt_name,
        "ros_package_record_found": info["package_record_found"],
        "classification_basis": "current_apt_cache",
    }

    if info["package_record_found"]:
        aligned.append(record)
    else:
        excluded.append({
            **record,
            "exclusion_reason": "NO_ROS_APT_PACKAGE_RECORD"
        })


def write_csv(path, records):
    if records:
        with path.open("w", newline="") as f:
            writer = csv.DictWriter(
                f, fieldnames=list(records[0])
            )
            writer.writeheader()
            writer.writerows(records)


write_csv(
    OUT / "scope_aligned_details.csv",
    aligned
)

write_csv(
    OUT / "scope_aligned_excluded.csv",
    excluded
)

(OUT / "scope_classification.json").write_text(
    json.dumps(classification, indent=2) + "\n"
)

matched = sum(
    r["status"] == "MATCHED" for r in aligned
)

apt_only = sum(
    r["status"] == "APT_ONLY" for r in aligned
)

stage2_only = sum(
    r["status"] == "STAGE2_ONLY" for r in aligned
)

stage2_count = matched + stage2_only
apt_count = matched + apt_only

assert len(rows) == len(aligned) + len(excluded)
assert len(aligned) == matched + apt_only + stage2_only

metrics = {
    "comparison_type": "ros_apt_scope_aligned",
    "classification_basis": "current_apt_cache",
    "original_union_count": len(rows),
    "aligned_union_count": len(aligned),
    "excluded_count": len(excluded),
    "stage2_count": stage2_count,
    "apt_count": apt_count,
    "matched_count": matched,
    "apt_only_count": apt_only,
    "stage2_only_count": stage2_only,
    "stage2_agreement": (
        matched / stage2_count if stage2_count else None
    ),
    "jaccard_similarity": (
        matched / len(aligned) if aligned else None
    ),
    "limitations": [
        "Different Debian build versions",
        "Current APT package availability used for classification",
        "ROS exec and Debian Depends differ in semantics",
        "Not an independent accuracy benchmark",
    ],
}

(OUT / "scope_aligned_metrics.json").write_text(
    json.dumps(metrics, indent=2) + "\n"
)

print("=== SCOPE ALIGNED RESULTS ===")
print(json.dumps(metrics, indent=2))

print("\n=== EXCLUDED RELATIONS ===")
for row in excluded:
    print(
        row["source_package"],
        "->",
        row["dependency"],
        "|",
        row["exclusion_reason"]
    )

print("\n=== REMAINING DIFFERENCES ===")
for row in aligned:
    if row["status"] != "MATCHED":
        print(
            row["source_package"],
            "->",
            row["dependency"],
            "|",
            row["status"]
        )
