import copy
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[3]

OLD = BASE / "docs/input_freeze_manifest.json"
OUT = BASE / "docs/input_freeze_manifest_v2.json"

def load(path):
    return json.loads(path.read_text())

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def rel(path):
    return path.relative_to(ROOT).as_posix()

assert not OUT.exists()

subprocess.run(
    ["sha256sum", "-c", "input_freeze_manifest.sha256"],
    cwd=BASE / "docs",
    check=True,
)

subprocess.run(
    [
        sys.executable,
        str(BASE / "scripts/verify_revalidation_input_freeze.py"),
    ],
    check=True,
)

old = load(OLD)
new = copy.deepcopy(old)

assert old["status"] == "FROZEN"
assert len(old["rows"]) == 30

repair = load(BASE / "docs/consumer_map_repair_v2.json")

assert repair["status"] == "PASS"
assert repair["maps_repaired"] == 6

changed_rows = 0
unchanged_rows = 0

for old_row, new_row in zip(old["rows"], new["rows"]):

    condition = old_row["condition"]

    if condition in {"R2", "R3", "R4"}:

        old_map = ROOT / old_row["artifact_consumer_map"]
        new_map = old_map.with_name(
            "artifact_consumer_map_v2.json"
        )

        before = load(old_map)
        after = load(new_map)

        check = copy.deepcopy(after)

        assert check["mappings"][0].pop("basename") == (
            "nav2_params.yaml"
        )

        assert before == check

        new_row["artifact_consumer_map"] = rel(new_map)

        evidence_path = new_map.with_name(
            "consumer_map_evidence_v2.json"
        )

        evidence = load(evidence_path)

        assert evidence["consumer_map"] == rel(new_map)
        assert evidence["consumer_map_sha256"] == sha(new_map)

        new["files"][rel(new_map)] = sha(new_map)
        new["files"][rel(evidence_path)] = sha(evidence_path)

        changed_rows += 1

    else:
        assert condition in {"R0", "R1"}
        unchanged_rows += 1

    check_row = copy.deepcopy(new_row)

    check_row["artifact_consumer_map"] = (
        old_row["artifact_consumer_map"]
    )

    assert check_row == old_row

assert changed_rows == 18
assert unchanged_rows == 12

additional = [
    OLD,
    BASE / "docs/input_freeze_manifest.sha256",
    BASE / "docs/consumer_map_repair_v2.json",
    BASE / "scripts/repair_consumer_maps_v2.py",
    BASE / "scripts/freeze_revalidation_inputs_v2.py",
    BASE / "scripts/verify_revalidation_input_freeze.py",
    BASE / "scripts/verify_revalidation_input_freeze_v2.py",
    BASE / "scripts/run_revalidation_batch.py",
    BASE / "scripts/run_revalidation_batch_v2.py",
]

previous_results = BASE / "results/model_comparison"

for path in sorted(previous_results.rglob("*")):
    if path.is_file():
        additional.append(path)

for path in additional:
    new["files"][rel(path)] = sha(path)

for name, expected in old["files"].items():
    assert new["files"][name] == expected
    assert sha(ROOT / name) == expected

new["freeze_version"] = (
    "week8-e2-e3-revalidation-input-v2"
)

new["created_at"] = datetime.now(timezone.utc).isoformat()

new["previous_input_freeze"] = {
    "version": old["freeze_version"],
    "path": rel(OLD),
    "sha256": sha(OLD),
}

new["input_revision"] = {
    "reason": "Required basename field missing in v1 consumer maps",
    "repair_type": "INPUT_SCHEMA_COMPATIBILITY",
    "consumer_maps_repaired": 6,
    "changed_input_rows": changed_rows,
    "unchanged_input_rows": unchanged_rows,
    "gt_changed": False,
    "model_changed": False,
    "stage2_changed": False,
    "stage4_changed": False,
    "runtime_graph_changed": False,
    "previous_pilot_results_preserved": True,
    "pilot_predictions_already_generated": True,
    "repair_based_on_prediction_outcomes": False,
}

new["limitations"].append(
    "Input v2 was frozen after a v1 pilot validation failure. "
    "Only the required basename field was added to consumer maps. "
    "The previous pilot results and inputs remain preserved."
)

new["limitations"].append(
    "Basename fallback matching is permitted by the model. "
    "All evaluated findings within each run refer to one target path."
)

assert new["models"] == old["models"]
assert new["gt_freeze_sha256"] == old["gt_freeze_sha256"]

with OUT.open("x") as f:
    json.dump(new, f, indent=2)
    f.write("\n")

print("\n===== INPUT FREEZE V2 =====")
print("Previous frozen files:", len(old["files"]))
print("New frozen files:", len(new["files"]))
print("Changed input rows:", changed_rows)
print("Unchanged input rows:", unchanged_rows)
print("Input rows:", len(new["rows"]))
print("Planned executions:", new["planned_model_executions"])
print("Previous pilot preserved: YES")
print("GT modified: NO")
print("Status: FROZEN")
print("Saved:", OUT)
