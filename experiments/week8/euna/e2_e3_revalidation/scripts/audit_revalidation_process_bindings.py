import csv
import copy
import json
import hashlib
import re
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[3]
RESULTS = BASE / "results/model_comparison_v2"

NODE = "/velocity_smoother"
PACKAGE = "nav2_velocity_smoother"
EXE = "/opt/ros/humble/lib/nav2_velocity_smoother/velocity_smoother"

def load(path):
    return json.loads(path.read_text())

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def verify():
    subprocess.run(
        ["sha256sum", "-c", "input_freeze_manifest_v2.sha256"],
        cwd=BASE / "docs",
        check=True,
    )
    subprocess.run(
        [
            sys.executable,
            str(BASE / "scripts/verify_revalidation_input_freeze_v2.py"),
        ],
        check=True,
    )

verify()

manifest = load(BASE / "docs/input_freeze_manifest_v2.json")
gt_manifest = load(BASE / "docs/gt_freeze_manifest.json")

gt_files = {
    entry["path"]: entry["sha256"]
    for entry in gt_manifest["files"]
}

assert len(gt_files) == len(gt_manifest["files"])
assert len(gt_files) == 1789

with (RESULTS / "revalidation_locator_audit.csv").open() as f:
    pending = [
        r for r in csv.DictReader(f)
        if r["original_graph_status"] == "PROCESS_AUDIT_REQUIRED"
    ]

assert len(pending) == 6
assert len({
    (r["scenario"], r["run"]) for r in pending
}) == 6

records = []

