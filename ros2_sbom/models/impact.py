"""
ros2_sbom/models/impact.py

Stage 5 — Impact 분석 데이터 모델 (은아: schema / 입력계약 담당).

역할:
    이 파일은 Stage 5 의 입출력 "계약(contract)"을 dataclass 로 고정한다.
    재희의 VDGraph/path search, 민서의 SCTS/report 가 모두 이 모델을 import 해서
    dict 를 직접 조립하지 않고 타입이 고정된 객체로 주고받는다.

설계 원칙 (문서 반영):
    - dict 직접 조립 금지 → 모델로 계약 고정
    - impact score 는 최종값만이 아니라 "계산 요소 전부"를 보존 (#11)
    - 0.0 하나로 여러 상태를 합치지 않음 → ImpactStatus 로 구분 (#11, #13)
    - None(분석 불가)을 0.0(안전)으로 처리하지 않음 (#14)
    - node ID 는 report_id 등 안정적 식별자 사용 (#5)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, List, Optional


# ---------------------------------------------------------------------------
# 열거형 — 상태를 문자열 오타 없이 고정
# ---------------------------------------------------------------------------

class ImpactStatus(str, Enum):
    """
    finding 하나의 영향 분석 결과 상태.
    0.0 점수 하나로 아래 상태들을 뭉뚱그리지 않는다 (#11).
    """
    CRITICAL_INTERFACE_REACHABLE = "critical_interface_reachable"
    VERIFIED_NOT_REACHABLE = "verified_not_reachable"
    GRAPH_EVIDENCE_MISSING = "graph_evidence_missing"
    NO_CRITICAL_INTERFACE_CONFIGURED = "no_critical_interface_configured"
    PACKAGE_NOT_IN_GRAPH = "package_not_in_graph"


class RiskBand(str, Enum):
    """impact_score 를 사람이 읽는 구간으로 (#11)."""
    CRITICAL = "critical"   # 0.70 ~ 1.00
    HIGH = "high"           # 0.40 ~ 0.69
    MEDIUM = "medium"       # 0.20 ~ 0.39
    LOW = "low"             # 0.01 ~ 0.19
    NONE = "none"           # 0.00 (또는 unknown)

    @staticmethod
    def from_score(score: Optional[float]) -> "RiskBand":
        if score is None:
            return RiskBand.NONE
        if score >= 0.70:
            return RiskBand.CRITICAL
        if score >= 0.40:
            return RiskBand.HIGH
        if score >= 0.20:
            return RiskBand.MEDIUM
        if score > 0.0:
            return RiskBand.LOW
        return RiskBand.NONE


class InferenceMethod(str, Enum):
    """edge/경로가 어떻게 추론됐는지 (#6, #9)."""
    EXPLICIT = "explicit"           # runtime observation 등 확실
    SOURCE_CALL = "source_call"     # static ROS API 호출
    LAUNCH = "launch"               # launch 선언
    PLUGIN = "plugin"               # plugin 연관
    KEYWORD = "keyword"             # 이름 기반 추론 (약함)


    TYPE_INFERRED = "type_inferred"


class AnalysisMode(str, Enum):
    STATIC = "static"
    RUNTIME = "runtime"
    HYBRID = "hybrid"
    STATIC_METADATA_ONLY = "static_metadata_only"
    STATIC_SOURCE_ENRICHED = "static_source_enriched"
    RUNTIME_OBSERVED_ONLY = "runtime_observed_only"
    HYBRID_STATIC_RUNTIME = "hybrid_static_runtime"


# confidence 기준값 (#9) — 추론 방식별 신뢰도
INFERENCE_CONFIDENCE = {
    InferenceMethod.EXPLICIT: 1.0,
    InferenceMethod.SOURCE_CALL: 0.9,
    InferenceMethod.TYPE_INFERRED: 0.5,
    InferenceMethod.LAUNCH: 0.8,
    InferenceMethod.PLUGIN: 0.6,
    InferenceMethod.KEYWORD: 0.25,
}

# severity → 위험 가중치 (#11)
SEVERITY_WEIGHT = {
    "critical": 1.0,
    "high": 0.8,
    "medium": 0.5,
    "low": 0.2,
    "info": 0.1,
}


# ---------------------------------------------------------------------------
# 경로 상의 한 홉(edge)
# ---------------------------------------------------------------------------

@dataclass
class PathEdge:
    """VDGraph 경로에서 노드 간 한 연결. 근거를 함께 보존한다 (#6)."""
    src: str
    dst: str
    kind: str                       # 예: node_publishes_topic
    confidence: float = 1.0
    evidence_source: str = ""       # 예: runtime_ros_graph, executable_name
    inference_method: InferenceMethod = InferenceMethod.EXPLICIT
    evidence: List[dict[str, Any]] = field(default_factory=list)
    verification_status: str = "UNRESOLVED"
    observation_status: str = "NOT_ASSESSED"

    def to_dict(self) -> dict:
        return {
            "src": self.src,
            "dst": self.dst,
            "kind": self.kind,
            "confidence": round(self.confidence, 4),
            "evidence_source": self.evidence_source,
            "inference_method": self.inference_method.value,
            "evidence": [dict(record) for record in self.evidence],
            "verification_status": self.verification_status,
            "observation_status": self.observation_status,
        }

    @staticmethod
    def from_dict(d: dict) -> "PathEdge":
        return PathEdge(
            src=d["src"],
            dst=d["dst"],
            kind=d["kind"],
            confidence=float(d.get("confidence", 1.0)),
            evidence_source=d.get("evidence_source", ""),
            inference_method=InferenceMethod(d.get("inference_method", "explicit")),
            evidence=[dict(record) for record in (d.get("evidence") or [])],
            verification_status=d.get("verification_status") or "UNRESOLVED",
            observation_status=d.get("observation_status") or "NOT_ASSESSED",
        )


# ---------------------------------------------------------------------------
# finding → critical interface 까지의 한 경로
# ---------------------------------------------------------------------------

@dataclass
class ImpactPath:
    """
    finding 에서 critical interface 까지의 한 경로.
    사람이 읽는 노드 시퀀스 + 근거 edge + 이 경로가 도달한 interface.
    """
    target_interface: str                       # 예: /cmd_vel
    interface_kind: str = "topic"               # topic|service|action
    nodes: List[str] = field(default_factory=list)   # 노드 ID 시퀀스
    edges: List[PathEdge] = field(default_factory=list)
    path_confidence: float = 1.0                 # 경로 전체 신뢰도(edge곱 등)
    distance: int = 0                            # 홉 수
    inferred_only: bool = False                  # keyword 추론만으로 구성됐는가 (#9)
    evidence_status: Optional[str] = None

    def __post_init__(self) -> None:
        if self.evidence_status is not None:
            return

        statuses = {edge.verification_status for edge in self.edges}
        if statuses == {"CONFIRMED"}:
            self.evidence_status = "CONFIRMED"
        elif statuses and statuses <= {"CONFIRMED", "POSSIBLE"}:
            self.evidence_status = "POSSIBLE"
        else:
            self.evidence_status = "UNRESOLVED"

    def to_dict(self) -> dict:
        return {
            "target_interface": self.target_interface,
            "interface_kind": self.interface_kind,
            "nodes": self.nodes,
            "edges": [e.to_dict() for e in self.edges],
            "path_confidence": round(self.path_confidence, 4),
            "distance": self.distance,
            "inferred_only": self.inferred_only,
            "evidence_status": self.evidence_status,
        }

    @staticmethod
    def from_dict(d: dict) -> "ImpactPath":
        return ImpactPath(
            target_interface=d["target_interface"],
            interface_kind=d.get("interface_kind", "topic"),
            nodes=d.get("nodes", []),
            edges=[PathEdge.from_dict(e) for e in d.get("edges", [])],
            path_confidence=float(d.get("path_confidence", 1.0)),
            distance=int(d.get("distance", 0)),
            inferred_only=bool(d.get("inferred_only", False)),
            evidence_status=d.get("evidence_status"),
        )


# ---------------------------------------------------------------------------
# impact score 계산 요소 (최종값만이 아니라 전부 보존) (#11)
# ---------------------------------------------------------------------------

@dataclass
class ImpactFactor:
    """
    impact_score 를 만든 요소를 전부 보존한다.
    impact_score = finding_risk × max(path_exposure)
      finding_risk  = severity_weight × finding_confidence
      path_exposure = criticality_weight × path_confidence × distance_decay
    """
    severity_weight: float
    finding_confidence: float
    criticality_weight: float
    path_confidence: float
    distance: int
    distance_decay: float
    impact_score: float

    def to_dict(self) -> dict:
        return {
            "severity_weight": round(self.severity_weight, 4),
            "finding_confidence": round(self.finding_confidence, 4),
            "criticality_weight": round(self.criticality_weight, 4),
            "path_confidence": round(self.path_confidence, 4),
            "distance": self.distance,
            "distance_decay": round(self.distance_decay, 4),
            "impact_score": round(self.impact_score, 4),
        }

    @staticmethod
    def from_dict(d: dict) -> "ImpactFactor":
        return ImpactFactor(
            severity_weight=float(d["severity_weight"]),
            finding_confidence=float(d["finding_confidence"]),
            criticality_weight=float(d["criticality_weight"]),
            path_confidence=float(d["path_confidence"]),
            distance=int(d["distance"]),
            distance_decay=float(d["distance_decay"]),
            impact_score=float(d["impact_score"]),
        )

    # 패키지 경계를 넘는 의존성 전파를 나타내는 엣지 종류.
    # 나머지 엣지(finding_affects_file, file_belongs_to_package,
    # package_runs_node, node_publishes_topic 등)는 동일 실체의 층위
    # 표현이므로 위험이 "멀어진" 것이 아니다.
    DEPENDENCY_EDGE_KINDS = frozenset({
        "package_depends_on",
        "dependency_used_by",
    })

    @staticmethod
    def distance_decay_value(distance: int, gentle: bool = False) -> float:
        """[deprecated] 그래프 거리 기반 감쇠.

        VDGraph 경로는 finding→file→pkg→...→node→topic 형태로 구성되어
        최단 경로도 5~6단계가 된다. 따라서 1/d 는 모든 finding 을 일괄
        축소하면서 거리 간 변별력은 제공하지 못한다(실측 감쇠 범위
        0.125~0.200). hop_decay_value 를 사용한다.
        """
        if gentle:
            return 1.0 / (1.0 + 0.5 * max(distance, 0))
        return 1.0 / max(distance, 1)

    @staticmethod
    def dependency_hops(edges) -> int:
        """경로에서 패키지 간 의존성 전파 횟수.

        depends_on 과 used_by 가 쌍으로 나타나므로 2로 나눈다.
        같은 패키지 내부에 머무르면 0 이 되어 감쇠가 발생하지 않는다.
        """
        count = 0
        for edge in edges:
            kind = getattr(edge, "kind", None)
            if kind is None and isinstance(edge, dict):
                kind = edge.get("kind")
            if kind in ImpactFactor.DEPENDENCY_EDGE_KINDS:
                count += 1
        return count // 2

    @staticmethod
    def hop_decay_value(hops: int) -> float:
        """의존성 홉 기반 감쇠. 홉 0 이면 감쇠 없음(1.0)."""
        return 1.0 / (1.0 + max(hops, 0))


# ---------------------------------------------------------------------------
# finding 하나의 impact 분석 결과
# ---------------------------------------------------------------------------

@dataclass
class ImpactResult:
    """finding 하나에 대한 Stage 5 분석 결과 (#13 packages[].[] 항목)."""
    report_id: str
    finding_id: str
    package_name: str
    severity: str
    finding_confidence: float
    impact_status: ImpactStatus
    impact_score: Optional[float] = None        # None = 분석 불가 (0과 구분)
    risk_band: RiskBand = RiskBand.NONE
    factor: Optional[ImpactFactor] = None
    best_path: Optional[ImpactPath] = None
    alternative_paths: List[ImpactPath] = field(default_factory=list)
    analysis_limitations: List[str] = field(default_factory=list)
    evidence_status: Optional[str] = field(default=None, init=False)

    def __post_init__(self) -> None:
        # risk_band 를 score 로부터 자동 동기화
        if self.risk_band == RiskBand.NONE and self.impact_score is not None:
            self.risk_band = RiskBand.from_score(self.impact_score)

        # Stage 5 supplies the score-ranked Top-K paths. Their order stays intact.
        paths = [self.best_path, *self.alternative_paths]
        statuses = {path.evidence_status for path in paths if path is not None}
        if "CONFIRMED" in statuses:
            self.evidence_status = "CONFIRMED"
        elif "POSSIBLE" in statuses:
            self.evidence_status = "POSSIBLE"
        elif statuses:
            self.evidence_status = "UNRESOLVED"

    def to_dict(self) -> dict:
        return {
            "report_id": self.report_id,
            "finding_id": self.finding_id,
            "package_name": self.package_name,
            "severity": self.severity,
            "finding_confidence": round(self.finding_confidence, 4),
            "impact_status": self.impact_status.value,
            "impact_score": (
                None if self.impact_score is None else round(self.impact_score, 4)
            ),
            "risk_band": self.risk_band.value,
            "factor": self.factor.to_dict() if self.factor else None,
            "best_path": self.best_path.to_dict() if self.best_path else None,
            "alternative_paths": [p.to_dict() for p in self.alternative_paths],
            "analysis_limitations": self.analysis_limitations,
            "evidence_status": self.evidence_status,
        }

    @staticmethod
    def from_dict(d: dict) -> "ImpactResult":
        return ImpactResult(
            report_id=d["report_id"],
            finding_id=d["finding_id"],
            package_name=d["package_name"],
            severity=d["severity"],
            finding_confidence=float(d.get("finding_confidence", 0.0)),
            impact_status=ImpactStatus(d["impact_status"]),
            impact_score=d.get("impact_score"),
            risk_band=RiskBand(d.get("risk_band", "none")),
            factor=ImpactFactor.from_dict(d["factor"]) if d.get("factor") else None,
            best_path=ImpactPath.from_dict(d["best_path"]) if d.get("best_path") else None,
            alternative_paths=[
                ImpactPath.from_dict(p) for p in d.get("alternative_paths", [])
            ],
            analysis_limitations=d.get("analysis_limitations", []),
        )


# ---------------------------------------------------------------------------
# coverage 집계 (#13)
# ---------------------------------------------------------------------------

@dataclass
class CoverageReport:
    total_findings: int = 0
    findings_mapped_to_file: int = 0
    findings_mapped_to_package_only: int = 0
    packages_in_graph: int = 0
    runtime_nodes_observed: int = 0
    explicit_interface_edges: int = 0
    inferred_interface_edges: int = 0
    source_call_interface_edges: int = 0
    type_inferred_interface_edges: int = 0
    unresolved_type_only_interfaces: int = 0
    unresolved_param_default_topics: int = 0

    def to_dict(self) -> dict:
        return {
            "total_findings": self.total_findings,
            "findings_mapped_to_file": self.findings_mapped_to_file,
            "findings_mapped_to_package_only": self.findings_mapped_to_package_only,
            "packages_in_graph": self.packages_in_graph,
            "runtime_nodes_observed": self.runtime_nodes_observed,
            "explicit_interface_edges": self.explicit_interface_edges,
            "inferred_interface_edges": self.inferred_interface_edges,
            "source_call_interface_edges": self.source_call_interface_edges,
            "type_inferred_interface_edges": self.type_inferred_interface_edges,
            "unresolved_type_only_interfaces": self.unresolved_type_only_interfaces,
            "unresolved_param_default_topics": self.unresolved_param_default_topics,
        }

    @staticmethod
    def from_dict(d: dict) -> "CoverageReport":
        return CoverageReport(**{k: d.get(k, 0) for k in CoverageReport().to_dict()})


@dataclass
class GraphSummary:
    node_count: int = 0
    edge_count: int = 0

    def to_dict(self) -> dict:
        return {"node_count": self.node_count, "edge_count": self.edge_count}

    @staticmethod
    def from_dict(d: dict) -> "GraphSummary":
        return GraphSummary(
            node_count=d.get("node_count", 0),
            edge_count=d.get("edge_count", 0),
        )


# ---------------------------------------------------------------------------
# stage5_impact.json 최상위 (#13)
# ---------------------------------------------------------------------------

@dataclass
class ImpactReport:
    schema_version: str = "1.0"
    generated_at: str = ""
    analysis_mode: AnalysisMode = AnalysisMode.STATIC
    input_provenance: dict = field(default_factory=dict)
    coverage: CoverageReport = field(default_factory=CoverageReport)
    graph_summary: GraphSummary = field(default_factory=GraphSummary)
    analysis_limitations: List[str] = field(default_factory=list)
    # 패키지 이름 → 그 패키지 finding 들의 ImpactResult 목록
    packages: dict[str, List[ImpactResult]] = field(default_factory=dict)
    unmapped_findings: List[dict] = field(default_factory=list)
    analysis_mode_legacy: Optional[str] = None
    analysis_mode_evidence: dict = field(default_factory=dict)

    def add_result(self, result: ImpactResult) -> None:
        self.packages.setdefault(result.package_name, []).append(result)

    # 문서 #13: score 0 패키지까지 impacted 로 세지 않도록 분리 집계
    def analyzed_packages(self) -> int:
        return len(self.packages)

    def reachable_packages(self) -> int:
        return sum(
            1 for results in self.packages.values()
            if any(r.impact_status == ImpactStatus.CRITICAL_INTERFACE_REACHABLE
                   for r in results)
        )

    def unreachable_packages(self) -> int:
        return sum(
            1 for results in self.packages.values()
            if results and all(
                r.impact_status == ImpactStatus.VERIFIED_NOT_REACHABLE
                for r in results)
        )

    def unknown_packages(self) -> int:
        unknown_states = {
            ImpactStatus.GRAPH_EVIDENCE_MISSING,
            ImpactStatus.PACKAGE_NOT_IN_GRAPH,
            ImpactStatus.NO_CRITICAL_INTERFACE_CONFIGURED,
        }
        return sum(
            1 for results in self.packages.values()
            if results and all(r.impact_status in unknown_states for r in results)
        )

    def to_dict(self) -> dict:
        data = {
            "schema_version": self.schema_version,
            "generated_at": self.generated_at,
            "analysis_mode": self.analysis_mode.value,
            "input_provenance": self.input_provenance,
            "coverage": self.coverage.to_dict(),
            "graph_summary": self.graph_summary.to_dict(),
            "analysis_limitations": self.analysis_limitations,
            "package_classification": {
                "analyzed_packages": self.analyzed_packages(),
                "reachable_packages": self.reachable_packages(),
                "unreachable_packages": self.unreachable_packages(),
                "unknown_packages": self.unknown_packages(),
            },
            "packages": {
                name: [r.to_dict() for r in results]
                for name, results in self.packages.items()
            },
            "unmapped_findings": self.unmapped_findings,
        }
        if self.analysis_mode_legacy is not None:
            data["analysis_mode_legacy"] = self.analysis_mode_legacy
            data["analysis_mode_evidence"] = self.analysis_mode_evidence
        return data

    @staticmethod
    def from_dict(d: dict) -> "ImpactReport":
        report = ImpactReport(
            schema_version=d.get("schema_version", "1.0"),
            generated_at=d.get("generated_at", ""),
            analysis_mode=AnalysisMode(d.get("analysis_mode", "static")),
            input_provenance=d.get("input_provenance", {}),
            coverage=CoverageReport.from_dict(d.get("coverage", {})),
            graph_summary=GraphSummary.from_dict(d.get("graph_summary", {})),
            analysis_limitations=d.get("analysis_limitations", []),
            unmapped_findings=d.get("unmapped_findings", []),
            analysis_mode_legacy=d.get("analysis_mode_legacy"),
            analysis_mode_evidence=d.get("analysis_mode_evidence", {}),
        )
        for name, results in d.get("packages", {}).items():
            report.packages[name] = [ImpactResult.from_dict(r) for r in results]
        return report

