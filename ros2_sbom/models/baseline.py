"""
민서용 baseline 모델 (최소 버전)
runtime_surface + provenance 판단용
"""

from dataclasses import dataclass, field
from typing import Optional, List


# =========================
# File Hash Entry (hash_collector 요구)
# =========================
@dataclass
@dataclass
class FileHashEntry:
    path: str
    hash: str

    file_type: str = "other"

    baseline_sha256: str | None = None
    baseline_source: str | None = None
    integrity_status: str = "unknown"


# =========================
# Baseline Info Model
# =========================
@dataclass
class BaselineInfo:
    package_name: str
    version: Optional[str] = None

    executables: List[str] = field(default_factory=list)
    libraries: List[str] = field(default_factory=list)
    launch_files: List[str] = field(default_factory=list)
    plugin_libraries: List[str] = field(default_factory=list)

    def __post_init__(self):
        # 안전 보정 (None 들어와도 list로 유지)
        self.executables = self.executables or []
        self.libraries = self.libraries or []
        self.launch_files = self.launch_files or []
        self.plugin_libraries = self.plugin_libraries or []

    def to_dict(self) -> dict:
        return {
            "package_name": self.package_name,
            "version": self.version,
            "executables": self.executables,
            "libraries": self.libraries,
            "launch_files": self.launch_files,
            "plugin_libraries": self.plugin_libraries,
        }

    def __repr__(self) -> str:
        return (
            f"BaselineInfo("
            f"pkg={self.package_name}, "
            f"exe={len(self.executables)}, "
            f"lib={len(self.libraries)})"
        )