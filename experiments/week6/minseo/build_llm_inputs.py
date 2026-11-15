import json
from pathlib import Path
from datetime import datetime, timezone

BASE = Path("experiments/week5/_handoff/jaehee/02_full_results")
OUT = Path("experiments/week6/minseo/llm_inputs")

def load_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        return {"_load_error": str(e)}

def find_files():
    results = []
    for exp in ["E1", "E2", "E3", "E4", "E5"]:
        folder = BASE / exp
        if not folder.exists():
            print("폴더 없음:", folder)
            continue

        for run in sorted(folder.iterdir()):
            if not run.is_dir():
                continue

            stage5_path = run / "stage5.json"
            graph_path = run / "graph.json"

            if not stage5_path.exists() and not graph_path.exists():
                continue

            results.append({
                "experiment_id": exp,
                "run_id": run.name,
                "stage5_path": stage5_path,
                "graph_path": graph_path
            })

    return results

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    records = find_files()

    summary = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "purpose": "LLM input evidence preparation",
        "model": "qwen3.5:4b",
        "record_count": 0,
        "records": []
    }

    for item in records:
        stage5 = {}
        graph = {}

        if item["stage5_path"].exists():
            stage5 = load_json(item["stage5_path"])

        if item["graph_path"].exists():
            graph = load_json(item["graph_path"])

        if isinstance(graph, dict):
            nodes = graph.get("nodes", graph.get("node_ids", []))
            edge_index = graph.get("edge_index", [])
            edges = graph.get("edges", edge_index)
            metadata = graph.get("metadata", {})
            node_count = metadata.get("node_count", len(nodes))
            if edge_index and len(edge_index) == 2:
                edge_count = len(edge_index[0])
            else:
                edge_count = metadata.get("edge_count", len(edges))
        else:
            nodes = []
            edges = []
            node_count = 0
            edge_count = 0

        record = {
            "experiment_id": item["experiment_id"],
            "run_id": item["run_id"],
            "supply_chain_risk": {
                "source": "stage5.json",
                "evidence": stage5
            },
            "control_impact": {
                "source": "graph.json",
                "node_count": node_count,
                "edge_count": edge_count,
                "critical_interface": "/cmd_vel",
                "graph_evidence": graph
            },
            "SCTS": {
                "source": "stage5.json",
                "evidence": stage5
            },
            "GNN": {
                "status": "experimental_poc",
                "prediction": None,
                "probability": None,
                "warning": "No validated GNN prediction available"
            },
            "provenance": {
                "stage5_file": str(item["stage5_path"]),
                "graph_file": str(item["graph_path"]),
                "stage5_available": item["stage5_path"].exists(),
                "graph_available": item["graph_path"].exists()
            },
            "unknowns": [
                "Values not explicitly present in source evidence must not be inferred.",
                "Structural reachability does not prove successful runtime attack.",
                "GNN experimental results must not be represented as validated predictions."
            ]
        }

        filename = item["experiment_id"] + "_" + item["run_id"] + ".json"
        output = OUT / filename

        with open(output, "w", encoding="utf-8") as f:
            json.dump(record, f, ensure_ascii=False, indent=2)

        summary["records"].append({
            "experiment_id": item["experiment_id"],
            "run_id": item["run_id"],
            "output": str(output),
            "stage5_available": item["stage5_path"].exists(),
            "graph_available": item["graph_path"].exists(),
            "node_count": node_count,
            "edge_count": edge_count
        })

        print("생성:", output)

    summary["record_count"] = len(summary["records"])

    with open(OUT / "index.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print("\n===== 생성 결과 =====")
    print("전체 입력 파일:", summary["record_count"])
    print("저장 위치:", OUT)

    if not records:
        print("주의: 입력 원본 파일을 찾지 못했습니다.")

if __name__ == "__main__":
    main()
