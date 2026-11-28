from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path, PurePosixPath


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Stage 5 ROS 2 impact analysis.")
    parser.add_argument("--stage2", type=Path, default=PROJECT_ROOT / "output" / "stage2_metadata.json")
    parser.add_argument("--findings", type=Path, default=PROJECT_ROOT / "output" / "stage4_findings.json")
    parser.add_argument("--runtime-graph", type=Path, default=None)
    parser.add_argument("--critical-config", type=Path, default=PROJECT_ROOT / "config" / "critical_interfaces.yaml")
    parser.add_argument(
        "--node-package-map",
        type=Path,
        default=None,
        help="Approved node-to-package JSON map; overrides node_package_map_file in the critical config.",
    )
    parser.add_argument(
        "--effective-remappings",
        type=Path,
        default=None,
        help="Node/direction-specific effective remappings JSON; overrides effective_remappings_file in the critical config.",
    )
    parser.add_argument(
        "--reconciliation-scope",
        type=Path,
        default=None,
        help="Scenario-scope metadata JSON; overrides reconciliation_scope_file in the critical config.",
    )
    parser.add_argument(
        "--artifact-consumer-map",
        type=Path,
        default=None,
        help="Configuration/artifact file to runtime consumer mapping JSON.",
    )
    parser.add_argument(
        "--artifact-region-map",
        type=Path,
        default=None,
        help="Region-level mapping for composite artifacts such as SDF files.",
    )
    parser.add_argument("--mode", choices=("static", "runtime", "hybrid"), default="static")
    parser.add_argument("--max-depth", type=int, default=8)
    parser.add_argument("--top-k", type=int, default=3)
    parser.add_argument("--output", type=Path, default=PROJECT_ROOT / "output" / "stage5_impact.json")
    parser.add_argument("--graph-output", type=Path, default=None)
    args = parser.parse_args(argv)

    from ros2_sbom.impact.input_contract import extract_findings, load_json, load_yaml, validate_all
    from ros2_sbom.impact.static import analyze_static_impact
    from ros2_sbom.impact.vd_graph import RECORDED_IMU_SOURCE
    from ros2_sbom.resolver.purl import enrich_stage2_purls

    stage2 = load_json(args.stage2)
    enrich_stage2_purls(stage2)

    stage4 = load_json(args.findings)
    critical_cfg = load_yaml(args.critical_config)
    node_package_map_path = _resolve_config_input(
        args.node_package_map,
        critical_cfg.get("node_package_map_file"),
        args.critical_config.parent,
    )
    effective_remappings_path = _resolve_config_input(
        args.effective_remappings,
        critical_cfg.get("effective_remappings_file"),
        args.critical_config.parent,
    )
    reconciliation_scope_path = _resolve_config_input(
        args.reconciliation_scope,
        critical_cfg.get("reconciliation_scope_file"),
        args.critical_config.parent,
    )
    artifact_consumer_map_path = _resolve_config_input(
        args.artifact_consumer_map,
        critical_cfg.get("artifact_consumer_map_file"),
        args.critical_config.parent,
    )
    artifact_region_map_path = _resolve_config_input(
        args.artifact_region_map,
        critical_cfg.get("artifact_region_map_file"),
        args.critical_config.parent,
    )
    if node_package_map_path is not None:
        critical_cfg["node_package_map"] = load_json(
            node_package_map_path
        )
    if effective_remappings_path is not None:
        critical_cfg["effective_remappings"] = load_json(
            effective_remappings_path
        )
    if artifact_consumer_map_path is not None:
        critical_cfg["artifact_consumer_map"] = load_json(
            artifact_consumer_map_path
        )
    if artifact_region_map_path is not None:
        critical_cfg["artifact_region_map"] = load_json(
            artifact_region_map_path
        )
    reconciliation_scope = None
    if reconciliation_scope_path is not None:
        reconciliation_scope = load_json(reconciliation_scope_path)
        critical_cfg["reconciliation_scope"] = reconciliation_scope
    runtime_graph = load_json(args.runtime_graph) if args.runtime_graph else None
    evidence_artifacts = {
        "runtime_graph": args.runtime_graph,
        "stage4_findings": args.findings,
        "node_package_map": node_package_map_path,
        "artifact_consumer_map": artifact_consumer_map_path,
        "artifact_region_map": artifact_region_map_path,
    }
    critical_cfg["_evidence_artifacts"] = {
        name: path.as_posix() for name, path in evidence_artifacts.items() if path is not None
    }

    if args.mode == "runtime" and runtime_graph is None:
        raise ValueError("--mode runtime requires --runtime-graph.")

    validation = validate_all(stage2, stage4, critical_cfg, runtime_graph)
    print(validation.report())
    validation.raise_if_failed()

    if (
        args.mode in {"runtime", "hybrid"}
        and args.runtime_graph is not None
        and isinstance(runtime_graph, dict)
        and runtime_graph.get("source") == RECORDED_IMU_SOURCE
    ):
        recorded_imu = _load_recorded_imu_evidence(args.runtime_graph, runtime_graph, PROJECT_ROOT)
        if recorded_imu is not None:
            critical_cfg["_recorded_imu_evidence"] = recorded_imu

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
        "node_package_map_sha256": _sha256(node_package_map_path),
        "effective_remappings_sha256": _sha256(
            effective_remappings_path
        ),
        "reconciliation_scope_sha256": _sha256(
            reconciliation_scope_path
        ),
        "artifact_consumer_map_sha256": _sha256(
            artifact_consumer_map_path
        ),
        "artifact_region_map_sha256": _sha256(
            artifact_region_map_path
        ),
        "runtime_graph_sha256": _sha256(args.runtime_graph) if args.runtime_graph else None,
        "runtime_capture": runtime_graph.get("capture") if isinstance(runtime_graph, dict) else None,
        # Week 7: dependency findings propagate only through their own package
        # unless the critical config sets finding_scoped_dependencies: false.
        "dependency_traversal": (
            "finding_scoped"
            if critical_cfg.get("finding_scoped_dependencies", True)
            else "shared"
        ),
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

    report_data = report.to_dict()
    if reconciliation_scope is not None:
        report_data["reconciliation_scope"] = reconciliation_scope
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report_data, indent=2, ensure_ascii=False) + "\n",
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
        graph_data = graph.to_dict()
        graph_data["input_provenance"] = report.input_provenance
        if reconciliation_scope is not None:
            graph_data["reconciliation_scope"] = reconciliation_scope
        args.graph_output.write_text(
            json.dumps(graph_data, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(f"Generated Stage 5 graph debug output: {args.graph_output}")

    return 0


def _load_recorded_imu_evidence(
    scoped_path: Path, scoped_graph: dict, project_root: Path
):
    from ros2_sbom.impact.vd_graph import RecordedImuEvidence

    run = scoped_path.parent.parent.name
    if (
        scoped_path.parent.name != "inputs"
        or scoped_path.name != "runtime_graph_scoped_complete.json"
        or not re.fullmatch(r"run_[0-9]+", run)
    ):
        return None

    source_relative = Path("experiments", "week5", "E5", run, "runtime", "imu_graph.json")
    root = project_root.resolve()
    source_path = (root / source_relative).resolve()
    if not source_path.is_relative_to(root):
        return None

    try:
        manifest = json.loads(scoped_path.with_name("manifest.json").read_bytes())
        if (
            not isinstance(manifest, dict)
            or manifest.get("schema_version") != "crg-v2.1-week5-inputs-1.0"
        ):
            return None
        source_entry = PurePosixPath(str(manifest.get("source_imu_graph") or ""))
        scoped_entry = PurePosixPath(str(manifest.get("runtime_output") or ""))
        if (
            source_entry.parts[-len(source_relative.parts):] != source_relative.parts
            or scoped_entry.parts[-4:] != ("E5", run, "inputs", scoped_path.name)
        ):
            return None

        scoped_bytes = scoped_path.read_bytes()
        if (
            hashlib.sha256(scoped_bytes).hexdigest() != manifest.get("runtime_output_sha256")
            or json.loads(scoped_bytes) != scoped_graph
        ):
            return None
        source_bytes = source_path.read_bytes()
        if hashlib.sha256(source_bytes).hexdigest() != manifest.get("source_imu_graph_sha256"):
            return None
        capture = json.loads(source_bytes)
    except (OSError, ValueError):
        return None

    if not isinstance(capture, dict):
        return None
    return RecordedImuEvidence(source_path.as_posix(), scoped_path.as_posix(), capture)


def _resolve_config_input(
    cli_path: Path | None,
    configured_path: object,
    config_dir: Path,
) -> Path | None:
    if cli_path is not None:
        return cli_path.resolve()

    value = str(configured_path or "").strip()
    if not value:
        return None

    path = Path(value)
    if not path.is_absolute():
        path = config_dir / path
    return path.resolve()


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
 
