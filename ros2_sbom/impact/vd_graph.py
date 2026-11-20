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
from dataclasses import dataclass, field
from pathlib import PurePath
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


@dataclass
class VDNode:
    id: str
    kind: str
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass
class VDEdge:
    src: str
    dst: str
    kind: str
    confidence: float
    evidence_source: str = "unknown"
    inference_method: InferenceMethod = InferenceMethod.EXPLICIT

    def to_path_edge(self) -> PathEdge:
        return PathEdge(
            src=self.src,
            dst=self.dst,
            kind=self.kind,
            confidence=self.confidence,
            evidence_source=self.evidence_source,
            inference_method=self.inference_method,
        )


class VDGraph:
    """Vehicle dependency graph for Stage 5 impact analysis."""

    def __init__(self, critical_config: dict[str, Any] | None = None) -> None:
        self.critical_config = critical_config or {}
        self.nodes: dict[str, VDNode] = {}
        self.edges: list[VDEdge] = []
        self._adjacency: dict[str, list[VDEdge]] = {}
        self._edge_keys: set[tuple[str, str, str]] = set()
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
        self._effective_remappings = _load_effective_remappings(
            self.critical_config
        )
        self._artifact_consumers = _load_artifact_consumer_map(
            self.critical_config
        )
        self._artifact_regions = _load_artifact_region_map(
            self.critical_config
        )
        self._runtime_graph_added = False
        self._runtime_capture: dict[str, Any] = {}
        self._unresolved_type_only: set[tuple[str, str, str]] = set()
        self._unresolved_param_defaults: set[tuple[str, str]] = set()
        self._finding_bound_runtime_nodes: dict[str, set[str]] = {}
        # True (default): a dependency finding propagates only through its own
        # package.  False reproduces the pre-Week-7 shared-dependency traversal.
        self.finding_scoped_dependencies = bool(
            self.critical_config.get("finding_scoped_dependencies", True)
        )

    def build_from_stage2(self, stage2_data: dict[str, Any]) -> None:
        for pkg in stage2_data.get("packages", []):
            if isinstance(pkg, dict):
                self._add_package(pkg)

    def add_runtime_graph(self, runtime_graph: dict[str, Any] | None) -> None:
        if not runtime_graph:
            return

        self._runtime_graph_added = True
        self._runtime_capture = _mapping(runtime_graph.get("capture"))

        remappings = {
            str(item.get("from")): str(item.get("to"))
            for item in _list_values(runtime_graph.get("remappings"))
            if isinstance(item, dict) and item.get("from") and item.get("to")
        }
        source = str(runtime_graph.get("source") or "runtime_ros_graph")
        source_method = (
            InferenceMethod.SOURCE_CALL
            if source.startswith("static_")
            else InferenceMethod.EXPLICIT
        )
        source_confidence = INFERENCE_CONFIDENCE[source_method]

        for item in _list_values(runtime_graph.get("nodes")):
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
                self._actuator_by_node[node_id] = CriticalInterface(
                    name=node_name,
                    kind="actuator",
                    criticality="critical",
                    weight=1.0,
                )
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
            self.add_edge(pkg_id, node_id, "package_runs_node", 1.0, source, InferenceMethod.EXPLICIT)

            for key, kind, edge_kind in (
                ("publishers", "topic", "node_publishes_topic"),
                ("subscribers", "topic", "node_subscribes_topic"),
                ("services", "service", "node_provides_service"),
                ("service_clients", "service", "node_calls_service"),
                ("action_servers", "action", "node_provides_action"),
                ("action_clients", "action", "node_calls_action"),
            ):
                for name in _list_values(item.get(key)):
                    raw_name = str(name)
                    interface_name = remappings.get(raw_name, raw_name)
                    interface_id = f"{kind}:{interface_name}"
                    self.add_node(interface_id, kind, {"name": interface_name, "runtime": True})
                    self.add_edge(node_id, interface_id, edge_kind, source_confidence, source, source_method)
                    if edge_kind == "node_subscribes_topic":
                        self.add_edge(
                            interface_id,
                            node_id,
                            "topic_subscribed_by_node",
                            source_confidence,
                            source,
                            source_method,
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

    def add_findings(self, findings: list[dict[str, Any]]) -> dict[str, str]:
        start_nodes: dict[str, str] = {}
        for finding in findings:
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

            file_nodes = self._add_finding_file_edges(finding_id, finding, pkg_name)
            component_nodes = self._add_finding_component_edges(finding_id, finding, pkg_name)
            if not file_nodes and not component_nodes:
                self.add_edge(
                    finding_id,
                    f"pkg:{pkg_name}",
                    "finding_affects_package",
                    _confidence(finding, 1.0),
                    "stage4_finding",
                    InferenceMethod.EXPLICIT,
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
        if not self._runtime_graph_added:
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
                for mapping in (*self._artifact_consumers, *self._artifact_regions)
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
    ) -> None:
        key = (src, dst, kind)
        if key in self._edge_keys:
            return
        self._edge_keys.add(key)
        edge = VDEdge(
            src=src,
            dst=dst,
            kind=kind,
            confidence=max(0.0, min(float(confidence), 1.0)),
            evidence_source=evidence_source,
            inference_method=inference_method,
        )
        self.edges.append(edge)
        self._adjacency.setdefault(src, []).append(edge)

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
                }
                for edge in self.edges
            ],
        }

    def _add_package(self, pkg: dict[str, Any]) -> None:
        pkg_name = str(pkg.get("name") or pkg.get("package_name") or "").strip()
        if not pkg_name:
            return

        pkg_id = f"pkg:{pkg_name}"
        self.add_node(pkg_id, "package", {"name": pkg_name, "ecosystem": pkg.get("ecosystem", "unknown")})

        surface = _mapping(pkg.get("runtime_surface"))
        install_metadata = _mapping(pkg.get("install_metadata"))

        node_ids = self._add_executables(pkg_id, pkg_name, surface, install_metadata)
        node_ids |= self._add_launch_files(pkg_id, pkg_name, surface)
        configured_node_ids = self._add_configured_nodes(pkg_id, pkg_name)
        composition_host_ids = self._add_configured_plugin_composition(
            pkg_id, pkg_name
        )
        self._add_plugins(pkg_id, pkg_name, surface)
        self._add_dependencies(pkg_id, pkg)

        inferred_interfaces = _infer_critical_interfaces(pkg, surface, install_metadata, self.critical_interfaces)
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
                self._add_interface_edge(
                    node_id,
                    observation.interface,
                    observation.confidence,
                    observation.method,
                    observation.direction,
                    observation.evidence,
                    declared_name=observation.declared_name,
                )
            for interface in inferred_interfaces:
                if interface.node_id in {
                    observation.interface.node_id
                    for observation in explicit_interfaces
                }:
                    continue
                self._add_interface_edge(
                    node_id,
                    interface,
                    INFERENCE_CONFIDENCE[InferenceMethod.KEYWORD],
                    InferenceMethod.KEYWORD,
                    "publish",
                    "keyword",
                )

    def _add_configured_nodes(
        self,
        pkg_id: str,
        pkg_name: str,
    ) -> set[str]:
        """Add only nodes explicitly listed in the approved node-package map."""
        node_ids: set[str] = set()
        for node_name in self._configured_nodes_by_package.get(pkg_name, ()):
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
            self.add_edge(
                pkg_id,
                node_id,
                "package_runs_node",
                1.0,
                "node_package_map_config",
                InferenceMethod.EXPLICIT,
            )
            node_ids.add(node_id)
        return node_ids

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
    ) -> set[str]:
        node_ids: set[str] = set()
        executables = _list_values(surface.get("executables")) or _list_values(install_metadata.get("executables"))
        for executable in executables:
            executable_name = _name_from_path(executable)
            exe_id = f"exe:{pkg_name}:{executable_name}"
            node_id = f"node:{pkg_name}:{_node_name(executable_name)}"
            self.add_node(exe_id, "executable", {"name": executable_name, "package": pkg_name})
            self.add_node(node_id, "node", {"name": _node_name(executable_name), "package": pkg_name})
            self.add_edge(pkg_id, exe_id, "package_has_executable", 1.0, "stage2_runtime_surface", InferenceMethod.EXPLICIT)
            self.add_edge(exe_id, node_id, "executable_runs_node", 0.7, "executable_name", InferenceMethod.SOURCE_CALL)
            node_ids.add(node_id)
        return node_ids

    def _add_launch_files(self, pkg_id: str, pkg_name: str, surface: dict[str, Any]) -> set[str]:
        node_ids: set[str] = set()
        for launch_file in _list_values(surface.get("launch_files")):
            launch_name = _name_from_path(launch_file)
            launch_id = f"launch:{pkg_name}:{launch_name}"
            node_id = f"node:{pkg_name}:{_node_name(launch_name)}"
            self.add_node(launch_id, "launch", {"path": str(launch_file), "package": pkg_name})
            self.add_node(node_id, "node", {"name": _node_name(launch_name), "package": pkg_name})
            self.add_edge(pkg_id, launch_id, "package_has_launch", 1.0, "stage2_runtime_surface", InferenceMethod.EXPLICIT)
            self.add_edge(launch_id, node_id, "launch_starts_node", 0.8, "launch_file", InferenceMethod.LAUNCH)
            node_ids.add(node_id)
        return node_ids

    def _add_plugins(self, pkg_id: str, pkg_name: str, surface: dict[str, Any]) -> None:
        for plugin in _list_values(surface.get("plugin_libraries")) + _list_values(surface.get("plugin_xml_files")):
            plugin_name = _name_from_path(plugin)
            plugin_id = f"plugin:{pkg_name}:{plugin_name}"
            self.add_node(plugin_id, "plugin", {"name": plugin_name, "package": pkg_name})
            self.add_edge(pkg_id, plugin_id, "plugin_loaded_by_package", 0.6, "stage2_runtime_surface", InferenceMethod.PLUGIN)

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

        for item in _list_values(composition.get("mappings")):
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
            self.add_edge(
                pkg_id,
                plugin_id,
                "package_provides_plugin",
                1.0,
                "plugin_composition_config",
                InferenceMethod.PLUGIN,
            )
            self.add_edge(
                plugin_id,
                host_id,
                "plugin_loaded_by_node",
                1.0,
                "plugin_composition_config",
                InferenceMethod.PLUGIN,
            )
            host_ids.add(host_id)

        return host_ids

    def _add_dependencies(self, pkg_id: str, pkg: dict[str, Any]) -> None:
        for dep in _dependency_values(pkg):
            dep_id = _dependency_id(dep)
            if not dep_id:
                continue
            self.add_node(dep_id, "dependency", {"name": _dependency_name(dep), "purl": _dependency_purl(dep)})
            self.add_edge(pkg_id, dep_id, "package_depends_on", 0.9, "stage2_dependencies", InferenceMethod.EXPLICIT)
            self.add_edge(dep_id, pkg_id, "dependency_used_by", 0.9, "stage2_dependencies", InferenceMethod.EXPLICIT)

    def _add_finding_file_edges(self, finding_id: str, finding: dict[str, Any], pkg_name: str) -> set[str]:
        file_nodes: set[str] = set()
        for item in _list_values(finding.get("affected_files")):
            path = str(item.get("path") if isinstance(item, dict) else item).strip()
            if not path:
                continue
            file_id = f"file:{pkg_name}:{path}"
            file_nodes.add(file_id)
            self.add_node(file_id, "file", {"path": path, "package": pkg_name})
            self.add_edge(finding_id, file_id, "finding_affects_file", _confidence(finding, 1.0), "stage4_affected_files", InferenceMethod.EXPLICIT)
            self.add_edge(file_id, f"pkg:{pkg_name}", "file_belongs_to_package", 1.0, "stage4_affected_files", InferenceMethod.EXPLICIT)
            self._add_artifact_consumer_edges(
                finding_id, file_id, path, finding
            )
            self._add_artifact_region_edges(
                finding_id, file_id, path, finding
            )
        return file_nodes

    def _add_artifact_consumer_edges(
        self,
        finding_id: str,
        file_id: str,
        path: str,
        finding: dict[str, Any],
    ) -> None:
        for mapping in self._artifact_consumers:
            if not _artifact_path_matches(path, mapping):
                continue
            node_id = self._resolve_consumer_node(mapping)
            if node_id is None:
                continue
            confidence = _confidence(mapping, 1.0)
            self.add_edge(
                file_id,
                node_id,
                str(mapping.get("relationship") or "configuration_consumed_by_node"),
                confidence,
                str(mapping.get("evidence") or "artifact_consumer_map"),
                InferenceMethod.EXPLICIT,
            )
            self._record_runtime_binding(finding, node_id)

    def _add_artifact_region_edges(
        self,
        finding_id: str,
        file_id: str,
        path: str,
        finding: dict[str, Any],
    ) -> None:
        affected = {
            str(item.get("region_id") or "").strip()
            for item in _list_values(finding.get("affected_regions"))
            if isinstance(item, dict)
            and item.get("region_id")
            and _affected_region_matches_path(path, item)
        }
        if not affected:
            return

        for artifact in self._artifact_regions:
            if not _artifact_path_matches(path, artifact):
                continue
            for region in _list_values(artifact.get("regions")):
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
                self.add_edge(
                    file_id,
                    region_node_id,
                    "file_contains_affected_region",
                    1.0,
                    "stage4_affected_regions",
                    InferenceMethod.EXPLICIT,
                )
                node_id = self._resolve_consumer_node(region)
                if node_id is None:
                    continue
                self.add_edge(
                    region_node_id,
                    node_id,
                    "artifact_region_loaded_by_node",
                    _confidence(region, 1.0),
                    str(region.get("evidence") or "artifact_region_map"),
                    InferenceMethod.EXPLICIT,
                )
                self._record_runtime_binding(finding, node_id)

    def _resolve_consumer_node(self, mapping: dict[str, Any]) -> str | None:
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
        )
        return node_id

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

    def _add_finding_component_edges(self, finding_id: str, finding: dict[str, Any], pkg_name: str) -> set[str]:
        component_nodes: set[str] = set()
        for component in _list_values(finding.get("affected_components")):
            if not isinstance(component, dict):
                continue
            component_type = str(component.get("type") or "")
            if component_type in {"dependency", "pip_dependency", "apt_dependency", "ros_dependency"}:
                dep_id = _dependency_id(component)
                if not dep_id:
                    continue
                component_nodes.add(dep_id)
                self.add_node(dep_id, "dependency", {"name": _dependency_name(component), "purl": _dependency_purl(component)})
                self.add_edge(finding_id, dep_id, "finding_affects_dependency", _confidence(finding, 1.0), "stage4_affected_components", InferenceMethod.EXPLICIT)
                self.add_edge(dep_id, f"pkg:{pkg_name}", "dependency_used_by", 0.9, "stage4_affected_components", InferenceMethod.EXPLICIT)
            elif component.get("path"):
                path = str(component["path"])
                file_id = f"file:{pkg_name}:{path}"
                component_nodes.add(file_id)
                self.add_node(file_id, "file", {"path": path, "package": pkg_name, "symbol": component.get("symbol")})
                self.add_edge(finding_id, file_id, "finding_affects_file", _confidence(finding, 1.0), "stage4_affected_components", InferenceMethod.EXPLICIT)
                self.add_edge(file_id, f"pkg:{pkg_name}", "file_belongs_to_package", 1.0, "stage4_affected_components", InferenceMethod.EXPLICIT)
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
        )
        self.add_edge(
            observed_id,
            interface.node_id,
            f"{interface.kind}_remapped_to",
            1.0,
            "effective_remappings_config",
            InferenceMethod.EXPLICIT,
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
    effective_remappings: dict[tuple[str, str, str], str] | None = None,
) -> list[InterfaceObservation]:
    if _is_test_only_package_name(pkg.get("name") or pkg.get("package_name")):
        return []

    surface = _mapping(pkg.get("runtime_surface"))
    critical_by_pair = {(interface.kind, interface.name): interface for interface in critical_interfaces}
    observations: list[InterfaceObservation] = []
    remappings = effective_remappings or {}

    # C++ extraction records are read before the compatibility lists so their
    # SOURCE_CALL confidence survives a duplicate legacy published_topics value.
    for record in _list_values(surface.get("cpp_interfaces")):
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
    for source in (pkg, surface):
        for key, kind, direction in legacy_fields:
            for name in _list_values(source.get(key)):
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
) -> set[CriticalInterface]:
    if _is_test_only_package_name(pkg.get("name") or pkg.get("package_name")):
        return set()

    # Keyword inference is restricted to node-bearing artifacts. Package names,
    # dependency names, and plugin libraries do not prove that this package
    # directly exposes an interface.
    text_parts = [
        *_list_values(surface.get("executables")),
        *_list_values(surface.get("launch_files")),
        *_list_values(install_metadata.get("executables")),
    ]
    haystack = " ".join(str(part).lower() for part in text_parts if part)

    matches = set()
    for interface in critical_interfaces:
        keywords = TOPIC_KEYWORDS.get(interface.name, ())
        if any(keyword in haystack for keyword in keywords):
            matches.add(interface)
    return matches


