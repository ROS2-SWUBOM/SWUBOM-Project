"""
ros2_sbom/sbom/nis_enricher.py

Stage 3 — 국정원 NIS-SBOM 기본항목 v1.0 적용 (SW 공급망 보안 가이드라인 2024-05, 표 35)
------------------------------------------------------------------------------------
CycloneDX 직렬화 결과(dict)에 NIS-SBOM 20개 기본항목 중 백엔드가 채울 수 있는
필드를 주입한다. 기존 파이프라인 산출물(components/properties)은 수정하지 않고
필드를 추가만 하므로 후속 Stage 입력과 호환된다.

채우는 항목 (번호는 표 35 기준):
    ①  SBOM Standard      → metadata.properties nis:sbom_standard
    ②  SBOM Type          → metadata.properties nis:sbom_type ("Analyzed")
    ③  CycloneDX No.      → serialNumber (urn:uuid)
    ⑤  SBOM ID            → nis:sbom_id (기업명-생성년월일-일련번호 6자리)
    ⑥⑦ Product Name/Ver.  → metadata.component
    ⑨  Component Alias    → component property nis:component_alias (apt 별칭 등)
    ⑩  Component Version  → package.xml <version> 백필
    ⑪  Component Supplier → package.xml <maintainer> → component.supplier
    ⑫  Component Hash     → stage2 file_hashes 매니페스트 SHA-256 → component.hashes
    ⑬  Component Path     → install_metadata.install_path → nis:component_path
    ⑭  SBOM Author        → metadata.authors
    ⑯  Dependency Rel.    → 최상위 dependencies[] 그래프 (bom-ref 기반)
    ⑰  Timestamp          → metadata.timestamp
    ⑱  License            → package.xml <license> 백필
    ⑲  Vul. DB            → metadata.properties nis:vul_db
"""

from __future__ import annotations

import hashlib
import json
import re
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ros2_sbom.resolver.purl import make_purl

NIS_STANDARD = "NIS-SBOM 1.0 / CycloneDX 1.6"
NIS_SBOM_TYPE = "Analyzed"  # colcon build 완료 후 install 트리 분석 기반
NIS_VUL_DB = "OSV, NVD(CVE)"


