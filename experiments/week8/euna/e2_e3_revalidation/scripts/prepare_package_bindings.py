import copy
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[3]

NODE = "/velocity_smoother"
PACKAGE = "nav2_velocity_smoother"
EXECUTABLE = (
    "/opt/ros/humble/lib/"
    "nav2_velocity_smoother/velocity_smoother"
)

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
            str(
                BASE /
                "scripts/verify_revalidation_gt_freeze.py"
            ),
        ],
        cwd=ROOT,
        check=True,
    )

verify_gt()

plans = []

for scenario in ("E2", "E3"):
    for i in range(1, 4):
        run = f"run_{i:02d}"

        source = BASE / "source" / scenario / run
        inputs = BASE / "inputs" / scenario / run

        graph_path = inputs / "runtime_graph_filtered.json"
        process_path = source / "runtime/live_processes.json"

        output_path = inputs / "runtime_graph_bound.json"
        evidence_path = inputs / "package_binding_evidence.json"

        original = load(graph_path)
        processes = load(process_path)

        assert original["capture"]["coverage"] == "partial"
        assert original["source"] == "week5_live_ros_graph"

        matches = [
            (idx, p)
            for idx, p in enumerate(processes)
            if p.get("executable") == EXECUTABLE
        ]

        assert len(matches) == 1

        process_index, process = matches[0]
        argv = process["argv"]

        assert argv[0] == EXECUTABLE
        assert "__node:=velocity_smoother" in argv
        assert "--params-file" in argv
        assert "cmd_vel:=cmd_vel_nav" in argv
        assert "cmd_vel_smoothed:=cmd_vel" in argv
        assert isinstance(process["pid"], int)
        assert re.fullmatch(
            r"[0-9a-f]{64}",
            process["sha256"],
        )

        param_index = argv.index("--params-file") + 1
        params_file = argv[param_index]

        node_matches = [
            (idx, node)
            for idx, node in enumerate(original["nodes"])
            if node["node"] == NODE
        ]

        assert len(node_matches) == 1

        node_index, node = node_matches[0]

        assert node["package"] == PACKAGE
        assert "/cmd_vel" in node["publishers"]
        assert "/cmd_vel_nav" in node["subscribers"]
        assert "package_binding" not in node

        binding = {
            "observed": True,
            "package": PACKAGE,
            "node": NODE,
            "executable": EXECUTABLE,
        }

        derived = copy.deepcopy(original)

        derived["nodes"][node_index][
            "package_binding"
        ] = binding

        # Verify that only package_binding was added.
        restored = copy.deepcopy(derived)

        del restored["nodes"][node_index]["package_binding"]

        assert restored == original

        evidence = {
            "scenario": scenario,
            "run": run,
            "node": NODE,
            "package": PACKAGE,
            "pid": process["pid"],
            "executable": EXECUTABLE,
            "recorded_executable_sha256": process["sha256"],
            "params_file": params_file,
            "process_artifact": rel(process_path),
            "process_artifact_sha256": sha256(process_path),
            "process_locator": f"$[{process_index}]",
            "node_locator": f"$.nodes[{node_index}]",
            "binding_locator": (
                f"$.nodes[{node_index}].package_binding"
            ),
            "filtered_graph": rel(graph_path),
            "filtered_graph_sha256": sha256(graph_path),
            "binding_basis": (
                "Unique executable match, explicit node-name "
                "argument and same-run ROS CLI node record."
            ),
            "limitations": [
                "Process-to-node association is supported by "
                "executable and explicit node-name arguments.",
                "DDS endpoint-to-PID identity was not "
                "independently established.",
                "Executable hash is a recorded value, "
                "not a fresh binary verification.",
                "No graph coverage upgrade was performed.",
            ],
            "status": "PASS",
        }

        plans.append((
            output_path,
            evidence_path,
            derived,
            evidence,
        ))

summary_path = BASE / "docs/package_binding_summary.json"

for path in [summary_path] + [
    p for plan in plans for p in plan[:2]
]:
    if path.exists():
        raise SystemExit(f"Output already exists: {path}")

results = []

for output_path, evidence_path, derived, evidence in plans:
    save(output_path, derived)

    evidence["derived_graph"] = rel(output_path)
    evidence["derived_graph_sha256"] = sha256(output_path)

    save(evidence_path, evidence)

    results.append(evidence)

    print(
        f'{evidence["scenario"]}/{evidence["run"]}: PASS'
        f' | PID={evidence["pid"]}'
        f' | {evidence["node"]}'
    )

verify_gt()

summary = {
    "runs": len(results),
    "passed_runs": len(results),
    "added_package_bindings": len(results),
    "binding_scope": NODE,
    "coverage_modified": False,
    "remappings_modified": False,
    "original_graph_modified": False,
    "status": "PASS",
    "details": results,
}

save(summary_path, summary)

print("\n===== SUMMARY =====")
print(json.dumps(
    {k: v for k, v in summary.items() if k != "details"},
    indent=2,
))
print("Saved:", summary_path)
