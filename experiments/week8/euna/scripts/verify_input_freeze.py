import json
import hashlib
import subprocess
from pathlib import Path

ROOT = Path("experiments/week8/euna")

manifest = json.loads(
    (ROOT / "docs/input_freeze_manifest.json").read_text()
)

assert manifest["status"] == "FROZEN"

for path, expected in manifest["files"].items():
    p = Path(path)

    assert p.is_file(), f"Missing: {path}"

    actual = hashlib.sha256(
        p.read_bytes()
    ).hexdigest()

    assert actual == expected, f"Modified: {path}"

for model, folder in {
    "B2": Path.cwd().parent / "ros2_sbom_pre_v3",
    "B3": Path.cwd(),
}.items():
    actual = subprocess.check_output(
        ["git", "rev-parse", "HEAD"],
        cwd=folder,
        text=True
    ).strip()

    assert actual == manifest["models"][model], model

subprocess.run(
    ["python", str(ROOT / "scripts/verify_gt_freeze.py")],
    check=True
)

print("Input freeze:", manifest["freeze_version"])
print("Verified files:", len(manifest["files"]))
print("Runs:", manifest["run_count"])
print("Findings:", manifest["finding_count"])
print("INPUT FREEZE INTEGRITY: PASS")
