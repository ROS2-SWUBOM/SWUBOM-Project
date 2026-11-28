import json
import hashlib
import copy
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[3]
SOURCE = BASE / "source"
INPUTS = BASE / "inputs"
DOCS = BASE / "docs"

PROBE = "/official_nav2_capture_probe"

RELATION_FIELDS = (
    "subscribers",
    "publishers",
    "services",
    "service_clients",
    "action_servers",
    "action_clients",
)

def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def load(path):
    return json.loads(path.read_text())

def rel(path):
    return str(path.relative_to(ROOT))

def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("x") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")

def relation_count(nodes):
    return sum(
        len(node.get(field, []))
        for node in nodes
        for field in RELATION_FIELDS
    )

# Verify frozen GT before preprocessing.
subprocess.run(
    [
        sys.executable,
        str(BASE / "scripts/verify_revalidation_gt_freeze.py"),
    ],
    cwd=ROOT,
    check=True,
)

results = []
plans = []

for scenario in ("E2", "E3"):
    for i in range(1, 4):
        run = f"run_{i:02d}"

        source_path = (
            SOURCE / scenario / run /
            "runtime/runtime_graph.json"
        )

        output_path = (
            INPUTS / scenario / run /
            "runtime_graph_filtered.json"
        )

        locator_path = (
            INPUTS / scenario / run /
            "runtime_graph_locator_map.json"
        )

        original_hash = sha256(source_path)
        original = load(source_path)
        nodes = original["nodes"]

        assert original["source"] == "week5_live_ros_graph"
        assert original["capture"]["coverage"] == "partial"
        assert original["capture"]["phase"] == "driving"
        assert len(nodes) == 27

        names = [node["node"] for node in nodes]
        assert len(set(names)) == len(names)
        assert names.count(PROBE) == 1

        filtered = copy.deepcopy(original)
        filtered["nodes"] = []

        locator_map = []
        removed_nodes = []

        for old_index, node in enumerate(nodes):

            if node["node"] == PROBE:
                removed_nodes.append({
                    "node": node["node"],
                    "original_locator": f"$.nodes[{old_index}]",
                    "reason": "Experiment instrumentation",
                    "removed_relations": {
                        field: node.get(field, [])
                        for field in RELATION_FIELDS
                    },
                })
                continue

            new_index = len(filtered["nodes"])
            filtered["nodes"].append(copy.deepcopy(node))

            locator_map.append({
                "node": node["node"],
                "original_locator": f"$.nodes[{old_index}]",
                "derived_locator": f"$.nodes[{new_index}]",
            })

        assert len(filtered["nodes"]) == 26
        assert len(removed_nodes) == 1

        # Verify that every retained node is unchanged.
        assert filtered["nodes"] == [
            node for node in nodes
            if node["node"] != PROBE
        ]

        # Verify that all top-level metadata is unchanged.
        assert {
            k: v for k, v in original.items()
            if k != "nodes"
        } == {
            k: v for k, v in filtered.items()
            if k != "nodes"
        }

        by_name = {
            node["node"]: node
            for node in filtered["nodes"]
        }

        assert PROBE not in by_name

        controller = by_name["/controller_server"]
        smoother = by_name["/velocity_smoother"]
        diff_drive = by_name["/turtlebot3_diff_drive"]

        assert "/cmd_vel_nav" in controller["publishers"]
        assert "/cmd_vel_nav" in smoother["subscribers"]
        assert "/cmd_vel" in smoother["publishers"]
        assert "/cmd_vel" in diff_drive["subscribers"]

        before = relation_count(nodes)
        after = relation_count(filtered["nodes"])

        removed_count = sum(
            len(values)
            for values in removed_nodes[0]["removed_relations"].values()
        )

        assert before - after == removed_count

        plans.append({
            "scenario": scenario,
            "run": run,
            "source_path": source_path,
            "source_sha256": original_hash,
            "output_path": output_path,
            "locator_path": locator_path,
            "filtered": filtered,
            "locator_map": locator_map,
            "removed_nodes": removed_nodes,
            "relations_before": before,
            "relations_after": after,
            "removed_relations": removed_count,
        })

summary_path = DOCS / "runtime_preprocessing.json"

# Refuse to overwrite any previous outputs.
for path in [summary_path] + [
    p
    for plan in plans
    for p in (plan["output_path"], plan["locator_path"])
]:
    if path.exists():
        raise SystemExit(f"Output already exists: {path}")

for plan in plans:
    source_path = plan["source_path"]
    output_path = plan["output_path"]
    locator_path = plan["locator_path"]

    save(output_path, plan["filtered"])

    save(locator_path, {
        "source_path": rel(source_path),
        "source_sha256": plan["source_sha256"],
        "derived_path": rel(output_path),
        "derived_sha256": sha256(output_path),
        "node_locator_map": plan["locator_map"],
        "removed_nodes": plan["removed_nodes"],
        "locator_rule": (
            "Replace derived node index with original node index; "
            "all retained node fields and list indices are unchanged."
        ),
    })

    assert sha256(source_path) == plan["source_sha256"]

    result = {
        "scenario": plan["scenario"],
        "run": plan["run"],
        "source_path": rel(source_path),
        "source_sha256": plan["source_sha256"],
        "derived_path": rel(output_path),
        "derived_sha256": sha256(output_path),
        "locator_map_path": rel(locator_path),
        "locator_map_sha256": sha256(locator_path),
        "nodes_before": 27,
        "nodes_after": 26,
        "removed_nodes": 1,
        "relations_before": plan["relations_before"],
        "relations_after": plan["relations_after"],
        "removed_relations": plan["removed_relations"],
        "source_preserved": True,
        "metadata_preserved": True,
        "retained_nodes_unchanged": True,
        "control_relations_preserved": True,
        "coverage": "partial",
        "status": "PASS",
    }

    results.append(result)

    print(
        f'{result["scenario"]}/{result["run"]}: PASS'
        f' | nodes=27->26'
        f' | relations={result["relations_before"]}'
        f'->{result["relations_after"]}'
        f' | removed={result["removed_relations"]}'
    )

# Verify frozen evidence again after preprocessing.
subprocess.run(
    [
        sys.executable,
        str(BASE / "scripts/verify_revalidation_gt_freeze.py"),
    ],
    cwd=ROOT,
    check=True,
)

summary = {
    "status": "PASS",
    "runs": len(results),
    "passed_runs": len(results),
    "nodes_before": sum(r["nodes_before"] for r in results),
    "nodes_after": sum(r["nodes_after"] for r in results),
    "removed_nodes": sum(r["removed_nodes"] for r in results),
    "removed_relations": sum(r["removed_relations"] for r in results),
    "source_normalization": False,
    "package_binding_added": False,
    "remappings_modified": False,
    "coverage_modified": False,
    "original_sources_preserved": True,
    "details": results,
}

save(summary_path, summary)

print("\n===== SUMMARY =====")
print(json.dumps(
    {k: v for k, v in summary.items() if k != "details"},
    indent=2,
))
print("Saved:", summary_path)
