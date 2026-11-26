import json
import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path("experiments/week8/euna")
PROJECT = Path.cwd().resolve()

path = ROOT / "docs/input_freeze_manifest_v2.json"
data = json.loads(path.read_text())

assert data["freeze_version"] == "week8-input-v2"
assert data["status"] == "FROZEN"

for name, expected in data["files"].items():
    path = PROJECT / name
    assert path.is_file(), path

    actual = hashlib.sha256(
        path.read_bytes()
    ).hexdigest()

    assert actual == expected, (
        f"Frozen file changed: {path}"
    )

for model, worktree in {
    "B2": PROJECT.parent / "ros2_sbom_pre_v3",
    "B3": PROJECT,
}.items():
    actual = subprocess.check_output(
        ["git", "rev-parse", "HEAD"],
        cwd=worktree,
        text=True
    ).strip()

    assert actual == data["models"][model], model

    subprocess.run(
        [
            "git", "diff", "--quiet", "HEAD", "--",
            "ros2_sbom", "scripts/run_stage5.py", "config"
        ],
        cwd=worktree,
        check=True
    )

subprocess.run(
    [
        sys.executable,
        str(ROOT / "scripts/verify_gt_freeze.py")
    ],
    check=True
)

assert data["run_count"] == 33
assert data["finding_count"] == 42

print("\nInput freeze:", data["freeze_version"])
print("Verified files:", len(data["files"]))
print("Runs:", data["run_count"])
print("Findings:", data["finding_count"])
print("Models:", data["models"])
print("FINAL INPUT FREEZE INTEGRITY: PASS")
