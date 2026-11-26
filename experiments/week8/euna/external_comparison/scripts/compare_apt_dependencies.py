import csv
import json
import re
import hashlib
from pathlib import Path

BASE = Path("experiments/week8/euna/external_comparison")
OUT = BASE / "results" / "apt_dpkg"

REFERENCE = Path(
    "evidence/nav2_official_apt/2026-10-16_run09"
)

stage2_path = REFERENCE / "stage2_metadata.json"

provenance = json.loads(
    (REFERENCE / "provenance.json").read_text()
)

actual_sha = hashlib.sha256(
    stage2_path.read_bytes()
).hexdigest()

assert actual_sha == provenance["stage2_sha256"], \
    "Reference SHA256 mismatch"

data = json.loads(stage2_path.read_text())

packages = {
    p["name"]: p
    for p in data["packages"]
}

targets = [
    "nav2_bringup",
    "navigation2",
    "nav2_controller",
    "nav2_velocity_smoother",
    "nav2_map_server",
]

summary = []
details = []

for name in targets:
    package = packages[name]
    slug = name.replace("_", "-")

    dep_path = OUT / f"{slug}_dependencies.txt"
    policy_path = OUT / f"{slug}_policy.txt"

    apt_text = dep_path.read_text()
    policy_text = policy_path.read_text()

    candidate = re.search(
        r"^\s*Candidate:\s*(.+)$",
        policy_text,
        re.MULTILINE
    )

    apt_version = (
        candidate.group(1).strip()
        if candidate else "UNKNOWN"
    )

    stage2_deps = set(
        package["depends"].get("exec", [])
    )

    apt_deps = set()

    for line in apt_text.splitlines():
        match = re.fullmatch(
            r"\s*Depends:\s+ros-humble-([a-z0-9-]+)\s*",
            line
        )

        if match:
            apt_deps.add(
                match.group(1).replace("-", "_")
            )

    assert apt_deps, f"No APT dependencies: {name}"

    matched = stage2_deps & apt_deps
    apt_only = apt_deps - stage2_deps
    stage2_only = stage2_deps - apt_deps
    union = stage2_deps | apt_deps

    agreement = (
        len(matched) / len(stage2_deps)
        if stage2_deps else None
    )

    jaccard = (
        len(matched) / len(union)
        if union else None
    )

    summary.append({
        "package": name,
        "stage2_apt_version": package["apt_version"],
        "current_apt_candidate": apt_version,
        "same_apt_version": (
            package["apt_version"] == apt_version
        ),
        "stage2_count": len(stage2_deps),
        "apt_count": len(apt_deps),
        "matched_count": len(matched),
        "apt_only_count": len(apt_only),
        "stage2_only_count": len(stage2_only),
        "stage2_agreement": agreement,
        "jaccard_similarity": jaccard,
    })

    for dep in sorted(union):
        if dep in matched:
            status = "MATCHED"
        elif dep in apt_only:
            status = "APT_ONLY"
        else:
            status = "STAGE2_ONLY"

        details.append({
            "source_package": name,
            "dependency": dep,
            "in_stage2": dep in stage2_deps,
            "in_apt": dep in apt_deps,
            "status": status,
        })

    print("\n===", name, "===")
    print("Stage2:", len(stage2_deps))
    print("APT:", len(apt_deps))
    print("Matched:", len(matched))
    print("APT-only:", sorted(apt_only))
    print("Stage2-only:", sorted(stage2_only))
    print("Stage2 agreement:", agreement)
    print("Jaccard:", jaccard)


def write_csv(path, rows):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(rows[0])
        )
        writer.writeheader()
        writer.writerows(rows)


write_csv(
    OUT / "dependency_comparison_summary.csv",
    summary
)

write_csv(
    OUT / "dependency_comparison_details.csv",
    details
)

totals = {
    key: sum(row[key] for row in summary)
    for key in [
        "stage2_count",
        "apt_count",
        "matched_count",
        "apt_only_count",
        "stage2_only_count",
    ]
}

totals["stage2_agreement"] = (
    totals["matched_count"] / totals["stage2_count"]
)

totals["jaccard_similarity"] = (
    totals["matched_count"] /
    (
        totals["matched_count"]
        + totals["apt_only_count"]
        + totals["stage2_only_count"]
    )
)

result = {
    "comparison_type": "cross_version_metadata_agreement",
    "package_count": len(targets),
    "reference_sha256_verified": True,
    "reference_baseline_eligible": provenance["baseline_eligible"],
    "scope": "Direct ROS exec vs concrete ROS Humble APT Depends",
    "limitations": [
        "Different Debian build versions",
        "ROS exec and Debian Depends have different semantics",
        "Non-ROS dependencies excluded from APT comparison",
        "Alternative and virtual dependencies excluded",
        "Not an independent accuracy benchmark",
    ],
    "totals": totals,
    "packages": summary,
}

(OUT / "dependency_comparison_metrics.json").write_text(
    json.dumps(result, indent=2) + "\n"
)

print("\n=== TOTAL RESULTS ===")
print(json.dumps(totals, indent=2))
print("\nSaved summary, details and metrics.")
