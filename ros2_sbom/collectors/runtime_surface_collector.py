"""
ROS 2 runtime surface collector.

This module only collects observable package files. It does not assign
security labels or decide whether a package is malicious.
"""

from __future__ import annotations

import os
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Iterable

from ros2_sbom.models.package import Package
from ros2_sbom.models.runtime_surface import RuntimeSurface, RuntimeSurfaceDiff


LAUNCH_SUFFIXES = (
    ".launch.py",
    ".launch.xml",
    ".launch.yaml",
    ".launch.yml",
)

INTERFACE_SUFFIXES = (".msg", ".srv", ".action")


def collect_runtime_surface(install_dir: str | Path, pkg_name: str) -> RuntimeSurface:
    """
    Collect runtime surface metadata for a package.

    ``install_dir`` can be either the package install prefix
    (``install/<pkg>``) or a workspace install root containing ``<pkg>``.
    Returned paths are relative to the package install prefix.
    """
    package_root = _resolve_package_root(install_dir, pkg_name)
    plugin_xml_files = collect_plugin_xml(package_root, pkg_name)

    return RuntimeSurface(
        executables=collect_executables(package_root, pkg_name),
        libraries=collect_libraries(package_root, pkg_name),
        launch_files=collect_launch_files(package_root, pkg_name),
        plugin_xml_files=plugin_xml_files,
        plugin_libraries=collect_plugin_libraries(plugin_xml_files, package_root),
        python_files=collect_python_files(package_root, pkg_name),
        message_interfaces=collect_message_interfaces(package_root, pkg_name),
    )


def enrich_runtime_surface(
    pkg: Package,
    install_dir: str | Path,
    baseline_surface: RuntimeSurface | None = None,
) -> Package:
    """
    Fill ``pkg.runtime_surface`` with observable runtime surface evidence.

    This helper stays inside Seoyeon's collection scope. It does not assign
    security status or labels.
    """
    pkg.runtime_surface = collect_runtime_surface(install_dir, pkg.name)
    if baseline_surface is not None:
        pkg.runtime_surface.baseline_diff = compare_with_baseline_surface(
            pkg.runtime_surface,
            baseline_surface,
        )
    return pkg


def compare_with_baseline_surface(
    current: RuntimeSurface,
    baseline: RuntimeSurface,
) -> RuntimeSurfaceDiff:
    """Compare current runtime surface with a baseline surface."""
    added: dict[str, list[str]] = {}
    removed: dict[str, list[str]] = {}

    for field_name in _surface_field_names():
        current_values = set(getattr(current, field_name))
        baseline_values = set(getattr(baseline, field_name))
        added[field_name] = sorted(current_values - baseline_values)
        removed[field_name] = sorted(baseline_values - current_values)

    return RuntimeSurfaceDiff(added=added, removed=removed)


def collect_executables(install_dir: str | Path, pkg_name: str) -> list[str]:
    """Collect executable files under ``lib/<pkg_name>``."""
    root = _resolve_package_root(install_dir, pkg_name)
    executable_root = root / "lib" / pkg_name

    if not executable_root.exists():
        return []

    result = []
    for path in _iter_files(executable_root):
        if _is_shared_library(path) or _is_python_file(path):
            continue
        if os.access(path, os.X_OK):
            result.append(_relative(path, root))

    return sorted(result)


def collect_libraries(install_dir: str | Path, pkg_name: str) -> list[str]:
    """Collect shared libraries from the package install prefix."""
    root = _resolve_package_root(install_dir, pkg_name)
    return sorted(
        _relative(path, root)
        for path in _iter_files(root)
        if _is_shared_library(path)
    )


def collect_launch_files(install_dir: str | Path, pkg_name: str) -> list[str]:
    """Collect ROS 2 launch files from the package install prefix."""
    root = _resolve_package_root(install_dir, pkg_name)
    return sorted(
        _relative(path, root)
        for path in _iter_files(root)
        if path.name.endswith(LAUNCH_SUFFIXES)
    )


