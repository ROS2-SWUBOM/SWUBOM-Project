import json
from pathlib import Path

base = Path("experiments/week7/minseo/llm/inputs")
names = ["E1_run_01.json", "E2_run_01.json",
         "E3_run_01.json", "E5_run_02.json"]

for name in names:
    d = json.loads((base / name).read_text(encoding="utf-8"))
    s = d["supply_chain_risk"]["evidence"]
    g = d["control_impact"]["graph_evidence"]

    print("\n==", name, "==")
    print("MODE:", s.get("analysis_mode"))
    print("COVERAGE:", s.get("coverage"))
    print("GRAPH_SUMMARY:", s.get("graph_summary"))
    print("CLASSIFICATION:", s.get("package_classification"))
    print("MODE_EVIDENCE_KEYS:", list(s.get("analysis_mode_evidence", {}).keys()))
    print("NODES:", len(g.get("nodes", [])))
    print("EDGES:", len(g.get("edges", [])))
    print("EDGE_SAMPLE:", g.get("edges", [])[:1])