for row in pending:
    scenario = row["scenario"]
    run = row["run"]

    inputs = BASE / "inputs" / scenario / run
    source = BASE / "source" / scenario / run
    output = RESULTS / "R4" / scenario / run / "B3"

    evidence_path = inputs / "package_binding_evidence.json"
    bound_path = inputs / "runtime_graph_bound.json"
    filtered_path = inputs / "runtime_graph_filtered.json"
    process_path = source / "runtime/live_processes.json"

    evidence = load(evidence_path)
    bound = load(bound_path)
    filtered = load(filtered_path)
    processes = load(process_path)
    graph = load(output / "graph.json")
    execution = load(output / "execution.json")

    checks = {}

    def check(name, condition):
        checks[name] = bool(condition)

    check("correct_condition", row["condition"] == "R4")
    check("correct_scenario", evidence["scenario"] == scenario)
    check("correct_run", evidence["run"] == run)

    check(
        "execution_graph_hash",
        sha(output / "graph.json") == execution["graph_sha256"]
    )

    check(
        "execution_model_commit",
        execution["model_commit"] == manifest["models"]["B3"]["commit"]
    )

    check(
        "execution_manifest_hash",
        execution["input_manifest_sha256"]
        == sha(BASE / "docs/input_freeze_manifest_v2.json")
    )

    for path in (
        evidence_path,
        bound_path,
        filtered_path,
        process_path,
    ):
        relative = path.relative_to(ROOT).as_posix()

        expected = manifest["files"].get(relative)

        if expected is None:
            expected = gt_files.get(relative)

        check(
            "frozen_hash_" + path.name,
            expected is not None and sha(path) == expected
        )

    check(
        "process_source_path",
        (ROOT / evidence["process_artifact"]).resolve()
        == process_path.resolve()
    )

    check(
        "process_source_hash",
        sha(process_path) == evidence["process_artifact_sha256"]
    )

    check(
        "filtered_graph_hash",
        sha(filtered_path) == evidence["filtered_graph_sha256"]
    )

    check(
        "derived_graph_hash",
        sha(bound_path) == evidence["derived_graph_sha256"]
    )

    process_index = int(
        re.fullmatch(
            r"\$\[(\d+)\]",
            evidence["process_locator"]
        ).group(1)
    )

    node_index = int(
        re.fullmatch(
            r"\$\.nodes\[(\d+)\]",
            evidence["node_locator"]
        ).group(1)
    )

    process = processes[process_index]
    node = bound["nodes"][node_index]
    binding = node["package_binding"]
    argv = process["argv"]

    check(
        "unique_executable",
        sum(p.get("executable") == EXE for p in processes) == 1
    )

    check(
        "pid_match",
        process["pid"] == evidence["pid"]
        and isinstance(process["pid"], int)
        and process["pid"] > 0
    )

    check(
        "executable_match",
        process["executable"] == evidence["executable"] == EXE
    )

    check("argv_executable", argv[0] == EXE)

    remaps = [
        argv[i + 1]
        for i, arg in enumerate(argv[:-1])
        if arg == "-r"
    ]

    check(
        "explicit_node_name",
        "__node:=velocity_smoother" in remaps
    )

    check(
        "input_remapping",
        "cmd_vel:=cmd_vel_nav" in remaps
    )

    check(
        "output_remapping",
        "cmd_vel_smoothed:=cmd_vel" in remaps
    )

    check(
        "params_file_match",
        argv[argv.index("--params-file") + 1]
        == evidence["params_file"]
    )

    check(
        "recorded_binary_hash",
        process["sha256"] == evidence["recorded_executable_sha256"]
        and re.fullmatch(r"[0-9a-f]{64}", process["sha256"])
        is not None
    )

    check(
        "node_identity",
        node["node"] == evidence["node"] == NODE
    )

    check(
        "package_identity",
        node["package"] == evidence["package"] == PACKAGE
    )

    check(
        "unique_node",
        sum(n["node"] == NODE for n in bound["nodes"]) == 1
    )

    check(
        "binding_content",
        binding == {
            "observed": True,
            "package": PACKAGE,
            "node": NODE,
            "executable": EXE,
        }
    )

    check(
        "runtime_publisher",
        "/cmd_vel" in node["publishers"]
    )

    check(
        "runtime_subscriber",
        "/cmd_vel_nav" in node["subscribers"]
    )

    restored = copy.deepcopy(bound)
    del restored["nodes"][node_index]["package_binding"]

    check("only_binding_added", restored == filtered)

    check(
        "coverage_preserved",
        bound["capture"]["coverage"]
        == filtered["capture"]["coverage"]
        == "partial"
    )

    check(
        "binding_locator",
        row["locator"]
        == evidence["binding_locator"]
        == f"$.nodes[{node_index}].package_binding"
    )

    check(
        "binding_artifact",
        Path(row["artifact"]).resolve() == bound_path.resolve()
    )

    matches = [
        edge for edge in graph["edges"]
        if edge["src"] == row["src"]
        and edge["dst"] == row["dst"]
        and edge["kind"] == row["kind"]
    ]

    check("unique_graph_edge", len(matches) == 1)

    edge = matches[0]

    check(
        "edge_identity",
        edge["src"] == "pkg:" + PACKAGE
        and edge["dst"] == "node:" + NODE
        and edge["kind"] == "package_runs_node"
    )

    check(
        "edge_verification",
        edge["verification_status"] == "CONFIRMED"
    )

    check(
        "edge_observation",
        edge["observation_status"] == "RUNTIME_ONLY"
    )

    matching_evidence = [
        ev for ev in edge["evidence"]
        if ev["evidence_id"] == row["evidence_id"]
    ]

    check("unique_edge_evidence", len(matching_evidence) == 1)

    ev = matching_evidence[0]

    check(
        "evidence_reference",
        ev["artifact"] == row["artifact"]
        and ev["locator"] == row["locator"]
    )

    check(
        "evidence_status",
        ev["type"] == "RUNTIME_ROS_GRAPH"
        and ev["validation"] == "VERIFIED"
        and ev["observed"] is True
    )

    errors = [
        name for name, passed in checks.items()
        if not passed
    ]

    record = {
        "scenario": scenario,
        "run": run,
        "pid": process["pid"],
        "node": NODE,
        "package": PACKAGE,
        "process_artifact": evidence["process_artifact"],
        "process_locator": evidence["process_locator"],
        "binding_locator": row["locator"],
        "checks": len(checks),
        "passed_checks": sum(checks.values()),
        "checks_detail": checks,
        "errors": errors,
        "status": "PASS" if not errors else "FAIL",
    }

    records.append(record)

    print(
        scenario, run,
        record["status"],
        f'{record["passed_checks"]}/{record["checks"]}',
        errors
    )

summary = {
    "binding_cases": len(records),
    "passed_cases": sum(r["status"] == "PASS" for r in records),
    "total_checks": sum(r["checks"] for r in records),
    "passed_checks": sum(r["passed_checks"] for r in records),
    "remaining_process_audits": sum(
        r["status"] != "PASS" for r in records
    ),
    "binary_hash_freshly_verified": False,
    "dds_endpoint_pid_identity_verified": False,
    "artifact_direct_access_verified": False,
    "status": (
        "PASS"
        if all(r["status"] == "PASS" for r in records)
        else "FAIL"
    ),
    "details": records,
}

verify()

with (RESULTS / "revalidation_process_binding_audit.json").open("x") as f:
    json.dump(summary, f, indent=2)
    f.write("\n")

csv_rows = [
    {
        **{
            k: v for k, v in r.items()
            if k not in ("checks_detail", "errors")
        },
        "errors": ";".join(r["errors"]),
    }
    for r in records
]

with (RESULTS / "revalidation_process_binding_audit.csv").open(
    "x", newline=""
) as f:
    writer = csv.DictWriter(f, fieldnames=list(csv_rows[0]))
    writer.writeheader()
    writer.writerows(csv_rows)

print("\n===== PROCESS BINDING AUDIT =====")
print(json.dumps(
    {k: v for k, v in summary.items() if k != "details"},
    indent=2
))

sys.exit(0 if summary["status"] == "PASS" else 1)
