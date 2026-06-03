from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from ros2_sbom.models.sbom import CycloneDXProperty


class ROS2PropertyMapper:
    """Translate ROS 2 runtime surface metadata into CycloneDX properties."""

    def map_properties(self, pkg: dict[str, Any]) -> list[CycloneDXProperty]:
        runtime_surface = _mapping(pkg.get("runtime_surface"))
        install_metadata = _mapping(pkg.get("install_metadata"))

        executables = _string_list(
            runtime_surface.get("executables") or install_metadata.get("executables")
        )
        libraries = _string_list(
            runtime_surface.get("libraries") or install_metadata.get("libraries")
        )
        launch_files = _string_list(runtime_surface.get("launch_files"))
        plugin_xml_files = _string_list(runtime_surface.get("plugin_xml_files"))
        plugin_libraries = _string_list(runtime_surface.get("plugin_libraries"))
        message_interfaces = _string_list(runtime_surface.get("message_interfaces"))
        runtime_dependencies = self._runtime_dependencies(pkg)

        return [
            self.json_array_property("ros2:executables", executables),
            self.json_array_property("ros2:libraries", libraries),
            self.json_array_property("ros2:launch_files", launch_files),
            self.json_array_property("ros2:plugin_xml_files", plugin_xml_files),
            self.bool_property(
                "ros2:plugins",
                bool(plugin_xml_files or plugin_libraries),
            ),
            self.json_array_property("ros2:plugin_libraries", plugin_libraries),
            self.bool_property(
                "ros2:message_interfaces",
                bool(message_interfaces),
            ),
            self.json_array_property(
                "ros2:runtime_dependencies",
                runtime_dependencies,
            ),
        ]

    def json_array_property(
        self,
        name: str,
        values: list[str],
    ) -> CycloneDXProperty:
        return CycloneDXProperty.from_list(name, values)

    def bool_property(self, name: str, value: bool) -> CycloneDXProperty:
        return CycloneDXProperty.from_bool(name, value)

    def _runtime_dependencies(self, pkg: dict[str, Any]) -> list[str]:
        depends = _mapping(pkg.get("depends"))
        exec_deps = depends.get("exec")
        if exec_deps:
            return _dependency_names(exec_deps)

        classified_deps = pkg.get("classified_deps")
        if classified_deps:
            return _dependency_names(classified_deps)

        return []


def _mapping(value: Any) -> Mapping[str, Any]:
    if isinstance(value, Mapping):
        return value
    return {}


def _string_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, Mapping):
        name = value.get("name")
        return [str(name)] if name not in (None, "") else []
    if isinstance(value, Iterable):
        values: list[str] = []
        for item in value:
            if isinstance(item, Mapping):
                name = item.get("name")
                if name not in (None, ""):
                    values.append(str(name))
            elif item not in (None, ""):
                values.append(str(item))
        return values
    return [str(value)]


def _dependency_names(value: Any) -> list[str]:
    if isinstance(value, Mapping):
        for key in ("exec", "runtime", "dependencies"):
            nested = value.get(key)
            if nested:
                return _dependency_names(nested)
        name = value.get("name")
        return [str(name)] if name not in (None, "") else []

    return _string_list(value)
