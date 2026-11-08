"""
ros2_sbom/models/finding.py

Stage 4 - Finding 데이터 모델  (Day 1 최우선 공유)
----------------------------------------------------
A(민서)·C(세연)가 이 파일의 EvidenceItem, FindingReport를 import해서 사용한다.

채우는 주체:
    analyzer/integrity_findings.py   (민서 A)  → hash_mismatch 등 무결성 finding
    analyzer/behavior_findings.py    (세연 C)  → suspicious_launch_behavior 등
    analyzer/context_rule_engine.py  (은아 B)  → rule 기반 finding 생성
    impact/vd_graph.py               (재희 D)  → finding_affects_package edge 연결
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any, List, Literal, Optional


# ---------------------------------------------------------------------------
# 타입 정의
# ---------------------------------------------------------------------------

Severity = Literal["critical", "high", "medium", "low", "info"]

# finding_id 목록 (context_rule_engine + integrity/behavior generator에서 사용)
FINDING_IDS = Literal[
    "hash_mismatch",
    "unverified_known_package",
    "modified_known_package",
    "suspicious_launch_behavior",
    "suspicious_network_behavior",
    "suspicious_subprocess_behavior",
    "suspicious_obfuscation_behavior",
    "suspicious_filesystem_behavior",
    "unexpected_native_extension",
    "plugin_library_mismatch",
    "runtime_surface_changed",
    "executable_surface_changed",
    "oversized_python_source",
    "unparseable_python_source",
]


# ---------------------------------------------------------------------------
# EvidenceItem
# ---------------------------------------------------------------------------

@dataclass
class EvidenceItem:
    """
    Finding 하나를 뒷받침하는 관찰 사실 (증거)

    Attributes
    ----------
    kind       : 증거 종류
                 "keyword_match"     - Python 파일에서 의심 API 발견
                 "hash_mismatch"     - 파일 hash 불일치
                 "path_mismatch"     - plugin XML declared path와 실제 .so 불일치
                 "launch_pattern"    - launch 파일에서 의심 패턴 발견
                 "native_extension"  - 예상치 못한 .so 발견
    source     : 발견 위치 (파일 경로 또는 필드명)
                 예: "lib/nav2_amcl/amcl_node.py:42"
                     "security_status.runtime_surface_status"
    detail     : 발견 내용 설명
                 예: "socket.connect() at line 42"
                     "hash mismatch: expected abc123, got def456"
    confidence : 이 증거의 신뢰도 (0.0 ~ 1.0)

    Notes
    -----
    EvidenceItem은 관찰 사실만 기록한다.
    "악성이다"라는 판단은 FindingReport에서 한다.
    """
    kind:       str
    source:     str
    detail:     str
    confidence: float = 1.0

    def to_dict(self) -> dict:
        return {
            "kind":       self.kind,
            "source":     self.source,
            "detail":     self.detail,
            "confidence": round(self.confidence, 4),
        }

    @staticmethod
    def from_dict(d: dict) -> "EvidenceItem":
        return EvidenceItem(
            kind       = d["kind"],
            source     = d["source"],
            detail     = d["detail"],
            confidence = float(d.get("confidence", 1.0)),
        )


# ---------------------------------------------------------------------------
# FindingReport
# ---------------------------------------------------------------------------

@dataclass
class FindingReport:
    """
    패키지 하나에서 발견된 공급망 위험 finding

    Attributes
    ----------
    finding_id      : finding 종류 식별자
                      "hash_mismatch" / "suspicious_launch_behavior" 등
    package_name    : 대상 패키지 이름
    severity        : 위험도
                      "critical" / "high" / "medium" / "low" / "info"
    confidence      : finding 전체의 확신도 (0.0 ~ 1.0)
                      evidence 개수와 종류를 고려해서 산정
    evidence        : 이 finding을 뒷받침하는 EvidenceItem 목록
    description     : finding 설명 (사람이 읽는 용도)
    affected_files  : 영향받는 파일 경로 목록
    fp_controls     : FP 억제 근거 (오탐 방지 규칙 적용 내역)
    report_id       : finding 고유 ID (자동 생성)

    Notes
    -----
    Severity 기준:
        info     - 단일 의심 API 존재 → evidence만 기록
        low      - 의심 API 2개 이상, 위험 context 부족
        medium   - launch/runtime 경로에서 의심 API 사용
        high     - integrity mismatch + runtime surface 변화
        critical - integrity mismatch + 외부 통신 + critical topic 영향

    Confidence 기준:
        1.0 - hash 비교처럼 확실한 근거
        0.7 - 패턴 매칭 기반
        0.4 - 정적 분석 추정
        0.1 - 간접 추론
    """
    finding_id:     str
    package_name:   str
    severity:       Severity
    confidence:     float
    evidence:       List[EvidenceItem]     = field(default_factory=list)
    description:    str                    = ""
    affected_files: List[str]             = field(default_factory=list)
    # Composite artifacts (for example SDF files) may contain independent
    # runtime regions.  Keeping this structured prevents a change in an IMU
    # block from being attributed to a diff-drive block in the same file.
    affected_regions: List[dict[str, Any]] = field(default_factory=list)
    fp_controls:    List[str]             = field(default_factory=list)
    # report_id 는 결정적(안정) ID. 빈 값이면 (package, finding_id, affected_files)에서
    # 재현 가능하게 파생한다. 랜덤 uuid 는 매 실행 달라져 평가/그래프 노드 재현이 불가했음.
    report_id:      str                   = ""

    def __post_init__(self) -> None:
        if not self.report_id:
            self.report_id = self._stable_report_id()

    def _stable_report_id(self) -> str:
        base = f"{self.package_name}:{self.finding_id}"
        if self.affected_files:
            digest = hashlib.sha1(
                ",".join(sorted(str(f) for f in self.affected_files)).encode("utf-8")
            ).hexdigest()[:6]
            base = f"{base}@{digest}"
        if self.affected_regions:
            region_keys = sorted(
                f"{item.get('file', '')}#{item.get('region_id', '')}"
                for item in self.affected_regions
                if isinstance(item, dict)
            )
            if region_keys:
                digest = hashlib.sha1(
                    ",".join(region_keys).encode("utf-8")
                ).hexdigest()[:6]
                base = f"{base}#{digest}"
        return base

    def to_dict(self) -> dict:
        d = {
            "report_id":      self.report_id,
            "finding_id":     self.finding_id,
            "package_name":   self.package_name,
            "severity":       self.severity,
            "confidence":     round(self.confidence, 4),
            "evidence":       [e.to_dict() for e in self.evidence],
            "description":    self.description,
            "affected_files": self.affected_files,
        }
        if self.affected_regions:
            d["affected_regions"] = self.affected_regions
        if self.fp_controls:
            d["fp_controls"] = self.fp_controls
        return d

    @staticmethod
    def from_dict(d: dict) -> "FindingReport":
        return FindingReport(
            finding_id     = d["finding_id"],
            package_name   = d["package_name"],
            severity       = d["severity"],
            confidence     = float(d.get("confidence", 1.0)),
            evidence       = [EvidenceItem.from_dict(e) for e in d.get("evidence", [])],
            description    = d.get("description", ""),
            affected_files = d.get("affected_files", []),
            affected_regions = d.get("affected_regions", []),
            fp_controls    = d.get("fp_controls", []),
            report_id      = d.get("report_id", ""),
        )

    def is_high_risk(self) -> bool:
        """심각도가 high 이상인지 여부"""
        return self.severity in ("critical", "high")

    def summary(self) -> str:
        """한 줄 요약"""
        return (
            f"[{self.severity.upper()}] {self.finding_id} "
            f"← {self.package_name} "
            f"(confidence={self.confidence:.2f}, evidence={len(self.evidence)})"
        )


# ---------------------------------------------------------------------------
# FindingCollection
# ---------------------------------------------------------------------------

@dataclass
class FindingCollection:
    """
    Stage 4 전체 finding 집합

    stage4_findings.json 의 최상위 구조.
    run_stage4.py 가 생성하고, run_stage4_5.py / run_stage5.py 가 읽는다.
    """
    findings:       List[FindingReport] = field(default_factory=list)
    generated_at:   str                 = ""
    total_findings: int                 = 0

    def add(self, finding: FindingReport) -> None:
        self.findings.append(finding)
        self.total_findings = len(self.findings)

    def by_package(self, pkg_name: str) -> List[FindingReport]:
        return [f for f in self.findings if f.package_name == pkg_name]

    def by_severity(self, severity: Severity) -> List[FindingReport]:
        return [f for f in self.findings if f.severity == severity]

    def to_dict(self) -> dict:
        return {
            "generated_at":   self.generated_at,
            "total_findings": self.total_findings,
            "findings":       [f.to_dict() for f in self.findings],
        }

    @staticmethod
    def from_dict(d: dict) -> "FindingCollection":
        fc = FindingCollection(
            generated_at   = d.get("generated_at", ""),
            total_findings = d.get("total_findings", 0),
        )
        fc.findings = [FindingReport.from_dict(f) for f in d.get("findings", [])]
        return fc


# ---------------------------------------------------------------------------
# 단독 실행 / 빠른 확인
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import json

    # EvidenceItem 테스트
    ev1 = EvidenceItem(
        kind       = "keyword_match",
        source     = "lib/nav2_amcl/amcl_node.py:42",
        detail     = "socket.connect() at line 42",
        confidence = 0.8,
    )
    ev2 = EvidenceItem(
        kind       = "keyword_match",
        source     = "lib/nav2_amcl/amcl_node.py:55",
        detail     = "base64.b64encode() at line 55",
        confidence = 0.8,
    )

    # FindingReport 테스트
    finding = FindingReport(
        finding_id     = "suspicious_network_behavior",
        package_name   = "nav2_amcl",
        severity       = "medium",
        confidence     = 0.7,
        evidence       = [ev1, ev2],
        description    = "base64 and socket used in same Python module",
        affected_files = ["lib/nav2_amcl/amcl_node.py"],
        fp_controls    = ["no hardcoded external domain found - downgraded from high"],
    )

    # FindingCollection 테스트
    collection = FindingCollection(generated_at="2026-05-29T00:00:00")
    collection.add(finding)

    print(json.dumps(collection.to_dict(), indent=2, ensure_ascii=False))
    print()
    print(finding.summary())
    print("is_high_risk:", finding.is_high_risk())

    # from_dict 역직렬화 테스트
    restored = FindingReport.from_dict(finding.to_dict())
    assert restored.finding_id == finding.finding_id
    assert len(restored.evidence) == 2
    print("역직렬화 테스트 통과")
