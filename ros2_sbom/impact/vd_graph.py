from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from pathlib import PurePath
from typing import Any


CRITICAL_TOPICS = {
    "/cmd_vel": "critical",
    "/ackermann_cmd": "critical",
    "/drive": "critical",
    "/steering": "high",
    "/throttle": "high",
    "/brake": "high",
    "/move_base": "high",
    "/navigate_to_pose": "medium",
}

TOPIC_CRITICALITY_WEIGHT = {"critical": 1.0, "high": 0.7, "medium": 0.4}
SEVERITY_WEIGHT = {"critical": 1.0, "high": 0.8, "medium": 0.5, "low": 0.2, "info": 0.1}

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


class VDGraph:
    def __init__(self) -> None:
        self.nodes: dict[str, VDNode] = {}
        self.edges: list[VDEdge] = []
        self._adjacency: dict[str, list[VDEdge]] = {}
        self._edge_keys: set[tuple[str, str, str]] = set()

    def build_from_stage2(self, stage2_data: dict[str, Any]) -> None:
        for pkg in stage2_data.get("packages", []):
            if isinstance(pkg, dict):
                self._add_package(pkg)

    def add_findings(self, findings: list[dict[str, Any]]) -> None:
        for finding in findings:
            pkg_name = str(finding.get("package_name") or "").strip()
            finding_id = str(finding.get("finding_id") or "finding").strip()
            if not pkg_name:
                continue
            node_id = f"finding:{finding_id}:{pkg_name}"
            self.add_node(node_id, "finding", dict(finding))
            self.add_edge(node_id, f"pkg:{pkg_name}", "finding_affects_package", _confidence(finding, 1.0))

    def distance_to_critical_topic(self, start_id: str) -> list[dict[str, Any]]:
        if start_id not in self.nodes:
            return []

        queue = deque([(start_id, [start_id], 1.0)])
        best_seen = {start_id: 0}
        results = []

        while queue:
            current, path, confidence = queue.popleft()
            distance = len(path) - 1

            if current.startswith("topic:"):
                topic = current.removeprefix("topic:")
                criticality = CRITICAL_TOPICS.get(topic)
                if criticality:
                    results.append({
                        "topic": topic,
                        "distance": distance,
                        "criticality": criticality,
                        "path": path,
                        "confidence": round(confidence, 4),
                    })
                continue

            for edge in self._adjacency.get(current, []):
                next_distance = distance + 1
                previous_distance = best_seen.get(edge.dst)
                if previous_distance is not None and previous_distance <= next_distance:
                    continue
                best_seen[edge.dst] = next_distance
                queue.append((edge.dst, path + [edge.dst], confidence * edge.confidence))

        results.sort(
            key=lambda item: (
                item["distance"],
                -TOPIC_CRITICALITY_WEIGHT[item["criticality"]],
                -item.get("confidence", 0.0),
                item["topic"],
            )
        )
        return results

    def impact_score(self, finding: dict[str, Any], distance_info: list[dict[str, Any]]) -> float:
        if not distance_info:
            return 0.0

        severity = str(finding.get("severity") or "medium").lower()
        severity_weight = SEVERITY_WEIGHT.get(severity, SEVERITY_WEIGHT["medium"])
        finding_confidence = _confidence(finding, 1.0)

        best_exposure = 0.0
        for item in distance_info:
            distance = max(int(item.get("distance") or 1), 1)
            topic_weight = TOPIC_CRITICALITY_WEIGHT.get(str(item.get("criticality")), 0.0)
            path_confidence = _confidence(item, 1.0)
            exposure = topic_weight * (1.0 / distance) * path_confidence
            best_exposure = max(best_exposure, exposure)

        return round(min(1.0, severity_weight * finding_confidence * best_exposure), 4)

    def add_node(self, node_id: str, kind: str, meta: dict[str, Any] | None = None) -> None:
        if node_id not in self.nodes:
            self.nodes[node_id] = VDNode(id=node_id, kind=kind, meta=dict(meta or {}))
        elif meta:
            self.nodes[node_id].meta.update(meta)

    def add_edge(self, src: str, dst: str, kind: str, confidence: float) -> None:
        key = (src, dst, kind)
        if key in self._edge_keys:
            return
        self._edge_keys.add(key)
        edge = VDEdge(src=src, dst=dst, kind=kind, confidence=max(0.0, min(float(confidence), 1.0)))
        self.edges.append(edge)
        self._adjacency.setdefault(src, []).append(edge)

    def to_dict(self) -> dict[str, Any]:
        return {
            "nodes": [{"id": n.id, "kind": n.kind, "meta": n.meta} for n in self.nodes.values()],
            "edges": [{"src": e.src, "dst": e.dst, "kind": e.kind, "confidence": e.confidence} for e in self.edges],
        }

    def _add_package(self, pkg: dict[str, Any]) -> None:
        pkg_name = str(pkg.get("name") or pkg.get("package_name") or "").strip()
        if not pkg_name:
            return

        pkg_id = f"pkg:{pkg_name}"
        self.add_node(pkg_id, "package", {"name": pkg_name, "ecosystem": pkg.get("ecosystem", "unknown")})

        surface = _mapping(pkg.get("runtime_surface"))
        install_metadata = _mapping(pkg.get("install_metadata"))

        executable_ids = self._add_executables(pkg_id, pkg_name, surface, install_metadata)
        launch_node_ids = self._add_launch_files(pkg_id, pkg_name, surface)
        self._add_plugins(pkg_id, pkg_name, surface)

        node_ids = executable_ids | launch_node_ids
        explicit_topics = _extract_explicit_topics(pkg)
        inferred_topics = _infer_critical_topics(pkg, surface, install_metadata)
        topics = explicit_topics | inferred_topics

        for node_id in node_ids or {pkg_id}:
            for topic in topics:
                self._add_topic_edge(node_id, topic, 0.8 if topic in explicit_topics else 0.4)

    def _add_executables(
        self,
        pkg_id: str,
        pkg_name: str,
        surface: dict[str, Any],
        install_metadata: dict[str, Any],
    ) -> set[str]:
        node_ids = set()
        executables = _list_values(surface.get("executables")) or _list_values(install_metadata.get("executables"))
        for executable in executables:
            executable_name = _name_from_path(executable)
            exe_id = f"exe:{pkg_name}:{executable_name}"
            node_id = f"node:{pkg_name}:{_node_name(executable_name)}"
            self.add_node(exe_id, "executable", {"name": executable_name, "package": pkg_name})
            self.add_node(node_id, "node", {"name": _node_name(executable_name), "package": pkg_name})
            self.add_edge(pkg_id, exe_id, "package_has_executable", 1.0)
            self.add_edge(exe_id, node_id, "executable_runs_node", 0.7)
            node_ids.add(node_id)
        return node_ids

    def _add_launch_files(self, pkg_id: str, pkg_name: str, surface: dict[str, Any]) -> set[str]:
        node_ids = set()
        for launch_file in _list_values(surface.get("launch_files")):
            launch_name = _name_from_path(launch_file)
            launch_id = f"launch:{pkg_name}:{launch_name}"
            node_id = f"node:{pkg_name}:{_node_name(launch_name)}"
            self.add_node(launch_id, "launch", {"path": str(launch_file), "package": pkg_name})
            self.add_node(node_id, "node", {"name": _node_name(launch_name), "package": pkg_name})
            self.add_edge(pkg_id, launch_id, "package_has_launch", 1.0)
            self.add_edge(launch_id, node_id, "launch_starts_node", 0.6)
            node_ids.add(node_id)
        return node_ids

    def _add_plugins(self, pkg_id: str, pkg_name: str, surface: dict[str, Any]) -> None:
        for plugin in _list_values(surface.get("plugin_libraries")) + _list_values(surface.get("plugin_xml_files")):
            plugin_name = _name_from_path(plugin)
            plugin_id = f"plugin:{pkg_name}:{plugin_name}"
            self.add_node(plugin_id, "plugin", {"name": plugin_name, "package": pkg_name})
            self.add_edge(pkg_id, plugin_id, "package_has_plugin", 0.9)

    def _add_topic_edge(self, src: str, topic: str, confidence: float) -> None:
        if topic not in CRITICAL_TOPICS:
            return
        topic_id = f"topic:{topic}"
        self.add_node(topic_id, "topic", {"name": topic, "criticality": CRITICAL_TOPICS[topic]})
        self.add_edge(src, topic_id, "node_publishes_topic", confidence)


