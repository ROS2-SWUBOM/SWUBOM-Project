"""
ros2_sbom/models/sbom.py

Stage 3 - CycloneDX 출력 데이터 모델
--------------------------------------
Stage 3에서 생성하는 CycloneDX SBOM의 데이터 구조를 정의한다.

채우는 순서:
    sbom_generator.py       -> CycloneDXComponent 기본 필드 (민서)
    ros2_property_mapper.py -> ros2:* properties (세연)
    supply_chain_mapper.py  -> supply_chain:* properties (재희)
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

@dataclass
class CycloneDXRating:
    severity: str
    method: str | None = None
    vector: str | None = None
    score: float | None = None
    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {"severity": self.severity}
        if self.method: data["method"] = self.method
        if self.score is not None: data["score"] = self.score
        if self.vector: data["vector"] = self.vector
        return data

@dataclass
class CycloneDXVulnerability:
    id: str
    bom_ref: str | None = None
    source_name: str = "OSV"
    source_url: str | None = None
    ratings: list[CycloneDXRating] = field(default_factory=list)
    description: str = ""
    affects: list[str] = field(default_factory=list)
    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {"id": self.id}
        if self.bom_ref: data["bom-ref"] = self.bom_ref
        source: dict[str, Any] = {"name": self.source_name}
        if self.source_url: source["url"] = self.source_url
        data["source"] = source
        if self.ratings: data["ratings"] = [r.to_dict() for r in self.ratings]
        if self.description: data["description"] = self.description
        if self.affects: data["affects"] = [{"ref": ref} for ref in self.affects]
        return data


@dataclass
class CycloneDXProperty:
    name: str
    value: str

    @staticmethod
    def from_list(name: str, values: list[str]) -> "CycloneDXProperty":
        return CycloneDXProperty(name=name, value=json.dumps(values, ensure_ascii=False))

    @staticmethod
    def from_bool(name: str, value: bool) -> "CycloneDXProperty":
        return CycloneDXProperty(name=name, value="true" if value else "false")

    def to_dict(self) -> dict[str, str]:
        return {"name": self.name, "value": self.value}


@dataclass
class CycloneDXLicense:
    name: str

    @staticmethod
    def from_list(licenses: list[str]) -> list["CycloneDXLicense"]:
        return [CycloneDXLicense(name=license_name) for license_name in licenses if license_name]

    def to_dict(self) -> dict[str, dict[str, str]]:
        return {"license": {"name": self.name}}


@dataclass
class CycloneDXComponent:
    type: str = "library"
    name: str = ""
    version: str = ""
    purl: str | None = None
    bom_ref: str | None = None
    licenses: list[CycloneDXLicense] = field(default_factory=list)
    properties: list[CycloneDXProperty] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {"type": self.type, "name": self.name}
        if self.version:
            data["version"] = self.version
        if self.purl:
            data["purl"] = self.purl
        if self.bom_ref:
            data["bom-ref"] = self.bom_ref
        if self.licenses:
            data["licenses"] = [license_item.to_dict() for license_item in self.licenses]
        if self.properties:
            data["properties"] = [prop.to_dict() for prop in self.properties]
        return data


@dataclass
class CycloneDXBOM:
    bomFormat: str = "CycloneDX"
    specVersion: str = "1.6"
    version: int = 1
    metadata: dict[str, Any] = field(
        default_factory=lambda: {
            "tools": [{"vendor": "ros2_sbom_project", "name": "ros2-sbom", "version": "0.1.0"}],
            "properties": [{"name": "ros2_sbom:source_stage", "value": "stage2_metadata"}],
        }
    )
    components: list[CycloneDXComponent] = field(default_factory=list)
    vulnerabilities: list[CycloneDXVulnerability] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        result = {
            "bomFormat": self.bomFormat,
            "specVersion": self.specVersion,
            "version": self.version,
            "metadata": self.metadata,
            "components": [component.to_dict() for component in self.components],
        }
        if self.vulnerabilities:
            result["vulnerabilities"] = [v.to_dict() for v in self.vulnerabilities]
        return result
