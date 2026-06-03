"""
ros2_sbom/sbom/supply_chain_mapper.py

Stage 3 — 보안 상태·무결성 정보를 CycloneDX supply_chain:* properties로 변환한다.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ros2_sbom.models.sbom import CycloneDXProperty

_STATUS_KEYS = (
    ("provenance_status",      "supply_chain:provenance_status"),
    ("integrity_status",       "supply_chain:integrity_status"),
    ("runtime_surface_status", "supply_chain:runtime_surface_status"),
)


class SupplyChainPropertyMapper:
    def map_properties(self, pkg: Any) -> list[CycloneDXProperty]:
        props: list[CycloneDXProperty] = []
        props.extend(self.map_status_properties(pkg))
        props.extend(self.map_baseline_properties(pkg))
        return props

    def map_status_properties(self, pkg: Any) -> list[CycloneDXProperty]:
        m = _mapping(pkg)
        ss = _mapping(m.get("security_status") or {})
        props: list[CycloneDXProperty] = []
        for field, prop_name in _STATUS_KEYS:
            val = ss.get(field)
            if val is not None:
                props.append(_property(prop_name, val))
        return props

    def map_baseline_properties(self, pkg: Any) -> list[CycloneDXProperty]:
        m = _mapping(pkg)
        file_hashes = m.get("file_hashes") or []
        source = _aggregate_baseline_source(file_hashes)
        props = [_property("supply_chain:baseline_source", source)]

        # baseline_trust: baseline이 있으면 "verified", 없으면 "unknown"
        trust = "unknown" if source in ("none", "no_baseline") else "verified"
        props.append(_property("supply_chain:baseline_trust", trust))
        return props


def _aggregate_baseline_source(file_hashes: Any) -> str:
    if not isinstance(file_hashes, list) or len(file_hashes) == 0:
        return "none"
    sources: set[str] = {
        str(item.get("baseline_source", "none"))
        for item in file_hashes
        if isinstance(item, Mapping)
    }
    sources.discard("")
    if not sources:
        return "none"
    if len(sources) == 1:
        return sources.pop()
    return "mixed"


def _mapping(obj: Any) -> dict[str, Any]:
    if isinstance(obj, Mapping):
        return obj  # type: ignore[return-value]
    return {}


def _property(name: str, value: Any) -> CycloneDXProperty:
    return CycloneDXProperty(name=name, value=str(value))
