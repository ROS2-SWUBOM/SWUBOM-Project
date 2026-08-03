from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ros2_sbom.llm.qwen_client import QwenClient


@dataclass
class LLMClassification:
    classification: str
    confidence: float
    reason: str


def build_unknown_package_summary(pkg: Any) -> dict[str, Any]:
    surface = getattr(pkg, "runtime_surface", None)
    file_hashes = getattr(pkg, "file_hashes", None) or []

    def values(name: str) -> list[str]:
        return list(getattr(surface, name, None) or [])

    return {
        "name": getattr(pkg, "name", None),
        "version": getattr(pkg, "version", None),
        "ecosystem": getattr(pkg, "ecosystem", "unknown"),
        "install_source": getattr(pkg, "install_source", None),
        "runtime_surface": {
            "executables": values("executables"),
            "libraries": values("libraries"),
            "launch_files": values("launch_files"),
            "plugin_xml_files": values("plugin_xml_files"),
            "plugin_libraries": values("plugin_libraries"),
            "python_files": values("python_files"),
            "message_interfaces": values("message_interfaces"),
        },
        "hash_evidence": [
            {
                "path": getattr(h, "path", None),
                "file_type": getattr(h, "file_type", None),
                "integrity_status": getattr(h, "integrity_status", None),
            }
            for h in file_hashes
        ],
    }


def classify_unknown_package(
    summary: dict[str, Any],
    client: QwenClient | None = None,
) -> LLMClassification:
    result = (client or QwenClient()).classify_unknown_package(summary)

    if result is None:
        return LLMClassification("unknown_unverified_package", 0.0, "llm_unavailable")

    return LLMClassification(
        classification=str(result.get("classification", "unknown_unverified_package")),
        confidence=_clamp_confidence(result.get("confidence", 0.0)),
        reason=str(result.get("reason", "")),
    )


def _clamp_confidence(value: Any) -> float:
    try:
        confidence = float(value)
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, min(1.0, confidence))

def build_unknown_package_summary_from_dict(pkg: dict) -> dict:
    """
    stage2_metadata.json의 dict 형식 패키지에서 요약 생성.
    extract_unknown_packages.py에서 사용.
    """
    surface = pkg.get("runtime_surface", {}) or {}
    status = pkg.get("security_status", {}) or {}

    def count(key: str) -> int:
        val = surface.get(key, [])
        return len(val) if isinstance(val, list) else 0

    keyword_evidence = status.get("keyword_evidence", {}) or {}

    declared_deps = []
    depends = pkg.get("depends", {}) or {}
    if isinstance(depends, dict):
        dependency_items = depends.get("exec", []) or []
    elif isinstance(depends, list):
        dependency_items = depends
    else:
        dependency_items = []
    for dep in dependency_items:
        if isinstance(dep, dict):
            declared_deps.append(dep.get("name", ""))
        elif isinstance(dep, str):
            declared_deps.append(dep)

    integrity_counts: dict[str, int] = {}
    for item in pkg.get("file_hashes", []) or []:
        if isinstance(item, dict):
            state = str(item.get("integrity_status") or "unknown")
            integrity_counts[state] = integrity_counts.get(state, 0) + 1

    return {
        "package": pkg.get("name", ""),
        "version": pkg.get("version"),
        "ecosystem": pkg.get("ecosystem", "unknown"),
        "installed": bool(pkg.get("installed")),
        "install_source": pkg.get("install_source")
        or (pkg.get("install_metadata", {}) or {}).get("discovery_method"),
        "declared_dependencies": declared_deps,
        "executables_count": count("executables"),
        "libraries_count": count("libraries"),
        "launch_files_count": count("launch_files"),
        "plugin_count": count("plugin_libraries"),
        "integrity_evidence_counts": integrity_counts,
        "message_interfaces": bool(count("message_interfaces")),
        "keyword_summary": {
            "network_api": keyword_evidence.get("network", 0),
            "subprocess_api": keyword_evidence.get("subprocess", 0),
            "base64_api": keyword_evidence.get("obfuscation", 0),
        },
    }
