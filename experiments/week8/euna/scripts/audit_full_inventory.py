import csv
import json
from pathlib import Path
from collections import Counter

ROOT = Path("experiments/week8/euna")
BATCH = ROOT / "results/model_comparison/final_week8_v1"

expected = set()
expected_findings = 0

for dataset in ("week5", "week7"):
    manifest = json.loads(
        (ROOT / "inputs" /
         f"{dataset}_input_manifest_after_fix.json").read_text()
    )

    for r in manifest["runs"]:
        expected_findings += r["finding_count"]

        for model in ("B2", "B3"):
            expected.add((
                model,
                r["dataset"],
                r["scenario"],
                r["run"]
            ))

with (BATCH / "execution_summary.csv").open() as f:
    rows = list(csv.DictReader(f))

actual = Counter(
    (r["model"], r["dataset"], r["scenario"], r["run"])
    for r in rows
)

missing = expected - set(actual)
unexpected = set(actual) - expected
duplicates = {
    k: v for k, v in actual.items() if v > 1
}

failed = [
    r for r in rows if r["status"] != "PASS"
]

missing_outputs = []

for model, dataset, scenario, run in sorted(expected):
    folder = BATCH / model / dataset / scenario / run

    for name in (
        "stage5.json",
        "graph.json",
        "command.json",
        "run.log"
    ):
        if not (folder / name).is_file():
            missing_outputs.append(str(folder / name))

print("=== FULL INVENTORY AUDIT ===")
print("Expected executions:", len(expected))
print("Actual executions:", len(rows))
print("Expected findings per model:", expected_findings)
print("Missing executions:", len(missing))
print("Unexpected executions:", len(unexpected))
print("Duplicate executions:", len(duplicates))
print("Failed executions:", len(failed))
print("Missing output files:", len(missing_outputs))

assert len(expected) == 66
assert expected_findings == 42
assert not missing, missing
assert not unexpected, unexpected
assert not duplicates, duplicates
assert not failed, failed
assert not missing_outputs, missing_outputs

print("FULL INVENTORY AUDIT: PASS")
