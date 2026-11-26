import csv
import json
import re
from pathlib import Path
from collections import Counter

ROOT = Path("experiments/week8/euna")
BASE = ROOT / "results/model_comparison"

PILOTS = [
    ("pilot_e7_after_fix", "week7", "E7", "run_01"),
    ("pilot_e2_after_fix", "week5", "E2", "run_01"),
    ("pilot_e5_after_fix", "week5", "E5", "run_02"),
]

cache = {}
rows = []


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


for batch, dataset, scenario, run in PILOTS:
    graph_path = (
        BASE / batch / "B3" / dataset
        / scenario / run / "graph.json"
    )

    graph = json.loads(graph_path.read_text())

    manifest = json.loads(
        (ROOT / "inputs" /
         f"{dataset}_input_manifest_after_fix.json")
        .read_text()
    )

    entry = next(
        r for r in manifest["runs"]
        if r["scenario"] == scenario
        and r["run"] == run
    )

    aliases = {
        "stage2_metadata": "stage2",
        "stage4_findings": "stage4",
        "runtime_graph": "runtime_graph",
        "artifact_consumer_map": "artifact_consumer_map",
        "artifact_region_map": "artifact_region_map",
    }

    counts = Counter()

    for edge in graph["edges"]:
        for ev in edge.get("evidence", []):
            artifact = ev.get("artifact") or ""
            locator = ev.get("locator") or ""

            path = Path(artifact)

            if artifact in aliases:
                desc = entry.get(aliases[artifact])

                if isinstance(desc, dict):
                    path = Path(desc["path"])

            status = "RESOLVED"
            detail = ""
            value = ""

            try:
                if not artifact or not locator:
                    raise ValueError("Missing reference")

                if not path.is_file():
                    status = "SOURCE_NOT_FOUND"
                    detail = str(path)

                elif path.suffix.lower() != ".json":
                    status = "UNSUPPORTED_SOURCE"
                    detail = str(path)

                else:
                    key = str(path.resolve())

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
                "resolved_value": value,
                "detail": detail,
            })

    print(f"\n=== {scenario}/{run} ===")
    print("Records:", sum(counts.values()))
    print(dict(counts))

output = ROOT / "results/pilot_locator_audit.csv"

with output.open("w", newline="") as f:
    writer = csv.DictWriter(
        f, fieldnames=list(rows[0])
    )
    writer.writeheader()
    writer.writerows(rows)

total = Counter(
    r["locator_status"] for r in rows
)

print("\n=== TOTAL ===")
print("Evidence records:", len(rows))
print(dict(total))

print(
    "Locator resolution rate:",
    round(total["RESOLVED"] / len(rows) * 100, 2)
)

print("\n=== NON-RESOLVED REFERENCES ===")

for key, count in Counter(
    (r["artifact"], r["locator_status"])
    for r in rows
    if r["locator_status"] != "RESOLVED"
).items():
    print(key, count)

print("\nSaved:", output)
