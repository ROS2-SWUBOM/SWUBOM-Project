from pathlib import Path
from datetime import datetime, timezone
from collections import Counter
import hashlib
import subprocess
import json
import csv

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parents[2]
GT = ROOT / "ground_truth"
DOCS = ROOT / "docs"

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def load(p):
    with p.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

runs = load(GT / "reviewed_run_gt.csv")
findings = load(GT / "reviewed_finding_gt.csv")

assert len(runs) == 33
assert len(findings) == 42

assert Counter(
    r["gt_reachability"] for r in findings
) == {
    "REACHABLE": 30,
    "NOT_REACHABLE": 6,
    "UNKNOWN": 6,
}

assert all(
    r["crg_v3_prediction_used"] == "NO"
    for r in runs + findings
)

audit_names = [
    "week7_relation_audit.csv",
    "week5_e5_relation_audit.csv",
    "week5_e2_e3_relation_audit.csv",
    "week5_e5_imu_graph_audit.csv",
]

audit_counts = Counter()

for name in audit_names:
    rows = load(ROOT / "evidence" / name)
    audit_counts.update(
        r["audit_status"] for r in rows
    )

assert audit_counts == {
    "VERIFIED": 146,
    "UNKNOWN": 22,
}

files = sorted(
    p for p in GT.rglob("*")
    if p.is_file()
)

files += [
    ROOT / "evidence" / name
    for name in audit_names
]

files += [
    ROOT / "evidence/week7_relation_audit_strict.csv",
    DOCS / "evaluation_protocol.md",
    DOCS / "model_versions.txt",
    DOCS / "evaluation_commit.txt",
]

files += sorted(
    (ROOT / "scripts").glob("*.py")
)

for p in files:
    assert p.is_file(), p

versions = dict(
    line.split("=", 1)
    for line in (
        DOCS / "model_versions.txt"
    ).read_text().splitlines()
    if "=" in line
)

commit = subprocess.check_output(
    ["git", "rev-parse", "HEAD"],
    cwd=PROJECT,
    text=True
).strip()

assert commit == versions["B3_CRG_V3"]

manifest = {
    "freeze_version": "week8-gt-v1",
    "status": "FROZEN",
    "frozen_at": datetime.now(
        timezone.utc
    ).isoformat(),
    "reviewer": "Euna",
    "evaluation_commit": commit,
    "model_versions": versions,
    "crg_v3_predictions_used": False,
    "run_count": len(runs),
    "finding_count": len(findings),
    "run_reachability": dict(Counter(
        r["gt_reachability"] for r in runs
    )),
    "finding_reachability": dict(Counter(
        r["gt_reachability"] for r in findings
    )),
    "source_audit_counts": dict(audit_counts),
    "limitations": [
        "Repeated runs and findings are not independent interventions",
        "E2 and E3 lack same-run direct runtime graphs",
        "E5 nonreachability is region and observation scoped",
        "E13B1 global reachability remains unknown",
        "Week7 consumer bindings are supplied",
        "Source audit is not CRG edge accuracy",
        "Node instance identity is not established",
    ],
    "files": [
        {
            "path": str(p.relative_to(PROJECT)),
            "sha256": sha(p),
        }
        for p in files
    ],
}

output = DOCS / "gt_freeze_manifest.json"

assert not output.exists(), (
    "Freeze manifest already exists. "
    "Do not overwrite a frozen version."
)

output.write_text(
    json.dumps(manifest, indent=2) + "\n"
)

print("Saved:", output)
print("Freeze version:", manifest["freeze_version"])
print("Status:", manifest["status"])
print("Frozen files:", len(files))
print("Run GT:", len(runs))
print("Finding GT:", len(findings))
print("Source audit:", dict(audit_counts))
