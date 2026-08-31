"""
Security Analysis Report 생성기 (Part B: 분석 계층)

역할: stage5_impact.json + stage4_findings.json 을 받아
사람이 읽을 수 있는 Security Analysis Report 생성

구조 (VEX/VDR 정렬):
  1. Executive Summary (위험 한 줄)
  2. Finding 목록 (심각도별 정렬)
  3. Critical Interface 도달 현황
  4. SCTS 최종 점수
  5. 권고사항
  6. 분석 메타데이터 (근거, coverage, 제한사항)
"""

from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
import json


@dataclass
class FindingDetail:
    """단일 finding의 분석 결과"""
    report_id: str
    finding_id: str
    package_name: str
    severity: str
    confidence: float
    impact_status: str
    impact_score: Optional[float]
    risk_band: str
    affected_files: List[str] = field(default_factory=list)
    best_path: Optional[Dict] = None
    alternative_paths: List[Dict] = field(default_factory=list)
    evidence: str = ""  # 평문: "subprocess.run(shell=True) at line 42"


@dataclass
class SecurityAnalysisReport:
    """최종 보안 분석 보고서 (Part B)"""
    
    generated_at: str
    package_name: str
    version: str
    ecosystem: str
    
    # SCTS 점수들
    scts_final: Optional[float]
    behavior_trust: Optional[float]
    impact_trust: Optional[float]
    
    # 분석 대상
    total_findings: int = 0
    critical_findings: List[FindingDetail] = field(default_factory=list)
    high_findings: List[FindingDetail] = field(default_factory=list)
    medium_findings: List[FindingDetail] = field(default_factory=list)
    low_findings: List[FindingDetail] = field(default_factory=list)
    
    # 영향 범위
    critical_interface_reachable_count: int = 0
    verified_not_reachable_count: int = 0
    graph_evidence_missing_count: int = 0
    
    # 분석 범위
    packages_analyzed: int = 0
    explicit_interface_edges: int = 0
    inferred_interface_edges: int = 0
    
    # 권고사항
    recommendations: List[str] = field(default_factory=list)
    
    # 분석 제한사항
    analysis_limitations: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """JSON 직렬화"""
        return {
            "generated_at": self.generated_at,
            "package_name": self.package_name,
            "version": self.version,
            "ecosystem": self.ecosystem,
            "scts": {
                "final_score": self.scts_final,
                "behavior_trust": self.behavior_trust,
                "impact_trust": self.impact_trust,
            },
            "findings": {
                "total": self.total_findings,
                "by_severity": {
                    "critical": len(self.critical_findings),
                    "high": len(self.high_findings),
                    "medium": len(self.medium_findings),
                    "low": len(self.low_findings),
                }
            },
            "impact": {
                "critical_interface_reachable": self.critical_interface_reachable_count,
                "verified_not_reachable": self.verified_not_reachable_count,
                "graph_evidence_missing": self.graph_evidence_missing_count,
            },
            "analysis": {
                "packages_analyzed": self.packages_analyzed,
                "explicit_edges": self.explicit_interface_edges,
                "inferred_edges": self.inferred_interface_edges,
            },
            "recommendations": self.recommendations,
            "limitations": self.analysis_limitations,
        }


