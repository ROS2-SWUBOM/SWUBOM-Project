import json
import hashlib
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[3]

path = BASE / "docs/gt_freeze_manifest.json"
manifest = json.loads(path.read_text())

assert manifest["status"] == "FROZEN"
assert manifest["crg_v3_predictions_used"] is False
assert manifest["run_count"] == 6
assert manifest["finding_count"] == 12

assert len(manifest["files"]) == manifest["file_count"]

missing = []
mismatch = []
matched = 0

for entry in manifest["files"]:
    target = ROOT / entry["path"]

    if not target.is_file():
        missing.append(entry["path"])
        continue

    actual = hashlib.sha256(
        target.read_bytes()
    ).hexdigest()

    if actual != entry["sha256"]:
        mismatch.append(entry["path"])
    else:
        matched += 1

ok = (
    not missing
    and not mismatch
    and matched == manifest["file_count"]
)

print("Freeze version:", manifest["freeze_version"])
print("Expected files:", manifest["file_count"])
print("Matched:", matched)
print("Missing:", len(missing))
print("Mismatch:", len(mismatch))

for name in missing:
    print("MISSING:", name)

for name in mismatch:
    print("MISMATCH:", name)

print("GT FREEZE INTEGRITY:", "PASS" if ok else "FAIL")

raise SystemExit(0 if ok else 1)
