from pathlib import Path
from collections import Counter
import argparse
import json
import csv

ROOT = Path(__file__).resolve().parents[1]

parser = argparse.ArgumentParser()
parser.add_argument("--batch-id", required=True)
args = parser.parse_args()

BASE = ROOT / "results/model_comparison" / args.batch_id

def load(p):
    return json.loads(p.read_text())

def read_csv(p):
    with p.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def save_csv(p, rows):
    if not rows:
        return
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

NEW_FIELDS = {
    "evidence",
    "evidence_status",
    "verification_status",
    "observation_status",
}

def legacy(obj):
    if isinstance(obj, dict):
        return {
            k: legacy(v)
            for k, v in obj.items()
            if k not in NEW_FIELDS
        }
    if isinstance(obj, list):
        return [legacy(v) for v in obj]
    return obj

def canonical(obj):
    return json.dumps(obj, sort_keys=True)

def findings(report):
    rows = [
        r
        for group in report["packages"].values()
        for r in group
    ]
    rows.extend(report.get("unmapped_findings", []))

    result = {r["report_id"]: r for r in rows}
    assert len(result) == len(rows)
    return result

gt = {
    (
        r["dataset"],
        r["scenario"],
        r["run"],
        r["report_id"],
    ): r
    for r in read_csv(
        ROOT / "ground_truth/reviewed_finding_gt.csv"
    )
}

execution = read_csv(BASE / "execution_summary.csv")

assert all(r["status"] == "PASS" for r in execution)

jobs = {
    (r["dataset"], r["scenario"], r["run"])
    for r in execution
}

assert len(execution) == 2 * len(jobs)

graph_rows = []
finding_rows = []
missing_rows = []

for dataset, scenario, run in sorted(jobs):

    p2 = BASE / "B2" / dataset / scenario / run
    p3 = BASE / "B3" / dataset / scenario / run

    g2 = load(p2 / "graph.json")
    g3 = load(p3 / "graph.json")

    s2 = load(p2 / "stage5.json")
    s3 = load(p3 / "stage5.json")

    assert s2["input_provenance"] == s3["input_provenance"]

    edges = g3["edges"]

    with_evidence = sum(
        bool(e.get("evidence")) for e in edges
    )

    graph_rows.append({
        "dataset": dataset,
        "scenario": scenario,
        "run": run,
        "b2_nodes": len(g2["nodes"]),
        "b3_nodes": len(g3["nodes"]),
        "b2_edges": len(g2["edges"]),
        "b3_edges": len(edges),
        "nodes_identical": Counter(
            canonical(n) for n in g2["nodes"]
        ) == Counter(
            canonical(n) for n in g3["nodes"]
        ),
        "legacy_edges_identical": Counter(
            canonical(e) for e in g2["edges"]
        ) == Counter(
            canonical(legacy(e)) for e in edges
        ),
        "edges_with_evidence": with_evidence,
        "edges_without_evidence": len(edges) - with_evidence,
        "evidence_completeness": (
            with_evidence / len(edges) if edges else None
        ),
        "confirmed_edges": sum(
            e.get("verification_status") == "CONFIRMED"
            for e in edges
        ),
        "possible_edges": sum(
            e.get("verification_status") == "POSSIBLE"
            for e in edges
        ),
        "unresolved_edges": sum(
            e.get("verification_status") == "UNRESOLVED"
            for e in edges
        ),
    })

    for e in edges:
        if not e.get("evidence"):
            missing_rows.append({
                "dataset": dataset,
                "scenario": scenario,
                "run": run,
                "src": e["src"],
                "dst": e["dst"],
                "kind": e["kind"],
                "evidence_source": e.get("evidence_source"),
            })

    f2 = findings(s2)
    f3 = findings(s3)

    expected = {
        k[3] for k in gt
        if k[:3] == (dataset, scenario, run)
    }

    assert set(f2) == set(f3) == expected, (
        dataset, scenario, run,
        set(f2), set(f3), expected
    )

    for rid in sorted(expected):

        a, b = f2[rid], f3[rid]
        truth = gt[(dataset, scenario, run, rid)]

        path = b.get("best_path")
        path_edges = path["edges"] if path else []

        finding_rows.append({
            "dataset": dataset,
            "scenario": scenario,
            "run": run,
            "report_id": rid,
            "gt_reachability": truth["gt_reachability"],
            "evaluation_scope": truth["evaluation_scope"],
            "b2_status": a["impact_status"],
            "b3_status": b["impact_status"],
            "b2_score": a["impact_score"],
            "b3_score": b["impact_score"],
            "status_preserved": (
                a["impact_status"] == b["impact_status"]
            ),
            "score_preserved": (
                a["impact_score"] == b["impact_score"]
            ),
            "best_path_preserved": (
                a.get("best_path") == legacy(path)
            ),
            "alternative_paths_preserved": (
                a.get("alternative_paths")
                == legacy(b.get("alternative_paths"))
            ),
            "legacy_result_preserved": a == legacy(b),
            "b3_evidence_status": b.get("evidence_status"),
            "best_path_evidence_status": (
                path.get("evidence_status") if path else None
            ),
            "best_path_edges": len(path_edges),
            "best_path_edges_with_evidence": sum(
                bool(e.get("evidence")) for e in path_edges
            ),
            "best_path_evidence_completeness": (
                sum(bool(e.get("evidence")) for e in path_edges)
                / len(path_edges) if path_edges else None
            ),
        })

save_csv(BASE / "graph_comparison.csv", graph_rows)
save_csv(BASE / "finding_comparison.csv", finding_rows)
save_csv(BASE / "missing_evidence_edges.csv", missing_rows)

total_edges = sum(r["b3_edges"] for r in graph_rows)
evidence_edges = sum(
    r["edges_with_evidence"] for r in graph_rows
)

print("\n=== MODEL COMPARISON ===")
print("Runs:", len(graph_rows))
print("Findings:", len(finding_rows))

for key in ["nodes_identical", "legacy_edges_identical"]:
    print(key, sum(r[key] for r in graph_rows),
          "/", len(graph_rows))

for key in [
    "status_preserved",
    "score_preserved",
    "best_path_preserved",
    "alternative_paths_preserved",
    "legacy_result_preserved",
]:
    print(key, sum(r[key] for r in finding_rows),
          "/", len(finding_rows))

print("\n=== EVIDENCE ===")
print("Total edges:", total_edges)
print("Evidence edges:", evidence_edges)
print("Missing edges:", total_edges - evidence_edges)

print("Evidence completeness:", (
    round(100 * evidence_edges / total_edges, 2)
    if total_edges else "N/A"
))

print("Missing edge types:", dict(Counter(
    r["kind"] for r in missing_rows
)))

print("Finding evidence status:", dict(Counter(
    r["b3_evidence_status"] for r in finding_rows
)))

print("\nSaved comparison tables to:", BASE)
