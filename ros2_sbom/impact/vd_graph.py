"""Vehicle Dependency Graph implementation for Stage 5 impact analysis.

Builds a directed graph over packages, ROS interfaces, and findings,
then supports Top-K path search from findings to critical interfaces.
Combines static edges (Stage 2 package.xml + ROS interface extractors)
with optional runtime edges (``runtime_graph.json``).

Stage: 5 (impact analysis)
Depends on:
    - ros2_sbom.models.impact (path/edge dataclasses)
    - config/critical_interfaces.yaml (critical interface definitions)
Called by:
    - ros2_sbom.impact.static.analyze_static_impact
    - scripts/run_stage5.py (via analyze_static_impact)

Notes:
    Path search uses a Dijkstra-like traversal with a
    confidence-weighted cost function; see ``VDGraph.top_k_paths``
    for the exact scoring formula and admissible pruning rule.
"""

from __future__ import annotations

import heapq
import json
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import PurePath, PurePosixPath
from typing import Any

from ros2_sbom.models.impact import (
    INFERENCE_CONFIDENCE,
    ImpactFactor,
    ImpactPath,
    InferenceMethod,
    PathEdge,
)


TOPIC_KEYWORDS = {
    "/cmd_vel": ("cmd_vel", "twist", "velocity", "diff_drive", "teleop", "controller"),
    "/ackermann_cmd": ("ackermann",),
    "/drive": ("drive", "base_controller"),
    "/steering": ("steering", "steer"),
    "/throttle": ("throttle",),
    "/brake": ("brake",),
    "/move_base": ("move_base",),
    "/navigate_to_pose": ("navigate_to_pose", "nav2", "navigation", "navigator"),
}


def _is_test_only_package_name(name: object) -> bool:
    """Return whether a package is dedicated to tests, not deployment."""
    normalized = str(name or "").strip().lower().replace("-", "_")
    return (
        normalized.startswith(("test_", "tests_"))
        or normalized.endswith(("_test", "_tests"))
    )


@dataclass(frozen=True)
class CriticalInterface:
    name: str
    kind: str
    criticality: str
    weight: float

    @property
    def node_id(self) -> str:
        return f"{self.kind}:{self.name}"


@dataclass(frozen=True)
class InterfaceObservation:
    interface: CriticalInterface
    confidence: float
    method: InferenceMethod
    direction: str
    evidence: str
    declared_name: str
    locator: str
    recorded_node: str | None = None
    run_id: str | None = None
    launch_profile: str | None = None


@dataclass(frozen=True)
class InterfaceScope:
    package: str
    node: str
    relation: str
    interface: str
    run_id: str
    launch_profile: str | None


@dataclass
class VDNode:
    id: str
    kind: str
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class NodePackageMapping:
    node_name: str
    locator: str
    run_id: str | None = None
    launch_profile: str | None = None
    validation: str = "UNVERIFIED"

    def to_evidence(
        self, package_id: str, node_id: str, validation: str, *, artifact: str
    ) -> dict[str, Any]:
        return {
            "evidence_id": (
                f"ev:binding:{artifact}:{self.locator}:{self.run_id or ''}:"
                f"{package_id}:{node_id}"
            ),
            "type": "APPROVED_NODE_PACKAGE_MAP",
            "artifact": artifact,
            "locator": self.locator,
            "observed": False,
            "run_id": self.run_id,
            "collected_at": None,
            "validation": validation,
        }


@dataclass(frozen=True)
class EffectiveRemapping:
    effective_name: str
    locator: str
    run_id: str | None = None


RECORDED_IMU_SOURCE = "week5_recorded_imu_graph"
_RECORDED_IMU_FIELDS = {
    ("/turtlebot3_imu", "publishers"): "imu_publishers",
    ("/turtlebot3_diff_drive", "subscribers"): "diff_drive_subscribers",
}


@dataclass(frozen=True)
class RecordedImuEvidence:
    artifact: str
    scoped_artifact: str
    capture: dict[str, Any]

    def endpoint_locator(self, node_name: str, relation_field: str, name: str) -> str | None:
        field = _RECORDED_IMU_FIELDS.get((node_name, relation_field))
        if not field:
            return None
        rows = self.capture.get(field)
        if not isinstance(rows, list):
            return None
        for index, row in enumerate(rows):
            if (
                isinstance(row, list)
                and len(row) == 2
                and row[0] == name
                and isinstance(row[1], list)
                and any(_optional_text(message_type) for message_type in row[1])
            ):
                return f"$.{field}[{index}][0]"
        return None


@dataclass(frozen=True)
class EvidenceArtifact:
    artifact: str
    run_id: str | None = None
    collected_at: str | None = None

    def record(
        self,
        evidence_type: str,
        locator: str,
        src: str,
        dst: str,
        *,
        observed: bool = False,
    ) -> dict[str, Any]:
        return {
            "evidence_id": (
                f"ev:{evidence_type}:{self.artifact}:{self.run_id or ''}:"
                f"{self.collected_at or ''}:{locator}:{src}:{dst}"
            ),
            "type": evidence_type,
            "artifact": self.artifact,
            "locator": locator,
            "observed": observed,
            "run_id": self.run_id,
            "collected_at": self.collected_at,
            "validation": "VERIFIED" if observed else "UNVERIFIED",
        }


@dataclass(frozen=True)
class FindingEvidenceSource:
    artifact: str
    locator: str
    run_id: str | None = None

    def record(
        self, field: str, src: str, dst: str, *, verified: bool = False
    ) -> dict[str, Any]:
        locator = f"{self.locator}.{field}"
        return {
            "evidence_id": f"ev:stage4:{self.artifact}:{locator}:{self.run_id or ''}:{src}:{dst}",
            "type": "STAGE4_FINDING",
            "artifact": self.artifact,
            "locator": locator,
            "observed": False,
            "run_id": self.run_id,
            "collected_at": None,
            "validation": "VERIFIED" if verified else "UNVERIFIED",
        }


@dataclass
class VDEdge:
    src: str
    dst: str
    kind: str
    confidence: float
    evidence_source: str = "unknown"
    inference_method: InferenceMethod = InferenceMethod.EXPLICIT
    evidence: list[dict[str, Any]] = field(default_factory=list)
    verification_status: str = "UNRESOLVED"
    observation_status: str = "NOT_ASSESSED"

    def to_path_edge(self) -> PathEdge:
        return PathEdge(
            src=self.src,
            dst=self.dst,
            kind=self.kind,
            confidence=self.confidence,
            evidence_source=self.evidence_source,
            inference_method=self.inference_method,
            evidence=[dict(record) for record in self.evidence],
            verification_status=self.verification_status,
            observation_status=self.observation_status,
        )


