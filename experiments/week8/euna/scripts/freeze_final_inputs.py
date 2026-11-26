import json
import hashlib
import subprocess
import sys
import copy
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone

ROOT = Path("experiments/week8/euna")
PROJECT = Path.cwd().resolve()

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def commit(path):
    return subprocess.check_output(
        ["git", "rev-parse", "HEAD"],
        cwd=path,
        text=True
    ).strip()

subprocess.run(
    [sys.executable, str(ROOT / "scripts/verify_gt_freeze.py")],
    check=True
)

previous_path = ROOT / "docs/input_freeze_manifest.json"
previous = json.loads(previous_path.read_text())

assert previous["freeze_version"] == "week8-input-v1"
assert previous["status"] == "FROZEN"

files = {}

for path, expected in previous["files"].items():
    assert sha(path) == expected, path
    files[path] = expected

print("Previous frozen files verified:", len(files))

def register(path):
    path = Path(path).resolve()
    assert path.is_file(), path
    key = str(path.relative_to(PROJECT))
    digest = sha(path)

    if key in files:
        assert files[key] == digest, key

    files[key] = digest

def verify_descriptor(value):
    if isinstance(value, dict):
        if "path" in value and "sha256" in value:
            assert sha(value["path"]) == value["sha256"]
            register(value["path"])
        else:
            for item in value.values():
                verify_descriptor(item)
    elif isinstance(value, list):
        for item in value:
            verify_descriptor(item)

models = {
    "B2": "8d5c7813758356acbf7174430986e57ef031518d",
    "B3": "4974eae02fcc3262eac1390f836a533f440aefa1",
}

assert commit(PROJECT) == models["B3"]
assert commit(PROJECT.parent / "ros2_sbom_pre_v3") == models["B2"]

runs = []
manifests = {}
added = []

for dataset in ("week5", "week7"):
    old_path = ROOT / "inputs" / (
        f"{dataset}_input_manifest_after_fix.json"
    )

    new_path = ROOT / "inputs" / (
        f"{dataset}_input_manifest_final.json"
    )

    old = json.loads(old_path.read_text())
    data = json.loads(new_path.read_text())

    assert data["models"] == models

    restored = copy.deepcopy(data)
    restored["models"] = old["models"]

    for row in restored["runs"]:
        expected = (
            dataset == "week5"
            and row["scenario"] == "E5"
            and row["run"] in {"run_04", "run_05"}
        )

        for key in (
            "recorded_imu_source",
            "recorded_imu_manifest",
        ):
            item = row.pop(key, None)

            if expected:
                assert item is not None
                added.append(item["path"])
            else:
                assert item is None

    assert restored == old

    verify_descriptor(data)
    register(new_path)

    manifests[dataset] = {
        "path": str(new_path),
        "sha256": sha(new_path),
    }

    runs.extend(data["runs"])

assert len(runs) == 33
assert sum(r["finding_count"] for r in runs) == 42
assert len(set(added)) == 4

assert len({
    (r["dataset"], r["scenario"], r["run"])
    for r in runs
}) == 33

for name in (
    "build_final_input_manifests.py",
    "run_model_comparison_final.py",
    "freeze_final_inputs.py",
):
    register(ROOT / "scripts" / name)

register(previous_path)
register(ROOT / "docs/model_versions_final.txt")
register(ROOT / "results/regression_test_final_fix.log")

output = ROOT / "docs/input_freeze_manifest_v2.json"

result = {
    "freeze_version": "week8-input-v2",
    "status": "FROZEN",
    "created_at": datetime.now(timezone.utc).isoformat(),
    "gt_freeze_version": "week8-gt-v1",
    "previous_input_freeze": "week8-input-v1",
    "models": models,
    "input_manifests": manifests,
    "run_count": len(runs),
    "finding_count": 42,
    "mode_distribution": dict(
        Counter(r["mode"] for r in runs)
    ),
    "additional_provenance_files": added,
    "original_analysis_inputs_preserved": True,
    "files": files,
}

with output.open("x") as f:
    f.write(json.dumps(result, indent=2) + "\n")

print("\n=== FINAL INPUT FREEZE ===")
print("Version:", result["freeze_version"])
print("Runs:", len(runs))
print("Findings:", result["finding_count"])
print("Modes:", result["mode_distribution"])
print("Additional provenance files:", len(added))
print("Frozen files:", len(files))
print("Models:", models)
print("Original analysis inputs preserved: YES")
print("FINAL INPUT FREEZE: PASS")
print("Saved:", output)
