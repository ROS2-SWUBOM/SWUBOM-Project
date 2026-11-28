import json
import hashlib
import subprocess
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone

ROOT = Path("experiments/week8/euna")
PROJECT = Path.cwd()

def sha(path):
    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()

def commit(path):
    return subprocess.check_output(
        ["git", "rev-parse", "HEAD"],
        cwd=path,
        text=True
    ).strip()

subprocess.run(
    ["python", str(ROOT / "scripts/verify_gt_freeze.py")],
    check=True
)

files = {}
runs = []
models = None
manifests = {}

def register(path):
    path = Path(path).resolve()
    assert path.is_file(), path

    key = str(path.relative_to(PROJECT))
    files[key] = sha(path)

def verify_descriptor(value):
    if isinstance(value, dict):
        if "path" in value and "sha256" in value:
            path = Path(value["path"])
            assert path.is_file(), path
            assert sha(path) == value["sha256"], path
            register(path)
        else:
            for v in value.values():
                verify_descriptor(v)

    elif isinstance(value, list):
        for v in value:
            verify_descriptor(v)

for dataset in ("week5", "week7"):
    original_path = (
        ROOT / "inputs" /
        f"{dataset}_input_manifest.json"
    )

    final_path = (
        ROOT / "inputs" /
        f"{dataset}_input_manifest_after_fix.json"
    )

    original = json.loads(original_path.read_text())
    data = json.loads(final_path.read_text())

    assert data["runs"] == original["runs"]
    assert data["critical_config"] == original["critical_config"]

    if models is None:
        models = data["models"]
    else:
        assert models == data["models"]

    verify_descriptor(data)

    register(original_path)
    register(final_path)

    manifests[dataset] = {
        "path": str(final_path),
        "sha256": sha(final_path)
    }

    runs.extend(data["runs"])

assert len(runs) == 33

keys = {
    (r["dataset"], r["scenario"], r["run"])
    for r in runs
}

assert len(keys) == 33
assert sum(r["finding_count"] for r in runs) == 42

assert commit(PROJECT) == models["B3"]

assert commit(
    PROJECT.parent / "ros2_sbom_pre_v3"
) == models["B2"]

for name in (
    "run_model_comparison_after_fix.py",
    "evaluate_model_comparison.py",
    "audit_pilot_locators.py",
    "audit_runtime_relations.py",
    "audit_graph_path_evidence.py",
    "freeze_model_inputs.py",
):
    register(ROOT / "scripts" / name)

register(ROOT / "docs/model_versions_after_fix.txt")
register(ROOT / "docs/gt_freeze_manifest.json")

output = ROOT / "docs/input_freeze_manifest.json"

assert not output.exists(), "Freeze already exists"

result = {
    "freeze_version": "week8-input-v1",
    "status": "FROZEN",
    "created_at": datetime.now(timezone.utc).isoformat(),
    "gt_freeze_version": "week8-gt-v1",
    "models": models,
    "input_manifests": manifests,
    "run_count": len(runs),
    "finding_count": 42,
    "mode_distribution": dict(
        Counter(r["mode"] for r in runs)
    ),
    "files": files,
}

output.write_text(
    json.dumps(result, indent=2) + "\n"
)

print("\n=== INPUT FREEZE ===")
print("Version:", result["freeze_version"])
print("Runs:", len(runs))
print("Findings:", result["finding_count"])
print("Modes:", result["mode_distribution"])
print("Frozen files:", len(files))
print("Models:", models)
print("INPUT FREEZE: PASS")
print("Saved:", output)
