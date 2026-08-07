"""
ros2_sbom/sbom/nis_validator.py

국정원 NIS-SBOM 기본항목 v1.0 적합성 검증기
--------------------------------------------
생성된 CycloneDX SBOM(dict)을 표 35의 20개 항목에 대해 채점한다.
대시보드의 NisCompliance 뷰가 소비할 수 있는 구조화 리포트를 반환한다.

status: "ok"(충족) | "part"(부분 충족) | "miss"(미충족) | "na"(해당 없음)
coverage_pct: 컴포넌트 단위 항목은 실측 비율(%), 문서 단위 항목은 0/100.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

NIS_STANDARD_LABEL = (
    "NIS-SBOM 기본항목 v1.0 — 국가정보원 『SW 공급망 보안 가이드라인』(2024-05) 표 35"
)

_FIELDS: list[tuple[int, str, str]] = [
    (1, "SBOM Standard", "SBOM 표준"),
    (2, "SBOM Type", "SBOM 생성단계"),
    (3, "CycloneDX No.", "CycloneDX 번호"),
    (4, "SPDX Doc. ID", "SPDX 문서번호"),
    (5, "SBOM ID", "SBOM 문서번호"),
    (6, "Product Name", "제품 이름"),
    (7, "Product Version", "제품 버전"),
    (8, "Component Name", "컴포넌트 이름"),
    (9, "Component Alias", "컴포넌트 별칭"),
    (10, "Component Version", "컴포넌트 버전"),
    (11, "Component Supplier Name", "컴포넌트 공급자 이름"),
    (12, "Component Hash", "컴포넌트 해시"),
    (13, "Component Path", "컴포넌트 경로"),
    (14, "SBOM Author Name", "SBOM 작성자"),
    (15, "Unique Identifier", "고유 식별자"),
    (16, "Dependency Relationship", "종속성 관계"),
    (17, "Timestamp", "SBOM 생성일시"),
    (18, "License Name·Version", "라이선스 이름·버전"),
    (19, "Vul. DB", "보안취약점 DB"),
    (20, "Vul. Info", "보안취약점 정보"),
]


class NISValidator:
    def validate(
        self,
        payload: dict[str, Any],
        cve_report: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        components = [
            component
            for component in payload.get("components", [])
            if isinstance(component, dict)
        ]
        metadata = payload.get("metadata") or {}
        meta_props = self._props(metadata.get("properties"))
        product = metadata.get("component") or {}

        checks: dict[int, tuple[float, str]] = {
            1: self._doc_check(
                meta_props.get("nis:sbom_standard")
                or (payload.get("bomFormat") and payload.get("specVersion")),
                detail=meta_props.get("nis:sbom_standard")
                or f"{payload.get('bomFormat', '')} {payload.get('specVersion', '')}".strip(),
            ),
            2: self._doc_check(
                meta_props.get("nis:sbom_type"),
                detail=meta_props.get("nis:sbom_type", ""),
            ),
            3: self._doc_check(
                payload.get("serialNumber"), detail=payload.get("serialNumber", "")
            ),
            5: self._doc_check(
                meta_props.get("nis:sbom_id"), detail=meta_props.get("nis:sbom_id", "")
            ),
            6: self._doc_check(product.get("name"), detail=product.get("name", "")),
            7: self._doc_check(
                product.get("version"), detail=product.get("version", "")
            ),
            8: self._component_ratio(components, lambda c: bool(c.get("name"))),
            9: self._component_ratio(
                components,
                lambda c: bool(self._props(c.get("properties")).get("nis:component_alias")),
            ),
            10: self._component_ratio(components, lambda c: bool(c.get("version"))),
            11: self._component_ratio(
                components, lambda c: bool((c.get("supplier") or {}).get("name"))
            ),
            12: self._component_ratio(components, lambda c: bool(c.get("hashes"))),
            13: self._component_ratio(
                components,
                lambda c: bool(self._props(c.get("properties")).get("nis:component_path")),
            ),
            14: self._doc_check(
                metadata.get("authors"),
                detail=", ".join(
                    author.get("name", "") for author in metadata.get("authors") or []
                ),
            ),
            15: self._component_ratio(components, lambda c: bool(c.get("purl"))),
            16: self._dependency_check(payload, components),
            17: self._doc_check(
                metadata.get("timestamp"), detail=metadata.get("timestamp", "")
            ),
            18: self._component_ratio(components, lambda c: bool(c.get("licenses"))),
            19: self._doc_check(
                meta_props.get("nis:vul_db"), detail=meta_props.get("nis:vul_db", "")
            ),
            20: self._vul_info_check(payload, cve_report),
        }

        items = []
        for n, field, field_ko in _FIELDS:
            if n == 4:  # CycloneDX 채택 → SPDX 문서번호 해당 없음
                items.append(
                    self._item(n, field, field_ko, "na", 0, "CycloneDX 채택으로 해당 없음")
                )
                continue
            coverage, detail = checks[n]
            status = "ok" if coverage >= 100 else ("part" if coverage > 0 else "miss")
            items.append(self._item(n, field, field_ko, status, coverage, detail))

        summary = {
            "ok": sum(1 for item in items if item["status"] == "ok"),
            "part": sum(1 for item in items if item["status"] == "part"),
            "miss": sum(1 for item in items if item["status"] == "miss"),
            "na": sum(1 for item in items if item["status"] == "na"),
        }
        scored = [item for item in items if item["status"] != "na"]
        summary["score_pct"] = round(
            sum(item["coverage_pct"] for item in scored) / len(scored), 1
        ) if scored else 0.0

        return {
            "standard": NIS_STANDARD_LABEL,
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "component_count": len(components),
            "summary": summary,
            "items": items,
        }

    # ------------------------------------------------------------------

    @staticmethod
    def _item(
        n: int, field: str, field_ko: str, status: str, coverage: float, detail: str
    ) -> dict[str, Any]:
        return {
            "n": n,
            "field": field,
            "field_ko": field_ko,
            "status": status,
            "coverage_pct": round(coverage, 1),
            "detail": detail,
        }

    @staticmethod
    def _props(properties: Any) -> dict[str, str]:
        if not isinstance(properties, list):
            return {}
        return {
            prop.get("name", ""): prop.get("value", "")
            for prop in properties
            if isinstance(prop, dict)
        }

    @staticmethod
    def _doc_check(present: Any, detail: str = "") -> tuple[float, str]:
        return (100.0 if present else 0.0, detail if present else "누락")

    @staticmethod
    def _component_ratio(components: list[dict], predicate) -> tuple[float, str]:
        if not components:
            return 0.0, "컴포넌트 없음"
        hit = sum(1 for component in components if predicate(component))
        return hit / len(components) * 100, f"{hit}/{len(components)} 컴포넌트"

    @staticmethod
    def _dependency_check(
        payload: dict[str, Any], components: list[dict]
    ) -> tuple[float, str]:
        dependencies = payload.get("dependencies")
        if not isinstance(dependencies, list) or not dependencies:
            return 0.0, "dependencies 배열 없음"
        refs_with_edges = {
            entry.get("ref")
            for entry in dependencies
            if isinstance(entry, dict) and entry.get("ref")
        }
        component_refs = {c.get("bom-ref") for c in components if c.get("bom-ref")}
        covered = len(component_refs & refs_with_edges)
        total = len(component_refs) or 1
        edge_count = sum(
            len(entry.get("dependsOn") or [])
            for entry in dependencies
            if isinstance(entry, dict)
        )
        return covered / total * 100, f"{covered}/{total} 컴포넌트, edge {edge_count}건"

    @staticmethod
    def _vul_info_check(
        payload: dict[str, Any], cve_report: dict[str, Any] | None
    ) -> tuple[float, str]:
        vulnerabilities = payload.get("vulnerabilities")
        if isinstance(vulnerabilities, list) and vulnerabilities:
            with_rating = sum(
                1
                for vuln in vulnerabilities
                if isinstance(vuln, dict) and vuln.get("id") and vuln.get("ratings")
            )
            return (
                with_rating / len(vulnerabilities) * 100,
                f"취약점 {len(vulnerabilities)}건 (CVSS 등급 {with_rating}건)",
            )
        if cve_report is not None:
            scanned = cve_report.get("packages_scanned", 0)
            matches = cve_report.get("total_matches", 0)
            if scanned:
                return 100.0, f"CVE 스캔 {scanned}개 패키지, 매칭 {matches}건"
        return 0.0, "취약점 연동 결과 없음"