class VDGraph:
    """Vehicle dependency graph for Stage 5 impact analysis."""

    def __init__(self, critical_config: dict[str, Any] | None = None) -> None:
        self.critical_config = critical_config or {}
        self._evidence_artifacts = _mapping(self.critical_config.get("_evidence_artifacts"))
        self.nodes: dict[str, VDNode] = {}
        self.edges: list[VDEdge] = []
        self._adjacency: dict[str, list[VDEdge]] = {}
        self._edges_by_key: dict[tuple[str, str, str], VDEdge] = {}
        self._scoped_interface_records: dict[
            InterfaceScope, dict[tuple[tuple[str, str, str], str], dict[str, Any]]
        ] = {}
        self.critical_interfaces = _load_critical_interfaces(self.critical_config)
        self.actuator_nodes = {
            str(name).strip()
            for name in _list_values(self.critical_config.get("actuator_nodes"))
            if str(name).strip()
        }
        self._actuator_by_node: dict[str, CriticalInterface] = {}
        self._critical_by_node = {interface.node_id: interface for interface in self.critical_interfaces}
        self._critical_by_pair = {
            (interface.kind, interface.name): interface
            for interface in self.critical_interfaces
        }
        self._configured_nodes_by_package = _load_node_package_map(
            self.critical_config
        )
        self._configured_packages_by_node: dict[str, list[str]] = {}
        for package_name, nodes in self._configured_nodes_by_package.items():
            for node_name in nodes:
                self._configured_packages_by_node.setdefault(node_name, []).append(package_name)
        self._effective_remappings = _load_effective_remappings(
            self.critical_config
        )
        self._artifact_consumers = _load_artifact_mappings(
            self.critical_config, "artifact_consumer_map"
        )
        self._artifact_regions = _load_artifact_mappings(
            self.critical_config, "artifact_region_map"
        )
        self._observed_artifact_bindings: dict[
            tuple[str, PurePosixPath, str | None], list[tuple[EvidenceArtifact, str]]
        ] = {}
        self._runtime_graph_added = False
        self._runtime_capture: dict[str, Any] = {}
        self._restored_from_json = False
        self._unresolved_type_only: set[tuple[str, str, str]] = set()
        self._unresolved_param_defaults: set[tuple[str, str]] = set()
        self._finding_bound_runtime_nodes: dict[str, set[str]] = {}
        # True (default): a dependency finding propagates only through its own
        # package.  False reproduces the pre-Week-7 shared-dependency traversal.
        self.finding_scoped_dependencies = bool(
            self.critical_config.get("finding_scoped_dependencies", True)
        )

    def _evidence_artifact(self, name: str) -> str:
        return _optional_text(self._evidence_artifacts.get(name)) or name

    def build_from_stage2(
        self,
        stage2_data: dict[str, Any],
        *,
        artifact: str = "stage2_metadata",
    ) -> None:
        for package_index, pkg in enumerate(stage2_data.get("packages", [])):
            if isinstance(pkg, dict):
                self._add_package(pkg, package_index, artifact)

    def add_runtime_graph(
        self,
        runtime_graph: dict[str, Any] | None,
        *,
        artifact: str | None = None,
    ) -> None:
        if not runtime_graph:
            return

        self._runtime_graph_added = True
        self._runtime_capture = _mapping(runtime_graph.get("capture"))
        self._observed_artifact_bindings.clear()
        scoped_nodes = None
        if self._runtime_capture.get("coverage") == "scoped_complete":
            scope = _mapping(self._runtime_capture.get("scope"))
            scoped_nodes = {name for name in _list_values(scope.get("nodes")) if isinstance(name, str)}

        remappings = {
            str(item.get("from")): (str(item.get("to")), locator)
            for item, locator in _located_values(runtime_graph.get("remappings"), "$.remappings")
            if isinstance(item, dict) and item.get("from") and item.get("to")
        }
        source = str(runtime_graph.get("source") or "runtime_ros_graph")
        source_method = (
            InferenceMethod.SOURCE_CALL
            if source.startswith("static_")
            else InferenceMethod.EXPLICIT
        )
        source_confidence = INFERENCE_CONFIDENCE[source_method]
        is_runtime_snapshot = _is_observed_runtime_source(runtime_graph.get("source"))
        is_recorded_imu = runtime_graph.get("source") == RECORDED_IMU_SOURCE
        run_id = runtime_graph.get("run_id") or self._runtime_capture.get("run_id")
        collected_at = runtime_graph.get("collected_at") or self._runtime_capture.get("collected_at")
        launch_profile = _optional_text(
            runtime_graph.get("launch_profile") or self._runtime_capture.get("launch_profile")
        )
        run_id = _optional_text(run_id)
        collected_at = collected_at if isinstance(collected_at, str) else None
        snapshot_artifact = EvidenceArtifact(
            artifact or self._evidence_artifact("runtime_graph"), run_id, collected_at
        )
        recorded_imu = self.critical_config.get("_recorded_imu_evidence")
        if not (
            is_recorded_imu
            and isinstance(recorded_imu, RecordedImuEvidence)
            and recorded_imu.scoped_artifact == snapshot_artifact.artifact
        ):
            recorded_imu = None

        for item, node_locator in _located_values(runtime_graph.get("nodes"), "$.nodes"):
            if not isinstance(item, dict):
                continue
            package_name = str(item.get("package") or "").strip()
            node_name = str(item.get("node") or item.get("executable") or "").strip()
            if not package_name or not node_name:
                continue

            pkg_id = f"pkg:{package_name}"
            node_id = _runtime_node_id(node_name, package_name)
            is_actuator = node_name in self.actuator_nodes
            if is_actuator:
                self._register_actuator(node_id, node_name)
            self.add_node(pkg_id, "package", {"name": package_name})
            self.add_node(
                node_id,
                "node",
                {
                    "name": node_name,
                    "package": package_name,
                    "runtime": source_method == InferenceMethod.EXPLICIT,
                    "actuator": is_actuator,
                },
            )
            recorded_node = item.get("node")
            has_observed_node = (
                is_runtime_snapshot
                and isinstance(recorded_node, str)
                and bool(recorded_node.strip())
            )
            binding_evidence = [
                snapshot_artifact.record(
                    "RUNTIME_ROS_GRAPH" if is_runtime_snapshot else "INFERRED",
                    f"{node_locator}.package", pkg_id, node_id,
                )
            ]
            in_capture_scope = scoped_nodes is None or node_name in scoped_nodes
            if has_observed_node and node_name.startswith("/") and in_capture_scope:
                if _observed_package_binding(
                    item.get("package_binding"), package_name, node_name, run_id
                ):
                    binding_evidence.append(
                        snapshot_artifact.record(
                            "RUNTIME_ROS_GRAPH", f"{node_locator}.package_binding",
                            pkg_id, node_id, observed=True,
                        )
                    )
                if run_id:
                    binding_evidence.extend(
                        self._scoped_node_binding_evidence(
                            package_name, node_name, node_id, run_id, launch_profile
                        )
                    )
                self._record_observed_artifact_bindings(
                    item, node_id, node_locator, snapshot_artifact
                )
            self.add_edge(
                pkg_id,
                node_id,
                "package_runs_node",
                1.0,
                source,
                InferenceMethod.EXPLICIT,
                evidence=binding_evidence,
                verification_status=(
                    "CONFIRMED"
                    if any(record["validation"] == "VERIFIED" for record in binding_evidence)
                    else "POSSIBLE"
                ),
                observation_status=(
                    "RUNTIME_ONLY" if any(record["observed"] for record in binding_evidence)
                    else "NOT_ASSESSED"
                ),
            )

            for key, kind, edge_kind in (
                ("publishers", "topic", "node_publishes_topic"),
                ("subscribers", "topic", "node_subscribes_topic"),
                ("services", "service", "node_provides_service"),
                ("service_clients", "service", "node_calls_service"),
                ("action_servers", "action", "node_provides_action"),
                ("action_clients", "action", "node_calls_action"),
            ):
                for name, locator in _located_values(item.get(key), f"{node_locator}.{key}"):
                    raw_name = str(name)
                    interface_name, remap_locator = remappings.get(raw_name, (raw_name, None))
                    interface_id = f"{kind}:{interface_name}"
                    self.add_node(interface_id, kind, {"name": interface_name, "runtime": True})

                    evidence = []
                    is_derived_imu_endpoint = (
                        is_recorded_imu
                        and recorded_node == node_name
                        and (node_name, key) in _RECORDED_IMU_FIELDS
                    )
                    has_endpoint_record = (
                        (has_observed_node or is_derived_imu_endpoint)
                        and bool(_optional_text(name))
                    )
                    origin_locator = None
                    if (
                        recorded_imu is not None
                        and has_endpoint_record
                        and scoped_nodes is not None
                        and in_capture_scope
                        and raw_name == interface_name
                    ):
                        origin_locator = recorded_imu.endpoint_locator(node_name, key, raw_name)
                    observed = (
                        has_endpoint_record
                        and raw_name == interface_name
                        and (has_observed_node or origin_locator is not None)
                    )
                    if has_endpoint_record:
                        evidence.append(
                            snapshot_artifact.record(
                                "RUNTIME_ROS_GRAPH", locator, node_id, interface_id,
                                observed=observed,
                            )
                        )
                        if origin_locator is not None and recorded_imu is not None:
                            # The original capture does not attest a separate run ID.
                            evidence.append(
                                EvidenceArtifact(recorded_imu.artifact).record(
                                    "RUNTIME_ROS_GRAPH", origin_locator, node_id, interface_id,
                                    observed=True,
                                )
                            )
                        if not observed and remap_locator:
                            evidence.append(
                                snapshot_artifact.record(
                                    "INFERRED", remap_locator, node_id, interface_id
                                )
                            )
                    verification = (
                        "CONFIRMED" if observed else "POSSIBLE" if evidence else "UNRESOLVED"
                    )
                    observation = "RUNTIME_ONLY" if observed else "NOT_ASSESSED"
                    self.add_edge(
                        node_id,
                        interface_id,
                        edge_kind,
                        source_confidence,
                        source,
                        source_method,
                        evidence=evidence,
                        verification_status=verification,
                        observation_status=observation,
                    )
                    if edge_kind == "node_subscribes_topic":
                        self.add_edge(
                            interface_id,
                            node_id,
                            "topic_subscribed_by_node",
                            source_confidence,
                            source,
                            source_method,
                            evidence=evidence,
                            verification_status=verification,
                            observation_status=observation,
                        )
                    if observed and run_id and node_name.startswith("/"):
                        scope = InterfaceScope(
                            package_name, node_name, edge_kind, interface_id, run_id, launch_profile
                        )
                        self._register_scoped_interface(
                            scope, (node_id, interface_id, edge_kind), evidence[0]
                        )
                        if edge_kind == "node_subscribes_topic":
                            self._register_scoped_interface(
                                scope, (interface_id, node_id, "topic_subscribed_by_node"), evidence[0]
                            )
                    self._connect_runtime_critical_alias(
                        observed_id=interface_id,
                        observed_name=interface_name,
                        kind=kind,
                        source=source,
                        confidence=source_confidence,
                        method=source_method,
                    )

            self._add_type_only_runtime_observations(node_id, package_name, item)
            for topic in _list_values(item.get("param_default_topics")):
                if topic:
                    self._unresolved_param_defaults.add((package_name, str(topic)))

    def add_findings(
        self,
        findings: list[dict[str, Any]],
        *,
        artifact: str | None = None,
    ) -> dict[str, str]:
        artifact = artifact or self._evidence_artifact("stage4_findings")
        start_nodes: dict[str, str] = {}
        for index, finding in enumerate(findings):
            pkg_name = str(finding.get("package_name") or "").strip()
            report_id = str(finding.get("report_id") or "").strip()
            if not pkg_name or not report_id:
                continue

            finding_id = f"finding:{report_id}"
            start_nodes[report_id] = finding_id
            self.add_node(
                finding_id,
                "finding",
                {
                    "report_id": report_id,
                    "finding_id": finding.get("finding_id", "unknown_finding"),
                    "package_name": pkg_name,
                    "severity": finding.get("severity", "medium"),
                    "confidence": finding.get("confidence", 1.0),
                },
            )

            source = FindingEvidenceSource(
                artifact, f"$.findings[{index}]", _optional_text(finding.get("run_id"))
            )
            file_nodes = self._add_finding_file_edges(finding_id, finding, pkg_name, source)
            component_nodes = self._add_finding_component_edges(
                finding_id, finding, pkg_name, source
            )
            if not file_nodes and not component_nodes:
                pkg_id = f"pkg:{pkg_name}"
                package_record = finding.get("package_name")
                verified = self.has_package(pkg_name) and isinstance(package_record, str)
                self.add_edge(
                    finding_id,
                    pkg_id,
                    "finding_affects_package",
                    _confidence(finding, 1.0),
                    "stage4_finding",
                    InferenceMethod.EXPLICIT,
                    evidence=[source.record("package_name", finding_id, pkg_id, verified=verified)],
                    verification_status="CONFIRMED" if verified else "UNRESOLVED",
                )
        return start_nodes

    def top_k_paths(self, start_id: str, top_k: int = 3, max_depth: int = 8) -> list[ImpactPath]:
        """finding 노드에서 critical interface 까지 top-k 경로.

        성능: 순진한 "모든 단순경로 완전열거" DFS 는 dense 한 실제 그래프에서 폭발한다
        (실측: 실제 Nav2 40패키지에서 finding 1개에 ~80s). 여기서는 결과를 바꾸지 않는
        admissible pruning 을 쓴다: 어떤 분기의 '달성 가능한 최선 점수 상한'이 현재 top-k
        하한보다 낮으면(그 분기는 top-k 에 못 든다) 가지친다. path_score 는
          weight × path_confidence × distance_decay 이고 셋 다 진행할수록 증가하지 않으므로
          상한 = max_weight × path_confidence_so_far × decay(edges_so_far). (admissible)
        소형 그래프(top-k 미만 경로)에서는 pruning 이 발동하지 않아 결과가 기존과 동일하다.
        추가로 반복 상한(HARD_CAP)을 둬 병리적 그래프에서도 무한 탐색을 막는다.
        """
        if start_id not in self.nodes or (
            not self.critical_interfaces and not self.actuator_nodes
        ):
            return []

        max_weight = max(
            [interface.weight for interface in self.critical_interfaces]
            + [actuator.weight for actuator in self._actuator_by_node.values()],
            default=0.0,
        )
        # Finding attribution: a finding raised against package P that names a
        # shared dependency D (e.g. PyYAML) is attributed to P's use of D, not to
        # every package that happens to depend on the same D.  Without this, the
        # path finding -> D -> other_pkg -> /cmd_vel lets an isolated package's
        # finding borrow another package's control path (Week 7 Trivy case).
        # The dependency identifier (PURL) is kept unchanged; only the traversal
        # out of the finding's own dependency node is scoped.
        attributed_pkg = None
        if self.finding_scoped_dependencies:
            name = str(self.nodes[start_id].meta.get("package_name") or "").strip()
            attributed_pkg = f"pkg:{name}" if name else None
        candidates: list[ImpactPath] = []
        best_scores: list[float] = []  # 현재 top-k 점수의 min-heap → best_scores[0] 이 하한
        stack: list[tuple[str, list[str], list[VDEdge], float]] = [(start_id, [start_id], [], 1.0)]
        iterations = 0
        HARD_CAP = 500_000

        while stack:
            iterations += 1
            if iterations > HARD_CAP:  # 안전장치: 폭발 방지(부분 결과 반환)
                break
            current, nodes, edges, path_confidence = stack.pop()

            # admissible pruning: 이 분기 최선 상한 < 현재 top-k 하한이면 버림(결과 불변)
            if len(best_scores) == top_k:
                bound = max_weight * path_confidence * ImpactFactor.hop_decay_value(
                    ImpactFactor.dependency_hops(edges)
                )
                if bound < best_scores[0]:
                    continue

            critical = (
                self._critical_by_node.get(current)
                or self._actuator_by_node.get(current)
            )
            if critical and edges:
                path = ImpactPath(
                    target_interface=critical.name,
                    interface_kind=critical.kind,
                    nodes=list(nodes),
                    edges=[edge.to_path_edge() for edge in edges],
                    path_confidence=round(path_confidence, 6),
                    distance=len(edges),
                    inferred_only=self._is_inferred_only_path(edges),
                )
                candidates.append(path)
                score = self.path_score(path)
                if len(best_scores) < top_k:
                    heapq.heappush(best_scores, score)
                elif score > best_scores[0]:
                    heapq.heapreplace(best_scores, score)
                continue

            if len(edges) >= max_depth:
                continue

            for edge in self._adjacency.get(current, []):
                # Traverse only influence-bearing directions:
                # dependency -> consumer, and never subscriber -> topic.
                if edge.kind in {"package_depends_on", "node_subscribes_topic"}:
                    continue
                if edge.dst in nodes:
                    continue
                if (
                    attributed_pkg
                    and edge.kind == "dependency_used_by"
                    and edges
                    and edges[-1].kind == "finding_affects_dependency"
                    and edge.dst != attributed_pkg
                ):
                    continue
                stack.append((edge.dst, nodes + [edge.dst], edges + [edge], path_confidence * edge.confidence))

        candidates.sort(key=lambda path: (-self.path_score(path), path.distance, path.target_interface))
        return candidates[:top_k]

    def path_score(self, path: ImpactPath) -> float:
        hops = ImpactFactor.dependency_hops(path.edges)
        return (
            self.critical_weight(path.target_interface, path.interface_kind)
            * path.path_confidence
            * ImpactFactor.hop_decay_value(hops)
        )

    def critical_weight(self, interface_name: str, interface_kind: str) -> float:
        if interface_kind == "actuator":
            return 1.0 if interface_name in self.actuator_nodes else 0.0

        interface = self._critical_by_node.get(
            f"{interface_kind}:{interface_name}"
        )
        return interface.weight if interface else 0.0

    def _is_inferred_only_path(self, edges: list[VDEdge]) -> bool:
        interface_edges = [edge for edge in edges if edge.dst in self._critical_by_node]
        if not interface_edges:
            return False
        return all(
            edge.inference_method in {InferenceMethod.KEYWORD, InferenceMethod.TYPE_INFERRED}
            for edge in interface_edges
        )

    def _add_type_only_runtime_observations(
        self,
        node_id: str,
        package_name: str,
        item: dict[str, Any],
    ) -> None:
        mappings = _mapping(self.critical_config.get("type_to_interface_mapping"))
        for observation in _list_values(item.get("type_only_interfaces")):
            if not isinstance(observation, dict):
                continue
            message_type = str(observation.get("message_type") or "")
            kind = str(observation.get("kind") or "").lower()
            direction = str(observation.get("direction") or "").lower()
            mapped = False
            for candidate in _list_values(mappings.get(message_type)):
                if not isinstance(candidate, dict):
                    continue
                name = str(candidate.get("name") or "")
                candidate_kind = str(candidate.get("kind") or kind).lower()
                candidate_direction = str(candidate.get("direction") or direction).lower()
                interface = self._critical_by_pair.get((candidate_kind, name))
                edge_kind = _interface_edge_kind(candidate_kind, candidate_direction)
                if interface is None or edge_kind is None:
                    continue
                self.add_node(
                    interface.node_id,
                    interface.kind,
                    {"name": interface.name, "criticality": interface.criticality, "weight": interface.weight},
                )
                self.add_edge(
                    node_id,
                    interface.node_id,
                    edge_kind,
                    INFERENCE_CONFIDENCE[InferenceMethod.TYPE_INFERRED],
                    "type_to_interface_mapping",
                    InferenceMethod.TYPE_INFERRED,
                )
                mapped = True
            if not mapped:
                self._unresolved_type_only.add((package_name, message_type, direction))

    @property
    def runtime_capture_is_partial(self) -> bool:
        return str(self._runtime_capture.get("coverage") or "").lower() == "partial"

    def analysis_limitations(self) -> list[str]:
        limitations: list[str] = []
        if self._restored_from_json:
            limitations.append("serialized graph does not retain the runtime capture scope")
        elif not self._runtime_graph_added:
            limitations.append("static analysis cannot observe runtime-generated interfaces")
        elif self.runtime_capture_is_partial:
            limitations.append("runtime graph capture is partial; absent paths are inconclusive")
        if self._unresolved_type_only:
            limitations.append(
                f"{len(self._unresolved_type_only)} type-only observations were excluded from reachability"
            )
        if self._unresolved_param_defaults:
            limitations.append(
                f"{len(self._unresolved_param_defaults)} parameter-default topics have unresolved direction"
            )
        return limitations

    def has_package(self, package_name: str) -> bool:
        return f"pkg:{package_name}" in self.nodes

    def has_interface_evidence(self) -> bool:
        return any(edge.dst in self._critical_by_node for edge in self.edges)

    def can_verify_not_reachable(self, finding: dict[str, Any]) -> bool:
        """Return whether absence of a path is supported for this finding.

        A critical edge elsewhere in the graph is not negative evidence for a
        particular changed file.  Negative reachability requires a complete
        capture and a structured binding from that finding to a runtime node.
        """
        if self._restored_from_json:
            return False

        affected_paths = [
            str(item.get("path") if isinstance(item, dict) else item).strip()
            for item in _list_values(finding.get("affected_files"))
        ]
        affected_paths.extend(
            str(item.get("path") or "").strip()
            for item in _list_values(finding.get("affected_components"))
            if isinstance(item, dict) and item.get("path")
        )
        artifact_suffixes = {
            ".yaml", ".yml", ".xml", ".sdf", ".model", ".urdf", ".xacro"
        }
        artifact_targeted = bool(finding.get("affected_regions")) or any(
            PurePath(path).suffix.lower() in artifact_suffixes
            or any(
                _artifact_path_matches(path, mapping)
                for mapping, _ in (*self._artifact_consumers, *self._artifact_regions)
            )
            for path in affected_paths
            if path
        )
        # Preserve the established package-level static semantics.  The strict
        # provenance rule is required for file/region findings, where a package
        # may own an artifact that is consumed by a different runtime node.
        if not artifact_targeted:
            return not self.runtime_capture_is_partial and self.has_interface_evidence()
        if not self._runtime_graph_added:
            return False
        coverage = str(self._runtime_capture.get("coverage") or "").lower()
        if coverage not in {"complete", "scoped_complete"}:
            return False
        missing = self._runtime_capture.get("missing_components") or []
        if missing:
            return False
        report_id = str(finding.get("report_id") or "").strip()
        bound_nodes = self._finding_bound_runtime_nodes.get(report_id, set())
        if not bound_nodes:
            return False
        if coverage == "complete":
            return True
        scope = _mapping(self._runtime_capture.get("scope"))
        scoped_nodes = {
            _normalize_node_name(name)
            for name in _list_values(scope.get("nodes"))
            if _normalize_node_name(name)
        }
        scoped_interfaces = {
            str(name).strip()
            for name in _list_values(scope.get("interfaces"))
            if str(name).strip()
        }
        return bool(bound_nodes & scoped_nodes) and bool(scoped_interfaces)

    def coverage_counts(self) -> dict[str, int]:
        explicit = 0
        inferred = 0
        source_call = 0
        type_inferred = 0
        runtime_nodes = 0
        for node in self.nodes.values():
            if node.kind == "node" and node.meta.get("runtime"):
                runtime_nodes += 1
        for edge in self.edges:
            if edge.dst not in self._critical_by_node:
                continue
            if edge.inference_method == InferenceMethod.EXPLICIT:
                explicit += 1
            elif edge.inference_method == InferenceMethod.SOURCE_CALL:
                source_call += 1
            elif edge.inference_method == InferenceMethod.TYPE_INFERRED:
                type_inferred += 1
                inferred += 1
            elif edge.inference_method == InferenceMethod.KEYWORD:
                inferred += 1
        return {
            "packages_in_graph": sum(1 for node in self.nodes.values() if node.kind == "package"),
            "runtime_nodes_observed": runtime_nodes,
            "explicit_interface_edges": explicit,
            "inferred_interface_edges": inferred,
            "source_call_interface_edges": source_call,
            "type_inferred_interface_edges": type_inferred,
            "unresolved_type_only_interfaces": len(self._unresolved_type_only),
            "unresolved_param_default_topics": len(self._unresolved_param_defaults),
        }

    def add_node(self, node_id: str, kind: str, meta: dict[str, Any] | None = None) -> None:
        if node_id not in self.nodes:
            self.nodes[node_id] = VDNode(id=node_id, kind=kind, meta=dict(meta or {}))
            return
        if meta:
            self.nodes[node_id].meta.update(meta)

    def add_edge(
        self,
        src: str,
        dst: str,
        kind: str,
        confidence: float,
        evidence_source: str = "unknown",
        inference_method: InferenceMethod = InferenceMethod.EXPLICIT,
        *,
        evidence: list[dict[str, Any]] | None = None,
        verification_status: str = "UNRESOLVED",
        observation_status: str = "NOT_ASSESSED",
    ) -> None:
        key = (src, dst, kind)
        existing = self._edges_by_key.get(key)
        if existing is not None and not evidence:
            return

        evidence_by_id = {}
        if existing is not None:
            evidence_by_id.update(
                (record["evidence_id"], record) for record in existing.evidence
            )
        for record in evidence or ():
            evidence_by_id.setdefault(record["evidence_id"], dict(record))

        has_contradiction = any(
            record.get("validation") == "CONTRADICTED"
            for record in evidence_by_id.values()
        )
        if existing is not None:
            if has_contradiction:
                existing.verification_status = "UNRESOLVED"
            elif verification_status == "CONFIRMED" or (
                not existing.evidence and existing.verification_status == "UNRESOLVED"
            ):
                existing.verification_status = verification_status
            evidence_types = {record.get("type") for record in evidence_by_id.values()}
            if (
                existing.observation_status != "BOTH"
                and {"SBOM_METADATA", "RUNTIME_ROS_GRAPH"} <= evidence_types
            ):
                # A shared legacy edge key does not establish a shared capture scope.
                existing.observation_status = "NOT_ASSESSED"
            elif existing.observation_status == "NOT_ASSESSED":
                existing.observation_status = observation_status
            existing.evidence[:] = evidence_by_id.values()
            return

        if has_contradiction:
            verification_status = "UNRESOLVED"

        edge = VDEdge(
            src=src,
            dst=dst,
            kind=kind,
            confidence=max(0.0, min(float(confidence), 1.0)),
            evidence_source=evidence_source,
            inference_method=inference_method,
            evidence=list(evidence_by_id.values()),
            verification_status=verification_status,
            observation_status=observation_status,
        )
        self._edges_by_key[key] = edge
        self.edges.append(edge)
        self._adjacency.setdefault(src, []).append(edge)

    def _register_scoped_interface(
        self,
        scope: InterfaceScope,
        edge_key: tuple[str, str, str],
        record: dict[str, Any],
    ) -> None:
        records = self._scoped_interface_records.setdefault(scope, {})
        record_key = (edge_key, record["evidence_id"])
        if record_key in records:
            return

        # Match the full scoped relationship without unifying the legacy node IDs.
        for (other_key, _), other in records.items():
            if other["observed"] == record["observed"]:
                continue
            for key, counterpart in ((edge_key, other), (other_key, record)):
                edge = self._edges_by_key[key]
                self.add_edge(*key, edge.confidence, evidence=[counterpart])
                edge.observation_status = "BOTH"
        records[record_key] = record

    def to_dict(self) -> dict[str, Any]:
        return {
            "nodes": [
                {"id": node.id, "kind": node.kind, "meta": node.meta}
                for node in self.nodes.values()
            ],
            "edges": [
                {
                    "src": edge.src,
                    "dst": edge.dst,
                    "kind": edge.kind,
                    "confidence": edge.confidence,
                    "evidence_source": edge.evidence_source,
                    "inference_method": edge.inference_method.value,
                    "evidence": edge.evidence,
                    "verification_status": edge.verification_status,
                    "observation_status": edge.observation_status,
                }
                for edge in self.edges
            ],
        }

    @classmethod
    def from_dict(
        cls,
        payload: dict[str, Any],
        critical_config: dict[str, Any] | None = None,
    ) -> VDGraph:
        """Restore a graph snapshot; pass the original config for path queries."""
        graph = cls(critical_config)
        graph._restored_from_json = True
        for item in payload.get("nodes", []):
            node_id = item["id"]
            kind = item["kind"]
            meta = _mapping(item.get("meta"))
            graph.add_node(node_id, kind, meta)
            if kind == "node" and meta.get("actuator"):
                node_name = _optional_text(meta.get("name"))
                if node_name:
                    graph.actuator_nodes.add(node_name)
                    graph._register_actuator(node_id, node_name)

        for item in payload.get("edges", []):
            graph.add_edge(
                item["src"],
                item["dst"],
                item["kind"],
                float(item.get("confidence", 1.0)),
                item.get("evidence_source", "unknown"),
                InferenceMethod(item.get("inference_method", "explicit")),
                evidence=item.get("evidence"),
                verification_status=item.get("verification_status") or "UNRESOLVED",
                observation_status=item.get("observation_status") or "NOT_ASSESSED",
            )
        return graph

    def _register_actuator(self, node_id: str, node_name: str) -> None:
        self._actuator_by_node[node_id] = CriticalInterface(
            name=node_name,
            kind="actuator",
            criticality="critical",
            weight=1.0,
        )

    def _add_package(
        self,
        pkg: dict[str, Any],
        package_index: int,
        artifact: str,
    ) -> None:
        pkg_name = str(pkg.get("name") or pkg.get("package_name") or "").strip()
        if not pkg_name:
            return

        pkg_id = f"pkg:{pkg_name}"
        self.add_node(pkg_id, "package", {"name": pkg_name, "ecosystem": pkg.get("ecosystem", "unknown")})

        surface = _mapping(pkg.get("runtime_surface"))
        install_metadata = _mapping(pkg.get("install_metadata"))

        package_locator = f"$.packages[{package_index}]"
        node_ids = self._add_executables(
            pkg_id, pkg_name, surface, install_metadata, artifact, package_locator
        )
        node_ids |= self._add_launch_files(
            pkg_id, pkg_name, surface, artifact, package_locator
        )
        configured_node_ids = self._add_configured_nodes(pkg_id, pkg_name)
        composition_host_ids = self._add_configured_plugin_composition(
            pkg_id, pkg_name
        )
        self._add_plugins(pkg_id, pkg_name, surface, artifact, package_locator)
        self._add_dependencies(pkg_id, pkg, artifact, package_locator)

        inferred_interfaces = _infer_critical_interfaces(
            pkg, surface, install_metadata, self.critical_interfaces
        )
        for topic in _list_values(surface.get("param_default_topics")):
            if topic:
                self._unresolved_param_defaults.add((pkg_name, str(topic)))

        # A package-level source observation may be assigned to a configured
        # node only when the approved map leaves exactly one possible owner.
        # Multiple candidates stay package-scoped instead of being guessed.
        mapped_interface_sources = (
            configured_node_ids if len(configured_node_ids) == 1 else set()
        )
        interface_sources = (
            composition_host_ids
            or mapped_interface_sources
            or node_ids
            or {pkg_id}
        )
        for node_id in interface_sources:
            node_name = self._configured_node_name(node_id)
            explicit_interfaces = _extract_interface_observations(
                pkg,
                self.critical_interfaces,
                node_name=node_name,
                effective_remappings=self._effective_remappings,
            )
            self._add_type_only_runtime_observations(node_id, pkg_name, surface)
            for observation in explicit_interfaces:
                locator = f"{package_locator}{observation.locator}"
                static_evidence = {
                    "evidence_id": (
                        f"ev:stage2-interface:{artifact}:{locator}:{observation.run_id or ''}:"
                        f"{node_id}:{observation.interface.node_id}"
                    ),
                    "type": "SBOM_METADATA",
                    "artifact": artifact,
                    "locator": locator,
                    "observed": False,
                    "run_id": observation.run_id,
                    "collected_at": None,
                    "validation": "UNVERIFIED",
                }
                self._add_interface_edge(
                    node_id,
                    observation.interface,
                    observation.confidence,
                    observation.method,
                    observation.direction,
                    observation.evidence,
                    declared_name=observation.declared_name,
                    evidence_records=[static_evidence],
                    verification_status="POSSIBLE",
                    observation_status="STATIC_ONLY",
                )
                edge_kind = _interface_edge_kind(observation.interface.kind, observation.direction)
                if (
                    edge_kind
                    and observation.run_id
                    and observation.recorded_node
                    and observation.recorded_node.startswith("/")
                    and observation.recorded_node == node_name
                    and observation.declared_name == observation.interface.name
                ):
                    scope = InterfaceScope(
                        pkg_name,
                        observation.recorded_node,
                        edge_kind,
                        observation.interface.node_id,
                        observation.run_id,
                        observation.launch_profile,
                    )
                    self._register_scoped_interface(
                        scope, (node_id, observation.interface.node_id, edge_kind), static_evidence
                    )
            for interface, matched_fields in inferred_interfaces.items():
                if interface.node_id in {
                    observation.interface.node_id
                    for observation in explicit_interfaces
                }:
                    continue
                evidence_records = []
                for field_name in matched_fields:
                    locator = f"{package_locator}.{field_name}"
                    evidence_records.append(
                        {
                            "evidence_id": f"ev:keyword:{artifact}:{locator}:{node_id}:{interface.node_id}",
                            "type": "INFERRED",
                            "artifact": artifact,
                            "locator": locator,
                            "observed": False,
                            "run_id": None,
                            "collected_at": None,
                            "validation": "UNVERIFIED",
                        }
                    )
                self._add_interface_edge(
                    node_id,
                    interface,
                    INFERENCE_CONFIDENCE[InferenceMethod.KEYWORD],
                    InferenceMethod.KEYWORD,
                    "publish",
                    "keyword",
                    evidence_records=evidence_records,
                    verification_status="POSSIBLE",
                )

    def _add_configured_nodes(
        self,
        pkg_id: str,
        pkg_name: str,
    ) -> set[str]:
        """Add only nodes explicitly listed in the approved node-package map."""
        node_ids: set[str] = set()
        for node_name, mappings in self._configured_nodes_by_package.get(pkg_name, {}).items():
            node_id = _configured_node_id(node_name, pkg_name)
            self.add_node(
                node_id,
                "node",
                {
                    "name": node_name,
                    "package": pkg_name,
                    "configured": True,
                    "mapping_source": "node_package_map_config",
                },
            )
            evidence = [
                mapping.to_evidence(
                    pkg_id, node_id, "UNVERIFIED", artifact=self._evidence_artifact("node_package_map")
                )
                for mapping in mappings
            ]
            verification_status = (
                "UNRESOLVED"
                if len(self._configured_packages_by_node[node_name]) > 1
                else "POSSIBLE"
            )
            self.add_edge(
                pkg_id,
                node_id,
                "package_runs_node",
                1.0,
                "node_package_map_config",
                InferenceMethod.EXPLICIT,
                evidence=evidence,
                verification_status=verification_status,
                observation_status="STATIC_ONLY",
            )
            node_ids.add(node_id)
        return node_ids

    def _scoped_node_binding_evidence(
        self,
        package_name: str,
        node_name: str,
        node_id: str,
        run_id: str,
        launch_profile: str | None,
    ) -> list[dict[str, Any]]:
        # Unscoped candidates can make ownership ambiguous, but only an
        # independently verified entry for this run can confirm ownership.
        applicable: dict[str, list[NodePackageMapping]] = {}
        for owner in self._configured_packages_by_node.get(node_name, ()):
            matches = [
                mapping
                for mapping in self._configured_nodes_by_package[owner][node_name]
                if mapping.run_id in (None, run_id)
                and mapping.launch_profile in (None, launch_profile)
            ]
            if matches:
                applicable[owner] = matches

        if set(applicable) != {package_name}:
            return []

        return [
            mapping.to_evidence(
                f"pkg:{package_name}", node_id, mapping.validation,
                artifact=self._evidence_artifact("node_package_map"),
            )
            for mapping in applicable[package_name]
            if mapping.node_name == node_name
            and mapping.run_id == run_id
            and mapping.validation in {"VERIFIED", "CONTRADICTED"}
        ]

    def _configured_node_name(self, node_id: str) -> str | None:
        node = self.nodes.get(node_id)
        if node is None or node.kind != "node":
            return None
        return _normalize_node_name(node.meta.get("name"))

    def _add_executables(
        self,
        pkg_id: str,
        pkg_name: str,
        surface: dict[str, Any],
        install_metadata: dict[str, Any],
        artifact: str,
        package_locator: str,
    ) -> set[str]:
        node_ids: set[str] = set()
        inventory = surface.get("executables")
        source_field = "runtime_surface"
        if not _list_values(inventory):
            inventory = install_metadata.get("executables")
            source_field = "install_metadata"

        for index, executable in enumerate(_list_values(inventory)):
            executable_name = _name_from_path(executable)
            exe_id = f"exe:{pkg_name}:{executable_name}"
            node_id = f"node:{pkg_name}:{_node_name(executable_name)}"
            self.add_node(exe_id, "executable", {"name": executable_name, "package": pkg_name})
            self.add_node(node_id, "node", {"name": _node_name(executable_name), "package": pkg_name})

            ownership_records = []
            execution_records = []
            ownership_status = "UNRESOLVED"
            execution_status = "UNRESOLVED"
            if isinstance(executable, str) and executable.strip():
                locator = f"{package_locator}.{source_field}.executables"
                if isinstance(inventory, (list, tuple)):
                    locator += f"[{index}]"

                # The collectors enumerate executables under lib/<package>.
                # The install inventory stores the basename and its owning package.
                executable_path = PurePosixPath(executable.strip().replace("\\", "/"))
                path_parts = executable_path.parts
                owned_by_path = (
                    len(path_parts) > 2
                    and path_parts[:2] == ("lib", pkg_name)
                    and ".." not in path_parts
                )
                owned_by_inventory = (
                    source_field == "install_metadata"
                    and install_metadata.get("name") == pkg_name
                    and len(path_parts) == 1
                    and executable_path.name not in {"", ".."}
                )
                ownership_verified = owned_by_path or owned_by_inventory
                ownership_status = "CONFIRMED" if ownership_verified else "POSSIBLE"
                execution_status = "POSSIBLE"
                ownership_record = {
                    "evidence_id": f"ev:executable-owner:{artifact}:{locator}:{pkg_id}:{exe_id}",
                    "type": "SBOM_METADATA",
                    "artifact": artifact,
                    "locator": locator,
                    "observed": False,
                    "run_id": None,
                    "collected_at": None,
                    "validation": "VERIFIED" if ownership_verified else "UNVERIFIED",
                }
                ownership_records.append(ownership_record)
                execution_records.append(
                    {
                        **ownership_record,
                        "evidence_id": f"ev:executable-name:{artifact}:{locator}:{exe_id}:{node_id}",
                        "type": "INFERRED",
                        "validation": "UNVERIFIED",
                    }
                )

            self.add_edge(
                pkg_id,
                exe_id,
                "package_has_executable",
                1.0,
                "stage2_runtime_surface",
                InferenceMethod.EXPLICIT,
                evidence=ownership_records,
                verification_status=ownership_status,
                observation_status="STATIC_ONLY" if ownership_records else "NOT_ASSESSED",
            )
            self.add_edge(
                exe_id,
                node_id,
                "executable_runs_node",
                0.7,
                "executable_name",
                InferenceMethod.SOURCE_CALL,
                evidence=execution_records,
                verification_status=execution_status,
            )
            node_ids.add(node_id)
        return node_ids

    def _add_launch_files(
        self,
        pkg_id: str,
        pkg_name: str,
        surface: dict[str, Any],
        artifact: str,
        package_locator: str,
    ) -> set[str]:
        node_ids: set[str] = set()
        for launch_file, locator in _located_values(
            surface.get("launch_files"), f"{package_locator}.runtime_surface.launch_files"
        ):
            launch_name = _name_from_path(launch_file)
            launch_id = f"launch:{pkg_name}:{launch_name}"
            node_id = f"node:{pkg_name}:{_node_name(launch_name)}"
            self.add_node(launch_id, "launch", {"path": str(launch_file), "package": pkg_name})
            self.add_node(node_id, "node", {"name": _node_name(launch_name), "package": pkg_name})

            launch_path = _optional_text(launch_file)
            ownership_evidence = []
            startup_evidence = []
            ownership_status = "UNRESOLVED"
            if launch_path:
                parts = PurePosixPath(launch_path.replace("\\", "/")).parts
                ownership_verified = (
                    len(parts) > 3
                    and parts[:3] == ("share", pkg_name, "launch")
                    and ".." not in parts
                )
                ownership_status = "CONFIRMED" if ownership_verified else "POSSIBLE"
                ownership_evidence.append(
                    _stage2_evidence(
                        artifact, locator, "package_has_launch", pkg_id, launch_id,
                        verified=ownership_verified,
                    )
                )
                # The legacy node is derived from the filename; the file inventory
                # does not establish the node declaration or a runtime start.
                startup_evidence.append(
                    _stage2_evidence(
                        artifact, locator, "launch_starts_node", launch_id, node_id,
                        evidence_type="INFERRED",
                    )
                )
            self.add_edge(
                pkg_id, launch_id, "package_has_launch", 1.0,
                "stage2_runtime_surface", InferenceMethod.EXPLICIT,
                evidence=ownership_evidence,
                verification_status=ownership_status,
                observation_status="STATIC_ONLY" if ownership_evidence else "NOT_ASSESSED",
            )
            self.add_edge(
                launch_id, node_id, "launch_starts_node", 0.8,
                "launch_file", InferenceMethod.LAUNCH,
                evidence=startup_evidence,
                verification_status="POSSIBLE" if startup_evidence else "UNRESOLVED",
            )
            node_ids.add(node_id)
        return node_ids

    def _add_plugins(
        self,
        pkg_id: str,
        pkg_name: str,
        surface: dict[str, Any],
        artifact: str,
        package_locator: str,
    ) -> None:
        for field_name in ("plugin_libraries", "plugin_xml_files"):
            for plugin, locator in _located_values(
                surface.get(field_name), f"{package_locator}.runtime_surface.{field_name}"
            ):
                plugin_name = _name_from_path(plugin)
                plugin_id = f"plugin:{pkg_name}:{plugin_name}"
                self.add_node(plugin_id, "plugin", {"name": plugin_name, "package": pkg_name})
                evidence = []
                if _optional_text(plugin):
                    evidence.append(
                        _stage2_evidence(
                            artifact, locator, "plugin_loaded_by_package", pkg_id, plugin_id,
                            evidence_type="PLUGIN_METADATA",
                        )
                    )
                self.add_edge(
                    pkg_id, plugin_id, "plugin_loaded_by_package", 0.6,
                    "stage2_runtime_surface", InferenceMethod.PLUGIN,
                    evidence=evidence,
                    verification_status="POSSIBLE" if evidence else "UNRESOLVED",
                    observation_status="STATIC_ONLY" if evidence else "NOT_ASSESSED",
                )

    def _add_configured_plugin_composition(
        self,
        pkg_id: str,
        pkg_name: str,
    ) -> set[str]:
        """Connect configured plugin classes to their host ROS node."""
        composition = _mapping(
            self.critical_config.get("plugin_composition")
        )
        host_ids: set[str] = set()
        mappings = composition.get("mappings")

        for index, item in enumerate(_list_values(mappings)):
            if not isinstance(item, dict):
                continue
            plugin_package = str(
                item.get("plugin_package") or ""
            ).strip()
            if plugin_package != pkg_name:
                continue

            plugin_class = str(
                item.get("plugin_class") or ""
            ).strip()
            plugin_alias = str(
                item.get("plugin_alias") or ""
            ).strip()
            host_package = str(
                item.get("host_package") or ""
            ).strip()
            host_node = str(
                item.get("host_node") or ""
            ).strip()

            if not plugin_class or not host_package or not host_node:
                continue

            host_name = _node_name(
                host_node.rstrip("/").rsplit("/", 1)[-1]
            )
            plugin_id = f"plugin:{pkg_name}:{plugin_class}"
            host_id = f"node:{host_package}:{host_name}"

            self.add_node(
                plugin_id,
                "plugin",
                {
                    "name": plugin_alias or plugin_class,
                    "class": plugin_class,
                    "package": pkg_name,
                    "configured": True,
                },
            )
            self.add_node(
                host_id,
                "node",
                {
                    "name": host_name,
                    "package": host_package,
                    "configured": True,
                },
            )
            locator = "$.plugin_composition.mappings"
            if isinstance(mappings, (list, tuple)):
                locator += f"[{index}]"
            run_id = item.get("run_id")
            mapping_record = {
                "type": "PLUGIN_METADATA",
                "artifact": "critical_config",
                "locator": locator,
                "observed": False,
                "run_id": run_id if isinstance(run_id, str) and run_id else None,
                "collected_at": None,
                "validation": "UNVERIFIED",
            }
            provision_record = {
                **mapping_record,
                "evidence_id": f"ev:plugin-provision:{locator}:{pkg_id}:{plugin_id}",
            }
            host_record = {
                **mapping_record,
                "evidence_id": f"ev:plugin-host:{locator}:{plugin_id}:{host_id}",
            }
            # The legacy host ID uses a basename and cannot establish a
            # qualified node identity when the configuration names a namespace.
            host_status = (
                "POSSIBLE"
                if host_name and "/" not in host_node.strip("/")
                else "UNRESOLVED"
            )
            self.add_edge(
                pkg_id,
                plugin_id,
                "package_provides_plugin",
                1.0,
                "plugin_composition_config",
                InferenceMethod.PLUGIN,
                evidence=[provision_record],
                verification_status="POSSIBLE",
                observation_status="STATIC_ONLY",
            )
            self.add_edge(
                plugin_id,
                host_id,
                "plugin_loaded_by_node",
                1.0,
                "plugin_composition_config",
                InferenceMethod.PLUGIN,
                evidence=[host_record],
                verification_status=host_status,
                observation_status="STATIC_ONLY",
            )
            if host_status == "UNRESOLVED":
                host_edge = self._edges_by_key[(plugin_id, host_id, "plugin_loaded_by_node")]
                host_edge.verification_status = "UNRESOLVED"
            host_ids.add(host_id)

        return host_ids

    def _add_dependencies(
        self,
        pkg_id: str,
        pkg: dict[str, Any],
        artifact: str,
        package_locator: str,
    ) -> None:
        for dep, locator in _located_dependencies(pkg, package_locator):
            dep_id = _dependency_id(dep)
            if not dep_id:
                continue
            self.add_node(dep_id, "dependency", {"name": _dependency_name(dep), "purl": _dependency_purl(dep)})
            for src, dst, relation in (
                (pkg_id, dep_id, "package_depends_on"),
                (dep_id, pkg_id, "dependency_used_by"),
            ):
                self.add_edge(
                    src, dst, relation, 0.9, "stage2_dependencies", InferenceMethod.EXPLICIT,
                    evidence=[_stage2_evidence(artifact, locator, relation, src, dst)],
                    verification_status="POSSIBLE",
                    observation_status="STATIC_ONLY",
                )

    def _add_finding_file_edges(
        self,
        finding_id: str,
        finding: dict[str, Any],
        pkg_name: str,
        source: FindingEvidenceSource,
    ) -> set[str]:
        file_nodes: set[str] = set()
        files = finding.get("affected_files")
        for index, item in enumerate(_list_values(files)):
            path_value = item.get("path") if isinstance(item, dict) else item
            path = str(path_value).strip()
            if not path:
                continue
            file_id = f"file:{pkg_name}:{path}"
            file_nodes.add(file_id)
            self.add_node(file_id, "file", {"path": path, "package": pkg_name})
            field = "affected_files"
            if isinstance(files, (list, tuple)):
                field += f"[{index}]"
            if isinstance(item, dict) and "path" in item:
                field += ".path"
            verified = isinstance(path_value, str)
            self.add_edge(
                finding_id, file_id, "finding_affects_file", _confidence(finding, 1.0),
                "stage4_affected_files", InferenceMethod.EXPLICIT,
                evidence=[source.record(field, finding_id, file_id, verified=verified)],
                verification_status="CONFIRMED" if verified else "UNRESOLVED",
            )
            pkg_id = f"pkg:{pkg_name}"
            self.add_edge(
                file_id, pkg_id, "file_belongs_to_package", 1.0,
                "stage4_affected_files", InferenceMethod.EXPLICIT,
                evidence=[source.record(field, file_id, pkg_id)],
                verification_status="POSSIBLE" if verified and self.has_package(pkg_name) else "UNRESOLVED",
            )
            self._add_artifact_consumer_edges(file_id, path, finding, source)
            self._add_artifact_region_edges(file_id, path, finding, source)
        return file_nodes

    def _add_artifact_consumer_edges(
        self,
        file_id: str,
        path: str,
        finding: dict[str, Any],
        source: FindingEvidenceSource,
    ) -> None:
        artifact = EvidenceArtifact(self._evidence_artifact("artifact_consumer_map"))
        for mapping, locator in self._artifact_consumers:
            if not _artifact_path_matches(path, mapping):
                continue
            node_id = self._resolve_consumer_node(mapping, artifact, locator)
            if node_id is None:
                continue

            relation = str(mapping.get("relationship") or "configuration_consumed_by_node")
            observed = (
                self._observed_binding_records(
                    file_id, path, node_id, finding_run_id=source.run_id,
                    mapping_run_id=_optional_text(mapping.get("run_id")),
                )
                if relation == "configuration_consumed_by_node" else []
            )
            self.add_edge(
                file_id,
                node_id,
                relation,
                _confidence(mapping, 1.0),
                str(mapping.get("evidence") or "artifact_consumer_map"),
                InferenceMethod.EXPLICIT,
                evidence=[artifact.record("STATIC_LAUNCH_CONFIG", locator, file_id, node_id), *observed],
                verification_status="CONFIRMED" if observed else "POSSIBLE",
                observation_status="NOT_ASSESSED" if observed else "STATIC_ONLY",
            )
            self._record_runtime_binding(finding, node_id)

    def _add_artifact_region_edges(
        self,
        file_id: str,
        path: str,
        finding: dict[str, Any],
        source: FindingEvidenceSource,
    ) -> None:
        affected: dict[str, list[tuple[str, bool]]] = {}
        for item, field in _located_values(finding.get("affected_regions"), "affected_regions"):
            if not isinstance(item, dict) or not _affected_region_matches_path(path, item):
                continue
            region_id = str(item.get("region_id") or "").strip()
            if region_id:
                region_path = _optional_text(item.get("file"))
                exact_path = bool(region_path and PurePath(region_path) == PurePath(path))
                affected.setdefault(region_id, []).append((field, exact_path))
        if not affected:
            return

        artifact_source = EvidenceArtifact(self._evidence_artifact("artifact_region_map"))
        for artifact, artifact_locator in self._artifact_regions:
            if not _artifact_path_matches(path, artifact):
                continue
            for region, locator in _located_values(artifact.get("regions"), f"{artifact_locator}.regions"):
                if not isinstance(region, dict):
                    continue
                region_id = str(region.get("region_id") or "").strip()
                if region_id not in affected:
                    continue
                region_node_id = f"region:{file_id}:{region_id}"
                self.add_node(
                    region_node_id,
                    "artifact_region",
                    {
                        "region_id": region_id,
                        "path": path,
                        "owner_package": artifact.get("owner_package"),
                    },
                )
                affected_records = [
                    source.record(field, file_id, region_node_id, verified=exact)
                    for field, exact in affected[region_id]
                ]
                self.add_edge(
                    file_id,
                    region_node_id,
                    "file_contains_affected_region",
                    1.0,
                    "stage4_affected_regions",
                    InferenceMethod.EXPLICIT,
                    evidence=[
                        *affected_records,
                        artifact_source.record("STATIC_LAUNCH_CONFIG", locator, file_id, region_node_id),
                    ],
                    verification_status=(
                        "CONFIRMED" if any(exact for _, exact in affected[region_id]) else "POSSIBLE"
                    ),
                    observation_status="STATIC_ONLY",
                )
                node_id = self._resolve_consumer_node(region, artifact_source, locator)
                if node_id is None:
                    continue
                observed = self._observed_binding_records(
                    region_node_id, path, node_id, region_id,
                    finding_run_id=source.run_id, mapping_run_id=_optional_text(region.get("run_id")),
                )
                self.add_edge(
                    region_node_id,
                    node_id,
                    "artifact_region_loaded_by_node",
                    _confidence(region, 1.0),
                    str(region.get("evidence") or "artifact_region_map"),
                    InferenceMethod.EXPLICIT,
                    evidence=[
                        artifact_source.record("STATIC_LAUNCH_CONFIG", locator, region_node_id, node_id),
                        *observed,
                    ],
                    verification_status="CONFIRMED" if observed else "POSSIBLE",
                    observation_status="NOT_ASSESSED" if observed else "STATIC_ONLY",
                )
                self._record_runtime_binding(finding, node_id)

    def _resolve_consumer_node(
        self, mapping: dict[str, Any], artifact: EvidenceArtifact, locator: str
    ) -> str | None:
        node_name = _normalize_node_name(mapping.get("consumer_node"))
        package_name = str(mapping.get("consumer_package") or "").strip()
        if not node_name or not package_name:
            return None

        for node_id, node in self.nodes.items():
            if node.kind != "node":
                continue
            if _normalize_node_name(node.meta.get("name")) != node_name:
                continue
            if str(node.meta.get("package") or "").strip() != package_name:
                continue
            return node_id

        pkg_id = f"pkg:{package_name}"
        node_id = _configured_node_id(node_name, package_name)
        self.add_node(pkg_id, "package", {"name": package_name})
        self.add_node(
            node_id,
            "node",
            {
                "name": node_name,
                "package": package_name,
                "configured": True,
                "mapping_source": "artifact_provenance_config",
            },
        )
        self.add_edge(
            pkg_id,
            node_id,
            "package_runs_node",
            1.0,
            "artifact_provenance_config",
            InferenceMethod.EXPLICIT,
            evidence=[artifact.record("STATIC_LAUNCH_CONFIG", locator, pkg_id, node_id)],
            verification_status="POSSIBLE",
            observation_status="STATIC_ONLY",
        )
        return node_id

    def _record_observed_artifact_bindings(
        self,
        node: dict[str, Any],
        node_id: str,
        node_locator: str,
        artifact: EvidenceArtifact,
    ) -> None:
        # Only a capture of the actual artifact use can corroborate the map.
        for item, locator in _located_values(node.get("artifact_bindings"), f"{node_locator}.artifact_bindings"):
            if not isinstance(item, dict) or item.get("observed") is not True:
                continue
            path = _optional_text(item.get("path"))
            if not path or not PurePosixPath(path).is_absolute():
                continue
            region_id = _optional_text(item.get("region_id"))
            self._observed_artifact_bindings.setdefault(
                (node_id, PurePosixPath(path), region_id), []
            ).append((artifact, locator))

    def _observed_binding_records(
        self,
        src: str,
        path: str,
        node_id: str,
        region_id: str | None = None,
        *,
        finding_run_id: str | None = None,
        mapping_run_id: str | None = None,
    ) -> list[dict[str, Any]]:
        required_runs = {run for run in (finding_run_id, mapping_run_id) if run}
        return [
            artifact.record("RUNTIME_ROS_GRAPH", locator, src, node_id, observed=True)
            for artifact, locator in self._observed_artifact_bindings.get(
                (node_id, PurePosixPath(path), region_id), ()
            )
            if not required_runs or required_runs == {artifact.run_id}
        ]

    def _record_runtime_binding(
        self,
        finding: dict[str, Any],
        node_id: str,
    ) -> None:
        node = self.nodes.get(node_id)
        if node is None or not node.meta.get("runtime"):
            return
        report_id = str(finding.get("report_id") or "").strip()
        node_name = _normalize_node_name(node.meta.get("name"))
        if report_id and node_name:
            self._finding_bound_runtime_nodes.setdefault(report_id, set()).add(
                node_name
            )

    def _add_finding_component_edges(
        self,
        finding_id: str,
        finding: dict[str, Any],
        pkg_name: str,
        source: FindingEvidenceSource,
    ) -> set[str]:
        component_nodes: set[str] = set()
        components = finding.get("affected_components")
        pkg_id = f"pkg:{pkg_name}"
        package_status = "POSSIBLE" if self.has_package(pkg_name) else "UNRESOLVED"
        for index, component in enumerate(_list_values(components)):
            if not isinstance(component, dict):
                continue
            field = "affected_components"
            if isinstance(components, (list, tuple)):
                field += f"[{index}]"
            component_type = str(component.get("type") or "")
            if component_type in {"dependency", "pip_dependency", "apt_dependency", "ros_dependency"}:
                dep_id = _dependency_id(component)
                if not dep_id:
                    continue
                component_nodes.add(dep_id)
                self.add_node(dep_id, "dependency", {"name": _dependency_name(component), "purl": _dependency_purl(component)})
                declared_identity = (
                    component.get("purl")
                    or component.get("name")
                    or component.get("package")
                    or component.get("package_name")
                )
                verified = bool(_optional_text(declared_identity))
                self.add_edge(
                    finding_id, dep_id, "finding_affects_dependency", _confidence(finding, 1.0),
                    "stage4_affected_components", InferenceMethod.EXPLICIT,
                    evidence=[source.record(field, finding_id, dep_id, verified=verified)],
                    verification_status="CONFIRMED" if verified else "UNRESOLVED",
                )
                self.add_edge(
                    dep_id, pkg_id, "dependency_used_by", 0.9,
                    "stage4_affected_components", InferenceMethod.EXPLICIT,
                    evidence=[source.record(field, dep_id, pkg_id)],
                    verification_status=package_status if verified else "UNRESOLVED",
                )
            elif component.get("path"):
                path = str(component["path"])
                file_id = f"file:{pkg_name}:{path}"
                component_nodes.add(file_id)
                self.add_node(file_id, "file", {"path": path, "package": pkg_name, "symbol": component.get("symbol")})
                verified = bool(_optional_text(component["path"]))
                self.add_edge(
                    finding_id, file_id, "finding_affects_file", _confidence(finding, 1.0),
                    "stage4_affected_components", InferenceMethod.EXPLICIT,
                    evidence=[source.record(f"{field}.path", finding_id, file_id, verified=verified)],
                    verification_status="CONFIRMED" if verified else "UNRESOLVED",
                )
                self.add_edge(
                    file_id, pkg_id, "file_belongs_to_package", 1.0,
                    "stage4_affected_components", InferenceMethod.EXPLICIT,
                    evidence=[source.record(f"{field}.path", file_id, pkg_id)],
                    verification_status=package_status if verified else "UNRESOLVED",
                )
        return component_nodes

    def _add_interface_edge(
        self,
        src: str,
        interface: CriticalInterface,
        confidence: float,
        method: InferenceMethod,
        direction: str,
        evidence: str,
        declared_name: str | None = None,
        *,
        evidence_records: list[dict[str, Any]] | None = None,
        verification_status: str = "UNRESOLVED",
        observation_status: str = "NOT_ASSESSED",
    ) -> None:
        self.add_node(
            interface.node_id,
            interface.kind,
            {"name": interface.name, "criticality": interface.criticality, "weight": interface.weight},
        )
        edge_kind = _interface_edge_kind(interface.kind, direction)
        if edge_kind is None:
            return
        raw_name = str(declared_name or interface.name)
        if raw_name == interface.name:
            self.add_edge(
                src,
                interface.node_id,
                edge_kind,
                confidence,
                evidence,
                method,
                evidence=evidence_records,
                verification_status=verification_status,
                observation_status=observation_status,
            )
            return

        # Keep the declared name auditable without accidentally treating it as
        # a critical endpoint before the configured remapping is applied.
        observed_id = f"observed:{interface.kind}:{src}:{raw_name}"
        self.add_node(
            observed_id,
            interface.kind,
            {
                "name": raw_name,
                "declared_name": raw_name,
                "effective_name": interface.name,
                "configured_remapping": True,
            },
        )
        self.add_edge(
            src,
            observed_id,
            edge_kind,
            confidence,
            evidence,
            method,
            evidence=evidence_records,
            verification_status=verification_status,
            observation_status=observation_status,
        )
        remapping_key = (self._configured_node_name(src) or "", direction.strip().lower(), raw_name)
        rules = self._effective_remappings.get(remapping_key, ())
        remapping_evidence = [
            {
                "evidence_id": f"ev:remap:{rule.locator}:{rule.run_id or ''}:{observed_id}:{interface.node_id}",
                "type": "STATIC_LAUNCH_CONFIG",
                "artifact": "effective_remappings",
                "locator": rule.locator,
                "observed": False,
                "run_id": rule.run_id,
                "collected_at": None,
                "validation": "UNVERIFIED",
            }
            for rule in rules
        ]
        effective_names = {rule.effective_name for rule in rules}
        self.add_edge(
            observed_id,
            interface.node_id,
            f"{interface.kind}_remapped_to",
            1.0,
            "effective_remappings_config",
            InferenceMethod.EXPLICIT,
            evidence=remapping_evidence,
            verification_status="POSSIBLE" if effective_names == {interface.name} else "UNRESOLVED",
            observation_status="STATIC_ONLY" if remapping_evidence else "NOT_ASSESSED",
        )

    def _connect_runtime_critical_alias(
        self,
        observed_id: str,
        observed_name: str,
        kind: str,
        source: str,
        confidence: float = 1.0,
        method: InferenceMethod = InferenceMethod.EXPLICIT,
    ) -> None:
        critical = self._critical_by_pair.get((kind, observed_name))
        if critical is None and _match_base_name_enabled(self.critical_config):
            critical = _find_base_name_match(kind, observed_name, self.critical_interfaces)

        if critical is None or critical.node_id == observed_id:
            return

        self.add_node(
            critical.node_id,
            critical.kind,
            {"name": critical.name, "criticality": critical.criticality, "weight": critical.weight},
        )
        self.add_edge(
            observed_id,
            critical.node_id,
            f"{kind}_remapped_to",
            confidence,
            source,
            method,
            evidence=[
                {
                    "evidence_id": f"ev:critical-alias:{observed_id}:{critical.node_id}",
                    "type": "INFERRED",
                    "artifact": "critical_config",
                    "locator": "$.remapping.match_base_name",
                    "observed": False,
                    "run_id": None,
                    "collected_at": None,
                    "validation": "UNVERIFIED",
                }
            ],
            verification_status="POSSIBLE",
        )


