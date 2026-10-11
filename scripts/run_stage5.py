from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Stage 5 ROS 2 impact analysis.")
    parser.add_argument("--stage2", type=Path, default=PROJECT_ROOT / "output" / "stage2_metadata.json")
    parser.add_argument("--findings", type=Path, default=PROJECT_ROOT / "output" / "stage4_findings.json")
    parser.add_argument("--runtime-graph", type=Path, default=None)
    parser.add_argument("--critical-config", type=Path, default=PROJECT_ROOT / "config" / "critical_interfaces.yaml")
    parser.add_argument("--mode", choices=("static", "runtime", "hybrid"), default="static")
    parser.add_argument("--max-depth", type=int, default=8)
    parser.add_argument("--top-k", type=int, default=3)
    parser.add_argument("--output", type=Path, default=PROJECT_ROOT / "output" / "stage5_impact.json")
    parser.add_argument("--graph-output", type=Path, default=None)
    args = parser.parse_args(argv)

    from ros2_sbom.impact.input_contract import extract_findings, load_json, load_yaml, validate_all
    from ros2_sbom.impact.static import analyze_static_impact
    from ros2_sbom.resolver.purl import enrich_stage2_purls

    stage2 = load_json(args.stage2)
    enrich_stage2_purls(stage2)

    stage4 = load_json(args.findings)
    critical_cfg = load_yaml(args.critical_config)
    runtime_graph = load_json(args.runtime_graph) if args.runtime_graph else None

    if args.mode == "runtime" and runtime_graph is None:
        raise ValueError("--mode runtime requires --runtime-graph.")

    validation = validate_all(stage2, stage4, critical_cfg, runtime_graph)
    print(validation.report())
    validation.raise_if_failed()

    findings = extract_findings(stage4)
    report = analyze_static_impact(
        stage2,
        findings,
        critical_cfg,
        runtime_graph=runtime_graph if args.mode in {"runtime", "hybrid"} else None,
        top_k=args.top_k,
        max_depth=args.max_depth,
    )

    report.input_provenance = {
        "stage2_sha256": _sha256(args.stage2),
        "stage4_sha256": _sha256(args.findings),
        "critical_config_sha256": _sha256(args.critical_config),
        "runtime_graph_sha256": _sha256(args.runtime_graph) if args.runtime_graph else None,
        "runtime_capture": runtime_graph.get("capture") if isinstance(runtime_graph, dict) else None,
    }

    from scripts.analysis_mode import classify
    from ros2_sbom.models.impact import AnalysisMode

    observed_input = runtime_graph if args.mode in {"runtime", "hybrid"} else None
    mode_check = classify(report.to_dict(), observed_input, _sha256(args.runtime_graph))
    report.analysis_mode_legacy = report.analysis_mode.value
    report.analysis_mode = AnalysisMode(mode_check["recommended_analysis_mode"])
    report.analysis_mode_evidence = classify(
        report.to_dict(), observed_input, _sha256(args.runtime_graph)
    )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report.to_dict(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Generated Stage 5 impact report: {args.output}")

    if args.graph_output:
        from ros2_sbom.impact.vd_graph import VDGraph

        graph = VDGraph(critical_cfg)
        graph.build_from_stage2(stage2)
        graph.add_runtime_graph(runtime_graph if args.mode in {"runtime", "hybrid"} else None)
        graph.add_findings(findings)

        args.graph_output.parent.mkdir(parents=True, exist_ok=True)
        args.graph_output.write_text(
            json.dumps(graph.to_dict(), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(f"Generated Stage 5 graph debug output: {args.graph_output}")

    return 0


def _sha256(path: Path | None) -> str | None:
    if path is None:
        return None

    digest = hashlib.sha256()
    with path.open("rb") as input_file:
        for chunk in iter(lambda: input_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())

