import argparse
import csv
import json
import re
import hashlib
from pathlib import Path
from collections import Counter

ROOT = Path("experiments/week8/euna")
BASE = ROOT / "results/model_comparison"

parser = argparse.ArgumentParser()
parser.add_argument("--batch-id", required=True)
parser.add_argument(
    "--manifest-suffix",
    default="_after_fix"
)
args = parser.parse_args()

BATCH = BASE / args.batch_id

cache = {}
hash_cache = {}
rows = []
run_rows = []

aliases = {
    "stage2_metadata": "stage2",
    "stage4_findings": "stage4",
    "runtime_graph": "runtime_graph",
    "artifact_consumer_map": "artifact_consumer_map",
    "artifact_region_map": "artifact_region_map",
}


def sha(path):
    key = str(path.resolve())

    if key not in hash_cache:
        hash_cache[key] = hashlib.sha256(
            path.read_bytes()
        ).hexdigest()

    return hash_cache[key]


def resolve_locator(data, locator):
    if locator == "$":
        return data

    if not locator.startswith("$"):
        raise ValueError("Unsupported locator")

    rest = locator[1:]

    while rest:
        match = re.match(
            r"\.([A-Za-z0-9_-]+)|\[(\d+)\]",
            rest
        )

        if not match:
            raise ValueError(
                f"Unsupported locator segment: {rest}"
            )

        if match.group(1) is not None:
            data = data[match.group(1)]
        else:
            data = data[int(match.group(2))]

        rest = rest[match.end():]

    return data


def collect_descriptors(obj):
    if isinstance(obj, dict):
        if "path" in obj and "sha256" in obj:
            yield obj

        for value in obj.values():
            yield from collect_descriptors(value)

    elif isinstance(obj, list):
        for value in obj:
            yield from collect_descriptors(value)


for dataset in ("week5", "week7"):
    manifest = json.loads(
        (ROOT / "inputs" /
         f"{dataset}_input_manifest{args.manifest_suffix}.json")
        .read_text()
    )

    for entry in manifest["runs"]:
        scenario = entry["scenario"]
        run = entry["run"]

        graph_path = (
            BATCH / "B3" / dataset
            / scenario / run / "graph.json"
        )

        graph = json.loads(graph_path.read_text())

        allowed = {
            str(Path(d["path"]).resolve()): d["sha256"]
            for d in collect_descriptors(entry)
        }

        for d in collect_descriptors(
            manifest.get("critical_config", {})
        ):
            allowed[str(Path(d["path"]).resolve())] = d["sha256"]

        counts = Counter()
        missing_edges = 0

        for edge in graph["edges"]:
            evidence = edge.get("evidence", [])

            if not evidence:
                missing_edges += 1

            for ev in evidence:
                artifact = ev.get("artifact") or ""
                locator = ev.get("locator") or ""

                path = Path(artifact)

                if artifact in aliases:
                    desc = entry.get(aliases[artifact])

                    if isinstance(desc, dict):
                        path = Path(desc["path"])

                status = "RESOLVED"
                binding = "NOT_ASSESSED"
                hash_status = "NOT_ASSESSED"
                detail = ""
                value = ""

                try:
                    if not artifact or not locator:
                        raise ValueError("Missing reference")

                    key = str(path.resolve())

                    if key in allowed:
                        binding = "MANIFEST_BOUND"
                    else:
                        binding = "NOT_IN_RUN_MANIFEST"

                    if not path.is_file():
                        status = "SOURCE_NOT_FOUND"
                        detail = str(path)

                    else:
                        if key in allowed:
                            hash_status = (
                                "MATCH"
                                if sha(path) == allowed[key]
                                else "MISMATCH"
                            )

                        if path.suffix.lower() != ".json":
                            status = "UNSUPPORTED_SOURCE"
                            detail = str(path)

                        else:
                            if key not in cache:
                                cache[key] = json.loads(
                                    path.read_text()
                                )

                            result = resolve_locator(
                                cache[key], locator
                            )

                            value = json.dumps(
                                result, ensure_ascii=False
                            )[:500]

                except (KeyError, IndexError, TypeError) as exc:
                    status = "LOCATOR_NOT_FOUND"
                    detail = str(exc)

                except (ValueError, OSError) as exc:
                    status = "NOT_ASSESSED"
                    detail = str(exc)

                counts[status] += 1

                rows.append({
                    "dataset": dataset,
                    "scenario": scenario,
                    "run": run,
                    "src": edge["src"],
                    "dst": edge["dst"],
                    "kind": edge["kind"],
                    "evidence_id": ev.get("evidence_id"),
                    "evidence_type": ev.get("type"),
                    "model_validation": ev.get("validation"),
                    "edge_verification": edge.get(
                        "verification_status"
                    ),
                    "artifact": artifact,
                    "resolved_source": str(path),
                    "locator": locator,
                    "locator_status": status,
                    "manifest_binding": binding,
                    "source_hash_status": hash_status,
                    "resolved_value": value,
                    "detail": detail,
                })

        run_rows.append({
            "dataset": dataset,
            "scenario": scenario,
            "run": run,
            "total_edges": len(graph["edges"]),
            "missing_evidence_edges": missing_edges,
            "evidence_records": sum(counts.values()),
            "resolved_records": counts["RESOLVED"],
            "non_resolved_records": (
                sum(counts.values()) - counts["RESOLVED"]
            ),
        })

        print(
            dataset, scenario, run,
            "records:", sum(counts.values()),
            "missing edges:", missing_edges,
            dict(counts)
        )


def save_csv(path, data):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(data[0])
        )
        writer.writeheader()
        writer.writerows(data)


assert len(run_rows) == 33
assert rows

save_csv(BATCH / "full_locator_audit.csv", rows)
save_csv(BATCH / "full_locator_run_summary.csv", run_rows)

total = Counter(r["locator_status"] for r in rows)

print("\n=== FULL LOCATOR AUDIT ===")
print("Runs:", len(run_rows))
print("Total edges:", sum(
    r["total_edges"] for r in run_rows
))
print("Missing evidence edges:", sum(
    r["missing_evidence_edges"] for r in run_rows
))
print("Evidence records:", len(rows))
print("Locator status:", dict(total))

print("Manifest binding:", dict(Counter(
    r["manifest_binding"] for r in rows
)))

print("Source hash status:", dict(Counter(
    r["source_hash_status"] for r in rows
)))

print("Evidence types:", dict(Counter(
    r["evidence_type"] for r in rows
)))

print("Model validation:", dict(Counter(
    r["model_validation"] for r in rows
)))

print("Locator resolution rate:", round(
    total["RESOLVED"] / len(rows) * 100, 4
))

print("\n=== NON-RESOLVED REFERENCES ===")

for key, count in Counter(
    (r["artifact"], r["locator_status"])
    for r in rows
    if r["locator_status"] != "RESOLVED"
).items():
    print(key, count)

print("\n=== UNBOUND REFERENCES ===")

for key, count in Counter(
    (r["artifact"], r["manifest_binding"])
    for r in rows
    if r["manifest_binding"] != "MANIFEST_BOUND"
).items():
    print(key, count)

print("\n=== HASH MISMATCHES ===")

for r in rows:
    if r["source_hash_status"] == "MISMATCH":
        print(r["resolved_source"])

print("\nSaved:", BATCH / "full_locator_audit.csv")
print("Saved:", BATCH / "full_locator_run_summary.csv")
