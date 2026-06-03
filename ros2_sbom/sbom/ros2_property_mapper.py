"""
ros2_sbom/sbom/ros2_property_mapper.py

Stage 3 — ROS2 런타임 표면 정보를 CycloneDX properties로 변환한다.
ros2:* 네임스페이스 property를 생성하는 역할.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from ros2_sbom.models.sbom import CycloneDXProperty


class ROS2PropertyMapper:
    def map_properties(self, pkg: Any) -> list[CycloneDXProperty]:
        m = _mapping(pkg)
        rs = _mapping(m.get("runtime_surface") or {})
        props: list[CycloneDXProperty] = []

        for key in ("executables", "libraries", "launch_files", "plugin_xml_files"):
            val = _string_list(rs.get(key))
            if val:
                props.append(self.json_array_property(f"ros2:{key}", val))

        plugin_libs = _string_list(rs.get("plugin_libraries"))
        props.append(self.bool_property("ros2:plugins", bool(plugin_libs)))
        if plugin_libs:
            props.append(self.json_array_property("ros2:plugin_libraries", plugin_libs))

        runtime_deps = _string_list(_runtime_dependencies(m))
        if runtime_deps:
            props.append(self.json_array_property("ros2:runtime_dependencies", runtime_deps))

        return props

    @staticmethod
    def json_array_property(name: str, values: list[str]) -> CycloneDXProperty:
        return CycloneDXProperty.from_list(name, values)

    @staticmethod
    def bool_property(name: str, value: bool) -> CycloneDXProperty:
        return CycloneDXProperty.from_bool(name, value)


def _mapping(obj: Any) -> dict[str, Any]:
    if isinstance(obj, Mapping):
        return obj  # type: ignore[return-value]
    return {}


def _string_list(val: Any) -> list[str]:
    if val is None:
        return []
    if isinstance(val, str):
        return [val]
    if isinstance(val, Mapping):
        return [str(val.get("name", ""))] if val.get("name") else []
    if isinstance(val, Iterable):
        result: list[str] = []
        for item in val:
            result.extend(_string_list(item))
        return result
    return [str(val)]


def _dependency_names(deps: Any) -> list[str]:
    if isinstance(deps, Mapping):
        return [str(deps.get("name", ""))] if deps.get("name") else []
    if isinstance(deps, str):
        return [deps]
    if isinstance(deps, Iterable):
        result: list[str] = []
        for item in deps:
            result.extend(_dependency_names(item))
        return result
    return _string_list(deps)


def _runtime_dependencies(pkg: Any) -> list[str]:
    m = _mapping(pkg)
    depends = _mapping(m.get("depends") or {})
    return _dependency_names(depends.get("exec") or [])
