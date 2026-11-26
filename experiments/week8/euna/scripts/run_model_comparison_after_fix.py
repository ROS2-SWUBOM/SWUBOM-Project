from pathlib import Path
from datetime import datetime, timezone
import argparse
import hashlib
import subprocess
import sys
import time
import json
import csv
import os

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parents[2]

MODELS = {
    "B2": PROJECT.parent / "ros2_sbom_pre_v3",
    "B3": PROJECT,
}

parser = argparse.ArgumentParser()

parser.add_argument(
    "--dataset",
    choices=["week5", "week7", "all"],
    default="all",
)

parser.add_argument("--scenario")
parser.add_argument("--run")

parser.add_argument(
    "--batch-id",
    required=True,
)

args = parser.parse_args()

assert "/" not in args.batch_id
assert args.batch_id not in {".", "..", ""}

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def resolve(item):
    p = PROJECT / item["path"]

    assert p.is_file(), p
    assert sha(p) == item["sha256"], (
        f"Input changed: {p}"
    )

    return p.resolve()

subprocess.run(
    [
        sys.executable,
        str(ROOT / "scripts/verify_gt_freeze.py"),
    ],
    cwd=PROJECT,
    check=True,
)

datasets = (
    ["week5", "week7"]
    if args.dataset == "all"
    else [args.dataset]
)

jobs = []

for dataset in datasets:
    manifest_path = (
        ROOT / "inputs"
        / f"{dataset}_input_manifest_after_fix.json"
    )

    manifest = json.loads(
        manifest_path.read_text()
    )

    config = resolve(manifest["critical_config"])

    for model, worktree in MODELS.items():
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=worktree,
            text=True,
        ).strip()

        assert commit == manifest["models"][model], (
            model, commit
        )

        subprocess.run(
            ["git", "diff", "--quiet", "HEAD", "--",
             "ros2_sbom", "scripts/run_stage5.py", "config"],
            cwd=worktree,
            check=True,
        )

    for row in manifest["runs"]:
        if args.scenario and row["scenario"] != args.scenario:
            continue

        if args.run and row["run"] != args.run:
            continue

        for key, value in row.items():
            if (
                isinstance(value, dict)
                and "sha256" in value
                and "path" in value
            ):
                resolve(value)

        jobs.append((
            row, config, sha(manifest_path)
        ))

assert jobs, "No matching runs"

batch = ROOT / "results/model_comparison" / args.batch_id

assert not batch.exists(), (
    "Batch already exists; use a new batch ID"
)

batch.mkdir(parents=True)

env = os.environ.copy()
env.pop("PYTHONPATH", None)

records = []

for row, config, manifest_hash in jobs:

    dataset = row["dataset"]
    scenario = row["scenario"]
    run = row["run"]

    for model, worktree in MODELS.items():

        output = (
            batch / model / dataset / scenario / run
        )

        output.mkdir(parents=True)

        command = [
            sys.executable,
            str(worktree / "scripts/run_stage5.py"),
            "--stage2", str(resolve(row["stage2"])),
            "--findings", str(resolve(row["stage4"])),
            "--critical-config", str(config),
            "--mode", row["mode"],
            "--max-depth", str(row["max_depth"]),
            "--top-k", str(row["top_k"]),
            "--output", str(output / "stage5.json"),
            "--graph-output", str(output / "graph.json"),
        ]

        optional = {
            "runtime_graph": "--runtime-graph",
            "artifact_consumer_map": "--artifact-consumer-map",
            "artifact_region_map": "--artifact-region-map",
        }

        for key, flag in optional.items():
            if row.get(key):
                command.extend([
                    flag, str(resolve(row[key]))
                ])

        (output / "command.json").write_text(
            json.dumps(command, indent=2) + "\n"
        )

        print(
            f"RUN {model} {dataset}/{scenario}/{run}",
            flush=True,
        )

        started = datetime.now(
            timezone.utc
        ).isoformat()

        t0 = time.perf_counter()

        with (output / "run.log").open("w") as log:
            result = subprocess.run(
                command,
                cwd=worktree,
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
            )

        elapsed = time.perf_counter() - t0

        complete = (
            result.returncode == 0
            and (output / "stage5.json").is_file()
            and (output / "graph.json").is_file()
        )

        record = {
            "model": model,
            "dataset": dataset,
            "scenario": scenario,
            "run": run,
            "mode": row["mode"],
            "runtime_coverage": row["runtime_coverage"],
            "expected_findings": row["finding_count"],
            "input_manifest_sha256": manifest_hash,
            "started_at": started,
            "elapsed_seconds": round(elapsed, 6),
            "returncode": result.returncode,
            "status": "PASS" if complete else "FAIL",
            "output_dir": str(output.relative_to(PROJECT)),
        }

        records.append(record)

        with (batch / "execution_summary.csv").open(
            "w", newline="", encoding="utf-8"
        ) as f:
            writer = csv.DictWriter(
                f, fieldnames=list(records[0])
            )
            writer.writeheader()
            writer.writerows(records)

        print(
            record["status"],
            f"{elapsed:.3f}s",
            flush=True,
        )

        if not complete:
            print("Check:", output / "run.log")
            sys.exit(1)

print("\nCompleted model runs:", len(records))
print("Results:", batch)
