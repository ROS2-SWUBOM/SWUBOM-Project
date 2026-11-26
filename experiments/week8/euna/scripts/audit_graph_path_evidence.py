import csv
import json
from pathlib import Path
from collections import Counter

ROOT = Path("experiments/week8/euna")
BASE = ROOT / "results/model_comparison"

PILOTS = [
    ("pilot_e7_after_fix", "week7", "E7", "run_01"),
    ("pilot_e2_after_fix", "week5", "E2", "run_01"),
    ("pilot_e5_after_fix", "week5", "E5", "run_02"),
]

FIELDS = [
    "evidence",
    "verification_status",
    "observation_status",
]

rows = []
path_rows = []


def edge_key(edge):
    return (
        edge["src"],
        edge["dst"],
        edge["kind"],
    )


def normalize_evidence(items):
    return sorted(
        json.dumps(x, sort_keys=True, ensure_ascii=False)
        for x in items
    )


for batch, dataset, scenario, run in PILOTS:
    folder = BASE / batch / "B3" / dataset / scenario / run

    graph = json.loads(
        (folder / "graph.json").read_text()
    )

    report = json.loads(
        (folder / "stage5.json").read_text()
    )

    graph_edges = {
        edge_key(e): e for e in graph["edges"]
    }

    assert len(graph_edges) == len(graph["edges"])

    findings = [
        f
        for group in report["packages"].values()
        for f in group
    ]

    findings.extend(
        report.get("unmapped_findings", [])
    )

    print(f"\n=== {scenario}/{run} ===")

    for finding in findings:
        report_id = finding.get("report_id")

        paths = []

        if finding.get("best_path"):
            paths.append(
                ("BEST", finding["best_path"])
            )

        for i, path in enumerate(
            finding.get("alternative_paths") or [], 1
        ):
            paths.append((f"ALT_{i}", path))

        if not paths:
            print(report_id, "NO_PATH")
            continue

        for path_name, path in paths:
            counts = Counter()
            statuses = []

            for edge in path["edges"]:
                key = edge_key(edge)
                original = graph_edges.get(key)
                differences = []

                if original is None:
                    differences.append("EDGE_NOT_FOUND")
                else:
                    for field in FIELDS:
                        if field not in edge or field not in original:
                            differences.append(field + "_MISSING")
                            continue

                        a = edge[field]
                        b = original[field]

                        if field == "evidence":
                            a = normalize_evidence(a)
                            b = normalize_evidence(b)

                        if a != b:
                            differences.append(field)

                status = (
                    "MATCH" if not differences
                    else "MISMATCH"
                )

                counts[status] += 1
                statuses.append(
                    edge.get("verification_status")
                )

                rows.append({
                    "dataset": dataset,
                    "scenario": scenario,
                    "run": run,
                    "report_id": report_id,
                    "path": path_name,
                    "src": key[0],
                    "dst": key[1],
                    "kind": key[2],
                    "status": status,
                    "differences": ";".join(differences),
                })

            if not statuses:
                expected = None
            elif any(
                s not in {"CONFIRMED", "POSSIBLE", "UNRESOLVED"}
                for s in statuses
            ):
                expected = "NOT_ASSESSED"
            elif "UNRESOLVED" in statuses:
                expected = "UNRESOLVED"
            elif "POSSIBLE" in statuses:
                expected = "POSSIBLE"
            else:
                expected = "CONFIRMED"

            actual = path.get("evidence_status")

            path_rows.append({
                "dataset": dataset,
                "scenario": scenario,
                "run": run,
                "report_id": report_id,
                "path": path_name,
                "edge_count": len(path["edges"]),
                "expected_status": expected,
                "actual_status": actual,
                "status_match": expected == actual,
            })

            print(
                report_id, path_name,
                dict(counts),
                "expected:", expected,
                "actual:", actual
            )


def save(name, records):
    if not records:
        return

    output = ROOT / "results" / name

    with output.open("w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(records[0])
        )
        writer.writeheader()
        writer.writerows(records)

    print("Saved:", output)


print("\n=== TOTAL ===")
print("Path edge records:", len(rows))
print(Counter(r["status"] for r in rows))
print("Paths:", len(path_rows))
print(Counter(r["status_match"] for r in path_rows))

save("pilot_graph_path_evidence_audit.csv", rows)
save("pilot_path_status_audit.csv", path_rows)
