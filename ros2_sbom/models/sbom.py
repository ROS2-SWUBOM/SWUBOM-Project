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
from typing import List, Optional


@dataclass
class CycloneDXProperty:
    """
    CycloneDX properties 배열의 단일 항목.

    value는 CycloneDX 호환성을 위해 반드시 문자열로 저장한다.
    list 값은 JSON 문자열, bool 값은 "true" / "false" 문자열로 변환한다.
    """

    name: str
    value: str

    @staticmethod
    def from_list(name: str, values: List[str]) -> "CycloneDXProperty":
        """list를 JSON 문자열 value로 변환하여 생성"""
        return CycloneDXProperty(
            name=name,
            value=json.dumps(values, ensure_ascii=False),
        )

    @staticmethod
    def from_bool(name: str, value: bool) -> "CycloneDXProperty":
        """bool을 "true" / "false" 문자열로 변환하여 생성"""
        return CycloneDXProperty(
            name=name,
            value="true" if value else "false",
        )

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "value": self.value,
        }


@dataclass
class CycloneDXLicense:
    """
    CycloneDX license 항목.

    CycloneDX 출력 형태:
        {"license": {"name": "Apache-2.0"}}
    """

    name: str

    @staticmethod
    def from_list(licenses: List[str]) -> List["CycloneDXLicense"]:
        """문자열 리스트를 CycloneDXLicense 리스트로 변환"""
        return [CycloneDXLicense(name=lic) for lic in licenses if lic]

    def to_dict(self) -> dict:
        return {
            "license": {
                "name": self.name,
            }
        }


@dataclass
class CycloneDXComponent:
    """
    CycloneDX component 단일 항목.

    properties에는 ros2:* / supply_chain:* 확장 property가 들어간다.
    """

    type: str = "library"
    name: str = ""
    version: str = ""
    purl: Optional[str] = None
    bom_ref: Optional[str] = None
    licenses: List[CycloneDXLicense] = field(default_factory=list)
    properties: List[CycloneDXProperty] = field(default_factory=list)

    def to_dict(self) -> dict:
        """
        CycloneDX component 구조로 직렬화.

        빈 값 생략 규칙:
        - version == ""      -> 생략
        - purl is None       -> 생략
        - bom_ref is None    -> 생략
        - licenses == []     -> 생략
        - properties == []   -> 생략
        """
        d: dict = {
            "type": self.type,
            "name": self.name,
        }

        if self.version:
            d["version"] = self.version

        if self.purl is not None:
            d["purl"] = self.purl

        if self.bom_ref is not None:
            d["bom-ref"] = self.bom_ref

        if self.licenses:
            d["licenses"] = [lic.to_dict() for lic in self.licenses]

        if self.properties:
            d["properties"] = [prop.to_dict() for prop in self.properties]

        return d


@dataclass
class CycloneDXBOM:
    """
    CycloneDX BOM 최상위 구조.
    """

    bomFormat: str = "CycloneDX"
    specVersion: str = "1.6"
    version: int = 1
    metadata: dict = field(default_factory=lambda: {
        "tools": [
            {
                "vendor": "ros2_sbom_project",
                "name": "ros2-sbom",
                "version": "0.1.0",
            }
        ],
        "properties": [
            {
                "name": "ros2_sbom:source_stage",
                "value": "stage2_metadata",
            }
        ],
    })
    components: List[CycloneDXComponent] = field(default_factory=list)

    def to_dict(self) -> dict:
        """CycloneDX JSON root 구조로 직렬화"""
        return {
            "bomFormat": self.bomFormat,
            "specVersion": self.specVersion,
            "version": self.version,
            "metadata": self.metadata,
            "components": [component.to_dict() for component in self.components],
        }


if __name__ == "__main__":
    bom = CycloneDXBOM()

    component = CycloneDXComponent(
        type="library",
        name="nav2_controller",
        version="1.1.13",
        purl="pkg:ros/nav2_controller@1.1.13",
        bom_ref="pkg:ros/nav2_controller@1.1.13",
        licenses=CycloneDXLicense.from_list(["Apache-2.0"]),
        properties=[
            CycloneDXProperty.from_list(
                "ros2:executables",
                ["controller_server"],
            ),
            CycloneDXProperty.from_list(
                "ros2:libraries",
                ["libcontroller_server.so"],
            ),
            CycloneDXProperty.from_list(
                "ros2:launch_files",
                ["controller_launch.py"],
            ),
            CycloneDXProperty.from_bool(
                "ros2:plugins",
                True,
            ),
            CycloneDXProperty.from_list(
                "ros2:plugin_libraries",
                ["libnav2_controller_plugins.so"],
            ),
            CycloneDXProperty(
                name="supply_chain:provenance_status",
                value="local",
            ),
            CycloneDXProperty(
                name="supply_chain:integrity_status",
                value="no_baseline",
            ),
            CycloneDXProperty(
                name="supply_chain:baseline_source",
                value="none",
            ),
            CycloneDXProperty(
                name="supply_chain:baseline_trust",
                value="unknown",
            ),
            CycloneDXProperty(
                name="supply_chain:runtime_surface_status",
                value="expected",
            ),
        ],
    )

    bom.components.append(component)

    print(json.dumps(bom.to_dict(), indent=2, ensure_ascii=False))