class SecurityReportGenerator:
    """보고서 생성 엔진"""
    
    # 심각도별 정렬 순서
    SEVERITY_ORDER = {
        "critical": 0,
        "high": 1,
        "medium": 2,
        "low": 3,
        "info": 4,
    }
    
    # risk_band 설명
    RISK_BAND_DESCRIPTION = {
        "critical": "로봇 제어에 즉시 영향 (높은 신뢰도)",
        "high": "주요 인터페이스에 영향 가능",
        "medium": "중간 경로를 통한 간접 영향",
        "low": "낮은 신뢰도 또는 도달 경로 단순",
        "none": "도달 경로 없음",
    }
    
    def __init__(self,
                 stage2_metadata: Dict[str, Any],
                 stage4_findings: List[Dict[str, Any]],
                 stage5_impact: Dict[str, Any],
                 scts_scores: Dict[str, Any]):
        """
        Args:
            stage2_metadata: stage2_metadata.json (패키지 정보)
            stage4_findings: stage4_findings.json (발견된 위협)
            stage5_impact: stage5_impact.json (영향 경로)
            scts_scores: SCTS 계산 결과
        """
        self.stage2 = stage2_metadata
        self.stage4 = stage4_findings if stage4_findings else []
        self.stage5 = stage5_impact if stage5_impact else {}
        self.scts = scts_scores
    
    def _get_finding_detail(self, finding: Dict[str, Any]) -> FindingDetail:
        """Stage 4 finding을 보고서용 detail로 변환"""
        
        # Stage 5에서 해당 finding의 impact 정보 찾기
        impact_info = self._find_impact_for_finding(
            finding.get("report_id"),
            finding.get("finding_id"),
            finding.get("package_name")
        )
        
        affected_files = []
        if "affected_files" in finding:
            affected_files = finding["affected_files"]
        elif "affected_components" in finding:
            affected_files = [
                c.get("path", "unknown")
                for c in finding.get("affected_components", [])
            ]
        
        evidence_text = ""
        if "affected_components" in finding and finding["affected_components"]:
            comp = finding["affected_components"][0]
            if "symbol" in comp and "line" in comp:
                evidence_text = f"{comp['symbol']}() at {comp['path']}:{comp['line']}"
        
        return FindingDetail(
            report_id=finding.get("report_id", "unknown"),
            finding_id=finding.get("finding_id", "unknown"),
            package_name=finding.get("package_name", "unknown"),
            severity=finding.get("severity", "info"),
            confidence=finding.get("confidence", 0.0),
            impact_status=impact_info.get("status", "graph_evidence_missing"),
            impact_score=impact_info.get("score"),
            risk_band=impact_info.get("risk_band", "none"),
            affected_files=affected_files,
            best_path=impact_info.get("best_path"),
            alternative_paths=impact_info.get("alternative_paths", []),
            evidence=evidence_text,
        )
    
    def _find_impact_for_finding(self, report_id: str, finding_id: str,
                                  pkg_name: str) -> Dict[str, Any]:
        """Stage 5에서 해당 finding의 impact 정보 찾기"""
        packages = self.stage5.get("packages", {})
        
        if pkg_name not in packages:
            return {"status": "package_not_in_graph", "score": None}
        
        for result in packages[pkg_name]:
            if (result.get("report_id") == report_id and 
                result.get("finding_id") == finding_id):
                return {
                    "status": result.get("impact_status"),
                    "score": result.get("impact_score"),
                    "risk_band": result.get("risk_band"),
                    "best_path": result.get("best_path"),
                    "alternative_paths": result.get("alternative_paths", []),
                }
        
        return {"status": "graph_evidence_missing", "score": None}
    
    def _generate_recommendations(self,
                                  critical_reachable: int,
                                  high_reachable: int) -> List[str]:
        """위험도에 따른 권고사항"""
        recommendations = []
        
        if critical_reachable > 0:
            recommendations.append(
                f"CRITICAL: {critical_reachable}개의 심각한 위협이 로봇 제어 인터페이스에 도달 가능합니다. "
                "즉시 패키지 업데이트 또는 격리 검토를 권장합니다."
            )
        
        if high_reachable > 0:
            recommendations.append(
                f"HIGH: {high_reachable}개의 높은 위협이 탐지되었습니다. "
                "영향 경로를 검토하고 dependency 업데이트를 고려하세요."
            )
        
        if critical_reachable == 0 and high_reachable == 0 and self.scts["final_scts"] is not None:
            recommendations.append(
                "분석 범위 내에서 critical interface에 도달하는 위협이 없습니다. "
                "정기적인 보안 스캔을 계속 실시하세요."
            )
        
        recommendations.append(
            "Stage 5 분석 범위: 정적 분석 기반 경로 탐색. "
            "Runtime 환경에서의 실제 거동은 별도 검증 필요합니다."
        )
        
        return recommendations
    
    def _generate_limitations(self) -> List[str]:
        """분석 제한사항"""
        limitations = []
        
        coverage = self.stage5.get("coverage", {})
        
        if coverage.get("inferred_interface_edges", 0) > 0:
            total_edges = (
                coverage.get("explicit_interface_edges", 0) +
                coverage.get("inferred_interface_edges", 0)
            )
            inferred_ratio = coverage.get("inferred_interface_edges", 0) / total_edges if total_edges > 0 else 0
            if inferred_ratio > 0.5:
                limitations.append(
                    f"인터페이스 연결 {inferred_ratio:.0%}이 이름 기반 추론(keyword)입니다. "
                    "명시적 runtime graph 수집으로 신뢰도를 높이세요."
                )
        
        analysis_mode = self.stage5.get("analysis_mode", "static")
        if analysis_mode == "static":
            limitations.append(
                "정적 분석 모드: publisher/subscriber 정보는 launch 파일 + 소스 코드 분석 기반입니다. "
                "Runtime 모드 재분석 권장."
            )
        
        if coverage.get("findings_mapped_to_package_only", 0) > 0:
            limitations.append(
                f"{coverage.get('findings_mapped_to_package_only', 0)}개 finding은 "
                "패키지 수준으로만 연결되어 구체적인 파일/함수 매핑이 없습니다."
            )
        
        return limitations
    
    def generate(self) -> SecurityAnalysisReport:
        """전체 보고서 생성"""
        pkg = self.stage2
        
        # Finding별 상세 정보
        all_details = []
        for finding in self.stage4:
            detail = self._get_finding_detail(finding)
            all_details.append(detail)
        
        # 심각도별 분류
        critical = [d for d in all_details
                   if self.SEVERITY_ORDER.get(d.severity, 99) == 0]
        high = [d for d in all_details
               if self.SEVERITY_ORDER.get(d.severity, 99) == 1]
        medium = [d for d in all_details
                 if self.SEVERITY_ORDER.get(d.severity, 99) == 2]
        low = [d for d in all_details
              if self.SEVERITY_ORDER.get(d.severity, 99) == 3]
        
        # 영향 범위 통계
        critical_reachable = sum(
            1 for d in all_details
            if d.impact_status == "critical_interface_reachable" and
            self.SEVERITY_ORDER.get(d.severity, 99) == 0
        )
        high_reachable = sum(
            1 for d in all_details
            if d.impact_status == "critical_interface_reachable" and
            self.SEVERITY_ORDER.get(d.severity, 99) == 1
        )
        verified_not = sum(
            1 for d in all_details
            if d.impact_status == "verified_not_reachable"
        )
        missing_evidence = sum(
            1 for d in all_details
            if d.impact_status in ["graph_evidence_missing", "package_not_in_graph", 
                                   "no_critical_interface_configured"]
        )
        
        coverage = self.stage5.get("coverage", {})
        
        recommendations = self._generate_recommendations(critical_reachable, high_reachable)
        limitations = self._generate_limitations()
        
        return SecurityAnalysisReport(
            generated_at=datetime.now().isoformat(),
            package_name=pkg.get("name", "unknown"),
            version=pkg.get("version", "unknown"),
            ecosystem=pkg.get("ecosystem", "ros"),
            scts_final=self.scts.get("final_scts"),
            behavior_trust=self.scts.get("behavior_trust"),
            impact_trust=self.scts.get("impact_trust"),
            total_findings=len(all_details),
            critical_findings=critical,
            high_findings=high,
            medium_findings=medium,
            low_findings=low,
            critical_interface_reachable_count=critical_reachable + high_reachable,
            verified_not_reachable_count=verified_not,
            graph_evidence_missing_count=missing_evidence,
            packages_analyzed=coverage.get("packages_in_graph", 0),
            explicit_interface_edges=coverage.get("explicit_interface_edges", 0),
            inferred_interface_edges=coverage.get("inferred_interface_edges", 0),
            recommendations=recommendations,
            analysis_limitations=limitations,
        )
    
    def to_markdown(self, report: SecurityAnalysisReport) -> str:
        """Markdown 형식 보고서"""
        # 변수를 먼저 계산해서 f-string 에러 방지
        scts_score_str = f"{report.scts_final:.2f}" if report.scts_final is not None else 'N/A'
        scts_status = _scts_band(report.scts_final)
        behavior_trust_str = f"{report.behavior_trust:.2f}" if report.behavior_trust is not None else 'N/A'
        impact_trust_str = f"{report.impact_trust:.2f}" if report.impact_trust is not None else 'N/A'
        
        md = f"""# Security Analysis Report

**Generated**: {report.generated_at}  
**Target**: {report.package_name} v{report.version} ({report.ecosystem})

---

## SCTS (Supply Chain Transparency Score)

| Item | Score | Assessment |
|------|-------|---|
| Final SCTS | {scts_score_str} | {scts_status} |
| Behavior Trust (Stage 4) | {behavior_trust_str} | Threat Severity |
| Impact Trust (Stage 5) | {impact_trust_str} | Robot Control Impact |

---

## Finding Summary

**Total {report.total_findings} findings detected**

- Critical: {len(report.critical_findings)}
- High: {len(report.high_findings)}
- Medium: {len(report.medium_findings)}
- Low: {len(report.low_findings)}

### Critical Interface Reachability

- Critical interface reachable: {report.critical_interface_reachable_count}
- Verified not reachable: {report.verified_not_reachable_count}
- Evidence missing: {report.graph_evidence_missing_count}

---

## Detailed Findings

"""
        
        # Critical findings
        if report.critical_findings:
            md += f"\n### Critical ({len(report.critical_findings)})\n\n"
            for f in report.critical_findings:
                md += self._finding_to_markdown(f)
        
        # High findings
        if report.high_findings:
            md += f"\n### High ({len(report.high_findings)})\n\n"
            for f in report.high_findings:
                md += self._finding_to_markdown(f)
        
        # Medium findings
        if report.medium_findings:
            md += f"\n### Medium ({len(report.medium_findings)})\n\n"
            for f in report.medium_findings:
                md += self._finding_to_markdown(f)
        
        # Recommendations
        md += "\n---\n\n## Recommendations\n\n"
        for i, rec in enumerate(report.recommendations, 1):
            md += f"{i}. {rec}\n\n"
        
        # Limitations
        md += "\n---\n\n## Analysis Limitations\n\n"
        for lim in report.analysis_limitations:
            md += f"- {lim}\n"
        
        # Metadata
        md += f"""

---

## Analysis Metadata

| Item | Value |
|------|-------|
| Packages Analyzed | {report.packages_analyzed} |
| Explicit Interface Edges | {report.explicit_interface_edges} |
| Inferred Interface Edges | {report.inferred_interface_edges} |

"""
        
        return md
    
    def _finding_to_markdown(self, detail: FindingDetail) -> str:
        """단일 finding을 markdown으로"""
        md = f"""#### {detail.finding_id}

**Package**: {detail.package_name}  
**Confidence**: {detail.confidence:.1%}  
**Impact Status**: {detail.impact_status}  
**Risk Band**: {detail.risk_band}

"""
        if detail.affected_files:
            md += "**Affected Files**:\n"
            for f in detail.affected_files[:3]:
                md += f"  - {f}\n"
            if len(detail.affected_files) > 3:
                md += f"  - ... +{len(detail.affected_files) - 3} more\n"
            md += "\n"
        
        if detail.evidence:
            md += f"**Evidence**: `{detail.evidence}`\n\n"
        
        return md


