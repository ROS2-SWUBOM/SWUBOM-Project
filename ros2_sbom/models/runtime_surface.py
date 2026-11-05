"""
ros2_sbom/models/runtime_surface.py

ROS 2 패키지의 런타임 실행 표면 데이터 모델
- 세연(runtime_surface_collector.py)이 수집해서 채움
- 재희(security_enricher.py)가 runtime_surface_status 판단에 사용
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional   # 🔥 (민서/세연 연결 안정화용 추가)


@dataclass
class RuntimeSurfaceDiff:
    """
    baseline runtime surface 대비 현재 설치 surface의 변화 evidence

    added/removed는 각 runtime surface 필드별 상대 경로 목록이다.
    """
    added: Dict[str, List[str]] = field(default_factory=dict)
    removed: Dict[str, List[str]] = field(default_factory=dict)

    def has_changes(self) -> bool:
        return any(self.added.values()) or any(self.removed.values())

    # 🔥 추가 (안정성)
    def is_empty(self) -> bool:
        return not self.has_changes()

    def to_dict(self) -> dict:
        return {
            "added": self.added,
            "removed": self.removed,
            "changed": self.has_changes(),
        }


@dataclass
class RuntimeSurface:
    """
    패키지의 런타임 실행 표면 정보

    Attributes
    ----------
    executables         : 실행 가능한 바이너리 파일 목록
    libraries           : .so shared library 목록
    launch_files        : launch 파일 목록 (.launch.py / .xml / .yaml)
    plugin_xml_files    : pluginlib XML 파일 목록
    plugin_libraries    : plugin XML에 등록된 library path 목록
    python_files        : Python 모듈/스크립트 목록
    message_interfaces  : msg/srv/action 인터페이스 파일 목록
    """
    executables:        List[str] = field(default_factory=list)
    libraries:          List[str] = field(default_factory=list)
    launch_files:       List[str] = field(default_factory=list)
    plugin_xml_files:   List[str] = field(default_factory=list)
    plugin_libraries:   List[str] = field(default_factory=list)
    python_files:       List[str] = field(default_factory=list)
    message_interfaces: List[str] = field(default_factory=list)
    baseline_diff:      RuntimeSurfaceDiff | None = None

    # 🔥 민서/세연/재희 협업 연결 필드 (Stage2 안정화)
    provenance_hint: Optional[str] = None
    # Parameter/configuration YAML is distinct from executable launch YAML.
    configuration_files: List[str] = field(default_factory=list)

    def is_empty(self) -> bool:
        """실행 표면이 완전히 비어있는지 여부"""
        return not any([
            self.executables,
            self.libraries,
            self.launch_files,
            self.plugin_xml_files,
            self.plugin_libraries,
            self.python_files,
            self.message_interfaces,
            self.configuration_files,
        ])

    def has_suspicious_surface(self) -> bool:
        """
        unknown 패키지 기준으로 의심스러운 실행 표면인지 판단
        - executable 있음
        - launch 파일 있음
        - plugin .so 있음
        - shared library 있음 (세연/민서 기준 추가)
        """
        return bool(
            self.executables or
            self.launch_files or
            self.plugin_libraries or
            self.libraries
        )

    def to_dict(self) -> dict:
        return {
            "executables":        self.executables,
            "libraries":          self.libraries,
            "launch_files":       self.launch_files,
            "plugin_xml_files":   self.plugin_xml_files,
            "plugin_libraries":   self.plugin_libraries,
            "python_files":       self.python_files,
            "message_interfaces": self.message_interfaces,
            "configuration_files": self.configuration_files,
            "baseline_diff":      self.baseline_diff.to_dict()
                                  if self.baseline_diff else None,

            # 🔥 Stage2 연결 (민서 → 세연 → 재희 pipeline)
            "provenance_hint": self.provenance_hint,
        }

    def __repr__(self) -> str:
        return (
            f"RuntimeSurface("
            f"exe={len(self.executables)}, "
            f"lib={len(self.libraries)}, "
            f"launch={len(self.launch_files)}, "
            f"plugin={len(self.plugin_libraries)}, "
            f"interfaces={len(self.message_interfaces)})"
        )
