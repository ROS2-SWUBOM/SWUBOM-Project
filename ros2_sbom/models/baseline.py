"""
ros2_sbom/models/baseline.py

패키지 baseline 및 무결성 데이터 모델
- 민서(baseline_collector.py)가 baseline/provenance 정보를 채움
- 세연(hash_collector.py)이 FileHashEntry를 생성함
- 재희(security_enricher.py)가 integrity_status 판단에 사용
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class FileHashEntry:
    """
    파일 하나의 hash 정보

    Attributes
    ----------
    path             : 파일 경로 (install/ 기준 상대 경로)
    sha256           : 실제 설치된 파일의 sha256
    file_type        : 파일 종류
                       "executable" / "library" / "launch" /
                       "plugin_xml" / "plugin_library" /
                       "python" / "interface" / "other"
    baseline_sha256  : baseline 기준 sha256 (없으면 None)
    baseline_source  : 이 baseline_sha256의 출처
    integrity_status : 비교 결과
                       "matched"     - 일치
                       "mismatched"  - 불일치 (변조 evidence)
                       "no_baseline" - baseline 없어서 비교 불가
    """
    path:             str
    sha256:           str
    file_type:        str           = "other"
    baseline_sha256:  Optional[str] = None
    baseline_source:  Optional[str] = None
    integrity_status: str           = "no_baseline"

    def is_mismatched(self) -> bool:
        return self.integrity_status == "mismatched"

    def to_dict(self) -> dict:
        return {
            "path":             self.path,
            "sha256":           self.sha256,
            "file_type":        self.file_type,
            "baseline_sha256":  self.baseline_sha256,
            "baseline_source":  self.baseline_source,
            "integrity_status": self.integrity_status,
        }


@dataclass
class BaselineInfo:
    """
    패키지 전체의 baseline 및 출처 정보

    Attributes
    ----------
    baseline_source    : baseline 유형
                         "package_manager"    - apt/dpkg 기반 (신뢰도 high)
                         "ci_artifact"        - CI 빌드 산출물 (신뢰도 medium)
                         "trust_on_first_use" - 최초 설치 snapshot (신뢰도 low)
                         "none"               - baseline 없음 (신뢰도 unknown)
    baseline_trust     : baseline 신뢰도
                         "high" / "medium" / "low" / "unknown"
    baseline_available : baseline이 존재하는지 여부
    provenance_status  : 패키지 출처 상태
                         "official" - rosdistro / apt 공식 패키지
                         "local"    - workspace src 빌드
                         "unknown"  - 출처 확인 불가
    install_source     : 실제 설치 방법
                         "apt" / "pip" / "ros_workspace" / "local_build" / "unknown"

    Notes
    -----
    file_hashes는 BaselineInfo가 아니라 Package.file_hashes로 관리한다.
    BaselineInfo는 출처와 baseline 신뢰 정보만 담는다.
    """
    baseline_source:    str  = "none"
    baseline_trust:     str  = "unknown"
    baseline_available: bool = False
    provenance_status:  str  = "unknown"
    install_source:     str  = "unknown"

    def to_dict(self) -> dict:
        return {
            "baseline_source":    self.baseline_source,
            "baseline_trust":     self.baseline_trust,
            "baseline_available": self.baseline_available,
            "provenance_status":  self.provenance_status,
            "install_source":     self.install_source,
        }

    def __repr__(self) -> str:
        return (
            f"BaselineInfo("
            f"source={self.baseline_source!r}, "
            f"trust={self.baseline_trust!r}, "
            f"provenance={self.provenance_status!r})"
        )
