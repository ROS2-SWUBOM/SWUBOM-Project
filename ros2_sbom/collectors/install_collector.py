"""Stage 1 — colcon install/ directory collector.

Scans the colcon install tree to enumerate actually-installed ROS packages.
Collects: package names, versions, executables, shared libraries, runtime
dependencies, and message/plugin metadata from the install tree.

Does NOT: parse source-level dependencies (build_depend, exec_depend) or
perform rosdep/apt/pip mappings — those are Stage 2+ responsibilities.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree

log = logging.getLogger(__name__)

# Colcon writes these top-level entries that are not ROS packages.
_COLCON_ARTIFACTS = frozenset({
    "setup.bash", "setup.ps1", "setup.sh", "setup.zsh",
    "local_setup.bash", "local_setup.ps1", "local_setup.sh", "local_setup.zsh",
    "_local_setup_util_ps1.py", "_local_setup_util_sh.py",
    "COLCON_IGNORE",
})


@dataclass
class InstalledPackage:
    """One ROS package found in the colcon install tree."""

    name: str
    version: str
    install_path: str
    has_executables: bool
    executables: list[str] = field(default_factory=list)
    has_libraries: bool = False
    libraries: list[str] = field(default_factory=list)
    run_depends: list[str] = field(default_factory=list)
    has_msg_defs: bool = False
    has_plugins: bool = False
    discovery_method: str = "unknown"


def collect(install_dir: str | Path) -> list[InstalledPackage]:
    """Return all installed ROS packages found under *install_dir*.

    Returns an empty list (not an exception) when the directory does not
    exist, so callers degrade gracefully when the workspace is unbuilt.
    """
    install_path = Path(install_dir).expanduser().resolve()

    if not install_path.exists():
        log.warning("install dir not found: %s", install_path)
        return []

    packages: list[InstalledPackage] = []

    for candidate in sorted(install_path.iterdir()):
        if not candidate.is_dir() or candidate.name in _COLCON_ARTIFACTS:
            continue
        pkg = _try_build_package(candidate)
        if pkg is not None:
            packages.append(pkg)

    log.info("install_collector: found %d packages in %s", len(packages), install_path)
    return packages


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _try_build_package(pkg_dir: Path) -> InstalledPackage | None:
    name = pkg_dir.name

    pkg_xml = pkg_dir / "share" / name / "package.xml"
    version, discovery_method = _parse_package_xml(pkg_xml, name)

    if discovery_method == "unknown":
        # Fall back to ament_index marker before giving up.
        marker = (
            pkg_dir / "share" / "ament_index"
            / "resource_index" / "packages" / name
        )
        if not marker.exists():
            log.debug("skip %s — no package.xml or ament_index marker", name)
            return None
        discovery_method = "ament_index_marker"

    run_depends = _read_run_depends(pkg_dir, name)
    executables, has_executables = _find_executables(pkg_dir, name)
    libraries, has_libraries = _find_libraries(pkg_dir, name)
    has_msg_defs = _has_message_definitions(pkg_dir, name)
    has_plugins = _has_plugins(pkg_dir, name)

    return InstalledPackage(
        name=name,
        version=version,
        install_path=str(pkg_dir),
        has_executables=has_executables,
        executables=executables,
        has_libraries=has_libraries,
        libraries=libraries,
        run_depends=run_depends,
        has_msg_defs=has_msg_defs,
        has_plugins=has_plugins,
        discovery_method=discovery_method,
    )


def _parse_package_xml(pkg_xml: Path, name: str) -> tuple[str, str]:
    """Parse version from package.xml. Returns ("", "unknown") if not found."""
    if not pkg_xml.exists():
        return "", "unknown"
    try:
        root = ElementTree.parse(pkg_xml).getroot()
        el = root.find("version")
        version = el.text.strip() if el is not None and el.text else ""
        return version, "package_xml"
    except ElementTree.ParseError as exc:
        log.warning("malformed package.xml for %s: %s", name, exc)
        return "", "package_xml_malformed"


def _read_run_depends(pkg_dir: Path, name: str) -> list[str]:
    """Read semicolon-separated runtime deps from ament_index."""
    dep_file = (
        pkg_dir / "share" / "ament_index"
        / "resource_index" / "package_run_dependencies" / name
    )
    if not dep_file.exists():
        return []
    raw = dep_file.read_text(encoding="utf-8").strip()
    return [d for d in raw.split(";") if d]


def _find_executables(pkg_dir: Path, name: str) -> tuple[list[str], bool]:
    """Find executable files (mode & 0o111) in lib/<name>/."""
    exec_dir = pkg_dir / "lib" / name
    if not exec_dir.is_dir():
        return [], False
    executables = [
        p.name
        for p in sorted(exec_dir.iterdir())
        if p.is_file() and bool(p.stat().st_mode & 0o111)
    ]
    return executables, bool(executables)


def _find_libraries(pkg_dir: Path, name: str) -> tuple[list[str], bool]:
    """Find .so shared libraries in lib/<name>/."""
    lib_dir = pkg_dir / "lib" / name
    if not lib_dir.is_dir():
        return [], False
    so_files = [
        p.name for p in sorted(lib_dir.iterdir())
        if p.is_file() and p.suffix == ".so"
    ]
    return so_files, bool(so_files)


def _has_message_definitions(pkg_dir: Path, name: str) -> bool:
    """Check for .msg or .srv files in share/<name>/."""
    msg_dir = pkg_dir / "share" / name
    if not msg_dir.is_dir():
        return False
    return any(p.suffix in (".msg", ".srv") for p in msg_dir.glob("*"))


def _has_plugins(pkg_dir: Path, name: str) -> bool:
    """Check if package registers plugins via pluginlib."""
    plugin_marker = (
        pkg_dir / "share" / "ament_index"
        / "resource_index" / "pluginlib__plugin" / name
    )
    return plugin_marker.exists()
