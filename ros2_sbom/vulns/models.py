"""
ros2_sbom/vulns/models.py

취약점(CVE) 데이터 모델.

OSV.dev 응답을 프로젝트 내부 표현으로 정규화한다.
finding.py 의 EvidenceItem/FindingReport 와 동일한 dataclass + to_dict/from_dict
스타일을 따른다.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class VulnerabilityMatch:
    """
    한 패키지(이름+버전)에 매칭된 취약점 1건.

    Attributes
    ----------
    package_name   : 취약점이 매칭된 패키지 이름 (예: "PyYAML")
    package_version: 매칭 당시 버전 (예: "5.3.1")
    ecosystem      : 생태계 (예: "PyPI")
    vuln_id        : OSV 기본 ID (예: "GHSA-8q59-q68h-6hv4")
    cve_id         : CVE 식별자 (aliases 에서 추출, 없으면 None)
    aliases        : 모든 별칭 ID 목록 (CVE/GHSA/PYSEC 등)
    severity       : 정규화된 심각도 ("critical"/"high"/"medium"/"low"/"unknown")
    cvss           : CVSS 벡터 문자열 (있으면)
    summary        : 한 줄 요약
    fixed_version  : 패치된 최초 버전 (있으면, 예: "5.4")
    introduced     : 취약점이 도입된 버전 (보통 "0")
    references     : 참고 URL 목록
    source         : 데이터 출처 ("osv.dev")
    """
    package_name: str
    package_version: str
    ecosystem: str
    vuln_id: str
    cve_id: Optional[str] = None
    aliases: List[str] = field(default_factory=list)
    severity: str = "unknown"
    cvss: Optional[str] = None
    summary: str = ""
    fixed_version: Optional[str] = None
    introduced: Optional[str] = None
    references: List[str] = field(default_factory=list)
    source: str = "osv.dev"

    @property
    def primary_id(self) -> str:
        """CVE 우선, 없으면 OSV id."""
        return self.cve_id or self.vuln_id

    def to_dict(self) -> dict:
        return {
            "package_name": self.package_name,
            "package_version": self.package_version,
            "ecosystem": self.ecosystem,
            "vuln_id": self.vuln_id,
            "cve_id": self.cve_id,
            "primary_id": self.primary_id,
            "aliases": self.aliases,
            "severity": self.severity,
            "cvss": self.cvss,
            "summary": self.summary,
            "fixed_version": self.fixed_version,
            "introduced": self.introduced,
            "references": self.references,
            "source": self.source,
        }

    @staticmethod
    def from_dict(d: dict) -> "VulnerabilityMatch":
        return VulnerabilityMatch(
            package_name=d["package_name"],
            package_version=d["package_version"],
            ecosystem=d.get("ecosystem", ""),
            vuln_id=d["vuln_id"],
            cve_id=d.get("cve_id"),
            aliases=d.get("aliases", []),
            severity=d.get("severity", "unknown"),
            cvss=d.get("cvss"),
            summary=d.get("summary", ""),
            fixed_version=d.get("fixed_version"),
            introduced=d.get("introduced"),
            references=d.get("references", []),
            source=d.get("source", "osv.dev"),
        )

    def summary_line(self) -> str:
        sev = self.severity.upper()
        fix = f" (fixed in {self.fixed_version})" if self.fixed_version else ""
        return (
            f"[{sev:8}] {self.primary_id} ← {self.package_name}=={self.package_version}{fix}"
        )


@dataclass
class VulnerabilityReport:
    """
    전체 CVE 매칭 결과 집합. cve_findings.json 의 최상위 구조.
    """
    matches: List[VulnerabilityMatch] = field(default_factory=list)
    generated_at: str = ""
    packages_scanned: int = 0
    packages_with_vulns: int = 0

    def add(self, match: VulnerabilityMatch) -> None:
        self.matches.append(match)

    def by_package(self, name: str) -> List[VulnerabilityMatch]:
        return [m for m in self.matches if m.package_name == name]

    def to_dict(self) -> dict:
        return {
            "generated_at": self.generated_at,
            "packages_scanned": self.packages_scanned,
            "packages_with_vulns": self.packages_with_vulns,
            "total_matches": len(self.matches),
            "matches": [m.to_dict() for m in self.matches],
        }

    @staticmethod
    def from_dict(d: dict) -> "VulnerabilityReport":
        r = VulnerabilityReport(
            generated_at=d.get("generated_at", ""),
            packages_scanned=d.get("packages_scanned", 0),
            packages_with_vulns=d.get("packages_with_vulns", 0),
        )
        r.matches = [VulnerabilityMatch.from_dict(m) for m in d.get("matches", [])]
        return r


# ---------------------------------------------------------------------------
# OSV 응답 → VulnerabilityMatch 정규화
# ---------------------------------------------------------------------------

_SEVERITY_ORDER = {"critical": 4, "high": 3, "medium": 2, "low": 1, "unknown": 0}


def _extract_cve(aliases: List[str]) -> Optional[str]:
    for a in aliases:
        if a.upper().startswith("CVE-"):
            return a
    return None


def _normalize_severity(vuln: dict, affected: dict) -> str:
    """
    OSV 의 severity 표기는 일관적이지 않아 여러 위치를 본다:
      - affected[].database_specific.severity   ("HIGH" 등)
      - vuln.database_specific.severity
      - vuln.severity[].score (CVSS 벡터 → 등급 추정은 생략, cvss 필드로 보존)
    """
    for src in (affected.get("database_specific", {}),
                vuln.get("database_specific", {})):
        sev = str(src.get("severity", "")).lower()
        if sev in _SEVERITY_ORDER:
            return sev
    return "unknown"


def _extract_cvss(vuln: dict) -> Optional[str]:
    for s in vuln.get("severity", []) or []:
        score = s.get("score")
        if score:
            return score
    return None


def _extract_fixed_introduced(affected: dict) -> tuple[Optional[str], Optional[str]]:
    introduced = None
    fixed = None
    for rng in affected.get("ranges", []) or []:
        for event in rng.get("events", []) or []:
            if "introduced" in event and introduced is None:
                introduced = event["introduced"]
            if "fixed" in event:
                fixed = event["fixed"]
    return fixed, introduced


def vuln_from_osv(
    osv_vuln: dict,
    package_name: str,
    package_version: str,
    ecosystem: str,
) -> VulnerabilityMatch:
    """OSV vuln 객체 하나를 VulnerabilityMatch 로 변환."""
    aliases = osv_vuln.get("aliases", []) or []
    vuln_id = osv_vuln.get("id", "")

    # 이 패키지에 해당하는 affected 엔트리 찾기
    target_affected: dict = {}
    for aff in osv_vuln.get("affected", []) or []:
        pkg = aff.get("package", {})
        if pkg.get("name", "").lower() == package_name.lower():
            target_affected = aff
            break
    if not target_affected and osv_vuln.get("affected"):
        target_affected = osv_vuln["affected"][0]

    fixed, introduced = _extract_fixed_introduced(target_affected)
    references = [r.get("url", "") for r in osv_vuln.get("references", []) or [] if r.get("url")]

    return VulnerabilityMatch(
        package_name=package_name,
        package_version=package_version,
        ecosystem=ecosystem,
        vuln_id=vuln_id,
        cve_id=_extract_cve(aliases),
        aliases=aliases,
        severity=_normalize_severity(osv_vuln, target_affected),
        cvss=_extract_cvss(osv_vuln),
        summary=osv_vuln.get("summary", "") or osv_vuln.get("details", "")[:120],
        fixed_version=fixed,
        introduced=introduced,
        references=references,
        source="osv.dev",
    )