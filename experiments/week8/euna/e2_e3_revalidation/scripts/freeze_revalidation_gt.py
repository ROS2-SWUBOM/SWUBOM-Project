import csv
import json
import hashlib
import subprocess
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[3]
GT = BASE / "ground_truth"
DOCS = BASE / "docs"
SOURCE = BASE / "source"

OUT = DOCS / "gt_freeze_manifest.json"

def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def load(path):
    return json.loads(path.read_text())

def read_csv(path):
    with path.open() as f:
        return list(csv.DictReader(f))

def rel(path):
    return str(path.relative_to(ROOT))

if OUT.exists():
    raise SystemExit(
        "GT freeze already exists. Refusing to overwrite."
    )

runs = read_csv(GT / "revalidation_run_gt.csv")
findings = read_csv(GT / "revalidation_finding_gt.csv")

assert len(runs) == 6
assert len(findings) == 12

assert len({
    r["finding_key"] for r in findings
}) == 12

assert all(
    r["crg_v3_prediction_used"] == "NO"
    for r in runs + findings
)

assert all(
    r["evaluation_scope"] == "ARTIFACT_LEVEL"
    for r in runs + findings
)

assert all(
    r["gt_reachability"] == "REACHABLE"
    for r in runs + findings
)

for row in runs:
    scenario = row["scenario"]
    run = row["run"]

    graph = load(
        SOURCE / scenario / run /
        "runtime/runtime_graph.json"
    )

    assert graph["capture"]["coverage"] == row["graph_coverage"]
    assert graph["capture"]["phase"] == "driving"

    expected = "UNCHANGED" if scenario == "E2" else "CHANGED"
    assert row["gt_behavior"] == expected

for row in findings:
    path = ROOT / row["stage4_path"]
    assert sha256(path) == row["stage4_sha256"]

for name in (
    "source_manifest_verification.json",
    "week5_week8_comparison.json",
    "raw_evidence_audit.json",
):
    assert load(DOCS / name)["status"] == "PASS"

assert load(
    DOCS / "raw_evidence_audit.json"
)["crg_predictions_used"] is False

subprocess.run(
    [
        "python",
        str(BASE.parent / "scripts/verify_gt_freeze.py"),
    ],
    cwd=ROOT,
    check=True,
)

paths = {
    GT / "revalidation_run_gt.csv",
    GT / "revalidation_finding_gt.csv",
    DOCS / "source_manifest_verification.json",
    DOCS / "week5_week8_comparison.csv",
    DOCS / "week5_week8_comparison.json",
    DOCS / "raw_evidence_audit.csv",
    DOCS / "raw_evidence_audit.json",
    BASE / "scripts/verify_source_manifest.py",
    BASE / "scripts/compare_week5_week8.py",
    BASE / "scripts/audit_raw_evidence.py",
    BASE / "scripts/build_revalidation_gt.py",
    Path(__file__).resolve(),
    BASE.parent / "docs/evaluation_protocol.md",
    BASE.parent / "docs/gt_freeze_manifest.json",
    ROOT / "experiments/week5/_sealed/E1_original/nav2_params.yaml",
}

# Freeze all imported source files, including failed runs.
paths.update(
    p for p in SOURCE.rglob("*")
    if p.is_file()
)

# Freeze historical comparison records and their supporting files.
for scenario in ("E2", "E3"):
    for i in range(1, 4):
        folder = (
            ROOT / "experiments/week5" /
            scenario / f"run_{i:02d}"
        )

        paths.update(
            p for p in folder.rglob("*")
            if p.is_file()
        )

# Preserve all explicit GT evidence references.
for row in runs:
    for name in row["evidence_reference"].split(";"):
        paths.add(ROOT / name)

files = []

for path in sorted(paths):
    assert path.is_file(), path

    files.append({
        "path": rel(path),
        "sha256": sha256(path),
    })

head = subprocess.check_output(
    ["git", "rev-parse", "HEAD"],
    cwd=ROOT,
    text=True,
).strip()

branch = subprocess.check_output(
    ["git", "branch", "--show-current"],
    cwd=ROOT,
    text=True,
).strip()

manifest = {
    "freeze_version": "week8-e2-e3-revalidation-gt-v1",
    "status": "FROZEN",
    "frozen_at": datetime.now(timezone.utc).isoformat(),
    "reviewer": "Euna",
    "dataset": "week8_revalidation",
    "evaluation_scope": "ARTIFACT_LEVEL",
    "evaluation_branch": branch,
    "evaluation_head": head,
    "source_commit": (
        "a9bdd4250f138c877debbd0c49873374a0b6e4ac"
    ),
    "model_versions": {
        "B2_PRE_V3": (
            "8d5c7813758356acbf7174430986e57ef031518d"
        ),
        "B3_FINAL": (
            "4974eae02fcc3262eac1390f836a533f440aefa1"
        ),
    },
    "previous_gt_freeze": "week8-gt-v1",
    "previous_gt_preserved": True,
    "crg_v3_predictions_used": False,
    "run_count": len(runs),
    "finding_count": len(findings),
    "run_reachability": dict(Counter(
        r["gt_reachability"] for r in runs
    )),
    "finding_reachability": dict(Counter(
        r["gt_reachability"] for r in findings
    )),
    "finding_behavior": dict(Counter(
        r["gt_behavior"] for r in findings
    )),
    "finding_evidence_validity": dict(Counter(
        r["gt_evidence_validity"] for r in findings
    )),
    "limitations": [
        "Artifact-level structural reachability only",
        "Structural reachability is not exploitability",
        "Raw evidence validity is not CRG edge accuracy",
        "Runtime graph capture remains partial",
        "Repeated runs and findings are not independent interventions",
        "Behavior labels use historical controls and recorded metrics",
        "Raw sample quantiles were not independently recomputed",
        "Multiple publishers exist on cmd_vel",
        "Runtime endpoint observations do not prove message-level causality",
        "Runtime capture windows are not atomic snapshots",
        "E3 run_01 uses an earlier collector revision",
        "Supplied consumer mappings must be disclosed",
        "Existing and revalidation evaluations must be reported separately",
    ],
    "file_count": len(files),
    "files": files,
}

with OUT.open("x") as f:
    json.dump(manifest, f, indent=2)
    f.write("\n")

print("\n===== GT FREEZE =====")
print("Version:", manifest["freeze_version"])
print("Branch:", branch)
print("HEAD:", head)
print("Runs:", len(runs))
print("Findings:", len(findings))
print("Frozen files:", len(files))
print("Previous GT preserved: YES")
print("CRG predictions used: NO")
print("Status: FROZEN")
print("Saved:", OUT)
