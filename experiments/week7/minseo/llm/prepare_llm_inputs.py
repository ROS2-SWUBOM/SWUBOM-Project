import json
from pathlib import Path
from collections import Counter

BASE = Path(__file__).resolve().parent
IN_DIR = BASE / "inputs"
OUT_DIR = BASE / "prepared"
OUT_DIR.mkdir(parents=True, exist_ok=True)

files = sorted(IN_DIR.glob("E*_run_*.json"))
ok = 0

for f in files:
    d = json.loads(f.read_text(encoding="utf-8"))
    stage5 = d["supply_chain_risk"]["evidence"]
    graph = d["control_impact"]["graph_evidence"]
    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])
    target = d["control_impact"].get("critical_interface", "/cmd_vel")

    node_types = Counter(n.get("kind", "unknown") for n in nodes)
    relevant_edges = [
        e for e in edges
        if target in str(e.get("src", "")) or target in str(e.get("dst", ""))
    ]

    if not relevant_edges:
        relevant_edges = edges[:30]

    prepared = {
        "experiment_id": d["experiment_id"],
            "run_id": d["run_id"],
        "supply_chain_risk": {
            "analysis_mode": stage5.get("analysis_mode"),
            "coverage": stage5.get("coverage"),
            "graph_summary": stage5.get("graph_summary"),
            "package_classification": stage5.get("package_classification"),
            "analysis_mode_evidence": stage5.get("analysis_mode_evidence"),
            "analysis_limitations": stage5.get("analysis_limitations"),
            "unmapped_findings": stage5.get("unmapped_findings"),
            "packages": stage5.get("packages")
        },
        "SCTS": {
            "source": d["SCTS"].get("source"),
            "evidence": stage5,
            "note": "SCTS score is not extracted unless explicitly present in source."
        },
        "control_impact": {
            "critical_interface": target,
            "node_count": len(nodes),
            "edge_count": len(edges),
            "node_types": dict(node_types),
            "relevant_edges": relevant_edges[:60],
            "relevant_edge_count": len(relevant_edges),
            "edge_truncated": len(relevant_edges) > 60
        },
        "GNN": d.get("GNN"),
        "provenance": d.get("provenance"),
        "unknowns": d.get("unknowns", [])
    }

    out = OUT_DIR / (f.stem.replace("_", "") + "_prepared.json")
    out.write_text(json.dumps(prepared, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    ok += 1

print(f"Prepared: {ok}/{len(files)}")
print("Output:", OUT_DIR)
