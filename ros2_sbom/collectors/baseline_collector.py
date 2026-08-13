"""Baseline 해시 저장·조회 (self-baseline 방식).

정상 상태를 한 번 스캔해 data/baselines/<pkg>.json 에 기록하고,
이후 스캔에서 그 값을 기준으로 변조를 판정한다.

경로 키는 install_dir 기준 상대경로로 정규화한다. 절대경로를 그대로
저장하면 다른 PC에서 키가 하나도 맞지 않아 전부 no_baseline이 된다.

Stage: 1 (무결성 baseline)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ros2_sbom.models.baseline import BaselineInfo, FileHashEntry


DEFAULT_BASELINE_DIR = Path("data/baselines")


class BaselineCollector:

    def __init__(self, baseline_dir: str | Path | None = None) -> None:
        self.baseline_dir = Path(baseline_dir or DEFAULT_BASELINE_DIR).expanduser()

    def load_apt_baseline(self, pkg_name: str) -> BaselineInfo | None:
        """저장된 baseline을 읽어 BaselineInfo로 반환. 없으면 None."""
        path = self._path_for(pkg_name)
        if not path.exists():
            return None

        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return None

        entries = [
            FileHashEntry(path=str(p), hash=str(h), integrity_status="baseline")
            for p, h in (raw.get("file_hashes") or {}).items()
        ]

        return BaselineInfo(
            baseline_source=raw.get("baseline_source", "self_baseline"),
            baseline_trust=raw.get("baseline_trust", "medium"),
            baseline_available=bool(entries),
            provenance_status=raw.get("provenance_status", "unknown"),
            file_hashes=entries,
        )

    def load_baseline_hashes(self, pkg_name: str) -> dict[str, str] | None:
        """hash_collector가 요구하는 BaselineHashes 형식으로 변환해 반환.

        BaselineInfo(List[FileHashEntry])와 BaselineHashes(Mapping[경로, 해시])는
        타입이 다르므로 이 변환이 반드시 필요하다.
        """
        info = self.load_apt_baseline(pkg_name)
        if info is None or not info.file_hashes:
            return None
        return {e.path: e.hash for e in info.file_hashes}

    def save_baseline(
        self,
        pkg_name: str,
        file_hashes: list[Any],
        install_dir: str | Path | None = None,
        baseline_source: str = "self_baseline",
        baseline_trust: str = "medium",
        provenance_status: str = "unknown",
    ) -> Path:
        """현재 스캔 결과를 baseline으로 기록한다."""
        root = Path(install_dir).expanduser().resolve() if install_dir else None

        mapping: dict[str, str] = {}
        for entry in file_hashes or []:
            if isinstance(entry, dict):
                p, h = entry.get("path"), entry.get("hash")
            else:
                p, h = getattr(entry, "path", None), getattr(entry, "hash", None)
            if p and h:
                mapping[self._normalize(p, root)] = h

        payload = {
            "package": pkg_name,
            "baseline_source": baseline_source,
            "baseline_trust": baseline_trust,
            "provenance_status": provenance_status,
            "file_count": len(mapping),
            "file_hashes": mapping,
        }

        path = self._path_for(pkg_name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return path

    def determine_provenance(self, pkg) -> str:
        """이름만으로 판정하지 않는다.

        기존 구현은 name에 'nav2'가 들어가면 official로 판정해
        위장 패키지 nav2_amc1이 그대로 통과했다.
        """
        name = pkg.get("name", "") if isinstance(pkg, dict) else getattr(pkg, "name", "")
        eco = pkg.get("ecosystem") if isinstance(pkg, dict) else getattr(pkg, "ecosystem", None)

        if eco in ("ros", "apt") and self._path_for(name).exists():
            return "official"
        if eco in ("ros", "apt"):
            return "declared_official_unverified"
        return "unknown"

    def determine_baseline_source(self, pkg) -> str:
        eco = pkg.get("ecosystem") if isinstance(pkg, dict) else getattr(pkg, "ecosystem", None)
        if eco == "apt":
            return "package_manager"
        if eco == "ros":
            return "self_baseline"
        return "unknown"

    def determine_baseline_trust(self, pkg) -> str:
        """원본은 pip/unknown에서 return 없이 None을 반환하는 버그가 있었다."""
        eco = pkg.get("ecosystem") if isinstance(pkg, dict) else getattr(pkg, "ecosystem", None)
        if eco in ("apt", "ros"):
            return "high"
        if eco == "pip":
            return "medium"
        return "low"

    def _path_for(self, pkg_name: str) -> Path:
        safe = "".join(c for c in str(pkg_name) if c.isalnum() or c in "._-")
        return self.baseline_dir / f"{safe}.json"

    @staticmethod
    def _normalize(path_str: str, root: Path | None) -> str:
        p = Path(path_str)
        if root is not None and p.is_absolute():
            try:
                return p.resolve().relative_to(root).as_posix()
            except ValueError:
                pass
        return p.as_posix()