def _dependency_values(pkg: dict[str, Any]) -> list[Any]:
    values: list[Any] = []
    depends = _mapping(pkg.get("depends"))
    for key in ("exec", "run", "build"):
        values.extend(_list_values(depends.get(key)))

    classified = pkg.get("classified_deps") or pkg.get("resolved_deps") or []
    if isinstance(classified, dict):
        for value in classified.values():
            values.extend(_list_values(value))
    else:
        values.extend(_list_values(classified))
    return values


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
) -> dict[str, tuple[str, ...]]:
    raw = config.get("node_package_map")
    pairs: list[tuple[str, str]] = []

    if isinstance(raw, dict) and "mappings" not in raw:
        pairs.extend(
            (str(node_name), str(package_name))
            for node_name, package_name in raw.items()
        )
    else:
        mappings = _mapping(raw).get("mappings")
        for item in _list_values(mappings):
            if not isinstance(item, dict):
                continue
            pairs.append(
                (
                    str(item.get("node") or ""),
                    str(item.get("package") or ""),
                )
            )

    by_package: dict[str, list[str]] = {}
    for node_name, package_name in pairs:
        normalized_node = _normalize_node_name(node_name)
        normalized_package = package_name.strip()
        if not normalized_node or not normalized_package:
            continue
        by_package.setdefault(normalized_package, []).append(
            normalized_node
        )

    return {
        package_name: tuple(dict.fromkeys(node_names))
        for package_name, node_names in by_package.items()
    }


