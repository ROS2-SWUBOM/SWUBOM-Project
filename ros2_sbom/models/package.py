"""
ros2_sbom/models/package.py

Stage 1 -> Stage 2 공통 데이터 모델 (데이터 계약서)
------------------------------------------------------
채우는 순서:
    package_parser.py  -> name, version, description, maintainers,
                          licenses, depends, rosdep
    classifier.py      -> resolved, resolved_deps, ecosystem
    resolver/purl.py   -> purl, resolved_deps[*].purl
    graph_builder.py   -> depends["exec"] 읽어서 그래프 구성
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Literal, Optional


Ecosystem = Literal["apt", "pip", "ros", "unknown"]


@dataclass
class DependencyEntry:
    """package.xml 의존성 하나의 이름 + 버전 제약 조건."""

    name: str
    version_lt: Optional[str] = None
    version_lte: Optional[str] = None
    version_eq: Optional[str] = None
    version_gte: Optional[str] = None
    version_gt: Optional[str] = None

    def to_dict(self) -> dict:
        data = {"name": self.name}

        for key in (
            "version_lt",
            "version_lte",
            "version_eq",
            "version_gte",
            "version_gt",
        ):
            value = getattr(self, key)
            if value is not None:
                data[key] = value

        return data

    def version_constraint_str(self) -> str:
        parts = []

        if self.version_gte:
            parts.append(f">={self.version_gte}")
        if self.version_gt:
            parts.append(f">{self.version_gt}")
        if self.version_eq:
            parts.append(f"=={self.version_eq}")
        if self.version_lte:
            parts.append(f"<={self.version_lte}")
        if self.version_lt:
            parts.append(f"<{self.version_lt}")

        return ", ".join(parts) if parts else "any"


@dataclass
class MaintainerEntry:
    """package.xml maintainer 정보."""

    name: str
    email: Optional[str] = None

    def to_dict(self) -> dict:
        data = {"name": self.name}

        if self.email:
            data["email"] = self.email

        return data


@dataclass
class ResolvedDependency:
    """
    rosdep key 하나의 최종 분류 결과.

    classifier.py가 생성하고, resolver/purl.py가 purl을 채운다.
    """

    key: str
    ecosystem: Ecosystem
    name: str
    version: str = ""
    purl: Optional[str] = None
    source: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "key": self.key,
            "ecosystem": self.ecosystem,
            "name": self.name,
            "version": self.version,
            "purl": self.purl,
            "source": self.source,
        }


@dataclass
class Package:
    """
    Stage 1 -> Stage 2 공통 Package 모델.

    package_parser.py가 원본 package.xml 메타데이터를 채우고,
    classifier.py / resolver/purl.py / graph_builder.py가 Stage 2 필드를 채운다.
    """

    name: str

    # Stage 1: package.xml metadata
    version: str = ""
    description: str = ""
    maintainers: List[MaintainerEntry] = field(default_factory=list)
    licenses: List[str] = field(default_factory=list)

    # Stage 1: dependency metadata
    depends: Dict[str, List[DependencyEntry]] = field(
        default_factory=lambda: {
            "buildtool": [],
            "build": [],
            "exec": [],
            "test": [],
        }
    )

    # Stage 1: rosdep/classifier 입력용 key 목록
    # buildtool + build + exec + test 합집합, 중복 제거
    rosdep: List[str] = field(default_factory=list)

    # Stage 2: classifier.py가 채우는 key별 요약 mapping
    # 예:
    # {
    #   "rclcpp": {
    #       "apt": [],
    #       "pip": [],
    #       "ros": ["rclcpp"],
    #       "unknown": []
    #   }
    # }
    resolved: Dict[str, Dict[str, List[str]]] = field(default_factory=dict)

    # Stage 2: classifier.py가 생성하고 resolver/purl.py가 purl을 채우는 상세 결과
    resolved_deps: List[ResolvedDependency] = field(default_factory=list)

    # Stage 2: 이 Package 본인의 생태계와 purl
    ecosystem: Optional[Ecosystem] = None
    purl: Optional[str] = None

    def all_dependency_names(self) -> List[str]:
        """모든 의존성 타입의 이름을 중복 없이 반환."""
        seen = set()
        result = []

        for entries in self.depends.values():
            for entry in entries:
                if entry.name not in seen:
                    seen.add(entry.name)
                    result.append(entry.name)

        return result

    def exec_dependency_names(self) -> List[str]:
        """graph_builder.py가 사용할 exec_depend 이름 목록."""
        return [entry.name for entry in self.depends.get("exec", [])]

    def get_resolved_dep(self, key: str) -> Optional[ResolvedDependency]:
        """rosdep key로 ResolvedDependency 조회."""
        for dep in self.resolved_deps:
            if dep.key == key:
                return dep
        return None

    def is_resolved(self) -> bool:
        """classifier.py가 패키지 본인 분류를 완료했는지 여부."""
        return self.ecosystem is not None

    def is_purl_ready(self) -> bool:
        """resolver/purl.py가 패키지 본인 purl을 생성했는지 여부."""
        return self.purl is not None

    def to_dict(self) -> dict:
        """JSON 직렬화용 dict 변환."""
        return {
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "maintainers": [m.to_dict() for m in self.maintainers],
            "licenses": self.licenses,
            "depends": {
                dep_type: [entry.to_dict() for entry in entries]
                for dep_type, entries in self.depends.items()
            },
            "rosdep": self.rosdep,
            "resolved": self.resolved,
            "resolved_deps": [dep.to_dict() for dep in self.resolved_deps],
            "ecosystem": self.ecosystem,
            "purl": self.purl,
        }

    def __repr__(self) -> str:
        return (
            f"Package(name={self.name!r}, "
            f"version={self.version!r}, "
            f"ecosystem={self.ecosystem!r}, "
            f"purl={self.purl!r})"
        )
