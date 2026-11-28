import csv
import json
import re
import hashlib
import subprocess
import sys
from pathlib import Path
from collections import Counter

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[3]
RESULTS = BASE / "results/model_comparison_v2"

def load(path):
    return json.loads(path.read_text())

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def resolve(data, locator):
    if not locator.startswith("$"):
        raise ValueError("Unsupported locator")

    rest = locator[1:]

    while rest:
        match = re.match(
            r"\.([A-Za-z0-9_-]+)|\[(\d+)\]",
            rest
        )

        if not match:
            raise ValueError(rest)

        if match.group(1) is not None:
            data = data[match.group(1)]
        else:
            data = data[int(match.group(2))]

        rest = rest[match.end():]

    return data

def verify_freeze():
    subprocess.run(
        [
            sys.executable,
            str(BASE / "scripts/verify_revalidation_input_freeze_v2.py")
        ],
        check=True
    )

verify_freeze()

manifest = load(BASE / "docs/input_freeze_manifest_v2.json")

rules = {
    "node_publishes_topic": ("publishers", False, "topic"),
    "node_subscribes_topic": ("subscribers", False, "topic"),
    "topic_subscribed_by_node": ("subscribers", True, "topic"),
    "node_provides_service": ("services", False, "service"),
    "node_calls_service": ("service_clients", False, "service"),
    "node_provides_action": ("action_servers", False, "action"),
    "node_calls_action": ("action_clients", False, "action"),
}

def interface_name(value):
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return value[0] if value else None
    if isinstance(value, dict):
        return value.get("name")
    return None

records = []
cache = {}
hash_cache = {}

