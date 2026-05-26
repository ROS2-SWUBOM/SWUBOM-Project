"""
ros2_sbom/models/security_status.py

패키지 보안 상태 데이터 모델
- 재희(security_enricher.py)가 채움
- 재희(qwen_client.py / unknown_classifier.py)가 llm_classification / llm_confidence 채움
- 은아는 이 값을 담을 수 있는 schema를 정의함
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class SecurityStatus:
    """
    Stage 2에서 부여하는 패키지 보안 상태

    Attributes
    ----------
    provenance_status        : 패키지 출처 상태
                               "official" / "local" / "unknown"
    integrity_status         : 파일 무결성 상태
                               "matched"     - baseline과 일치
                               "mismatched"  - baseline과 불일치 (변조 evidence)
                               "no_baseline" - baseline 없어서 비교 불가
                               "unverified"  - 비교 자체가 불가능한 상태
    runtime_surface_status   : 실행 표면 변화 여부
                               "expected"   - 예상 범위 내
                               "changed"    - baseline 대비 변화 있음
                               "suspicious" - unknown 패키지 + 실행 표면 있음
                               "unknown"    - 판단 불가
    behavior_evidence_status : Stage 4 투입 전 초기 evidence 수준
                               "none" / "weak" / "moderate" / "strong"
    derived_label            : 최종 보안 분류 label (재희가 생성)
                               "known_unmodified_package"
                               "known_unverified_package"
                               "known_modified_content"
                               "unknown_unverified_package"
                               "modified_unknown_package"
    llm_classification       : LLM 보조 분류 결과 (재희가 채움)
                               unknown 패키지에만 적용
    llm_confidence           : LLM 분류 신뢰도 (0.0 ~ 1.0)

    Notes
    -----
    derived_label 규칙 (재희가 security_enricher.py에서 구현):
        ecosystem != unknown + integrity == matched
            → known_unmodified_package
        ecosystem != unknown + integrity == no_baseline
            → known_unverified_package
        ecosystem != unknown + integrity == mismatched
            → known_modified_content
        ecosystem == unknown + baseline 없음 + runtime surface 있음
            → unknown_unverified_package
        ecosystem == unknown
            + integrity in (mismatched/unverified/no_baseline)
            + runtime_surface in (changed/suspicious)
            + behavior_evidence in (weak/moderate/strong)
            → modified_unknown_package
    """
    provenance_status:        str            = "unknown"
    integrity_status:         str            = "no_baseline"
    runtime_surface_status:   str            = "unknown"
    behavior_evidence_status: str            = "none"
    derived_label:            Optional[str]  = None
    llm_classification:       Optional[str]  = None
    llm_confidence:           Optional[float] = None

    def is_suspicious(self) -> bool:
        """보안 위험이 있는 상태인지 여부"""
        return self.derived_label in (
            "known_modified_content",
            "unknown_unverified_package",
            "modified_unknown_package",
        )

    def is_verified_clean(self) -> bool:
        """검증된 정상 패키지인지 여부"""
        return self.derived_label == "known_unmodified_package"

    def to_dict(self) -> dict:
        return {
            "provenance_status":        self.provenance_status,
            "integrity_status":         self.integrity_status,
            "runtime_surface_status":   self.runtime_surface_status,
            "behavior_evidence_status": self.behavior_evidence_status,
            "derived_label":            self.derived_label,
            "llm_classification":       self.llm_classification,
            "llm_confidence":           self.llm_confidence,
        }

    def __repr__(self) -> str:
        return (
            f"SecurityStatus("
            f"provenance={self.provenance_status!r}, "
            f"integrity={self.integrity_status!r}, "
            f"surface={self.runtime_surface_status!r}, "
            f"label={self.derived_label!r})"
        )