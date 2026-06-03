"""
ros2_sbom/sbom/sbom_generator.py

Stage 3 - CycloneDX SBOM 생성기
---------------------------------
Stage 2 package dict를 CycloneDX component 기본 필드로 변환하고
BOM 전체를 생성한다.
"""

from __future__ import annotations

from typing import Any

from ros2_sbom.models.sbom import (
    CycloneDXBOM,
    CycloneDXComponent,
    CycloneDXLicense,
)
from ros2_sbom.resolver.purl import make_purl
from ros2_sbom.sbom.ros2_property_mapper import ROS2PropertyMapper
from ros2_sbom.sbom.supply_chain_mapper import SupplyChainPropertyMapper


class SBOMGenerator:
    def __init__(self) -> None:
        self._ros2_mapper = ROS2PropertyMapper()
        self._supply_chain_mapper = SupplyChainPropertyMapper()

    def generate(self, stage2_data: dict[str, Any]) -> CycloneDXBOM:
        """stage2_metadata.json 전체를 받아 CycloneDXBOM 반환."""
        bom = CycloneDXBOM()
        packages = stage2_data.get("packages", [])
        for pkg in packages:
            component = self.build_component(pkg)
            bom.components.append(component)
        return bom

    def build_component(self, pkg: dict[str, Any]) -> CycloneDXComponent:
        """package dict 하나를 CycloneDXComponent로 변환."""
        name = pkg.get("name", "")
        version = self._resolve_version(pkg)
        purl = self._resolve_purl(pkg, name, version)

        properties = []
        properties.extend(self._ros2_mapper.map_properties(pkg))
        properties.extend(self._supply_chain_mapper.map_properties(pkg))

        return CycloneDXComponent(
            type=self.component_type(pkg),
            name=name,
            version=version,
            purl=purl,
            bom_ref=purl,
            licenses=self.normalize_licenses(pkg),
            properties=properties,
        )

    def component_type(self, pkg: dict[str, Any]) -> str:
        """ROS 2 패키지는 기본 library로 통일."""
        return "library"

    def normalize_licenses(self, pkg: dict[str, Any]) -> list[CycloneDXLicense]:
        """licenses 필드를 CycloneDXLicense 리스트로 변환."""
        licenses = pkg.get("licenses", [])
        if not licenses:
            return []
        if isinstance(licenses, str):
            licenses = [licenses]
        return CycloneDXLicense.from_list(licenses)

    def _resolve_version(self, pkg: dict[str, Any]) -> str:
        """version 필드 우선, 없으면 install_metadata에서 가져옴."""
        version = pkg.get("version", "")
        if not version:
            version = (pkg.get("install_metadata") or {}).get("version", "")
        return version or ""

    def _resolve_purl(self, pkg: dict[str, Any], name: str, version: str) -> str | None:
        """purl 필드 우선, 없으면 make_purl로 생성."""
        purl = pkg.get("purl")
        if purl:
            return purl
        ecosystem = pkg.get("ecosystem", "unknown")
        return make_purl(name=name, ecosystem=ecosystem, version=version)
