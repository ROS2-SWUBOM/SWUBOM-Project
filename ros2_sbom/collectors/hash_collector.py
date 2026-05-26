"""
File hash collector for ROS 2 package runtime surface evidence.

This module records hash comparison evidence only. Final security status and
derived labels are assigned later by the security enricher.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Mapping

from ros2_sbom.models.baseline import FileHashEntry
from ros2_sbom.models.package import Package
from ros2_sbom.models.runtime_surface import RuntimeSurface


BaselineHashes = Mapping[str, str | Mapping[str, str | None]]


def compute_sha256(file_path: str | Path) -> str:
    """Compute a file's SHA-256 digest."""
    path = Path(file_path).expanduser()
    digest = hashlib.sha256()

    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def collect_file_hashes(
    install_dir: str | Path,
    runtime_surface: RuntimeSurface,
    baseline_hashes: BaselineHashes | None = None,
    baseline_source: str | None = None,
) -> list[FileHashEntry]:
    """Create hash evidence entries for important runtime surface files."""
    root = Path(install_dir).expanduser().resolve()
    targets = _hash_targets(runtime_surface)
    entries: list[FileHashEntry] = []
    seen: set[str] = set()

    for relative_path, file_type in targets:
        if relative_path in seen:
            continue
        seen.add(relative_path)

        absolute_path = root / relative_path
        if not absolute_path.exists() or not absolute_path.is_file():
            continue

        sha256 = compute_sha256(absolute_path)
        entries.append(
            compare_with_baseline(
                relative_path=relative_path,
                sha256=sha256,
                baseline_hashes=baseline_hashes,
                baseline_source=baseline_source,
                file_type=file_type,
            )
        )

    return entries


def compare_with_baseline(
    relative_path: str,
    sha256: str,
    baseline_hashes: BaselineHashes | None,
    baseline_source: str | None,
    file_type: str = "other",
) -> FileHashEntry:
    """Compare an observed hash with an optional baseline hash map."""
    baseline_sha256, entry_source = _lookup_baseline(
        relative_path,
        baseline_hashes,
        baseline_source,
    )

    if baseline_sha256 is None:
        integrity_status = "no_baseline"
    elif baseline_sha256 == sha256:
        integrity_status = "matched"
    else:
        integrity_status = "mismatched"

    return FileHashEntry(
        path=relative_path,
        sha256=sha256,
        file_type=file_type,
        baseline_sha256=baseline_sha256,
        baseline_source=entry_source,
        integrity_status=integrity_status,
    )


def enrich_runtime_hashes(
    pkg: Package,
    install_dir: str | Path,
    baseline_hashes: BaselineHashes | None = None,
) -> Package:
    """
    Fill ``pkg.file_hashes`` from an already collected runtime surface.

    The caller is expected to set ``pkg.runtime_surface`` first. This helper is
    intentionally limited to hash evidence and does not update labels.
    """
    if pkg.runtime_surface is None:
        pkg.file_hashes = []
        return pkg

    baseline_source = pkg.baseline.baseline_source if pkg.baseline else None
    pkg.file_hashes = collect_file_hashes(
        install_dir=install_dir,
        runtime_surface=pkg.runtime_surface,
        baseline_hashes=baseline_hashes,
        baseline_source=baseline_source,
    )
    return pkg


def _hash_targets(runtime_surface: RuntimeSurface) -> list[tuple[str, str]]:
    return [
        *((path, "executable") for path in runtime_surface.executables),
        *((path, "plugin_library") for path in runtime_surface.plugin_libraries),
        *((path, "library") for path in runtime_surface.libraries),
        *((path, "launch") for path in runtime_surface.launch_files),
        *((path, "plugin_xml") for path in runtime_surface.plugin_xml_files),
        *((path, "python") for path in runtime_surface.python_files),
        *((path, "interface") for path in runtime_surface.message_interfaces),
    ]


def _lookup_baseline(
    relative_path: str,
    baseline_hashes: BaselineHashes | None,
    default_source: str | None,
) -> tuple[str | None, str | None]:
    if not baseline_hashes or relative_path not in baseline_hashes:
        return None, default_source

    baseline_entry = baseline_hashes[relative_path]
    if isinstance(baseline_entry, str):
        return baseline_entry, default_source

    sha256 = baseline_entry.get("sha256") or baseline_entry.get("hash")
    source = baseline_entry.get("baseline_source") or default_source
    return sha256, source