class NISEnricher:
    def __init__(
        self,
        org: str = "SWUBOM",
        author: str = "SWUBOM pipeline",
        product_name: str = "Nav2 Navigation Stack",
        product_version: str = "ROS 2 Humble",
        serial_file: Path | None = None,
    ) -> None:
        self.org = org
        self.author = author
        self.product_name = product_name
        self.product_version = product_version
        self.serial_file = serial_file

    def enrich(
        self,
        payload: dict[str, Any],
        stage2_data: dict[str, Any] | None = None,
        workspace_src: Path | str | None = None,
    ) -> dict[str, Any]:
        stage2_data = stage2_data or {}
        stage2_index = self._index_stage2(stage2_data)
        pkgxml_index = self._index_package_xml(workspace_src)
        install_dir = str(stage2_data.get("install_dir") or "")

        self._enrich_metadata(payload)

        for component in payload.get("components", []):
            name = component.get("name", "")
            self._enrich_component(
                component,
                stage2_pkg=stage2_index.get(name, {}),
                pkgxml=pkgxml_index.get(name, {}),
                install_dir=install_dir,
            )

        self._build_dependency_graph(payload, stage2_index)
        return payload

    @staticmethod
    def backfill_stage_versions(
        stage2_data: dict[str, Any], workspace_src: Path | str | None = None
    ) -> int:
        """stage2 패키지에 package.xml <version>과 ecosystem을 주입한다.

        SBOM 생성·CVE 스캔 전에 호출하면 purl이 생성되고 버전 고정(pinned)되어
        CVE 매칭 대상에서 제외되지 않는다. 버전을 주입한 패키지 수를 반환한다.
        (워크스페이스 소스 빌드 패키지이므로 ecosystem 기본값은 "ros".)
        """
        pkgxml_index = NISEnricher._index_package_xml(
            workspace_src or stage2_data.get("workspace")
        )
        filled = 0
        for pkg in stage2_data.get("packages", []):
            if not isinstance(pkg, dict):
                continue
            pkg.setdefault("ecosystem", "ros")
            if pkg.get("version"):
                continue
            name = pkg.get("name", "")
            version = (
                pkgxml_index.get(name, {}).get("version")
                or (pkg.get("install_metadata") or {}).get("version")
                or ""
            )
            if version:
                pkg["version"] = version
                filled += 1
        return filled

    # ------------------------------------------------------------------
    # metadata (①②③⑤⑥⑦⑭⑰⑲)
    # ------------------------------------------------------------------

    def _enrich_metadata(self, payload: dict[str, Any]) -> None:
        payload.setdefault("serialNumber", f"urn:uuid:{uuid.uuid4()}")

        metadata = payload.setdefault("metadata", {})
        metadata.setdefault(
            "timestamp", datetime.now(timezone.utc).isoformat(timespec="seconds")
        )
        metadata.setdefault("authors", [{"name": self.author}])
        metadata.setdefault(
            "component",
            {
                "type": "application",
                "bom-ref": f"product:{self._slug(self.product_name)}",
                "name": self.product_name,
                "version": self.product_version,
            },
        )

        properties = metadata.setdefault("properties", [])
        existing = {prop.get("name") for prop in properties}
        for name, value in (
            ("nis:sbom_standard", NIS_STANDARD),
            ("nis:sbom_type", NIS_SBOM_TYPE),
            ("nis:sbom_id", self._next_sbom_id()),
            ("nis:vul_db", NIS_VUL_DB),
        ):
            if name not in existing:
                properties.append({"name": name, "value": value})

    def _next_sbom_id(self) -> str:
        """⑤ SBOM ID: 기업명-생성년월일-일련번호(6자리)."""
        today = datetime.now(timezone.utc).strftime("%Y%m%d")
        seq = 1
        if self.serial_file is not None:
            try:
                state = json.loads(self.serial_file.read_text(encoding="utf-8"))
                if state.get("date") == today:
                    seq = int(state.get("seq", 0)) + 1
            except (OSError, ValueError):
                pass
            try:
                self.serial_file.parent.mkdir(parents=True, exist_ok=True)
                self.serial_file.write_text(
                    json.dumps({"date": today, "seq": seq}), encoding="utf-8"
                )
            except OSError:
                pass
        return f"{self.org}-{today}-{seq:06d}"

    # ------------------------------------------------------------------
    # component (⑨⑩⑪⑫⑬⑱)
    # ------------------------------------------------------------------

    def _enrich_component(
        self,
        component: dict[str, Any],
        stage2_pkg: dict[str, Any],
        pkgxml: dict[str, Any],
        install_dir: str = "",
    ) -> None:
        name = component.get("name", "")
        install_meta = stage2_pkg.get("install_metadata") or {}

        # ⑩ version 백필: package.xml → install_metadata
        if not component.get("version"):
            version = pkgxml.get("version") or install_meta.get("version") or ""
            if version:
                component["version"] = version
                purl = component.get("purl")
                if purl and "@" not in purl:
                    component["purl"] = f"{purl}@{version}"

        # ⑮ purl 백필: 워크스페이스 소스 빌드 패키지는 ros 생태계로 식별
        if not component.get("purl"):
            purl = make_purl(
                name=name,
                ecosystem=str(stage2_pkg.get("ecosystem") or "ros"),
                version=component.get("version", ""),
            )
            if purl:
                component["purl"] = purl

        component.setdefault("bom-ref", component.get("purl") or f"pkg:generic/{name}")

        # ⑱ license 백필
        if not component.get("licenses") and pkgxml.get("licenses"):
            component["licenses"] = [
                {"license": {"name": license_name}}
                for license_name in pkgxml["licenses"]
            ]

        # ⑪ supplier: package.xml maintainer
        if not component.get("supplier") and pkgxml.get("maintainers"):
            maintainers = pkgxml["maintainers"]
            supplier: dict[str, Any] = {"name": maintainers[0]["name"]}
            contacts = [m for m in maintainers if m.get("email")]
            if contacts:
                supplier["contact"] = [
                    {"name": m["name"], "email": m["email"]} for m in contacts
                ]
            component["supplier"] = supplier

        # ⑫ hash: 파일 해시 목록의 매니페스트 SHA-256 (컴포넌트 단위 검증값)
        manifest_hash, hash_count = self._manifest_hash(stage2_pkg.get("file_hashes"))
        if manifest_hash and not component.get("hashes"):
            component["hashes"] = [{"alg": "SHA-256", "content": manifest_hash}]

        properties = component.setdefault("properties", [])
        existing = {prop.get("name") for prop in properties}

        def add_property(prop_name: str, value: str) -> None:
            if value and prop_name not in existing:
                properties.append({"name": prop_name, "value": value})

        # ⑬ path — install_metadata 우선, 없으면 install 트리에서 실제 위치 검증
        component_path = install_meta.get("install_path", "")
        if not component_path and install_dir and name:
            candidate = Path(install_dir) / name
            if candidate.is_dir():
                component_path = str(candidate)
        add_property("nis:component_path", component_path)
        # ⑨ alias: rosdep→apt 별칭 (ros-humble-* 바이너리 패키지명)
        add_property(
            "nis:component_alias", json.dumps(self._aliases(name), ensure_ascii=False)
        )
        if hash_count:
            add_property("nis:file_hash_count", str(hash_count))

    @staticmethod
    def _manifest_hash(file_hashes: Any) -> tuple[str, int]:
        if not isinstance(file_hashes, list) or not file_hashes:
            return "", 0
        entries = sorted(
            f"{fh.get('path', '')}:{fh.get('hash', '')}"
            for fh in file_hashes
            if isinstance(fh, dict) and fh.get("hash")
        )
        if not entries:
            return "", 0
        digest = hashlib.sha256("\n".join(entries).encode("utf-8")).hexdigest()
        return digest, len(entries)

    @staticmethod
    def _aliases(name: str) -> list[str]:
        if not name:
            return []
        return [f"ros-humble-{name.replace('_', '-')}"]

    # ------------------------------------------------------------------
    # dependencies (⑯)
    # ------------------------------------------------------------------

    def _build_dependency_graph(
        self, payload: dict[str, Any], stage2_index: dict[str, dict[str, Any]]
    ) -> None:
        ref_by_name = {
            component.get("name"): component.get("bom-ref")
            for component in payload.get("components", [])
            if component.get("bom-ref")
        }
        dependencies: list[dict[str, Any]] = []

        product_ref = (payload.get("metadata", {}).get("component") or {}).get("bom-ref")
        if product_ref and ref_by_name:
            dependencies.append(
                {"ref": product_ref, "dependsOn": sorted(ref_by_name.values())}
            )

        for name, ref in ref_by_name.items():
            depends = (stage2_index.get(name) or {}).get("depends") or {}
            dep_names: set[str] = set()
            for scope in ("build", "exec"):
                for dep in depends.get(scope) or []:
                    dep_name = dep.get("name") if isinstance(dep, dict) else str(dep)
                    if dep_name and dep_name in ref_by_name and dep_name != name:
                        dep_names.add(dep_name)
            dependencies.append(
                {
                    "ref": ref,
                    "dependsOn": sorted(ref_by_name[d] for d in dep_names),
                }
            )

        payload["dependencies"] = dependencies

    # ------------------------------------------------------------------
    # 입력 인덱싱
    # ------------------------------------------------------------------

    @staticmethod
    def _index_stage2(stage2_data: dict[str, Any]) -> dict[str, dict[str, Any]]:
        return {
            pkg["name"]: pkg
            for pkg in stage2_data.get("packages", [])
            if isinstance(pkg, dict) and pkg.get("name")
        }

    @staticmethod
    def _index_package_xml(
        workspace_src: Path | str | None,
    ) -> dict[str, dict[str, Any]]:
        """workspace src 트리의 package.xml에서 version/license/maintainer를 수집한다."""
        if not workspace_src:
            return {}
        src_root = Path(workspace_src).expanduser()
        if not src_root.is_dir():
            return {}

        index: dict[str, dict[str, Any]] = {}
        for xml_path in src_root.rglob("package.xml"):
            try:
                root = ET.parse(xml_path).getroot()
            except (ET.ParseError, OSError):
                continue
            name = (root.findtext("name") or "").strip()
            if not name:
                continue
            index[name] = {
                "version": (root.findtext("version") or "").strip(),
                "licenses": [
                    text.strip()
                    for el in root.findall("license")
                    if (text := el.text or "").strip()
                ],
                "maintainers": [
                    {
                        "name": (el.text or "").strip(),
                        "email": (el.get("email") or "").strip(),
                    }
                    for el in root.findall("maintainer")
                    if (el.text or "").strip()
                ],
            }
        return index

    @staticmethod
    def _slug(value: str) -> str:
        return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
