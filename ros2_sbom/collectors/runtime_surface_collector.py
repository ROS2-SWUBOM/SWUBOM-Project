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


# =========================================================
# MAIN API
# =========================================================

def collect_runtime_surface(install_dir: str | Path, pkg_name: str) -> RuntimeSurface:
    """
    Collect runtime surface metadata for a package.
    install_dir can be install/<pkg> or workspace install root.
    """
    package_root = _resolve_package_root(install_dir, pkg_name)
    install_root = Path(install_dir).expanduser().resolve()

    # install_root 전체를 훑으면 다른 패키지의 plugins.xml까지 수집된다.
    # 해당 패키지 디렉토리로 한정한다.
    plugin_xml_abs = collect_plugin_xml(package_root, package_root)

    return RuntimeSurface(
        executables=collect_executables(package_root, pkg_name),
        libraries=collect_libraries(package_root, pkg_name),
        launch_files=collect_launch_files(package_root, pkg_name),
        plugin_xml_files=[_safe_relative(Path(p), package_root) for p in plugin_xml_abs],
        plugin_libraries=collect_plugin_libraries(plugin_xml_abs, package_root),
        python_files=collect_python_files(package_root, pkg_name),
        message_interfaces=collect_message_interfaces(package_root, pkg_name),
        configuration_files=collect_configuration_files(package_root, pkg_name),
    )


def enrich_runtime_surface(
    pkg: Package,
    install_dir: str | Path,
    baseline_surface: RuntimeSurface | None = None,
) -> Package:
    pkg.runtime_surface = collect_runtime_surface(install_dir, pkg.name)

    if baseline_surface is not None:
        pkg.runtime_surface.baseline_diff = compare_with_baseline_surface(
            pkg.runtime_surface,
            baseline_surface,
        )

    return pkg


# =========================================================
# DIFF
# =========================================================

def compare_with_baseline_surface(
    current: RuntimeSurface,
    baseline: RuntimeSurface,
) -> RuntimeSurfaceDiff:

    added: dict[str, list[str]] = {}
    removed: dict[str, list[str]] = {}

    for field_name in _surface_field_names():
        current_values = set(getattr(current, field_name))
        baseline_values = set(getattr(baseline, field_name))

        added[field_name] = sorted(current_values - baseline_values)
        removed[field_name] = sorted(baseline_values - current_values)

    return RuntimeSurfaceDiff(added=added, removed=removed)


# =========================================================
# COLLECTORS
# =========================================================

def collect_executables(install_dir: str | Path, pkg_name: str) -> list[str]:
    root = _resolve_package_root(install_dir, pkg_name)
    executable_root = root / "lib" / pkg_name

    if not executable_root.exists():
        return []

    result = []
    for path in _iter_files(executable_root):
        try:
            if _is_shared_library(path) or _is_python_file(path):
                continue
            if os.access(path, os.X_OK):
                result.append(_safe_relative(path, root))
        except Exception:
            continue

    return sorted(result)


def collect_libraries(install_dir: str | Path, pkg_name: str) -> list[str]:
    root = _resolve_package_root(install_dir, pkg_name)

    return sorted(
        _safe_relative(path, root)
        for path in _iter_files(root)
        if _is_shared_library(path)
    )


def collect_launch_files(install_dir: str | Path, pkg_name: str) -> list[str]:
    root = _resolve_package_root(install_dir, pkg_name)

    return sorted(
        _safe_relative(path, root)
        for path in _iter_files(root)
        if path.name.endswith(LAUNCH_SUFFIXES)
    )


def collect_configuration_files(install_dir: str | Path, pkg_name: str) -> list[str]:
    """Collect this package's installed YAML, excluding executable launch files.

    Scope to share/<package> so merged apt prefixes do not assign another
    package's configuration to every package in the inventory.
    """
    root = _resolve_package_root(install_dir, pkg_name)
    return sorted(
        _safe_relative(path, root)
        for path in _iter_files(root / "share" / pkg_name)
        if path.suffix.lower() in {".yaml", ".yml"}
        and not path.name.endswith(LAUNCH_SUFFIXES)
    )


# =========================================================
# PLUGINS (FIXED)
# =========================================================

def collect_plugin_xml(
    install_dir: str | Path,
    install_root: Path,
) -> list[str]:
    result = []

    for path in _iter_files(install_root):
        if path.suffix.lower() != ".xml":
            continue

        if _extract_library_paths(path):
            result.append(str(path.resolve()))

    return sorted(set(result))


