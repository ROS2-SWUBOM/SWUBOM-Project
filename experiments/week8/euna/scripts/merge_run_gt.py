from pathlib import Path
from collections import Counter
import csv

GT = Path(__file__).resolve().parents[1] / "ground_truth"

rows = []
fields = None

for week, expected in [("week5", 15), ("week7", 18)]:
    with (GT / f"{week}_run_gt.csv").open(
        encoding="utf-8-sig"
    ) as f:
        reader = csv.DictReader(f)

        if fields is None:
            fields = reader.fieldnames
        else:
            assert fields == reader.fieldnames, "Schema mismatch"

        data = list(reader)

        assert len(data) == expected
        assert all(r["dataset"] == week for r in data)

        rows.extend(data)

keys = [
    (r["dataset"], r["scenario"], r["run"])
    for r in rows
]

assert len(rows) == 33
assert len(set(keys)) == 33

rows.sort(
    key=lambda r: (r["dataset"], r["scenario"], r["run"])
)

output = GT / "combined_run_gt.csv"

with output.open("w", encoding="utf-8", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)

print("Saved:", output)
print("Total runs:", len(rows))
print("Datasets:", dict(Counter(
    r["dataset"] for r in rows
)))
print("Reachability:", dict(Counter(
    r["gt_reachability"] for r in rows
)))
print("Behavior:", dict(Counter(
    r["gt_behavior"] for r in rows
)))
print("Evidence validity:", dict(Counter(
    r["gt_evidence_validity"] for r in rows
)))
print("Duplicate keys:", len(keys) - len(set(keys)))
