import hashlib
import json
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[3]

manifest = json.loads(
    (BASE / "docs/input_freeze_manifest_v2.json").read_text()
)

assert manifest["status"] == "FROZEN"

subprocess.run(
    [
        sys.executable,
        str(BASE / "scripts/verify_revalidation_gt_freeze.py"),
    ],
    check=True,
)

missing = []
mismatch = []
matched = 0

for name, expected in manifest["files"].items():
    path = ROOT / name

    if not path.is_file():
        missing.append(name)
        continue

    actual = hashlib.sha256(path.read_bytes()).hexdigest()

    if actual != expected:
        mismatch.append(name)
    else:
        matched += 1

for model, info in manifest["models"].items():
    directory = info["worktree"]

    actual = subprocess.check_output(
        ["git", "-C", directory, "rev-parse", "HEAD"],
        text=True,
    ).strip()

    assert actual == info["commit"], model

    status = subprocess.check_output(
        ["git", "-C", directory, "status", "--porcelain"],
        text=True,
    ).strip()

    assert not status, f"{model} worktree dirty"

    print(model, "MODEL INTEGRITY: PASS")

print("Freeze version:", manifest["freeze_version"])
print("Expected files:", len(manifest["files"]))
print("Matched:", matched)
print("Missing:", len(missing))
print("Mismatch:", len(mismatch))

for name in missing:
    print("MISSING:", name)

for name in mismatch:
    print("MISMATCH:", name)

passed = not missing and not mismatch

print("INPUT FREEZE INTEGRITY:", "PASS" if passed else "FAIL")

sys.exit(0 if passed else 1)