def _extract_explicit_topics(pkg: dict[str, Any]) -> set[str]:
    surface = _mapping(pkg.get("runtime_surface"))
    candidates = []
    for source in (pkg, surface):
        for key in ("topics", "published_topics", "subscriptions", "publishers"):
            candidates.extend(_list_values(source.get(key)))

    return {str(candidate) for candidate in candidates if str(candidate) in CRITICAL_TOPICS}


def _infer_critical_topics(pkg: dict[str, Any], surface: dict[str, Any], install_metadata: dict[str, Any]) -> set[str]:
    text_parts = [
        pkg.get("name"),
        pkg.get("package_name"),
        pkg.get("ecosystem"),
        *_list_values(surface.get("executables")),
        *_list_values(surface.get("launch_files")),
        *_list_values(surface.get("libraries")),
        *_list_values(install_metadata.get("executables")),
        *_dependency_names(pkg),
    ]
    haystack = " ".join(str(part).lower() for part in text_parts if part)

    topics = set()
    for topic, keywords in TOPIC_KEYWORDS.items():
        if any(keyword in haystack for keyword in keywords):
            topics.add(topic)
    return topics


def _dependency_names(pkg: dict[str, Any]) -> list[str]:
    names = []
    depends = _mapping(pkg.get("depends"))
    for key in ("exec", "run", "build"):
        names.extend(_name_values(depends.get(key)))

    classified = pkg.get("classified_deps") or pkg.get("resolved_deps") or []
    if isinstance(classified, dict):
        for value in classified.values():
            names.extend(_name_values(value))
    else:
        names.extend(_name_values(classified))
    return names


def _name_values(values: Any) -> list[str]:
    names = []
    for value in _list_values(values):
        if isinstance(value, dict):
            name = value.get("name") or value.get("package") or value.get("package_name")
        else:
            name = value
        if name:
            names.append(str(name))
    return names


def _mapping(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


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


def _confidence(value: dict[str, Any], default: float) -> float:
    try:
        return max(0.0, min(float(value.get("confidence", default)), 1.0))
    except (TypeError, ValueError):
        return default