for row in manifest["rows"]:
    scenario = row["scenario"]
    run = row["run"]
    condition = row["condition"]

    graph_path = (
        RESULTS / condition / scenario /
        run / "B3/graph.json"
    )

    graph = load(graph_path)

    allowed = {
        str((ROOT / row[field]).resolve()):
        manifest["files"][row[field]]
        for field in (
            "stage2",
            "stage4",
            "runtime_graph",
            "artifact_consumer_map",
            "artifact_region_map",
            "critical_config",
        )
        if row.get(field)
    }

    input_dir = BASE / "inputs" / scenario / run

    if row["runtime_graph"]:
        locator_map = load(
            input_dir / "runtime_graph_locator_map.json"
        )

        original_path = ROOT / locator_map["source_path"]
        filtered_path = ROOT / locator_map["derived_path"]

        assert sha(original_path) == locator_map["source_sha256"]
        assert sha(filtered_path) == locator_map["derived_sha256"]

        original = load(original_path)
        filtered = load(filtered_path)

        node_map = {
            m["derived_locator"]: m["original_locator"]
            for m in locator_map["node_locator_map"]
        }

        assert len(node_map) == len(filtered["nodes"])

    counts = Counter()

    for edge in graph["edges"]:
        assert edge.get("evidence")

        for ev in edge["evidence"]:
            artifact = ev.get("artifact") or ""
            locator = ev.get("locator") or ""
            path = (ROOT / artifact).resolve()
            key = str(path)

            locator_status = "NOT_ASSESSED"
            binding_status = "NOT_IN_RUN_MANIFEST"
            hash_status = "NOT_ASSESSED"
            semantic_status = "NOT_ASSESSED"
            original_status = "NOT_APPLICABLE"
            detail = ""

            try:
                assert artifact and locator

                if key in allowed:
                    binding_status = "MANIFEST_BOUND"

                assert path.is_file(), "SOURCE_NOT_FOUND"

                if key not in hash_cache:
                    hash_cache[key] = sha(path)

                if key in allowed:
                    hash_status = (
                        "MATCH"
                        if hash_cache[key] == allowed[key]
                        else "MISMATCH"
                    )

                if key not in cache:
                    cache[key] = load(path)

                data = cache[key]
                value = resolve(data, locator)
                locator_status = "RESOLVED"

                kind = edge["kind"]

                if kind in rules:
                    field, reverse, interface_kind = rules[kind]

                    assert ev["type"] == "RUNTIME_ROS_GRAPH"
                    assert key == str(
                        (ROOT / row["runtime_graph"]).resolve()
                    )

                    match = re.fullmatch(
                        r"(\$\.nodes\[(\d+)\])\.([a-z_]+)\[(\d+)\]",
                        locator
                    )

                    assert match, "INVALID_RUNTIME_LOCATOR"

                    prefix = match.group(1)
                    node = resolve(data, prefix)

                    node_id = edge["dst"] if reverse else edge["src"]
                    interface_id = edge["src"] if reverse else edge["dst"]

                    assert node["node"] == node_id.removeprefix("node:")
                    assert match.group(3) == field

                    assert interface_name(value) == (
                        interface_id.removeprefix(
                            interface_kind + ":"
                        )
                    )

                    semantic_status = "MATCH"

                    suffix = locator[len(prefix):]
                    raw_locator = node_map[prefix] + suffix

                    assert resolve(original, raw_locator) == value
                    assert resolve(filtered, locator) == value

                    assert resolve(
                        original, node_map[prefix]
                    )["node"] == node["node"]

                    original_status = "MATCH"

                elif kind in (
                    "finding_affects_file",
                    "file_belongs_to_package",
                ):
                    assert ev["type"] == "STAGE4_FINDING"
                    assert key == str(
                        (ROOT / row["stage4"]).resolve()
                    )

                    match = re.fullmatch(
                        r"(\$\.findings\[\d+\])\.affected_files\[\d+\]",
                        locator
                    )

                    assert match

                    finding = resolve(data, match.group(1))
                    file_id = (
                        edge["dst"]
                        if kind == "finding_affects_file"
                        else edge["src"]
                    )

                    assert file_id.endswith(":" + value)

                    if kind == "finding_affects_file":
                        assert edge["src"] == (
                            "finding:" + finding["report_id"]
                        )

                    semantic_status = "MATCH"

                elif (
                    kind == "package_runs_node"
                    and locator.endswith(".package")
                ):
                    assert ev["validation"] == "UNVERIFIED"

                    prefix = locator.removesuffix(".package")
                    node = resolve(data, prefix)

                    assert edge["src"] == "pkg:" + value
                    assert edge["dst"] == "node:" + node["node"]

                    semantic_status = "MATCH"

                    assert resolve(
                        original, node_map[prefix] + ".package"
                    ) == value

                    original_status = "MATCH"

                elif (
                    kind == "package_runs_node"
                    and locator.endswith(".package_binding")
                ):
                    assert condition == "R4"
                    assert ev["validation"] == "VERIFIED"
                    assert ev["observed"] is True

                    assert value["observed"] is True
                    assert edge["src"] == "pkg:" + value["package"]
                    assert edge["dst"] == "node:" + value["node"]

                    semantic_status = "MATCH"
                    original_status = "PROCESS_AUDIT_REQUIRED"

                elif ev["type"] == "STATIC_LAUNCH_CONFIG":
                    assert ev["validation"] == "UNVERIFIED"
                    assert ev["observed"] is False

                    assert key == str(
                        (ROOT / row["artifact_consumer_map"]).resolve()
                    )

                    assert locator == "$.mappings[0]"

                    if kind == "configuration_consumed_by_node":
                        assert edge["src"].endswith(
                            ":" + value["path"]
                        )

                        assert edge["dst"] in {
                            "node:" + value["consumer_node"],
                            "node:" + value["consumer_package"]
                            + ":" + value["consumer_node"].lstrip("/")
                        }

                    elif kind == "package_runs_node":
                        assert edge["src"] == (
                            "pkg:" + value["consumer_package"]
                        )

                        assert edge["dst"] in {
                            "node:" + value["consumer_node"],
                            "node:" + value["consumer_package"]
                            + ":" + value["consumer_node"].lstrip("/")
                        }

                    else:
                        raise ValueError("Unexpected static relation")

                    semantic_status = "MATCH"

                else:
                    raise ValueError("Unsupported evidence relation")

            except Exception as exc:
                detail = f"{type(exc).__name__}: {exc}"
                semantic_status = "FAIL"

            passed = (
                locator_status == "RESOLVED"
                and binding_status == "MANIFEST_BOUND"
                and hash_status == "MATCH"
                and semantic_status == "MATCH"
            )

            counts["PASS" if passed else "FAIL"] += 1

            records.append({
                "condition": condition,
                "scenario": scenario,
                "run": run,
                "src": edge["src"],
                "dst": edge["dst"],
                "kind": edge["kind"],
                "evidence_id": ev.get("evidence_id"),
                "evidence_type": ev.get("type"),
                "model_validation": ev.get("validation"),
                "artifact": artifact,
                "locator": locator,
                "locator_status": locator_status,
                "manifest_binding": binding_status,
                "source_hash_status": hash_status,
                "semantic_status": semantic_status,
                "original_graph_status": original_status,
                "audit_status": "PASS" if passed else "FAIL",
                "detail": detail,
            })

    print(condition, scenario, run, dict(counts))

assert len(records) == 6324

with (RESULTS / "revalidation_locator_audit.csv").open("x") as f:
    writer = csv.DictWriter(f, fieldnames=list(records[0]))
    writer.writeheader()
    writer.writerows(records)

summary = {
    "evidence_records": len(records),
    "audit_status": dict(Counter(
        r["audit_status"] for r in records
    )),
    "locator_status": dict(Counter(
        r["locator_status"] for r in records
    )),
    "manifest_binding": dict(Counter(
        r["manifest_binding"] for r in records
    )),
    "source_hash_status": dict(Counter(
        r["source_hash_status"] for r in records
    )),
    "semantic_status": dict(Counter(
        r["semantic_status"] for r in records
    )),
    "original_graph_status": dict(Counter(
        r["original_graph_status"] for r in records
    )),
    "model_validation": dict(Counter(
        r["model_validation"] for r in records
    )),
}

failed = [
    r for r in records
    if r["audit_status"] != "PASS"
]

summary["status"] = "PASS" if not failed else "FAIL"

with (RESULTS / "revalidation_locator_summary.json").open("x") as f:
    json.dump(summary, f, indent=2)
    f.write("\n")

verify_freeze()

print("\n===== LOCATOR AUDIT =====")
print(json.dumps(summary, indent=2))

for row in failed[:10]:
    print("FAILED:", row)

raise SystemExit(1 if failed else 0)
