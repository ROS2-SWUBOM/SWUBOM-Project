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
            "plugin_xml": values("plugin_xml"),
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
        confidence=float(result.get("confidence", 0.0)),
        reason=str(result.get("reason", "")),
    )