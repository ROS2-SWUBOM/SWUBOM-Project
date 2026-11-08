from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from ros2_sbom.impact.vd_graph import VDGraph
from ros2_sbom.models.impact import (
    AnalysisMode,
    CoverageReport,
    GraphSummary,
    ImpactFactor,
    ImpactReport,
    ImpactResult,
    ImpactStatus,
    RiskBand,
    SEVERITY_WEIGHT,
)


def analyze_static_impact(
    stage2_data: dict[str, Any],
    findings: list[dict[str, Any]],
    critical_config: dict[str, Any],
    runtime_graph: dict[str, Any] | None = None,
    top_k: int = 3,
    max_depth: int = 8,
) -> ImpactReport:
    graph = VDGraph(critical_config)
    graph.build_from_stage2(stage2_data)
    graph.add_runtime_graph(runtime_graph)
    start_nodes = graph.add_findings(findings)

    report = ImpactReport(
        generated_at=datetime.now(timezone.utc).isoformat(),
        analysis_mode=AnalysisMode.STATIC if runtime_graph is None else AnalysisMode.HYBRID,
        analysis_limitations=graph.analysis_limitations(),
    )

    file_mapped = 0
    package_only = 0
    for finding in findings:
        result = _analyze_finding(graph, finding, start_nodes, top_k=top_k, max_depth=max_depth)
        if result is None:
            report.unmapped_findings.append(dict(finding))
            continue
        if finding.get("affected_files") or finding.get("affected_components"):
            file_mapped += 1
        else:
            package_only += 1
        report.add_result(result)

    coverage = graph.coverage_counts()
    report.coverage = CoverageReport(
        total_findings=len(findings),
        findings_mapped_to_file=file_mapped,
        findings_mapped_to_package_only=package_only,
        packages_in_graph=coverage["packages_in_graph"],
        runtime_nodes_observed=coverage["runtime_nodes_observed"],
        explicit_interface_edges=coverage["explicit_interface_edges"],
        inferred_interface_edges=coverage["inferred_interface_edges"],
        source_call_interface_edges=coverage["source_call_interface_edges"],
        type_inferred_interface_edges=coverage["type_inferred_interface_edges"],
        unresolved_type_only_interfaces=coverage["unresolved_type_only_interfaces"],
        unresolved_param_default_topics=coverage["unresolved_param_default_topics"],
    )
    report.graph_summary = GraphSummary(node_count=len(graph.nodes), edge_count=len(graph.edges))
    return report


def _analyze_finding(
    graph: VDGraph,
    finding: dict[str, Any],
    start_nodes: dict[str, str],
    top_k: int,
    max_depth: int,
) -> ImpactResult | None:
    report_id = str(finding.get("report_id") or "").strip()
    package_name = str(finding.get("package_name") or "").strip()
    finding_id = str(finding.get("finding_id") or "unknown_finding")
    severity = str(finding.get("severity") or "medium").lower()
    finding_confidence = _confidence(finding, 1.0)
    severity_weight = SEVERITY_WEIGHT.get(severity, SEVERITY_WEIGHT["medium"])

    if not report_id or not package_name:
        return None

    limitations: list[str] = []

    if not graph.critical_interfaces:
        status = ImpactStatus.NO_CRITICAL_INTERFACE_CONFIGURED
        limitations.append("critical interface config is empty")
        return _result(report_id, finding_id, package_name, severity, finding_confidence, status, None, None, limitations)

    if not graph.has_package(package_name):
        status = ImpactStatus.PACKAGE_NOT_IN_GRAPH
        limitations.append("finding package is absent from Stage 2 graph")
        return _result(report_id, finding_id, package_name, severity, finding_confidence, status, None, None, limitations)

    start_id = start_nodes.get(report_id)
    paths = graph.top_k_paths(start_id or "", top_k=top_k, max_depth=max_depth)
    if not paths:
        if graph.runtime_capture_is_partial:
            status = ImpactStatus.GRAPH_EVIDENCE_MISSING
            score = None
            limitations.append("runtime graph capture is partial; absent path is inconclusive")
        elif graph.can_verify_not_reachable(finding):
            status = ImpactStatus.VERIFIED_NOT_REACHABLE
            score = 0.0
            limitations.append(
                "finding-scoped runtime evidence is complete and no critical path exists"
            )
        else:
            status = ImpactStatus.GRAPH_EVIDENCE_MISSING
            score = None
            limitations.append(
                "finding-scoped consumer or runtime coverage evidence is incomplete"
            )
        factor = _factor(severity_weight, finding_confidence, 0.0, 0.0, 0, score or 0.0)
        return _result(report_id, finding_id, package_name, severity, finding_confidence, status, score, factor, limitations)

    best_path = paths[0]
    criticality_weight = graph.critical_weight(best_path.target_interface, best_path.interface_kind)
    hops = ImpactFactor.dependency_hops(best_path.edges)
    distance_decay = ImpactFactor.hop_decay_value(hops)
    path_exposure = criticality_weight * best_path.path_confidence * distance_decay
    score = round(min(1.0, severity_weight * finding_confidence * path_exposure), 6)
    factor = _factor(
        severity_weight,
        finding_confidence,
        criticality_weight,
        best_path.path_confidence,
        best_path.distance,
        score,
        hops,
    )
    return ImpactResult(
        report_id=report_id,
        finding_id=finding_id,
        package_name=package_name,
        severity=severity,
        finding_confidence=finding_confidence,
        impact_status=ImpactStatus.CRITICAL_INTERFACE_REACHABLE,
        impact_score=score,
        risk_band=RiskBand.from_score(score),
        factor=factor,
        best_path=best_path,
        alternative_paths=paths[1:],
        analysis_limitations=limitations,
    )


def _result(
    report_id: str,
    finding_id: str,
    package_name: str,
    severity: str,
    finding_confidence: float,
    status: ImpactStatus,
    score: float | None,
    factor: ImpactFactor | None,
    limitations: list[str],
) -> ImpactResult:
    return ImpactResult(
        report_id=report_id,
        finding_id=finding_id,
        package_name=package_name,
        severity=severity,
        finding_confidence=finding_confidence,
        impact_status=status,
        impact_score=score,
        risk_band=RiskBand.from_score(score),
        factor=factor,
        analysis_limitations=limitations,
    )


def _factor(
    severity_weight: float,
    finding_confidence: float,
    criticality_weight: float,
    path_confidence: float,
    distance: int,
    impact_score: float,
    hops: int | None = None,
) -> ImpactFactor:
    return ImpactFactor(
        severity_weight=severity_weight,
        finding_confidence=finding_confidence,
        criticality_weight=criticality_weight,
        path_confidence=path_confidence,
        distance=distance,
        distance_decay=(
            ImpactFactor.hop_decay_value(hops)
            if hops is not None
            else ImpactFactor.distance_decay_value(distance)
        ),
        impact_score=impact_score,
    )


def _confidence(value: dict[str, Any], default: float) -> float:
    try:
        return max(0.0, min(float(value.get("confidence", default)), 1.0))
    except (TypeError, ValueError):
        return default

