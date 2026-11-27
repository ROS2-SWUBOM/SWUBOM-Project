import csv
import json
from pathlib import Path
from collections import Counter

BASE = Path(__file__).resolve().parents[1]
RESULTS = BASE / "results/model_comparison_v2"

def load(path):
    return json.loads(path.read_text())

def edge_key(edge):
    return (
        edge["src"],
        edge["dst"],
        edge["kind"],
    )

def legacy_edge(edge):
    return {
        k: v for k, v in edge.items()
        if k not in (
            "evidence",
            "verification_status",
            "observation_status",
        )
    }

def edge_map(graph):
    result = {
        edge_key(e): e for e in graph["edges"]
    }
    assert len(result) == len(graph["edges"])
    return result

def graph(condition, scenario, run, model):
    return load(
        RESULTS / condition /
        scenario / run / model / "graph.json"
    )

def save_csv(name, rows):
    with (RESULTS / name).open("x") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(rows[0])
        )
        writer.writeheader()
        writer.writerows(rows)

comparisons = []
bindings = []
distributions = []
errors = []

for scenario in ("E2", "E3"):
    for i in range(1, 4):
        run = f"run_{i:02d}"

        for condition in ("R0", "R1", "R2", "R3", "R4"):
            b2 = graph(condition, scenario, run, "B2")
            b3 = graph(condition, scenario, run, "B3")

            a = edge_map(b2)
            b = edge_map(b3)

            checks = {
                "nodes_equal": b2["nodes"] == b3["nodes"],
                "edge_keys_equal": set(a) == set(b),
                "legacy_edges_equal": (
                    {k: legacy_edge(v) for k, v in a.items()}
                    ==
                    {k: legacy_edge(v) for k, v in b.items()}
                ),
            }

            row = {
                "scenario": scenario,
                "run": run,
                "condition": condition,
                "b2_nodes": len(b2["nodes"]),
                "b3_nodes": len(b3["nodes"]),
                "b2_edges": len(a),
                "b3_edges": len(b),
                **checks,
                "passed": all(checks.values()),
            }

            comparisons.append(row)

            if not row["passed"]:
                errors.append(row)

            verification = Counter(
                e.get("verification_status")
                for e in b.values()
            )

            observation = Counter(
                e.get("observation_status")
                for e in b.values()
            )

            distributions.append({
                "scenario": scenario,
                "run": run,
                "condition": condition,
                "nodes": len(b3["nodes"]),
                "edges": len(b),
                "confirmed": verification["CONFIRMED"],
                "possible": verification["POSSIBLE"],
                "unresolved": verification["UNRESOLVED"],
                "runtime_only": observation["RUNTIME_ONLY"],
                "static_only": observation["STATIC_ONLY"],
                "not_assessed": observation["NOT_ASSESSED"],
                "both": observation["BOTH"],
                "evidence_records": sum(
                    len(e.get("evidence") or [])
                    for e in b.values()
                ),
                "missing_evidence_edges": sum(
                    not e.get("evidence")
                    for e in b.values()
                ),
            })

        r3 = graph("R3", scenario, run, "B3")
        r4 = graph("R4", scenario, run, "B3")

        a = edge_map(r3)
        b = edge_map(r4)

        target = (
            "pkg:nav2_velocity_smoother",
            "node:/velocity_smoother",
            "package_runs_node",
        )

        assert target in a and target in b

        changed = [
            key for key in set(a) & set(b)
            if (
                a[key]["verification_status"]
                != b[key]["verification_status"]
                or a[key]["observation_status"]
                != b[key]["observation_status"]
            )
        ]

        before = a[target]
        after = b[target]

        checks = {
            "edge_keys_preserved": set(a) == set(b),
            "legacy_edges_preserved": (
                {k: legacy_edge(v) for k, v in a.items()}
                ==
                {k: legacy_edge(v) for k, v in b.items()}
            ),
            "only_target_status_changed": changed == [target],
            "verification_upgraded": (
                before["verification_status"] == "POSSIBLE"
                and after["verification_status"] == "CONFIRMED"
            ),
            "observation_upgraded": (
                before["observation_status"] == "NOT_ASSESSED"
                and after["observation_status"] == "RUNTIME_ONLY"
            ),
            "original_evidence_preserved": any(
                e.get("validation") == "UNVERIFIED"
                and e.get("locator", "").endswith(".package")
                for e in after["evidence"]
            ),
            "verified_binding_added": any(
                e.get("validation") == "VERIFIED"
                and e.get("observed") is True
                and e.get("locator", "").endswith(
                    ".package_binding"
                )
                for e in after["evidence"]
            ),
            "one_evidence_record_added": (
                len(after["evidence"])
                == len(before["evidence"]) + 1
            ),
        }

        row = {
            "scenario": scenario,
            "run": run,
            "changed_status_edges": len(changed),
            **checks,
            "passed": all(checks.values()),
        }

        bindings.append(row)

        if not row["passed"]:
            errors.append(row)

        print(
            scenario, run,
            "BINDING:",
            "PASS" if row["passed"] else "FAIL"
        )

assert len(comparisons) == 30
assert len(bindings) == 6
assert len(distributions) == 30

save_csv("graph_structure_audit.csv", comparisons)
save_csv("package_binding_upgrade_audit.csv", bindings)
save_csv("graph_evidence_distribution.csv", distributions)

summary = {
    "graph_pairs": len(comparisons),
    "matched_graph_pairs": sum(
        r["passed"] for r in comparisons
    ),
    "binding_cases": len(bindings),
    "passed_binding_cases": sum(
        r["passed"] for r in bindings
    ),
    "b3_graphs": len(distributions),
    "b3_edges": sum(r["edges"] for r in distributions),
    "evidence_records": sum(
        r["evidence_records"] for r in distributions
    ),
    "missing_evidence_edges": sum(
        r["missing_evidence_edges"] for r in distributions
    ),
    "errors": errors,
    "status": "PASS" if not errors else "FAIL",
}

with (RESULTS / "graph_audit_summary.json").open("x") as f:
    json.dump(summary, f, indent=2)
    f.write("\n")

print("\n===== GRAPH AUDIT =====")
print(json.dumps(summary, indent=2))

for condition in ("R0", "R1", "R2", "R3", "R4"):
    rows = [
        r for r in distributions
        if r["condition"] == condition
    ]

    print("\n", condition)

    for field in (
        "edges", "confirmed", "possible", "unresolved",
        "runtime_only", "static_only", "not_assessed",
        "both", "evidence_records", "missing_evidence_edges"
    ):
        print(field, ":", sum(r[field] for r in rows))

raise SystemExit(0 if not errors else 1)
