from __future__ import annotations

from typing import Any

from ros2_sbom.models.sbom import CycloneDXBOM, CycloneDXComponent, CycloneDXLicense
from ros2_sbom.resolver.purl import make_purl
from ros2_sbom.sbom.ros2_property_mapper import ROS2PropertyMapper
from ros2_sbom.sbom.supply_chain_mapper import SupplyChainPropertyMapper


class SBOMGenerator:
    def __init__(self) -> None:
        self._ros2_mapper = ROS2PropertyMapper()
        self._supply_chain_mapper = SupplyChainPropertyMapper()

    def generate(self, stage2_data: dict[str, Any]) -> CycloneDXBOM:
        bom = CycloneDXBOM()
        for pkg in stage2_data.get("packages", []):
            if isinstance(pkg, dict):
                bom.components.append(self.build_component(pkg))
        return bom

    def build_component(self, pkg: dict[str, Any]) -> CycloneDXComponent:
        name = str(pkg.get("name", ""))
        version = self._resolve_version(pkg)
        purl = self._resolve_purl(pkg, name, version)

        properties = []
        properties.extend(self._ros2_mapper.map_properties(pkg))
        properties.extend(self._supply_chain_mapper.map_properties(pkg))

        return CycloneDXComponent(
            type="library",
            name=name,
            version=version,
            purl=purl,
            bom_ref=purl,
            licenses=self.normalize_licenses(pkg),
            properties=properties,
        )

    def normalize_licenses(self, pkg: dict[str, Any]) -> list[CycloneDXLicense]:
        licenses = pkg.get("licenses", [])
        if isinstance(licenses, str):
            licenses = [licenses]
        return CycloneDXLicense.from_list(licenses)

    def _resolve_version(self, pkg: dict[str, Any]) -> str:
        return str(pkg.get("version") or (pkg.get("install_metadata") or {}).get("version") or "")

    def _resolve_purl(self, pkg: dict[str, Any], name: str, version: str) -> str | None:
        if pkg.get("purl"):
            return str(pkg["purl"])
        return make_purl(name=name, ecosystem=str(pkg.get("ecosystem", "unknown")), version=version)
