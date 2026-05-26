from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ros2_sbom.models.sbom import CycloneDXProperty


class SupplyChainPropertyMapper:
    """Translate Stage 2 supply-chain metadata into CycloneDX properties."""

    def map_properties(self, pkg: dict[str, Any]) -> list[CycloneDXProperty]:
        properties = self.map_status_properties(pkg)
        properties.extend(self.map_baseline_properties(pkg))
        return properties

    def map_status_properties(self, pkg: dict[str, Any]) -> list[CycloneDXProperty]:
        security_status = _mapping(pkg.get("security_status"))

        properties = [
            _property(
                "supply_chain:provenance_status",
                security_status.get("provenance_status"),
                "unknown",
            ),
            _property(
                "supply_chain:integrity_status",
                security_status.get("integrity_status"),
                "no_baseline",
            ),
            _property(
                "supply_chain:runtime_surface_status",
                security_status.get("runtime_surface_status"),
                "unknown",
            ),
            _property(
                "supply_chain:behavior_evidence_status",
                security_status.get("behavior_evidence_status"),
                "none",
            ),
        ]

        derived_label = security_status.get("derived_label")
        if derived_label not in (None, ""):
            properties.append(
                CycloneDXProperty(
                    name="supply_chain:derived_label",
                    value=str(derived_label),
                )
            )

        return properties

    def map_baseline_properties(self, pkg: dict[str, Any]) -> list[CycloneDXProperty]:
        baseline = _mapping(pkg.get("baseline"))

        baseline_source = (
            baseline.get("baseline_source")
            or pkg.get("baseline_source")
            or self._aggregate_baseline_source(pkg.get("file_hashes", []))
        )
        baseline_trust = baseline.get("baseline_trust") or pkg.get("baseline_trust")

        return [
            _property("supply_chain:baseline_source", baseline_source, "none"),
            _property("supply_chain:baseline_trust", baseline_trust, "unknown"),
        ]

    def _aggregate_baseline_source(self, file_hashes: Any) -> str:
        if not isinstance(file_hashes, list):
            return "none"

        sources = {
            str(entry.get("baseline_source"))
            for entry in file_hashes
            if isinstance(entry, Mapping) and entry.get("baseline_source")
        }
        if not sources:
            return "none"
        if len(sources) == 1:
            return sources.pop()
        return "mixed"


def _mapping(value: Any) -> Mapping[str, Any]:
    if isinstance(value, Mapping):
        return value
    return {}


def _property(name: str, value: Any, default: str) -> CycloneDXProperty:
    if value in (None, ""):
        value = default
    return CycloneDXProperty(name=name, value=str(value))