def _load_critical_interfaces(config: dict[str, Any]) -> list[CriticalInterface]:
    interfaces = []
    for item in _list_values(config.get("interfaces")):
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        kind = str(item.get("kind") or "").strip()
        if not name or kind not in {"topic", "service", "action"}:
            continue
        interfaces.append(
            CriticalInterface(
                name=name,
                kind=kind,
                criticality=str(item.get("criticality") or "medium"),
                weight=max(0.0, min(float(item.get("weight", 0.0)), 1.0)),
            )
        )
    return interfaces


def _match_base_name_enabled(config: dict[str, Any]) -> bool:
    remapping = _mapping(config.get("remapping"))
    return bool(remapping.get("match_base_name"))


def _find_base_name_match(
    kind: str,
    observed_name: str,
    critical_interfaces: list[CriticalInterface],
) -> CriticalInterface | None:
    observed_base = _interface_base_name(observed_name)
    for interface in critical_interfaces:
        if interface.kind == kind and _interface_base_name(interface.name) == observed_base:
            return interface
    return None


def _interface_base_name(name: str) -> str:
    return str(name).rstrip("/").rsplit("/", 1)[-1]


def _extract_interface_observations(
    pkg: dict[str, Any],
    critical_interfaces: list[CriticalInterface],
    *,
    node_name: str | None = None,
    effective_remappings: dict[tuple[str, str, str], list[EffectiveRemapping]] | None = None,
) -> list[InterfaceObservation]:
    if _is_test_only_package_name(pkg.get("name") or pkg.get("package_name")):
        return []

    surface = _mapping(pkg.get("runtime_surface"))
    critical_by_pair = {(interface.kind, interface.name): interface for interface in critical_interfaces}
    observations: list[InterfaceObservation] = []
    remappings = effective_remappings or {}

    # C++ extraction records are read before the compatibility lists so their
    # SOURCE_CALL confidence survives a duplicate legacy published_topics value.
    cpp_interfaces = surface.get("cpp_interfaces")
    for index, record in enumerate(_list_values(cpp_interfaces)):
        if not isinstance(record, dict) or record.get("tier") != "literal":
            continue
        kind = str(record.get("kind") or "").lower()
        declared_name = str(record.get("topic") or "")
        direction = str(record.get("direction") or "").lower()
        effective_name = _effective_interface_name(
            node_name,
            direction,
            declared_name,
            remappings,
        )
        interface = critical_by_pair.get((kind, effective_name))
        if interface is not None:
            locator = ".runtime_surface.cpp_interfaces"
            if isinstance(cpp_interfaces, (list, tuple)):
                locator += f"[{index}]"
            observations.append(
                InterfaceObservation(
                    interface=interface,
                    confidence=INFERENCE_CONFIDENCE[
                        InferenceMethod.SOURCE_CALL
                    ],
                    method=InferenceMethod.SOURCE_CALL,
                    direction=direction,
                    evidence="cpp_source_call",
                    declared_name=declared_name,
                    locator=locator,
                    recorded_node=_optional_text(record.get("node")),
                    run_id=_optional_text(record.get("run_id")),
                    launch_profile=_optional_text(record.get("launch_profile")),
                )
            )

    legacy_fields = (
        ("topics", "topic", "publish"),
        ("published_topics", "topic", "publish"),
        ("publishers", "topic", "publish"),
        ("subscriptions", "topic", "subscribe"),
        ("services", "service", "provide"),
        ("service_clients", "service", "call"),
        ("actions", "action", "provide"),
        ("action_servers", "action", "provide"),
        ("action_clients", "action", "call"),
    )
    for source, source_locator in ((pkg, ""), (surface, ".runtime_surface")):
        for key, kind, direction in legacy_fields:
            names = source.get(key)
            for index, name in enumerate(_list_values(names)):
                declared_name = str(name)
                effective_name = _effective_interface_name(
                    node_name,
                    direction,
                    declared_name,
                    remappings,
                )
                interface = critical_by_pair.get(
                    (kind, effective_name)
                )
                if interface is not None:
                    locator = f"{source_locator}.{key}"
                    if isinstance(names, (list, tuple)):
                        locator += f"[{index}]"
                    observations.append(
                        InterfaceObservation(
                            interface=interface,
                            confidence=INFERENCE_CONFIDENCE[
                                InferenceMethod.EXPLICIT
                            ],
                            method=InferenceMethod.EXPLICIT,
                            direction=direction,
                            evidence=f"legacy_stage2:{key}",
                            declared_name=declared_name,
                            locator=locator,
                        )
                    )

    return observations


