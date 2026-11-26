import csv
import json
from pathlib import Path

OUT = Path(
    "experiments/week8/euna/external_comparison/"
    "results/dpkg_integrity"
)

packages = [
    "nav2-common",
    "nav2-map-server",
    "nav2-msgs",
    "nav2-util",
]

rows = []

for pkg in packages:
    reference = (
        OUT / f"{pkg}_reference.md5sums"
    ).read_text().splitlines()

    stdout = (
        OUT / f"{pkg}_verify.txt"
    ).read_text().strip()

    stderr = (
        OUT / f"{pkg}_verify_stderr.txt"
    ).read_text().strip()

    exit_code = int(
        (OUT / f"{pkg}_verify_exit.txt")
        .read_text().strip()
    )

    version = (
        OUT / f"{pkg}_version.txt"
    ).read_text().strip()

    status = (
        "NO_DISCREPANCY_REPORTED"
        if exit_code == 0 and not stdout and not stderr
        else "REVIEW_REQUIRED"
    )

    rows.append({
        "package": "ros-humble-" + pkg,
        "package_version": version.split("\t")[-1],
        "md5_reference_count": len(reference),
        "verification_output_lines": len(
            stdout.splitlines()
        ),
        "stderr_present": bool(stderr),
        "exit_code": exit_code,
        "status": status,
    })

with (OUT / "integrity_summary.csv").open(
    "w", newline=""
) as f:
    writer = csv.DictWriter(
        f, fieldnames=list(rows[0])
    )
    writer.writeheader()
    writer.writerows(rows)

metrics = {
    "experiment": "current_installed_package_verification",
    "package_count": len(rows),
    "md5_reference_count": sum(
        r["md5_reference_count"] for r in rows
    ),
    "packages_without_reported_discrepancy": sum(
        r["status"] == "NO_DISCREPANCY_REPORTED"
        for r in rows
    ),
    "packages_requiring_review": sum(
        r["status"] == "REVIEW_REQUIRED"
        for r in rows
    ),
    "verification_output_lines": sum(
        r["verification_output_lines"] for r in rows
    ),
    "controlled_tampering_performed": False,
    "limitations": [
        "Local dpkg MD5 reference database",
        "Reference entries are not full system coverage",
        "No discrepancy does not prove absence of tampering",
        "Different environment from historical E2/E3",
        "No detection accuracy claim",
    ],
}

(OUT / "integrity_metrics.json").write_text(
    json.dumps(metrics, indent=2) + "\n"
)

print(json.dumps(metrics, indent=2))
