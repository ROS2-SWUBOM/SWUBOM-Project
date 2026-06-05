from dataclasses import dataclass
from typing import Optional, List


@dataclass
class FileHashEntry:
    path: str
    hash: str

    file_type: str = "other"

    baseline_sha256: str | None = None
    baseline_source: str | None = None
    integrity_status: str = "unknown"


@dataclass
class BaselineInfo:
    baseline_source: Optional[str] = None
    baseline_trust: Optional[str] = None
    baseline_available: bool = False
    provenance_status: Optional[str] = None
    file_hashes: List[FileHashEntry] = None