def _interface_edge_kind(kind: str, direction: str) -> str | None:
    return {
        ("topic", "publish"): "node_publishes_topic",
        ("topic", "subscribe"): "node_subscribes_topic",
        ("service", "provide"): "node_provides_service",
        ("service", "call"): "node_calls_service",
        ("action", "provide"): "node_provides_action",
        ("action", "call"): "node_calls_action",
    }.get((kind, direction))


def _infer_critical_interfaces(
    pkg: dict[str, Any],
    surface: dict[str, Any],
    install_metadata: dict[str, Any],
    critical_interfaces: list[CriticalInterface],
) -> dict[CriticalInterface, list[str]]:
    if _is_test_only_package_name(pkg.get("name") or pkg.get("package_name")):
        return {}

    # Keyword inference is restricted to node-bearing artifacts. Package names,
    # dependency names, and plugin libraries do not prove that this package
    # directly exposes an interface.
    fields = {
        "runtime_surface.executables": surface.get("executables"),
        "runtime_surface.launch_files": surface.get("launch_files"),
        "install_metadata.executables": install_metadata.get("executables"),
    }
    field_text = {
        field_name: " ".join(str(part).lower() for part in _list_values(value) if part)
        for field_name, value in fields.items()
    }

    matches: dict[CriticalInterface, list[str]] = {}
    for interface in critical_interfaces:
        keywords = TOPIC_KEYWORDS.get(interface.name, ())
        matched_fields = [
            field_name
            for field_name, text in field_text.items()
            if any(keyword in text for keyword in keywords)
        ]
        if matched_fields:
            matches[interface] = matched_fields
    return matches


