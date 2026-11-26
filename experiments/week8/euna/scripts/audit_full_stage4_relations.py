import argparse
import csv
import json
import re
import hashlib
from pathlib import Path
from collections import Counter

ROOT = Path("experiments/week8/euna")

parser = argparse.ArgumentParser()
parser.add_argument("--batch-id", required=True)
args = parser.parse_args()

BATCH = ROOT / "results/model_comparison" / args.batch_id

with (BATCH / "full_locator_audit.csv").open() as f:
    source = list(csv.DictReader(f))

rows = []
cache = {}

for row in source:
    if row["evidence_type"] != "STAGE4_FINDING":
        continue

    if row["model_validation"] != "VERIFIED":
        continue

    status = "NOT_ASSESSED"
    detail = {}

    try:
        assert row["locator_status"] == "RESOLVED"
        assert row["manifest_binding"] == "MANIFEST_BOUND"
        assert row["source_hash_status"] == "MATCH"

        path = row["resolved_source"]

        if path not in cache:
            cache[path] = json.loads(
                Path(path).read_text()
            )

        match = re.fullmatch(
            r"\$\.findings\[(\d+)\]\."
            r"(affected_files|affected_regions)\[(\d+)\]",
            row["locator"]
        )

        if not match:
            raise ValueError("Unsupported locator")

        finding = cache[path]["findings"][int(match.group(1))]
        field = match.group(2)
        value = finding[field][int(match.group(3))]

        report_id = finding["report_id"]
        package = finding["package_name"]

        if row["kind"] == "finding_affects_file":
            if field != "affected_files":
                raise ValueError("Unexpected locator field")

            expected_src = f"finding:{report_id}"
            expected_dst = f"file:{package}:{value}"

        elif row["kind"] == "file_contains_affected_region":
            if field != "affected_regions":
                raise ValueError("Unexpected locator field")

            file_path = value["file"]
            region_id = value["region_id"]

            expected_src = f"file:{package}:{file_path}"
            expected_dst = (
                f"region:{expected_src}:{region_id}"
            )

            if file_path not in finding["affected_files"]:
                raise ValueError(
                    "Region file absent from affected_files"
                )

        else:
            raise ValueError("Unsupported relation")

        detail = {
            "expected_src": expected_src,
            "actual_src": row["src"],
            "expected_dst": expected_dst,
            "actual_dst": row["dst"],
            "report_id": report_id,
            "source_field": field,
        }

        status = (
            "MATCH"
            if expected_src == row["src"]
            and expected_dst == row["dst"]
            else "MISMATCH"
        )

    except (
        KeyError, IndexError, TypeError,
        ValueError, AssertionError, OSError
    ) as exc:
        status = "NOT_ASSESSED"
        detail = {
            "error": type(exc).__name__,
            "message": str(exc),
        }

    rows.append({
        **row,
        "relation_audit_status": status,
        "relation_audit_detail": json.dumps(
            detail, ensure_ascii=False
        ),
    })

assert rows, "No Stage4 VERIFIED evidence selected"

output = BATCH / "full_stage4_relation_audit.csv"

with output.open("w", newline="") as f:
    writer = csv.DictWriter(
        f, fieldnames=list(rows[0])
    )
    writer.writeheader()
    writer.writerows(rows)

counts = Counter(
    r["relation_audit_status"] for r in rows
)

print("=== STAGE4 RELATION AUDIT ===")
print("Records:", len(rows))
print(dict(counts))

print("Match rate:", round(
    counts["MATCH"] / len(rows) * 100, 4
))

print("\n=== BY RELATION ===")

for key, count in sorted(Counter(
    (r["kind"], r["relation_audit_status"])
    for r in rows
).items()):
    print(key, count)

print("\n=== NON-MATCH RECORDS ===")

for r in rows:
    if r["relation_audit_status"] != "MATCH":
        print(
            r["dataset"],
            r["scenario"],
            r["run"],
            r["kind"],
            r["relation_audit_status"],
            r["relation_audit_detail"]
        )

print("\nSaved:", output)
