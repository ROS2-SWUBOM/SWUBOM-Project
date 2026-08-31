"""
ros2_sbom/sbom/cve_enricher.py

SBOM CVE 보강 (은아 — CVE 통합).

재희가 만든 기본 SBOM(CycloneDXBOM)을 받아서, 각 컴포넌트의 purl 로
OSV 를 조회하고 취약점을 vulnerabilities 필드에 추가한다.

설계 (재희 코드 비침습):
    Stage3: SBOMGenerator.generate() → 기본 SBOM (재희, 그대로)
    이후:   CVEEnricher.enrich(bom)  → vulnerabilities 채운 SBOM (은아)

    → 재희의 생성 로직은 전혀 건드리지 않고, 뒤에 한 단계 얹기만 한다.

CVE 조회 대상:
    purl 이 pkg:pypi/... 인 컴포넌트만 (PyPI). OSV 커버리지가 확실한 생태계.
    pkg:deb/... (ROS/apt) 는 CVE 커버리지가 낮아 대부분 빈 결과 → 정상.
    (하이브리드 설계: ROS 는 행위기반, pip 은 CVE)
"""

from __future__ import annotations

import logging
from typing import Optional

from ros2_sbom.models.sbom import (
    CycloneDXBOM,
    CycloneDXVulnerability,
    CycloneDXRating,
)
from ros2_sbom.vulns.osv_client import OSVClient
from ros2_sbom.vulns.models import VulnerabilityMatch, vuln_from_osv

logger = logging.getLogger(__name__)

# CVE 조회를 지원하는 purl 타입 (OSV ecosystem 매핑)
_PURL_ECOSYSTEM = {
    "pypi": "PyPI",
    # 필요 시 확장: "npm": "npm", "cargo": "crates.io", "gem": "RubyGems"
    # pkg:deb 제외 근거 (2026-08-20 실측, OSV /v1/query):
    #   Debian / ros-humble-nav2-amcl     → 0건
    #   Debian / ros-humble-nav2-bringup  → 0건
    #   PyPI   / pyyaml                   → 8건 (조회 자체는 정상 동작)
    # 올바른 데비안 패키지명으로 질의해도 ROS 배포 패키지는 OSV Debian
    # 트랙에 등록되어 있지 않다. 이 공백은 Stage 4 행동 기반 탐지로 보완한다.
}


class CVEEnricher:
    def __init__(self, client: Optional[OSVClient] = None):
        self.client = client or OSVClient()

    def enrich(self, bom: CycloneDXBOM) -> CycloneDXBOM:
        """
        BOM 의 각 컴포넌트 purl 을 OSV 로 조회해 vulnerabilities 를 채운다.
        같은 CVE 가 여러 컴포넌트에 걸릴 수 있으므로 id 로 병합한다.
        """
        vuln_by_id: dict[str, CycloneDXVulnerability] = {}
        scanned = 0

        for comp in bom.components:
            purl = comp.purl
            if not purl:
                continue
            parsed = self._parse_purl(purl)
            if parsed is None:
                continue
            eco_type, name, version = parsed
            osv_eco = _PURL_ECOSYSTEM.get(eco_type)
            if osv_eco is None:
                continue  # CVE 조회 미지원 생태계 (예: deb/ROS) → skip
            if not version:
                logger.debug("버전 없어 조회 제외: %s", purl)
                continue

            scanned += 1
            osv = self.client.query(name, version, ecosystem=osv_eco)
            vulns = osv.get("vulns", []) if isinstance(osv, dict) else []

            # dedup 후 매칭 (matcher 와 동일 원칙: 같은 CVE 는 1건)
            matches = self._dedupe([
                vuln_from_osv(v, name, version, osv_eco) for v in vulns
            ])

            for m in matches:
                cdx_vuln = self._to_cyclonedx(m, affects_ref=comp.bom_ref or purl)
                key = cdx_vuln.id
                if key in vuln_by_id:
                    # 이미 있으면 affects 만 추가 (다른 컴포넌트가 같은 CVE)
                    existing = vuln_by_id[key]
                    for ref in cdx_vuln.affects:
                        if ref not in existing.affects:
                            existing.affects.append(ref)
                else:
                    vuln_by_id[key] = cdx_vuln

        bom.vulnerabilities = list(vuln_by_id.values())
        logger.info(
            "CVE enrich 완료: 조회 %d개 컴포넌트, 취약점 %d건",
            scanned, len(bom.vulnerabilities),
        )
        return bom

    # ------------------------------------------------------------------

    @staticmethod
    def _parse_purl(purl: str) -> Optional[tuple[str, str, str]]:
        """
        pkg:pypi/pyyaml@5.3.1 → ("pypi", "pyyaml", "5.3.1")
        간단 파서. 표준 purl 의 type/name@version 만 추출.
        """
        if not purl.startswith("pkg:"):
            return None
        body = purl[len("pkg:"):]              # pypi/pyyaml@5.3.1
        if "/" not in body:
            return None
        eco_type, rest = body.split("/", 1)    # pypi , pyyaml@5.3.1
        # namespace 가 있는 경우(pkg:deb/debian/...) 마지막 segment 가 name
        name_version = rest.split("/")[-1]
        if "@" in name_version:
            name, version = name_version.split("@", 1)
        else:
            name, version = name_version, ""
        # qualifier(?...) / subpath(#...) 제거
        version = version.split("?")[0].split("#")[0]
        return eco_type.lower(), name, version

    @staticmethod
    def _dedupe(matches: list[VulnerabilityMatch]) -> list[VulnerabilityMatch]:
        """같은 primary_id 병합 (matcher._dedupe_matches 와 동일 원칙, 축약)."""
        _rank = {"critical": 4, "high": 3, "medium": 2, "low": 1, "unknown": 0}
        merged: dict[str, VulnerabilityMatch] = {}
        for m in matches:
            key = m.primary_id
            if key not in merged:
                merged[key] = m
                continue
            exist = merged[key]
            if _rank.get(m.severity, 0) > _rank.get(exist.severity, 0):
                exist.severity = m.severity
            exist.cvss = exist.cvss or m.cvss
            exist.summary = exist.summary or m.summary
        return list(merged.values())

    @staticmethod
    def _to_cyclonedx(m: VulnerabilityMatch, affects_ref: str) -> CycloneDXVulnerability:
        """VulnerabilityMatch → CycloneDX vulnerability."""
        method = None
        if m.cvss:
            if m.cvss.startswith("CVSS:3.1"):
                method = "CVSSv31"
            elif m.cvss.startswith("CVSS:3.0"):
                method = "CVSSv3"
            elif m.cvss.startswith("CVSS:4.0"):
                method = "CVSSv4"

        rating = CycloneDXRating(
            severity=m.severity if m.severity != "unknown" else "unknown",
            method=method,
            vector=m.cvss,
        )
        source_url = None
        for ref in m.references:
            if "osv.dev" in ref or "nvd.nist.gov" in ref:
                source_url = ref
                break

        return CycloneDXVulnerability(
            id=m.primary_id,
            bom_ref=f"vuln-{m.primary_id}",
            source_name=m.source or "OSV",
            source_url=source_url,
            ratings=[rating],
            description=m.summary or "",
            affects=[affects_ref],
        )