def _located_values(value: Any, locator: str) -> Iterator[tuple[Any, str]]:
    for index, item in enumerate(_list_values(value)):
        item_locator = f"{locator}[{index}]" if isinstance(value, (list, tuple)) else locator
        yield item, item_locator


def _located_dependencies(
    pkg: dict[str, Any], package_locator: str
) -> Iterator[tuple[Any, str]]:
    depends = _mapping(pkg.get("depends"))
    for key in ("exec", "run", "build"):
        yield from _located_values(depends.get(key), f"{package_locator}.depends.{key}")

    source = "classified_deps" if pkg.get("classified_deps") else "resolved_deps"
    dependencies = pkg.get(source) or []
    locator = f"{package_locator}.{source}"
    if isinstance(dependencies, dict):
        for key, value in dependencies.items():
            yield from _located_values(value, f"{locator}[{json.dumps(str(key))}]")
    else:
        yield from _located_values(dependencies, locator)


def _stage2_evidence(
    artifact: str,
    locator: str,
    relation: str,
    src: str,
    dst: str,
    *,
    evidence_type: str = "SBOM_METADATA",
    verified: bool = False,
) -> dict[str, Any]:
    return {
        "evidence_id": f"ev:stage2:{artifact}:{locator}:{relation}:{src}:{dst}",
        "type": evidence_type,
        "artifact": artifact,
        "locator": locator,
        "observed": False,
        "run_id": None,
        "collected_at": None,
        "validation": "VERIFIED" if verified else "UNVERIFIED",
    }


