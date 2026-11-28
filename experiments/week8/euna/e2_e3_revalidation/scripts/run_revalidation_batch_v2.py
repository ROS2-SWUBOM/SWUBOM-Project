import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[3]

MANIFEST = BASE / "docs/input_freeze_manifest_v2.json"
RESULTS = BASE / "results/model_comparison_v2"

parser = argparse.ArgumentParser()
parser.add_argument(
    "--pilot",
    action="store_true",
)
args = parser.parse_args()

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def load(path):
    return json.loads(path.read_text())

def resolve(path):
    return str((ROOT / path).resolve())

def verify():
    subprocess.run(
        ["sha256sum", "-c", "input_freeze_manifest_v2.sha256"],
        cwd=BASE / "docs",
        check=True,
    )

    subprocess.run(
        [
            sys.executable,
            str(BASE / "scripts/verify_revalidation_input_freeze_v2.py"),
        ],
        check=True,
    )

verify()

manifest = load(MANIFEST)
manifest_hash = sha(MANIFEST)

assert manifest["status"] == "FROZEN"
assert len(manifest["rows"]) == 30

rows = manifest["rows"]

if args.pilot:
    rows = [
        row for row in rows
        if row["scenario"] == "E3"
        and row["run"] == "run_01"
    ]

assert len(rows) == (5 if args.pilot else 30)

env = os.environ.copy()
env.pop("PYTHONPATH", None)
env["PYTHONDONTWRITEBYTECODE"] = "1"
env["PYTHONHASHSEED"] = "0"

records = []

for row in rows:
    for model, info in manifest["models"].items():

        scenario = row["scenario"]
        run = row["run"]
        condition = row["condition"]

        out = (
            RESULTS / condition /
            scenario / run / model
        )

        label = f"{condition}/{scenario}/{run}/{model}"

        stage5 = out / "stage5.json"
        graph = out / "graph.json"
        execution = out / "execution.json"

        cmd = [
            manifest["python"],
            str(Path(info["worktree"]) / "scripts/run_stage5.py"),
            "--stage2", resolve(row["stage2"]),
            "--findings", resolve(row["stage4"]),
            "--critical-config", resolve(row["critical_config"]),
            "--artifact-consumer-map",
            resolve(row["artifact_consumer_map"]),
            "--artifact-region-map",
            resolve(row["artifact_region_map"]),
            "--mode", row["mode"],
            "--max-depth", str(row["max_depth"]),
            "--top-k", str(row["top_k"]),
            "--output", str(stage5),
            "--graph-output", str(graph),
        ]

        if row["runtime_graph"]:
            cmd.extend([
                "--runtime-graph",
                resolve(row["runtime_graph"]),
            ])

        if execution.exists():
            old = load(execution)

            assert old["status"] == "PASS", label
            assert old["model_commit"] == info["commit"]
            assert old["input_manifest_sha256"] == manifest_hash
            assert old["command"] == cmd
            assert sha(stage5) == old["stage5_sha256"]
            assert sha(graph) == old["graph_sha256"]

            records.append(old)
            print(label, "SKIP: VERIFIED EXISTING", flush=True)
            continue

        out.mkdir(parents=True, exist_ok=False)

        started = time.perf_counter()

        proc = subprocess.run(
            cmd,
            cwd=info["worktree"],
            env=env,
            capture_output=True,
            text=True,
        )

        elapsed = time.perf_counter() - started

        (out / "stdout.log").write_text(proc.stdout)
        (out / "stderr.log").write_text(proc.stderr)

        passed = (
            proc.returncode == 0
            and stage5.is_file()
            and graph.is_file()
        )

        record = {
            "scenario": scenario,
            "run": run,
            "condition": condition,
            "model": model,
            "model_commit": info["commit"],
            "mode": row["mode"],
            "command": cmd,
            "input_manifest_sha256": manifest_hash,
            "returncode": proc.returncode,
            "elapsed_seconds": elapsed,
            "executed_at": datetime.now(timezone.utc).isoformat(),
            "stage5_sha256": sha(stage5) if stage5.exists() else None,
            "graph_sha256": sha(graph) if graph.exists() else None,
            "status": "PASS" if passed else "FAIL",
        }

        execution.write_text(
            json.dumps(record, indent=2) + "\n"
        )

        records.append(record)

        print(
            label,
            record["status"],
            f"{elapsed:.3f}s",
            flush=True,
        )

        if not passed:
            print("STDERR:")
            print(proc.stderr[-4000:])
            print("STDOUT:")
            print(proc.stdout[-4000:])
            sys.exit(1)

verify()

summary = {
    "batch": "pilot" if args.pilot else "full",
    "expected_executions": len(rows) * 2,
    "completed_executions": len(records),
    "passed_executions": sum(
        r["status"] == "PASS" for r in records
    ),
    "input_manifest_sha256": manifest_hash,
    "records": records,
}

summary["status"] = (
    "PASS"
    if summary["expected_executions"]
    == summary["passed_executions"]
    else "FAIL"
)

summary_path = RESULTS / (
    "pilot_summary.json"
    if args.pilot else "full_summary.json"
)

summary_path.write_text(
    json.dumps(summary, indent=2) + "\n"
)

print("\n===== BATCH SUMMARY =====")

for key, value in summary.items():
    if key != "records":
        print(key, ":", value)

print("Saved:", summary_path)

sys.exit(0 if summary["status"] == "PASS" else 1)
