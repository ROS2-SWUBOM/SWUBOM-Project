from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parents[2]

manifest = json.loads(
    (ROOT / "docs/gt_freeze_manifest.json").read_text()
)

assert manifest["status"] == "FROZEN"

for item in manifest["files"]:
    p = PROJECT / item["path"]

    assert p.is_file(), f"MISSING: {p}"

    digest = hashlib.sha256(
        p.read_bytes()
    ).hexdigest()

    assert digest == item["sha256"], (
        f"CHANGED: {p}"
    )

print("Freeze version:", manifest["freeze_version"])
print("Verified files:", len(manifest["files"]))
print("GT FREEZE INTEGRITY: PASS")