# ---------------------------------------------------------------------------
# SCTS 판정 밴드
# ---------------------------------------------------------------------------
# 경계 근거 (2026-08-20 실측 10개 시나리오):
#   정상 워크스페이스 5종      0.829 ~ 0.849
#   [간극 0.73 ~ 0.83]
#   fixture 주입(악성 3종)     0.728
#   BKC 실제 악성 8종          0.691
#   제어 인터페이스 도달 확인   0.602
#
# Safe 하한 0.80 은 정상 그룹과 악성 주입 그룹 사이 관측된 빈 구간의
# 중앙값이며, 다음 요구사항을 모두 만족한다.
#   (1) 악성 패키지가 주입된 워크스페이스는 Safe 로 표시되지 않는다
#   (2) 경미한 finding 만 있는 정상 워크스페이스는 Safe 로 표시된다
#   (3) 제어 인터페이스 도달이 확인된 경우 Safe 로 표시되지 않는다
#
# Danger 하한 0.50 은 현재 관측 범위(최저 0.602) 밖이므로 검증되지
# 않았다. 향후 해당 구간 사례 확보 시 재검토가 필요하다.
SCTS_SAFE_MIN = 0.80
SCTS_DANGER_MAX = 0.50


def _scts_band(score) -> str:
    if score is None:
        return "Unknown"
    if score >= SCTS_SAFE_MIN:
        return "Safe"
    if score >= SCTS_DANGER_MAX:
        return "Warning"
    return "Danger"