def collect_plugin_libraries(
    plugin_xml_files: Iterable[str | Path],
    pkg_root: Path,
) -> list[str]:

    result: list[str] = []

    for entry in plugin_xml_files:
        path = Path(entry)

        for declared in _extract_library_paths(path):
            resolved = _resolve_plugin_library_path(declared, pkg_root)
            if resolved not in result:
                result.append(resolved)

    return sorted(result)


def collect_python_files(install_dir: str | Path, pkg_name: str) -> list[str]:
    root = _resolve_package_root(install_dir, pkg_name)

    return sorted(
        _safe_relative(path, root)
        for path in _iter_files(root)
        if _is_python_file(path) and not path.name.endswith(LAUNCH_SUFFIXES)
    )


def collect_message_interfaces(install_dir: str | Path, pkg_name: str) -> list[str]:
    root = _resolve_package_root(install_dir, pkg_name)

    return sorted(
        _safe_relative(path, root)
        for path in _iter_files(root)
        if path.suffix in INTERFACE_SUFFIXES
    )


# =========================================================
# PATH RESOLUTION FIX (CORE FIX)
# =========================================================

def _safe_relative(path: Path, root: Path) -> str:
    """
    Prevent runtime crash when install/src/build paths mismatch.
    """
    # resolve()는 symlink를 따라가 build/ 경로를 만든다.
    # colcon --symlink-install 환경에서 install 기준을 유지하려면
    # symlink를 풀지 않은 절대경로로 먼저 시도한다.
    try:
        return path.absolute().relative_to(root.absolute()).as_posix()
    except Exception:
        pass
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except Exception:
        pass
    # colcon --symlink-install 환경에서는 install 안의 파일이 build/ 또는 src/
    # 를 가리키는 symlink다. 그 대상 경로를 그대로 쓰면 재빌드 때마다 키가
    # 달라지므로, install 기준으로 잘라낼 수 있으면 그것을 우선한다.
    try:
        text = path.absolute().as_posix()
        marker = root.absolute().as_posix() + "/"
        if marker in text:
            return text.split(marker, 1)[1]
    except Exception:
        pass
    return path.absolute().as_posix()


def _resolve_package_root(install_dir: str | Path, pkg_name: str) -> Path:
    root = Path(install_dir).expanduser().resolve()
    nested = root / pkg_name

    if nested.exists() and (nested / "share").exists():
        return nested

    if (root / "share" / pkg_name).exists():
        return root

    # 루트 폴백은 워크스페이스 전체 파일을 그 패키지 것으로 오인 수집한다
    return root / "__not_installed__" / pkg_name


def _iter_files(root: Path) -> Iterable[Path]:
    if not root.exists():
        return []
    return (p for p in root.rglob("*") if p.is_file())


# =========================================================
# HELPERS
# =========================================================

def _is_shared_library(path: Path) -> bool:
    name = path.name
    return ".so" in name and (name.endswith(".so") or ".so." in name)


def _is_python_file(path: Path) -> bool:
    return path.suffix == ".py"


def _extract_library_paths(xml_path: Path) -> list[str]:
    if not xml_path.exists():
        return []

    try:
        tree = ET.parse(xml_path)
    except ET.ParseError:
        return []

    result = []
    for lib in tree.getroot().iter("library"):
        if "path" in lib.attrib:
            result.append(lib.attrib["path"])

    return result


def _resolve_plugin_library_path(declared: str, root: Path) -> str:
    candidates = _plugin_library_candidates(declared, root)

    for c in candidates:
        try:
            if c.exists():
                return _safe_relative(c, root)
        except Exception:
            continue

    return declared


def _plugin_library_candidates(declared: str, root: Path) -> list[Path]:
    declared_p = Path(declared)
    name = declared_p.name

    return [
        root / declared_p,
        root / "lib" / declared_p,
        root / f"lib{name}.so",
        root / "lib" / f"lib{name}.so",
        root / "lib" / name,
    ]


def _surface_field_names() -> tuple[str, ...]:
    return (
        "executables",
        "libraries",
        "launch_files",
        "plugin_xml_files",
        "plugin_libraries",
        "python_files",
        "message_interfaces",
        "configuration_files",
    )
