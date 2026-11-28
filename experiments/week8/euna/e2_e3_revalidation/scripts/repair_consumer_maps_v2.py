import hashlib
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[3]

def load(path):
    return json.loads(path.read_text())

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def rel(path):
    return path.relative_to(ROOT).as_posix()

def save(path, data):
    with path.open("x") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")

manifest = load(BASE / "docs/input_freeze_manifest.json")
assert manifest["status"] == "FROZEN"

plans = []

for scenario in ("E2", "E3"):
    for i in range(1, 4):
        run = f"run_{i:02d}"
        dst = BASE / "inputs" / scenario / run

        old_map = dst / "artifact_consumer_map.json"
        old_evidence = dst / "consumer_map_evidence.json"

        new_map = dst / "artifact_consumer_map_v2.json"
        new_evidence = dst / "consumer_map_evidence_v2.json"

        assert sha(old_map) == manifest["files"][rel(old_map)]
        assert sha(old_evidence) == manifest["files"][rel(old_evidence)]

        data = load(old_map)
        evidence = load(old_evidence)

        assert len(data["mappings"]) == 1

        mapping = data["mappings"][0]
        assert "basename" not in mapping

        target = mapping["path"]
        basename = Path(target).name

        assert basename == "nav2_params.yaml"
        assert mapping["consumer_node"] == "/velocity_smoother"
        assert mapping["consumer_package"] == "nav2_velocity_smoother"

        stage4 = load(
            BASE / "source" / scenario / run /
            "integrity/scan_run/stage4_findings.json"
        )

        paths = {
            path
            for finding in stage4["findings"]
            for path in finding["affected_files"]
        }

        assert paths == {target}

        mapping["basename"] = basename

        # Verify that basename is the only map change.
        original = load(old_map)
        check = json.loads(json.dumps(data))
        check["mappings"][0].pop("basename")

        assert check == original

        plans.append((
            scenario, run, old_map, new_map,
            new_evidence, data, evidence
        ))

summary_path = BASE / "docs/consumer_map_repair_v2.json"

assert not summary_path.exists()

for _, _, _, new_map, new_evidence, _, _ in plans:
    assert not new_map.exists()
    assert not new_evidence.exists()

results = []

for scenario, run, old_map, new_map, new_evidence, data, evidence in plans:

    save(new_map, data)

    evidence["previous_consumer_map"] = rel(old_map)
    evidence["previous_consumer_map_sha256"] = sha(old_map)

    evidence["consumer_map"] = rel(new_map)
    evidence["consumer_map_sha256"] = sha(new_map)

    evidence["schema_repair"] = {
        "field_added": "basename",
        "value": "nav2_params.yaml",
        "reason": "Required by both B2 and B3 input contracts",
        "semantic_mapping_changed": False,
        "basename_fallback_enabled": True,
        "evaluated_finding_paths_unique": True,
        "prediction_based_tuning": False,
    }

    evidence["limitations"].append(
        "The required basename field permits fallback matching; "
        "all affected paths in this run refer to the same target."
    )

    save(new_evidence, evidence)

    results.append({
        "scenario": scenario,
        "run": run,
        "old_map": rel(old_map),
        "old_sha256": sha(old_map),
        "new_map": rel(new_map),
        "new_sha256": sha(new_map),
        "only_basename_added": True,
        "status": "PASS",
    })

    print(f"{scenario}/{run}: PASS")

summary = {
    "status": "PASS",
    "repair_type": "INPUT_SCHEMA_COMPATIBILITY",
    "maps_repaired": len(results),
    "previous_input_freeze_preserved": True,
    "gt_modified": False,
    "model_code_modified": False,
    "stage2_modified": False,
    "stage4_modified": False,
    "runtime_graph_modified": False,
    "previous_pilot_results_preserved": True,
    "pilot_predictions_already_generated": True,
    "repair_based_on": "Explicit input contract validation error",
    "details": results,
}

save(summary_path, summary)

print("\n===== SUMMARY =====")
print(json.dumps(
    {k: v for k, v in summary.items() if k != "details"},
    indent=2,
))
