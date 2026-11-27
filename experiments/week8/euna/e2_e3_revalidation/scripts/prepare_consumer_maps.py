import hashlib
import json
import subprocess
import sys
from pathlib import Path

import yaml

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[3]

NODE = "/velocity_smoother"
PACKAGE = "nav2_velocity_smoother"

def load(path):
    return json.loads(path.read_text())

def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def rel(path):
    return str(path.relative_to(ROOT))

def save(path, data):
    with path.open("x") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")

def verify_gt():
    subprocess.run(
        [
            sys.executable,
            str(BASE / "scripts/verify_revalidation_gt_freeze.py"),
        ],
        cwd=ROOT,
        check=True,
    )

verify_gt()

plans = []

for scenario in ("E2", "E3"):
    for i in range(1, 4):
        run = f"run_{i:02d}"

        src = BASE / "source" / scenario / run
        dst = BASE / "inputs" / scenario / run

        stage4_path = (
            src / "integrity/scan_run/stage4_findings.json"
        )
        applied_path = src / "runtime/applied_config.json"
        observed_path = src / "raw/observed_nav2_params.yaml"
        binding_path = dst / "package_binding_evidence.json"
        dump_path = (
            src / "runtime/raw/driving/params/velocity_smoother.yaml"
        )

        findings = load(stage4_path)["findings"]
        applied = load(applied_path)
        binding = load(binding_path)

        assert len(findings) == 2
        assert binding["status"] == "PASS"

        paths = {
            path
            for finding in findings
            for path in finding["affected_files"]
        }

        assert len(paths) == 1
        target = next(iter(paths))

        assert Path(target).is_absolute()
        assert Path(target).name == "nav2_params.yaml"

        assert applied["target_sha256"] == sha256(observed_path)

        expected = (
            [0.26, 0.0, 1.0]
            if scenario == "E2"
            else [0.078, 0.0, 1.0]
        )

        assert applied["expected_max_velocity"] == expected
        assert applied["observed_max_velocity"] == expected
        assert applied["lifecycle"][NODE]["label"] == "active"

        param_files = [
            p for p in applied["parameter_files"]
            if p["runtime_path"] == binding["params_file"]
        ]

        assert len(param_files) == 1
        param_file = param_files[0]

        effective_path = src / "runtime" / param_file["copy"]

        assert sha256(effective_path) == param_file["sha256"]

        original = yaml.safe_load(observed_path.read_text())
        effective = yaml.safe_load(effective_path.read_text())
        dump = yaml.safe_load(dump_path.read_text())

        assert original["velocity_smoother"][
            "ros__parameters"
        ]["max_velocity"] == expected

        assert effective["velocity_smoother"][
            "ros__parameters"
        ]["max_velocity"] == expected

        assert dump[NODE]["ros__parameters"][
            "max_velocity"
        ] == expected

        consumer_map = {
            "schema_version": "1.0",
            "mappings": [
                {
                    "path": target,
                    "consumer_package": PACKAGE,
                    "consumer_node": NODE,
                    "relationship": "configuration_consumed_by_node",
                    "confidence": 1.0,
                    "evidence": rel(applied_path),
                }
            ],
        }

        evidence_paths = [
            stage4_path,
            applied_path,
            observed_path,
            binding_path,
            effective_path,
            dump_path,
            src / "runtime/live_processes.json",
            src / "raw/launch_command.json",
            src / "raw/mutation.diff",
        ]

        evidence = {
            "scenario": scenario,
            "run": run,
            "evaluation_scope": "ARTIFACT_LEVEL",
            "mapping_origin": "EVALUATOR_SUPPLIED",
            "finding_path": target,
            "runtime_parameter_path": binding["params_file"],
            "consumer_node": NODE,
            "consumer_package": PACKAGE,
            "expected_max_velocity": expected,
            "exact_runtime_path_match": (
                target == binding["params_file"]
            ),
            "evidence_files": [
                {
                    "path": rel(path),
                    "sha256": sha256(path),
                }
                for path in evidence_paths
            ],
            "limitations": [
                "The original configuration is passed to ROS launch.",
                "The node receives a generated parameter file.",
                "Original and effective parameter values agree.",
                "Direct original-file access by the node was not observed.",
                "Consumer mapping is supplied, not automatically discovered.",
                "E2 comment text is not a functional control region.",
            ],
            "status": "PASS",
        }

        plans.append((dst, consumer_map, evidence))

empty_map = {
    "schema_version": "1.0",
    "mappings": [],
}

outputs = [
    BASE / "inputs/empty_consumer_map.json",
    BASE / "inputs/empty_region_map.json",
    BASE / "docs/consumer_map_summary.json",
]

for dst, _, _ in plans:
    outputs.extend([
        dst / "artifact_consumer_map.json",
        dst / "consumer_map_evidence.json",
    ])

for path in outputs:
    if path.exists():
        raise SystemExit(f"Output already exists: {path}")

save(BASE / "inputs/empty_consumer_map.json", empty_map)
save(BASE / "inputs/empty_region_map.json", empty_map)

results = []

for dst, consumer_map, evidence in plans:
    map_path = dst / "artifact_consumer_map.json"

    save(map_path, consumer_map)

    evidence["consumer_map"] = rel(map_path)
    evidence["consumer_map_sha256"] = sha256(map_path)

    save(dst / "consumer_map_evidence.json", evidence)

    results.append(evidence)

    print(
        f'{evidence["scenario"]}/{evidence["run"]}: PASS'
        f' | exact runtime path match='
        f'{evidence["exact_runtime_path_match"]}'
    )

verify_gt()

summary = {
    "status": "PASS",
    "runs": len(results),
    "passed_runs": len(results),
    "consumer_maps": len(results),
    "scope": "ARTIFACT_LEVEL",
    "region_mapping_enabled": False,
    "observed_artifact_bindings_added": False,
    "stage4_modified": False,
    "gt_modified": False,
    "details": results,
}

save(BASE / "docs/consumer_map_summary.json", summary)

print("\n===== SUMMARY =====")
print(json.dumps(
    {k: v for k, v in summary.items() if k != "details"},
    indent=2,
))
