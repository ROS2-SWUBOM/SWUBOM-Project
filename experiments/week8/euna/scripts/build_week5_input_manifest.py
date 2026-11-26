from pathlib import Path
from collections import Counter
import hashlib
import json
import csv

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parents[2]

RAW = PROJECT / "experiments/week5"

HANDOFF = (
    PROJECT / "experiments/week6/week5_crg_v2_week5"
)

def describe(p):
    assert p.is_file(), p

    return {
        "path": str(p.relative_to(PROJECT)),
        "sha256": hashlib.sha256(
            p.read_bytes()
        ).hexdigest(),
    }

with (
    ROOT / "ground_truth/reviewed_run_gt.csv"
).open(encoding="utf-8-sig") as f:
    gt = [
        r for r in csv.DictReader(f)
        if r["dataset"] == "week5"
    ]

assert len(gt) == 15

rows = []

for r in gt:
    scenario = r["scenario"]
    run = r["run"]

    base = RAW / scenario / run

    stage2 = (
        base / "integrity/scan_run/stage2_metadata.json"
    )

    raw_stage4 = (
        base / "integrity/scan_run/stage4_findings.json"
    )

    stage4 = raw_stage4
    runtime = None
    consumer = None
    region = None

    mode = "static"
    coverage = "unavailable"

    if scenario in {"E2", "E3"}:
        consumer = (
            HANDOFF / "04_config/week5_artifact_consumers.json"
        )

    if scenario == "E5":
        inputs = (
            HANDOFF / "02_full_results/E5"
            / run / "inputs"
        )

        stage4 = (
            inputs / "stage4_findings_region_enriched.json"
        )

        runtime = (
            inputs / "runtime_graph_scoped_complete.json"
        )

        region = (
            HANDOFF / "04_config/week5_artifact_regions.json"
        )

        mode = "hybrid"
        coverage = "scoped_complete"

    data = json.loads(stage4.read_text())
    count = len(data["findings"])

    expected = (
        0 if scenario in {"E1", "E4"} else 2
    )

    assert count == expected, (scenario, run)

    rows.append({
        "dataset": "week5",
        "scenario": scenario,
        "run": run,
        "mode": mode,
        "max_depth": 8,
        "top_k": 3,
        "finding_count": count,
        "runtime_coverage": coverage,
        "stage2": describe(stage2),
        "raw_stage2": describe(stage2),
        "stage4": describe(stage4),
        "raw_stage4": describe(raw_stage4),
        "runtime_graph": (
            describe(runtime) if runtime else None
        ),
        "artifact_consumer_map": (
            describe(consumer) if consumer else None
        ),
        "artifact_region_map": (
            describe(region) if region else None
        ),
        "stage2_dependency_context": "ORIGINAL_SCAN",
        "consumer_binding": (
            "SUPPLIED_REGION" if region
            else "SUPPLIED_ARTIFACT" if consumer
            else "NONE"
        ),
    })

assert len(rows) == 15
assert sum(r["finding_count"] for r in rows) == 18

manifest = {
    "manifest_version": "week8-week5-input-v1",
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

output = ROOT / "inputs/week5_input_manifest.json"

output.write_text(
    json.dumps(manifest, indent=2) + "\n"
)

print("Saved:", output)
print("Total runs:", len(rows))
print("Total findings:", sum(
    r["finding_count"] for r in rows
))
print("Modes:", dict(Counter(
    r["mode"] for r in rows
)))
print("Runtime coverage:", dict(Counter(
    r["runtime_coverage"] for r in rows
)))