def _load_effective_remappings(
    config: dict[str, Any],
) -> dict[tuple[str, str, str], str]:
    raw = config.get("effective_remappings")
    entries = raw if isinstance(raw, list) else _mapping(raw).get("entries")
    remappings: dict[tuple[str, str, str], str] = {}
    for item in _list_values(entries):
        if not isinstance(item, dict):
            continue
        node_name = _normalize_node_name(item.get("node"))
        direction = str(item.get("direction") or "").strip().lower()
        declared_name = str(item.get("declared") or "").strip()
        effective_name = str(item.get("effective") or "").strip()
        if not node_name or not direction or not declared_name or not effective_name:
            continue
        remappings[(node_name, direction, declared_name)] = effective_name
    return remappings


def _load_artifact_consumer_map(
    config: dict[str, Any],
) -> tuple[dict[str, Any], ...]:
    raw = _mapping(config.get("artifact_consumer_map"))
    return tuple(
        dict(item)
        for item in _list_values(raw.get("mappings"))
        if isinstance(item, dict)
    )


def _load_artifact_region_map(
    config: dict[str, Any],
) -> tuple[dict[str, Any], ...]:
    raw = _mapping(config.get("artifact_region_map"))
    return tuple(
        dict(item)
        for item in _list_values(raw.get("mappings"))
        if isinstance(item, dict)
    )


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
    remappings: dict[tuple[str, str, str], str],
) -> str:
    normalized_node = _normalize_node_name(node_name)
    if not normalized_node:
        return declared_name
    return remappings.get(
        (normalized_node, direction.strip().lower(), declared_name),
        declared_name,
    )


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