def _dependency_id(value: Any) -> str | None:
    purl = _dependency_purl(value)
    if purl:
        return f"dep:{purl}"
    name = _dependency_name(value)
    return f"dep:{name}" if name else None


def _dependency_name(value: Any) -> str:
    if isinstance(value, dict):
        return str(value.get("name") or value.get("package") or value.get("package_name") or value.get("purl") or "")
    return str(value or "")


def _dependency_purl(value: Any) -> str | None:
    if isinstance(value, dict) and value.get("purl"):
        return str(value["purl"])
    return None


def _mapping(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _load_node_package_map(
    config: dict[str, Any],
) -> dict[str, dict[str, list[NodePackageMapping]]]:
    raw = config.get("node_package_map")
    entries: list[tuple[str, NodePackageMapping]] = []

    if isinstance(raw, dict) and "mappings" not in raw:
        entries.extend(
            (
                str(package_name),
                NodePackageMapping(
                    node_name=str(node_name).strip(),
                    locator=f"$[{json.dumps(str(node_name))}]",
                ),
            )
            for node_name, package_name in raw.items()
        )
    else:
        mappings = _mapping(raw).get("mappings")
        for index, item in enumerate(_list_values(mappings)):
            if not isinstance(item, dict):
                continue
            locator = f"$.mappings[{index}]" if isinstance(mappings, (list, tuple)) else "$.mappings"
            run_id = item.get("run_id")
            launch_profile = item.get("launch_profile")
            validation = item.get("validation")
            entries.append(
                (
                    str(item.get("package") or ""),
                    NodePackageMapping(
                        node_name=str(item.get("node") or "").strip(),
                        locator=locator,
                        run_id=run_id if isinstance(run_id, str) and run_id else None,
                        launch_profile=(
                            launch_profile if isinstance(launch_profile, str) and launch_profile else None
                        ),
                        validation=validation if isinstance(validation, str) else "UNVERIFIED",
                    ),
                )
            )

    by_package: dict[str, dict[str, list[NodePackageMapping]]] = {}
    for package_name, mapping in entries:
        normalized_node = _normalize_node_name(mapping.node_name)
        normalized_package = package_name.strip()
        if not normalized_node or not normalized_package:
            continue
        nodes = by_package.setdefault(normalized_package, {})
        nodes.setdefault(normalized_node, []).append(mapping)

    return by_package


def _load_effective_remappings(
    config: dict[str, Any],
) -> dict[tuple[str, str, str], list[EffectiveRemapping]]:
    raw = config.get("effective_remappings")
    entries = raw if isinstance(raw, list) else _mapping(raw).get("entries")
    locator_prefix = "$" if isinstance(raw, list) else "$.entries"
    remappings: dict[tuple[str, str, str], list[EffectiveRemapping]] = {}
    for index, item in enumerate(_list_values(entries)):
        if not isinstance(item, dict):
            continue
        node_name = _normalize_node_name(item.get("node"))
        direction = str(item.get("direction") or "").strip().lower()
        declared_name = str(item.get("declared") or "").strip()
        effective_name = str(item.get("effective") or "").strip()
        if not node_name or not direction or not declared_name or not effective_name:
            continue
        locator = locator_prefix
        if isinstance(entries, (list, tuple)):
            locator += f"[{index}]"
        run_id = item.get("run_id")
        key = (node_name, direction, declared_name)
        remappings.setdefault(key, []).append(
            EffectiveRemapping(
                effective_name=effective_name,
                locator=locator,
                run_id=run_id if isinstance(run_id, str) and run_id else None,
            )
        )
    return remappings


def _load_artifact_mappings(
    config: dict[str, Any], name: str
) -> tuple[tuple[dict[str, Any], str], ...]:
    raw = _mapping(config.get(name))
    return tuple(
        (dict(item), locator)
        for item, locator in _located_values(raw.get("mappings"), "$.mappings")
        if isinstance(item, dict)
    )


def _is_observed_runtime_source(value: Any) -> bool:
    return isinstance(value, str) and (
        value in {"runtime_ros_graph", "runtime", "week5_live_ros_graph"}
        or re.fullmatch(r"week[0-9]+_run[0-9]+_recorded_node_info", value) is not None
    )


def _observed_package_binding(
    value: Any, package_name: str, node_name: str, run_id: str | None
) -> bool:
    record = _mapping(value)
    executable = _optional_text(record.get("executable"))
    binding_run_id = _optional_text(record.get("run_id"))
    if (
        record.get("observed") is not True
        or record.get("package") != package_name
        or record.get("node") != node_name
        or (binding_run_id is not None and binding_run_id != run_id)
        or not executable
    ):
        return False
    path = PurePosixPath(executable)
    return path.is_absolute() and path.parts[-3:-1] == ("lib", package_name) and ".." not in path.parts


def _artifact_path_matches(path: str, mapping: dict[str, Any]) -> bool:
    expected_path = str(mapping.get("path") or "").strip()
    expected_basename = str(mapping.get("basename") or "").strip()
    normalized = str(PurePath(path))
    if expected_path and normalized == str(PurePath(expected_path)):
        return True
    return bool(expected_basename and PurePath(normalized).name == expected_basename)


def _affected_region_matches_path(
    path: str,
    affected_region: dict[str, Any],
) -> bool:
    region_path = str(affected_region.get("file") or "").strip()
    if not region_path:
        return True
    return (
        str(PurePath(region_path)) == str(PurePath(path))
        or PurePath(region_path).name == PurePath(path).name
    )


def _effective_interface_name(
    node_name: str | None,
    direction: str,
    declared_name: str,
    remappings: dict[tuple[str, str, str], list[EffectiveRemapping]],
) -> str:
    normalized_node = _normalize_node_name(node_name)
    if not normalized_node:
        return declared_name
    rules = remappings.get((normalized_node, direction.strip().lower(), declared_name))
    # Preserve the CRG v2 choice when the file contains repeated declarations.
    return rules[-1].effective_name if rules else declared_name


def _optional_text(value: Any) -> str | None:
    return (value.strip() or None) if isinstance(value, str) else None


def _normalize_node_name(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    return text if text.startswith("/") else f"/{text}"


def _configured_node_id(node_name: str, package_name: str) -> str:
    normalized = _normalize_node_name(node_name)
    local_name = normalized.lstrip("/") or package_name
    return f"node:{package_name}:{local_name}"


def _list_values(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, tuple) or isinstance(value, set):
        return list(value)
    return [value]


def _name_from_path(value: Any) -> str:
    text = str(value)
    try:
        name = PurePath(text).name
    except ValueError:
        name = text.rsplit("/", 1)[-1]
    return name or text


def _node_name(value: str) -> str:
    name = value
    for suffix in (".launch.py", ".py", ".xml", ".so"):
        if name.endswith(suffix):
            name = name[: -len(suffix)]
            break
    return name.replace(" ", "_")


def _runtime_node_id(node_name: str, package_name: str) -> str:
    return f"node:{node_name}" if node_name.startswith("/") else f"node:{package_name}:{_node_name(node_name)}"


def _confidence(value: dict[str, Any], default: float) -> float:
    try:
        return max(0.0, min(float(value.get("confidence", default)), 1.0))
    except (TypeError, ValueError):
        return default

