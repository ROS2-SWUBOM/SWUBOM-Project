"""
ros2_sbom/models/package.py

Stage 1 -> Stage 2 공통 데이터 모델 (데이터 계약서)
------------------------------------------------------
채우는 순서:
    package_parser.py              -> name, version, description, maintainers,
                                      licenses, depends, rosdep
    baseline_collector.py          -> baseline (민서)
    runtime_surface_collector.py   -> runtime_surface (세연)
    hash_collector.py              -> file_hashes (세연)
    security_enricher.py           -> security_status (재희)
    qwen_client.py/unknown_classifier.py -> security_status.llm_* (재희)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Literal, Optional

from ros2_sbom.models.runtime_surface import RuntimeSurface
from ros2_sbom.models.baseline import BaselineInfo, FileHashEntry
from ros2_sbom.models.security_status import SecurityStatus


Ecosystem = Literal["apt", "pip", "ros", "unknown"]


# ---------------------------------------------------------------------------
# 보조 데이터 클래스
# ---------------------------------------------------------------------------

@dataclass
class DependencyEntry:
    """
    의존성 하나의 이름 + 버전 제약 조건

    Examples
    --------
    >>> dep = DependencyEntry(name="rclcpp", version_gte="1.0.0")
    >>> dep.version_constraint_str()
    '>=1.0.0'
    """
    name:        str
    version_lt:  Optional[str] = None
    version_lte: Optional[str] = None
    version_eq:  Optional[str] = None
    version_gte: Optional[str] = None
    version_gt:  Optional[str] = None

    def to_dict(self) -> dict:
        d = {"name": self.name}
        for key in ("version_lt", "version_lte", "version_eq",
                    "version_gte", "version_gt"):
            val = getattr(self, key)
            if val is not None:
                d[key] = val
        return d

    def version_constraint_str(self) -> str:
        parts = []
        if self.version_gte: parts.append(f">={self.version_gte}")
        if self.version_gt:  parts.append(f">{self.version_gt}")
        if self.version_eq:  parts.append(f"=={self.version_eq}")
        if self.version_lte: parts.append(f"<={self.version_lte}")
        if self.version_lt:  parts.append(f"<{self.version_lt}")
        return ", ".join(parts) if parts else "any"


@dataclass
class MaintainerEntry:
    """패키지 관리자 정보"""
    name:  str
    email: Optional[str] = None

    def to_dict(self) -> dict:
        d = {"name": self.name}
        if self.email:
            d["email"] = self.email
        return d


@dataclass
class ResolvedDependency:
    """
    rosdep key 하나의 최종 분류 결과
    classifier.py 가 생성하고, purl_factory.py 가 purl 을 채운다.
    """
    key:       str
    ecosystem: Ecosystem
    name:      str
    version:   str           = ""
    purl:      Optional[str] = None
    source:    Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "key":       self.key,
            "ecosystem": self.ecosystem,
            "name":      self.name,
            "version":   self.version,
            "purl":      self.purl,
            "source":    self.source,
        }


# ---------------------------------------------------------------------------
# 핵심 데이터 모델
# ---------------------------------------------------------------------------

@dataclass
class Package:
    """
    Stage 1 -> Stage 2 공통 Package 모델

    필드 채우는 순서
    ----------------
    package_parser.py            -> name, version, description, maintainers,
                                    licenses, depends, rosdep
    baseline_collector.py        -> baseline          (민서)
    runtime_surface_collector.py -> runtime_surface   (세연)
    hash_collector.py            -> file_hashes       (세연)
    security_enricher.py         -> security_status   (재희)
    qwen_client.py               -> security_status.llm_* (재희)
    classifier.py                -> resolved, resolved_deps, ecosystem
    purl_factory.py              -> purl
    """

    # 필수
    name: str

    # SBOM 핵심 메타데이터 (package_parser.py 가 채움)
    version:     str                   = ""
    description: str                   = ""
    maintainers: List[MaintainerEntry] = field(default_factory=list)
    licenses:    List[str]             = field(default_factory=list)

    # 의존성 (package_parser.py 가 채움)
    depends: Dict[str, List[DependencyEntry]] = field(
        default_factory=lambda: {
            "buildtool": [],
            "build":     [],
            "exec":      [],
            "test":      [],
        }
    )

    # rosdep 키 목록 (package_parser.py 가 채움)
    rosdep: List[str] = field(default_factory=list)

    # Stage 2: classifier.py 가 채움
    resolved:      Dict[str, Dict[str, List[str]]] = field(default_factory=dict)
    resolved_deps: List[ResolvedDependency]        = field(default_factory=list)
    ecosystem:     Optional[Ecosystem]             = None
    purl:          Optional[str]                   = None

    # Stage 1 신규: 런타임 실행 표면 (세연이 채움)
    runtime_surface: Optional[RuntimeSurface] = None

    # Stage 1 신규: baseline 및 출처 정보 (민서가 채움)
    baseline: Optional[BaselineInfo] = None

    # Stage 1 신규: 파일 hash evidence (세연이 채움)
    file_hashes: List[FileHashEntry] = field(default_factory=list)

    # Stage 2 신규: 보안 상태 (재희가 채움)
    security_status: Optional[SecurityStatus] = None

    # -------------------------------------------------------------------------
    # 헬퍼 메서드
    # -------------------------------------------------------------------------

    def all_dependency_names(self) -> List[str]:
        """4가지 타입 전체 의존성 이름을 중복 없이 반환"""
        seen = set()
        result = []
        for entries in self.depends.values():
            for entry in entries:
                if entry.name not in seen:
                    seen.add(entry.name)
                    result.append(entry.name)
        return result

    def exec_dependency_names(self) -> List[str]:
        """graph_builder.py 가 사용할 exec_depend 이름 목록"""
        return [e.name for e in self.depends.get("exec", [])]

    def get_resolved_dep(self, key: str) -> Optional[ResolvedDependency]:
        """rosdep key 로 ResolvedDependency 조회"""
        for dep in self.resolved_deps:
            if dep.key == key:
                return dep
        return None

    def is_resolved(self) -> bool:
        """classifier.py 가 분류를 완료했는지 여부"""
        return self.ecosystem is not None

    def is_purl_ready(self) -> bool:
        """purl_factory.py 가 purl 을 생성했는지 여부"""
        return self.purl is not None

    def is_security_enriched(self) -> bool:
        """security_enricher.py 가 보안 상태를 부여했는지 여부"""
        return self.security_status is not None

    def derived_label(self) -> Optional[str]:
        """derived_label 바로 접근용 헬퍼"""
        if self.security_status:
            return self.security_status.derived_label
        return None

    def has_hash_mismatch(self) -> bool:
        """hash 불일치 파일이 하나라도 있는지 여부"""
        return any(h.is_mismatched() for h in self.file_hashes)

    def to_dict(self) -> dict:
        """JSON 직렬화용 딕셔너리 변환"""
        return {
            "name":          self.name,
            "version":       self.version,
            "description":   self.description,
            "maintainers":   [m.to_dict() for m in self.maintainers],
            "licenses":      self.licenses,
            "depends": {
                dep_type: [e.to_dict() for e in entries]
                for dep_type, entries in self.depends.items()
            },
            "rosdep":        self.rosdep,
            "resolved":      self.resolved,
            "resolved_deps": [d.to_dict() for d in self.resolved_deps],
            "ecosystem":     self.ecosystem,
            "purl":          self.purl,
            # 신규 필드
            "runtime_surface": self.runtime_surface.to_dict()
                                if self.runtime_surface else None,
            "baseline":        self.baseline.to_dict()
                                if self.baseline else None,
            "file_hashes":     [h.to_dict() for h in self.file_hashes],
            "security_status": self.security_status.to_dict()
                                if self.security_status else None,
        }

    def __repr__(self) -> str:
        return (
            f"Package(name={self.name!r}, "
            f"version={self.version!r}, "
            f"ecosystem={self.ecosystem!r}, "
            f"label={self.derived_label()!r})"
        )