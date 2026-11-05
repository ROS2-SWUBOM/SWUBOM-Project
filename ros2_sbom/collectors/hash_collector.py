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


# =========================================================
# HASH CORE
# =========================================================

def compute_sha256(file_path: str | Path) -> str:
    """Compute SHA-256 hash of a file."""
    path = Path(file_path).expanduser()
    digest = hashlib.sha256()

    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


# =========================================================
# MAIN COLLECTOR
# =========================================================

def collect_file_hashes(
    install_dir: str | Path,
    runtime_surface: RuntimeSurface,
    baseline_hashes: BaselineHashes | None = None,
    baseline_source: str | None = None,
    package_name: str | None = None,
) -> list[FileHashEntry]:

    root = Path(install_dir).expanduser().resolve()

    # runtime_surface의 경로는 package_root(install/<pkg>) 기준 상대경로다.
    # install 루트를 그대로 쓰면 패키지 이름이 빠져 파일을 못 찾고 전부
    # 건너뛰게 되므로, 패키지 디렉토리를 탐색 후보에 넣는다.
    roots = [root]
    if package_name:
        nested = root / package_name
        if nested.exists():
            roots.insert(0, nested)

    targets = _hash_targets(runtime_surface)

    entries: list[FileHashEntry] = []
    seen: set[str] = set()

    for relative_path, file_type in targets:

        if relative_path in seen:
            continue
        seen.add(relative_path)

        absolute_path = None
        for candidate_root in roots:
            candidate = _resolve_path(candidate_root, relative_path)
            if candidate.exists() and candidate.is_file():
                absolute_path = candidate
                break

        if absolute_path is None:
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


# =========================================================
# COMPARE BASELINE
# =========================================================

def compare_with_baseline(
    relative_path: str,
    sha256: str,
    baseline_hashes: BaselineHashes | None,
    baseline_source: str | None,
    file_type: str = "other",
) -> FileHashEntry:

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

    # =====================================================
    # 🔥 FIX: FileHashEntry uses "hash" NOT "sha256"
    # =====================================================
    return FileHashEntry(
        path=relative_path,
        hash=sha256,   # ✅ FIXED HERE
        file_type=file_type,
        baseline_sha256=baseline_sha256,
        baseline_source=entry_source,
        integrity_status=integrity_status,
    )


# =========================================================
# SAFE PATH HANDLING (IMPORTANT FIX)
# =========================================================

def _resolve_path(root: Path, relative_path: str | Path) -> Path:
    """
    Prevent broken path joins when relative_path is already absolute.
    """
    p = Path(relative_path)

    if p.is_absolute():
        return p

    return root / p


# =========================================================
# TARGET EXTRACTION
# =========================================================

def _hash_targets(runtime_surface: RuntimeSurface) -> list[tuple[str, str]]:
    return [
        *((p, "executable") for p in runtime_surface.executables),
        *((p, "plugin_library") for p in runtime_surface.plugin_libraries),
        *((p, "library") for p in runtime_surface.libraries),
        *((p, "launch") for p in runtime_surface.launch_files),
        *((p, "plugin_xml") for p in runtime_surface.plugin_xml_files),
        *((p, "python") for p in runtime_surface.python_files),
        *((p, "interface") for p in runtime_surface.message_interfaces),
        *((p, "configuration") for p in runtime_surface.configuration_files),
    ]


# =========================================================
# BASELINE LOOKUP
# =========================================================

def _lookup_baseline(
    relative_path: str,
    baseline_hashes: BaselineHashes | None,
    default_source: str | None,
) -> tuple[str | None, str | None]:

    if not baseline_hashes:
        return None, default_source

    entry = baseline_hashes.get(relative_path)

    if entry is None:
        # baseline은 상대경로로 저장되는데 현재 스캔이 절대경로를 낼 수 있다
        tail = Path(relative_path).as_posix()
        for key in baseline_hashes:
            if tail.endswith(key) or key.endswith(tail):
                entry = baseline_hashes[key]
                break

    if entry is None:
        return None, default_source

    if isinstance(entry, str):
        return entry, default_source

    return (
        entry.get("sha256") or entry.get("hash"),
        entry.get("baseline_source") or default_source,
    )


# =========================================================
# OPTIONAL: PACKAGE-LEVEL HELPER
# =========================================================

def enrich_runtime_hashes(
    pkg: Package,
    install_dir: str | Path,
    baseline_hashes: BaselineHashes | None = None,
) -> Package:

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
