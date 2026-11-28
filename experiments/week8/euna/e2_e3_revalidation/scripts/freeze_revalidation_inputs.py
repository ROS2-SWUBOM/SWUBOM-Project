import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[3]
OUT = BASE / "docs/input_freeze_manifest.json"

MODELS = {
    "B2": {
        "commit": "8d5c7813758356acbf7174430986e57ef031518d",
        "worktree": "/home/swubom/ros2_sbom_pre_v3",
    },
    "B3": {
        "commit": "4974eae02fcc3262eac1390f836a533f440aefa1",
        "worktree": "/home/swubom/ros2_sbom_b3_revalidation",
    },
}

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def relative(path):
    return path.relative_to(ROOT).as_posix()

def load(path):
    return json.loads(path.read_text())

def git(directory, *args):
    return subprocess.check_output(
        ["git", "-C", str(directory), *args],
        text=True,
    ).strip()

assert not OUT.exists(), "Input freeze already exists"

subprocess.run(
    [
        sys.executable,
        str(BASE / "scripts/verify_revalidation_gt_freeze.py"),
    ],
    check=True,
)

for model, info in MODELS.items():
    directory = Path(info["worktree"])

    assert git(directory, "rev-parse", "HEAD") == info["commit"]
    assert not git(directory, "status", "--porcelain")

    print(model, "VERSION AND WORKTREE: PASS")

common = BASE / "inputs/common"

critical = common / "critical_interfaces.yaml"
empty_consumer = common / "empty_consumer_map.json"
empty_region = common / "empty_region_map.json"

assert sha(critical) == (
    "e42f99ef373adb59cd7d12cb27df10d5ed54df78a2386b8f903ef001a1b484ca"
)

assert load(empty_consumer)["mappings"] == []
assert load(empty_region)["mappings"] == []

files = {}
rows = []
stage2_checks = []

def register(path):
    assert path.is_file(), f"Missing: {path}"
    key = relative(path)
    files[key] = sha(path)
    return key

previous_freeze = load(
    BASE.parent / "docs/input_freeze_manifest_v2.json"
)

for scenario in ("E2", "E3"):
    for i in range(1, 4):
        run = f"run_{i:02d}"

        source = BASE / "source" / scenario / run
        inputs = BASE / "inputs" / scenario / run

        stage2 = source / "integrity/scan_run/stage2_metadata.json"
        stage4 = source / "integrity/scan_run/stage4_findings.json"

        old_stage2 = (
            ROOT / "experiments/week5" / scenario / run /
            "integrity/scan_run/stage2_metadata.json"
        )

        assert sha(old_stage2) == (
            previous_freeze["files"][relative(old_stage2)]
        )

        old_packages = load(old_stage2)["packages"]
        new_packages = load(stage2)["packages"]

        assert len(old_packages) == len(new_packages) == 1

        old_package = dict(old_packages[0])
        new_package = dict(new_packages[0])

        assert new_package.pop("affected_regions", None) == []
        assert old_package == new_package

        findings = load(stage4)["findings"]

        assert len(findings) == 2
        assert all(
            not f.get("affected_regions") for f in findings
        )

        stage2_checks.append({
            "scenario": scenario,
            "run": run,
            "old_sha256": sha(old_stage2),
            "new_sha256": sha(stage2),
            "package_metadata_equal_except_empty_regions": True,
        })

        filtered = inputs / "runtime_graph_filtered.json"
        bound = inputs / "runtime_graph_bound.json"
        consumer = inputs / "artifact_consumer_map.json"

        assert load(filtered)["capture"]["coverage"] == "partial"
        assert load(bound)["capture"]["coverage"] == "partial"

        conditions = {
            "R0": (None, empty_consumer),
            "R1": (filtered, empty_consumer),
            "R2": (None, consumer),
            "R3": (filtered, consumer),
            "R4": (bound, consumer),
        }

        for condition, (runtime, consumer_map) in conditions.items():
            rows.append({
                "scenario": scenario,
                "run": run,
                "condition": condition,
                "stage2": register(stage2),
                "stage4": register(stage4),
                "runtime_graph": register(runtime) if runtime else None,
                "artifact_consumer_map": register(consumer_map),
                "artifact_region_map": register(empty_region),
                "critical_config": register(critical),
                "mode": "hybrid" if runtime else "static",
                "max_depth": 8,
                "top_k": 3,
                "finding_count": 2,
            })

        print(scenario, run, "INPUT CHECK: PASS")

for path in sorted((BASE / "inputs").rglob("*")):
    if path.is_file():
        register(path)

for path in sorted((BASE / "scripts").glob("*.py")):
    register(path)

for path in sorted((BASE / "ground_truth").glob("*.csv")):
    register(path)

for path in sorted((BASE / "docs").glob("*.json")):
    if path != OUT:
        register(path)

register(BASE / "docs/gt_freeze_manifest.sha256")

assert len(rows) == 30

manifest = {
    "freeze_version": "week8-e2-e3-revalidation-input-v1",
    "status": "FROZEN",
    "created_at": datetime.now(timezone.utc).isoformat(),
    "models": MODELS,
    "python": sys.executable,
    "gt_freeze_version": "week8-e2-e3-revalidation-gt-v1",
    "gt_freeze_sha256": sha(BASE / "docs/gt_freeze_manifest.json"),
    "source_commit": "a9bdd4250f138c877debbd0c49873374a0b6e4ac",
    "evaluation_branch": git(ROOT, "branch", "--show-current"),
    "evaluation_commit": git(ROOT, "rev-parse", "HEAD"),
    "run_count": 6,
    "unique_finding_count": 12,
    "input_conditions": 5,
    "planned_model_executions": 60,
    "planned_finding_predictions": 120,
    "stage2_comparison": stage2_checks,
    "predictions_used_for_input_preparation": False,
    "dependency_context_enriched": False,
    "evaluation_scope": "ARTIFACT_LEVEL",
    "limitations": [
        "Consumer mappings are evaluator supplied.",
        "GT and mappings share underlying raw evidence.",
        "GT is independent of new predictions but not fully blinded.",
        "Runtime graph coverage remains partial.",
        "E2 comment text has no functional control effect.",
        "Direct access to the original configuration path was not observed.",
        "Package binding is supported by process arguments, not DDS-to-PID identity.",
        "Repeated runs and findings are not independent samples.",
        "Historical evaluation results must remain unchanged.",
        "No automatic region discovery is evaluated.",
    ],
    "rows": rows,
    "files": files,
}

with OUT.open("x") as f:
    json.dump(manifest, f, indent=2)
    f.write("\n")

print("\n===== INPUT FREEZE SUMMARY =====")
print("Runs:", 6)
print("Unique findings:", 12)
print("Input conditions:", 5)
print("Input rows:", len(rows))
print("Models:", len(MODELS))
print("Planned executions:", len(rows) * len(MODELS))
print("Frozen files:", len(files))
print("Status: FROZEN")
print("Saved:", OUT)
