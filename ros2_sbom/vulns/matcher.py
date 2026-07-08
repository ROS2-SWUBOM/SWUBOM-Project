"""
ros2_sbom/vulns/matcher.py

CVE 매칭 핵심 로직.

입력 소스 (둘 다 지원):
  1. requirements.txt  — "PyYAML==5.3.1" 형태의 핀 고정 의존성
  2. stage2_metadata.json — resolved[].pip 에 들어 있는 pip 패키지

각 (name, version) 을 OSV.dev 에 조회해 VulnerabilityMatch 목록을 만든다.

설계 원칙:
  - 버전이 정확히 핀(==)된 것만 신뢰성 있게 매칭한다.
    범위(>=, ~=)나 버전 미상은 OSV 가 판정 못 하므로 'unversioned' 로 분류해
    매칭에서 제외하고 별도 보고한다(거짓 매칭 방지).
  - 생태계는 PyPI 로 고정 (pip 패키지 한정 — 하이브리드 설계).
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from ros2_sbom.vulns.models import (
    VulnerabilityMatch,
    VulnerabilityReport,
    vuln_from_osv,
)
from ros2_sbom.vulns.osv_client import OSVClient

logger = logging.getLogger(__name__)


# requirements.txt 한 줄에서 name==version 추출
# 지원: "PyYAML==5.3.1", "pyyaml == 5.3.1", "Flask==2.0.1  # comment"
_PINNED_RE = re.compile(
    r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*==\s*([^\s;#]+)"
)
# 핀이 아닌 버전 지정(>=, ~=, > 등) — 보고만 하고 매칭은 안 함
_UNPINNED_RE = re.compile(
    r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*([<>~!]=?|===)"
)


class PipPackage:
    __slots__ = ("name", "version", "source")

    def __init__(self, name: str, version: str, source: str):
        self.name = name
        self.version = version
        self.source = source

    def __repr__(self) -> str:
        return f"PipPackage({self.name}=={self.version} from {self.source})"


class CVEMatcher:
    def __init__(self, client: Optional[OSVClient] = None):
        self.client = client or OSVClient()

    # ------------------------------------------------------------------
    # 입력 파서
    # ------------------------------------------------------------------

    def parse_requirements(self, req_path: str | Path) -> tuple[list[PipPackage], list[str]]:
        """
        requirements.txt 파싱.
        반환: (핀 고정 패키지 목록, 핀 안 된 항목 설명 목록)
        """
        req_path = Path(req_path)
        pinned: list[PipPackage] = []
        unpinned: list[str] = []

        if not req_path.exists():
            logger.warning("requirements 파일 없음: %s", req_path)
            return pinned, unpinned

        for raw in req_path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or line.startswith("-"):
                continue  # 주석 / 빈 줄 / -r, --hash 등 옵션
            if line.startswith("git+") or "://" in line:
                unpinned.append(f"{line} (VCS/URL — OSV 버전매칭 불가)")
                continue

            m = _PINNED_RE.match(line)
            if m:
                pinned.append(PipPackage(m.group(1), m.group(2), str(req_path.name)))
                continue

            mu = _UNPINNED_RE.match(line)
            if mu:
                unpinned.append(f"{line} (버전 미고정 — 정확 매칭 제외)")
            else:
                unpinned.append(f"{line} (파싱 불가)")

        return pinned, unpinned

    def extract_pip_from_stage2(self, stage2: dict[str, Any]) -> list[PipPackage]:
        """
        stage2 메타데이터의 resolved[].pip 에서 pip 패키지 추출.
        stage2 가 pip 패키지의 정확한 버전을 담지 않는 경우가 많아,
        버전을 얻을 수 없으면 제외한다(거짓 매칭 방지).
        """
        result: list[PipPackage] = []
        for pkg in stage2.get("packages", []):
            resolved = pkg.get("resolved", {}) or {}
            for dep_name, eco in resolved.items():
                if not isinstance(eco, dict):
                    continue
                pip_names = eco.get("pip") or []
                for pip_name in pip_names:
                    name, version = self._split_pip_spec(pip_name)
                    if version:
                        result.append(PipPackage(name, version, f"stage2:{pkg.get('name')}"))
                    else:
                        logger.debug("pip 버전 미상으로 제외: %s", pip_name)
        return result

    @staticmethod
    def _split_pip_spec(spec: str) -> tuple[str, Optional[str]]:
        m = _PINNED_RE.match(spec)
        if m:
            return m.group(1), m.group(2)
        return spec.strip(), None

    # ------------------------------------------------------------------
    # 매칭
    # ------------------------------------------------------------------

    def match(self, packages: list[PipPackage]) -> VulnerabilityReport:
        report = VulnerabilityReport(
            generated_at=datetime.now(timezone.utc).isoformat(),
            packages_scanned=len(packages),
        )
        pkgs_with_vulns: set[str] = set()

        # 같은 (name,version) 중복 조회 방지
        seen_query: set[tuple[str, str]] = set()

        for pkg in packages:
            qkey = (pkg.name.lower(), pkg.version)
            if qkey in seen_query:
                continue
            seen_query.add(qkey)

            osv = self.client.query(pkg.name, pkg.version, ecosystem="PyPI")
            vulns = osv.get("vulns", []) if isinstance(osv, dict) else []

            raw_matches = [
                vuln_from_osv(v, pkg.name, pkg.version, "PyPI") for v in vulns
            ]
            # 같은 취약점을 여러 advisory(GHSA/PYSEC 등)로 중복 반환하는 경우가 많다.
            # primary_id(CVE 우선) 기준으로 합쳐 취약점 개수 부풀림을 막는다.
            for match in self._dedupe_matches(raw_matches):
                report.add(match)
                pkgs_with_vulns.add(pkg.name.lower())

        report.packages_with_vulns = len(pkgs_with_vulns)
        return report

    @staticmethod
    def _dedupe_matches(matches: list[VulnerabilityMatch]) -> list[VulnerabilityMatch]:
        """
        같은 취약점(primary_id)끼리 병합.
        - primary_id(CVE 있으면 CVE, 없으면 OSV id) 기준으로 그룹핑
        - severity 는 'unknown' 이 아닌 값을 우선(정보 많은 쪽)
        - cvss / fixed_version / summary 도 빈 값이면 채워지는 쪽 채택
        - aliases / references 는 합집합
        - CVE 별칭을 공유하면 서로 다른 OSV id 여도 같은 취약점으로 묶임
        """
        _SEV_RANK = {"critical": 4, "high": 3, "medium": 2, "low": 1, "unknown": 0}

        merged: dict[str, VulnerabilityMatch] = {}
        # CVE 별칭 → 대표 키 매핑 (다른 OSV id 라도 같은 CVE 면 합침)
        alias_to_key: dict[str, str] = {}

        for m in matches:
            # 이 match 가 이미 등록된 CVE 별칭을 공유하면 그 키로, 아니면 primary_id
            key = None
            for a in [m.primary_id, *m.aliases]:
                if a in alias_to_key:
                    key = alias_to_key[a]
                    break
            if key is None:
                key = m.primary_id

            # 이 match 의 모든 별칭을 대표 키에 연결
            for a in [m.primary_id, m.vuln_id, m.cve_id, *m.aliases]:
                if a:
                    alias_to_key[a] = key

            if key not in merged:
                merged[key] = m
                continue

            # 병합: 기존(exist) 에 새 정보(m) 를 보강
            exist = merged[key]
            # severity: 더 높은 정보(unknown 아님) 우선
            if _SEV_RANK.get(m.severity, 0) > _SEV_RANK.get(exist.severity, 0):
                exist.severity = m.severity
            # 빈 값 채우기
            exist.cvss = exist.cvss or m.cvss
            exist.fixed_version = exist.fixed_version or m.fixed_version
            exist.introduced = exist.introduced or m.introduced
            exist.summary = exist.summary or m.summary
            exist.cve_id = exist.cve_id or m.cve_id
            # 합집합
            exist.aliases = sorted(set(exist.aliases) | set(m.aliases))
            exist.references = sorted(set(exist.references) | set(m.references))

        return list(merged.values())