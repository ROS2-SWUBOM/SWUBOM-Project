"""
Stage 1 — colcon install/ directory collector.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree

log = logging.getLogger(__name__)

_COLCON_ARTIFACTS = frozenset({
    "setup.bash", "setup.ps1", "setup.sh", "setup.zsh",
    "local_setup.bash", "local_setup.ps1", "local_setup.sh", "local_setup.zsh",
    "_local_setup_util_ps1.py", "_local_setup_util_sh.py",
    "COLCON_IGNORE",
})


@dataclass
class InstalledPackage:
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


# 🔥 NEW: 핵심 추가 (install lookup용 dict)
def collect_map(install_dir: str | Path) -> dict[str, InstalledPackage]:
    """
    package_name -> InstalledPackage mapping
    (Stage1 안정화 핵심)
    """
    install_path = Path(install_dir).expanduser().resolve()

    if not install_path.exists():
        log.warning("install dir not found: %s", install_path)
        return {}

    result: dict[str, InstalledPackage] = {}

    for candidate in sorted(install_path.iterdir()):
        if not candidate.is_dir() or candidate.name in _COLCON_ARTIFACTS:
            continue

        pkg = _try_build_package(candidate)
        if pkg:
            result[pkg.name] = pkg

    log.info("install_collector: found %d packages in %s", len(result), install_path)
    return result


# 기존 호환용 유지
def collect(install_dir: str | Path) -> list[InstalledPackage]:
    return list(collect_map(install_dir).values())


# ---------------------------------------------------------------------------

def _try_build_package(pkg_dir: Path) -> InstalledPackage | None:
    name = pkg_dir.name

    pkg_xml = pkg_dir / "share" / name / "package.xml"
    version, discovery_method = _parse_package_xml(pkg_xml)

    # fallback
    if discovery_method == "unknown":
        marker = (
            pkg_dir / "share" / "ament_index"
            / "resource_index" / "packages" / name
        )
        if not marker.exists():
            return None
        discovery_method = "ament_index_marker"

    executables, has_exec = _find_executables(pkg_dir, name)
    libraries, has_lib = _find_libraries(pkg_dir, name)

    return InstalledPackage(
        name=name,
        version=version,
        install_path=str(pkg_dir),
        has_executables=has_exec,
        executables=executables,
        has_libraries=has_lib,
        libraries=libraries,
        run_depends=_read_run_depends(pkg_dir, name),
        has_msg_defs=_has_message_definitions(pkg_dir, name),
        has_plugins=_has_plugins(pkg_dir, name),
        discovery_method=discovery_method,
    )


# ---------------------------------------------------------------------------

def _parse_package_xml(pkg_xml: Path) -> tuple[str, str]:
    if not pkg_xml.exists():
        return "", "unknown"

    try:
        root = ElementTree.parse(pkg_xml).getroot()
        el = root.find("version")
        version = el.text.strip() if el is not None and el.text else ""
        return version, "package_xml"
    except ElementTree.ParseError:
        return "", "package_xml_malformed"


def _read_run_depends(pkg_dir: Path, name: str) -> list[str]:
    dep_file = (
        pkg_dir / "share" / "ament_index"
        / "resource_index" / "package_run_dependencies" / name
    )
    if not dep_file.exists():
        return []

    raw = dep_file.read_text(encoding="utf-8").strip()
    return [d for d in raw.split(";") if d]


def _find_executables(pkg_dir: Path, name: str):
    exec_dir = pkg_dir / "lib" / name
    if not exec_dir.is_dir():
        return [], False

    execs = [
        p.name for p in exec_dir.iterdir()
        if p.is_file() and p.stat().st_mode & 0o111
    ]
    return execs, bool(execs)


def _find_libraries(pkg_dir: Path, name: str):
    lib_dir = pkg_dir / "lib" / name
    if not lib_dir.is_dir():
        return [], False

    so_files = [p.name for p in lib_dir.iterdir() if p.suffix == ".so"]
    return so_files, bool(so_files)


def _has_message_definitions(pkg_dir: Path, name: str) -> bool:
    msg_dir = pkg_dir / "share" / name
    if not msg_dir.is_dir():
        return False

    return any(p.suffix in (".msg", ".srv") for p in msg_dir.rglob("*"))


def _has_plugins(pkg_dir: Path, name: str) -> bool:
    plugin_marker = (
        pkg_dir / "share" / "ament_index"
        / "resource_index" / "pluginlib__plugin" / name
    )
    return plugin_marker.exists()