def collect_plugin_xml(install_dir: str | Path, pkg_name: str) -> list[str]:
    """
    Collect pluginlib XML files.

    A file is treated as plugin XML when it contains at least one
    ``<library path="...">`` element.
    """
    root = _resolve_package_root(install_dir, pkg_name)
    result = []

    for path in _iter_files(root):
        if path.suffix.lower() != ".xml":
            continue
        if _extract_library_paths(path):
            result.append(_relative(path, root))

    return sorted(result)


def collect_plugin_libraries(
    plugin_xml_files: Iterable[str | Path],
    install_dir: str | Path | None = None,
) -> list[str]:
    """Collect resolved plugin library file paths from pluginlib XML files."""
    root = Path(install_dir).expanduser().resolve() if install_dir else None
    result: list[str] = []

    for entry in plugin_xml_files:
        path = Path(entry).expanduser()
        if not path.is_absolute() and root is not None:
            path = root / path

        for declared_path in _extract_library_paths(path):
            library_path = _resolve_plugin_library_path(declared_path, root)
            if library_path not in result:
                result.append(library_path)

    return sorted(result)


def collect_python_files(install_dir: str | Path, pkg_name: str) -> list[str]:
    """Collect non-launch Python files from the package install prefix."""
    root = _resolve_package_root(install_dir, pkg_name)
    return sorted(
        _relative(path, root)
        for path in _iter_files(root)
        if _is_python_file(path) and not path.name.endswith(LAUNCH_SUFFIXES)
    )


def collect_message_interfaces(install_dir: str | Path, pkg_name: str) -> list[str]:
    """Collect msg/srv/action interface files."""
    root = _resolve_package_root(install_dir, pkg_name)
    return sorted(
        _relative(path, root)
        for path in _iter_files(root)
        if path.suffix in INTERFACE_SUFFIXES
    )


def _resolve_package_root(install_dir: str | Path, pkg_name: str) -> Path:
    root = Path(install_dir).expanduser().resolve()
    nested = root / pkg_name

    if nested.exists() and (nested / "share").exists():
        return nested

    return root


def _iter_files(root: Path) -> Iterable[Path]:
    if not root.exists():
        return []
    return (path for path in root.rglob("*") if path.is_file())


def _relative(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def _is_shared_library(path: Path) -> bool:
    name = path.name
    return ".so" in name and (name.endswith(".so") or ".so." in name)


def _is_python_file(path: Path) -> bool:
    return path.suffix == ".py"


def _extract_library_paths(xml_path: Path) -> list[str]:
    if not xml_path.exists() or not xml_path.is_file():
        return []

    try:
        tree = ET.parse(xml_path)
    except ET.ParseError:
        return []

    result = []
    for library in tree.getroot().iter("library"):
        path = library.attrib.get("path")
        if path:
            result.append(path)

    return result


def _resolve_plugin_library_path(declared_path: str, root: Path | None) -> str:
    if root is None:
        return declared_path

    candidates = _plugin_library_candidates(declared_path, root)
    for candidate in candidates:
        if candidate.exists() and candidate.is_file():
            return _relative(candidate, root)

    return declared_path


def _plugin_library_candidates(declared_path: str, root: Path) -> list[Path]:
    declared = Path(declared_path)
    name = declared.name
    stem = name[:-3] if name.endswith(".so") else name
    candidates = [
        root / declared,
        root / "lib" / declared,
        root / f"{declared_path}.so",
        root / "lib" / f"{declared_path}.so",
        root / "lib" / f"lib{stem}.so",
    ]

    if name.startswith("lib"):
        candidates.append(root / "lib" / f"{stem}.so")

    result: list[Path] = []
    seen: set[Path] = set()
    for candidate in candidates:
        normalized = candidate.resolve()
        if normalized not in seen:
            seen.add(normalized)
            result.append(candidate)
    return result


def _surface_field_names() -> tuple[str, ...]:
    return (
        "executables",
        "libraries",
        "launch_files",
        "plugin_xml_files",
        "plugin_libraries",
        "python_files",
        "message_interfaces",
    )
