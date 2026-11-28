"""Export week-7 CRG graphs using the project's existing GNN feature converter."""
from __future__ import annotations

from collections import Counter
import csv
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
PROJECT = Path.home() / "Downloads/SWUBOM-Project-feature-week6-seyeon-final (1)/SWUBOM-Project-feature-week6-seyeon-final"
MODULE = PROJECT / "gnn_poc/convert_crg_graph.py"
HANDOFF = next(p for p in (Path.home() / "Downloads").iterdir() if p.is_dir() and p.name.startswith("handoff_") and (p / "재희/crg_inputs/E7").is_dir())
spec = importlib.util.spec_from_file_location("convert_crg_graph", MODULE)
mod = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(mod)

with (ROOT / "independent_structural_gt.csv").open(encoding="utf-8-sig", newline="") as f:
    gt = {(r["condition"], r["run"]): r for r in csv.DictReader(f)}

out = ROOT / "gnn_data"
out.mkdir(exist_ok=True)
index = []
totals = Counter()
for condition in ("E7", "E13A", "E13B1", "E14"):
    for run in ("run_01", "run_02", "run_03"):
        row = gt[(condition, run)]
        label = 0 if row["independent_structural_gt"] == "NO_ACTIVE_CONSUMER_IN_OBSERVED_LAUNCH" else 1
        source = PROJECT / f"experiments/week7/seyeon/runs/{condition}/{run}/integrity/scan_run"
        case = ROOT / "results" / condition / run
        graph_path = case / "graph_for_gnn_raw_stage2.json"
        raw_result_path = case / "stage5_raw_stage2_for_gnn.json"
        cmd = [sys.executable, str(PROJECT / "scripts/run_stage5.py"),
               "--stage2", str(source / "stage2_metadata.json"),
               "--findings", str(source / "stage4_findings.json"),
               "--runtime-graph", str(HANDOFF / "재희/crg_inputs" / condition / run / "runtime_graph.json")]
        # Runtime graph and key-level consumer binding are the same as the
        # baseline comparison; omit the dependency snapshot only for the
        # converter's established 15/16 feature contract.
        cmd += ["--artifact-consumer-map", str(case / "consumer_map.json"),
                "--mode", "hybrid", "--output", str(raw_result_path),
                "--graph-output", str(graph_path)]
        proc = subprocess.run(cmd, cwd=PROJECT, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if proc.returncode:
            raise RuntimeError(f"{condition}/{run}: {proc.stdout}\n{proc.stderr}")
        enriched = json.loads((case / "stage5.json").read_text(encoding="utf-8"))
        raw = json.loads(raw_result_path.read_text(encoding="utf-8"))
        def findings(report):
            return sorted((f["report_id"], f["impact_status"], f["impact_score"])
                          for fs in report["packages"].values() for f in fs)
        if findings(enriched) != findings(raw):
            raise ValueError(f"Dependency-context omission changed Stage 5 result: {condition}/{run}")
        result = mod.convert(graph_path, condition, run, label)
        # Existing converter only marks /cmd_vel as critical. E7 terminates at
        # /cmd_vel_nav, which is also critical in the project's Nav2 profile.
        crit_feature_index = len(mod.NODE_TYPES) + 2
        for i, node_id in enumerate(result["node_ids"]):
            if node_id in {"topic:/cmd_vel", "topic:/cmd_vel_nav"}:
                result["x"][i][crit_feature_index] = 1.0
        result["metadata"]["label_source"] = "independent_structural_gt.csv:independent_structural_gt"
        result["metadata"]["target_definition"] = "finding to active control interface in observed launch; E7 endpoint /cmd_vel_nav, others /cmd_vel"
        result["metadata"]["label_scope"] = row["limitation"]
        result["metadata"]["feature_revision"] = "week7: critical /cmd_vel and /cmd_vel_nav"
        result["metadata"]["evaluation_status"] = "exploratory_export_only; regenerate week5 features and use scenario-grouped splits before evaluation"
        result["metadata"]["stage2_view"] = "original week7 Stage 2 without frozen apt dependency enrichment; Stage 5 status and score checked equal to enriched run"
        path = out / f"{condition}_{run}.json"
        path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        index.append({
            "condition": condition, "run": run, "file": str(path),
            "nodes": len(result["x"]), "edges": len(result["edge_attr"]),
            "targets": len(result["targets"]), "label": label,
            "label_scope": row["limitation"], "model_evaluation_ready": "NO",
        })
        totals["graphs"] += 1
        totals["targets"] += len(result["targets"])
        totals[f"label_{label}"] += len(result["targets"])

with (ROOT / "gnn_export_index.csv").open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(index[0]))
    writer.writeheader()
    writer.writerows(index)
print(dict(totals))
