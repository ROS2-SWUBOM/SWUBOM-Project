from pathlib import Path
from collections import Counter
import hashlib
import json
import csv

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parents[2]

RAW = PROJECT / "experiments/week7/seyeon/runs"
REPLAY = (
    PROJECT /
    "experiments/week7/jaehee/seyeon_week7/results"
)

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def describe(p):
    assert p.is_file(), p
    return {
        "path": str(p.relative_to(PROJECT)),
        "sha256": sha(p),
    }

with (
    ROOT / "ground_truth/reviewed_run_gt.csv"
).open(encoding="utf-8-sig") as f:
    gt = [
        r for r in csv.DictReader(f)
        if r["dataset"] == "week7"
    ]

assert len(gt) == 18

rows = []

for r in gt:
    scenario = r["scenario"]
    run = r["run"]

    raw = RAW / scenario / run
    replay = REPLAY / scenario / run

    stage2 = replay / "stage2_with_dependency_context.json"
    stage4 = raw / "integrity/scan_run/stage4_findings.json"
    runtime = raw / "runtime/runtime_graph.json"
    consumer = replay / "consumer_map.json"

    raw_stage2 = raw / "integrity/scan_run/stage2_metadata.json"

    findings = json.loads(stage4.read_text())
    graph = json.loads(runtime.read_text())

    count = len(findings["findings"])

    assert findings["total_findings"] == count

    expected = (
        0 if r["gt_reachability"] == "NOT_APPLICABLE"
        else 2
    )

    assert count == expected, (scenario, run)

    rows.append({
        "dataset": "week7",
        "scenario": scenario,
        "run": run,
        "mode": "hybrid",
        "max_depth": 8,
        "top_k": 3,
        "finding_count": count,
        "runtime_coverage": graph["capture"]["coverage"],
        "stage2": describe(stage2),
        "raw_stage2": describe(raw_stage2),
        "stage4": describe(stage4),
        "runtime_graph": describe(runtime),
        "artifact_consumer_map": describe(consumer),
        "artifact_region_map": None,
        "stage2_dependency_context": "REUSED_WEEK7_ENRICHMENT",
        "consumer_binding": "SUPPLIED_PER_RUN",
    })

assert len(rows) == 18
assert sum(r["finding_count"] for r in rows) == 24

assert len({
    (r["dataset"], r["scenario"], r["run"])
    for r in rows
}) == 18

manifest = {
    "manifest_version": "week8-week7-input-v1",
    "status": "INPUT_CANDIDATE",
    "gt_freeze_version": "week8-gt-v1",
    "models": {
        "B2": "8d5c7813758356acbf7174430986e57ef031518d",
        "B3": "c2ba672a434a5a466109e05eebd830b19ba34fca",
    },
    "critical_config": describe(
        PROJECT / "config/critical_interfaces.yaml"
    ),
    "runs": rows,
}

output = ROOT / "inputs/week7_input_manifest.json"

output.write_text(
    json.dumps(manifest, indent=2) + "\n"
)

print("Saved:", output)
print("Total runs:", len(rows))
print("Total findings:", sum(
    r["finding_count"] for r in rows
))
print("Runtime coverage:", dict(Counter(
    r["runtime_coverage"] for r in rows
)))
print("Scenario counts:", dict(Counter(
    r["scenario"] for r in rows
)))
print("Input file references:", len(rows) * 5 + 1)
print("Status:", manifest["status"])
