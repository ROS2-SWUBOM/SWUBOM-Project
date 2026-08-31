"""
SCTS (Supply Chain Transparency Score) 계산기
Stage 5 impact score를 기반으로 impact_trust 산출 및 최종 SCTS 통합

역할:
  - Stage 4 behavior_trust (finding severity/confidence 기반)
  - Stage 5 impact_trust (실제 로봇 제어 영향 범위 기반)
  - 최종 SCTS: 두 차원의 weighted average
  
고정 가중치:
  - behavior_dimension_weight = 0.4 (무엇이 위험한가)
  - impact_dimension_weight = 0.6 (그것이 얼마나 영향을 미치는가)
"""

from typing import Optional, Dict, Any
from dataclasses import dataclass, asdict
import json
from pathlib import Path


@dataclass
class SCTSScores:
    """SCTS 최종 점수 (high=1.0, low=0.0)"""
    
    # Stage 4: 발견된 위험의 심각도 (0~1)
    behavior_trust: Optional[float]
    
    # Stage 5: 그 위험이 critical interface에 미치는 영향 (0~1)
    impact_trust: Optional[float]
    
    # 최종 통합 점수
    final_scts: Optional[float]
    
    # 차원별 가중치
    behavior_weight: float = 0.4
    impact_weight: float = 0.6
    
    # 분석 상태
    analysis_status: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class SCTSCalculator:
    """
    SCTS 최종 점수 계산기 (결정 c+b 반영)
    
    결정 c: behavior_trust와 impact_trust를 분리 보존
    결정 b: verified_not_reachable(격리)이면 감점 완화
    """
    
    SEVERITY_WEIGHT = {
        "critical": 1.0,
        "high": 0.8,
        "medium": 0.5,
        "low": 0.2,
        "info": 0.1,
    }
    
    RISK_BAND = {
        "critical": (0.70, 1.00),
        "high": (0.40, 0.69),
        "medium": (0.20, 0.39),
        "low": (0.01, 0.19),
        "none": (0.0, 0.0),
    }
    
    def __init__(self,
                 behavior_weight: float = 0.4,
                 impact_weight: float = 0.6,
                 isolation_mitigation: float = 1.0):
        """
        Args:
            behavior_weight: Stage 4 기여도
            impact_weight: Stage 5 기여도
            isolation_mitigation: 격리 시 behavior 감점 배율.

        isolation_mitigation 기본값 변경 (0.5 -> 1.0)
        ------------------------------------------------
        격리(verified_not_reachable) 사실이 behavior_trust 감점 완화와
        impact_trust=1.0 양쪽에 반영되어 이중 계산이 발생했다. 그 결과
        격리된 항목이 두 차원 모두에서 우세해져 behavior/impact 가중치를
        0:1 ~ 1:0 전 구간에서 변경해도 패키지 간 순위가 바뀌지 않았다
        (가중치가 지표에 아무 영향을 주지 못하는 상태).

        격리 여부는 impact 차원의 고유 정보이므로 behavior 차원에서는
        반영하지 않는다. 이로써 두 차원이 독립적인 정보를 담게 되어
        가중치가 판정에 실제로 기여한다.

        기존 동작이 필요하면 isolation_mitigation=0.5 로 명시 지정한다.
        """
        assert 0 < behavior_weight + impact_weight <= 1.0
        self.behavior_weight = behavior_weight
        self.impact_weight = impact_weight
        self.isolation_mitigation = isolation_mitigation
    
    def _is_finding_isolated(self, finding_id: str, stage5_impact: Dict[str, Any]) -> bool:
        """finding이 verified_not_reachable(격리)인지 확인"""
        for pkg_results in stage5_impact.get("packages", {}).values():
            for result in pkg_results:
                if result.get("finding_id") == finding_id:
                    if result.get("impact_status") == "verified_not_reachable":
                        return True
        return False
    
    def calculate_behavior_trust(self,
                                stage4_findings: list,
                                stage5_impact: Dict[str, Any] = None) -> Optional[float]:
        """
        Stage 4에서 behavior_trust 계산 (결정 b: 격리 시 감점 완화 포함)
        
        Args:
            stage4_findings: [{"severity": "high", "confidence": 0.9, "finding_id": "..."}, ...]
            stage5_impact: stage5_impact.json (verified_not_reachable 확인용)
        
        Returns:
            trust (1.0 - max_risk)
        """
        if not stage4_findings:
            return 1.0
        
        max_risk = 0.0
        for finding in stage4_findings:
            severity = finding.get("severity", "info")
            confidence = finding.get("confidence", 1.0)
            
            severity_weight = self.SEVERITY_WEIGHT.get(severity, 0.1)
            risk = severity_weight * confidence
            
            # 결정 b: 격리 시 감점 완화
            if stage5_impact:
                finding_id = finding.get("finding_id")
                if finding_id and self._is_finding_isolated(finding_id, stage5_impact):
                    risk *= self.isolation_mitigation
            
            max_risk = max(max_risk, risk)
        
        behavior_trust = 1.0 - max_risk
        return behavior_trust
    
    def calculate_impact_trust(self,
                              stage5_impact: Dict[str, Any]) -> Optional[float]:
        """
        Stage 5에서 impact_trust 계산
        
        Args:
            stage5_impact: stage5_impact.json
        
        Returns:
            trust (1.0 - max_impact_score)
        """
        if not stage5_impact:
            return None
        
        packages = stage5_impact.get("packages", {})
        if not packages:
            return None
        
        max_impact_score = 0.0
        found_reachable = False
        
        for pkg_name, results in packages.items():
            for result in results:
                impact_score = result.get("impact_score")
                
                if impact_score is None:
                    continue
                
                found_reachable = True
                max_impact_score = max(max_impact_score, impact_score)
        
        if not found_reachable:
            # impact_score 가 전부 None = 도달성 판단 불가.
            # 0.0(최악)을 반환하면 '모름'이 '최악'으로 단정되므로
            # Honest Fallback 원칙에 따라 None 을 반환해 partial 로 처리한다.
            return None
        
        impact_trust = 1.0 - max_impact_score
        return impact_trust
    
    def calculate_final_scts(self,
                            behavior_trust: Optional[float],
                            impact_trust: Optional[float]) -> Optional[float]:
        """
        Stage 4와 Stage 5 점수를 통합 (결정 c: 분리 보존하되 통합)
        """
        if behavior_trust is None and impact_trust is None:
            return None
        
        if behavior_trust is None:
            return impact_trust
        
        if impact_trust is None:
            return behavior_trust
        
        final_scts = (
            self.behavior_weight * behavior_trust +
            self.impact_weight * impact_trust
        )
        return final_scts
    
    def determine_analysis_status(self,
                                 behavior_trust: Optional[float],
                                 impact_trust: Optional[float]) -> str:
        """분석 상태를 텍스트로"""
        if behavior_trust is None and impact_trust is None:
            return "insufficient"
        if behavior_trust is None or impact_trust is None:
            return "partial"
        return "complete"
    
    def run(self,
            stage4_findings: list,
            stage5_impact: Dict[str, Any]) -> SCTSScores:
        """
        전체 계산 실행 (결정 c+b 반영)
        
        Args:
            stage4_findings: Stage 4 finding 목록
            stage5_impact: Stage 5 impact 분석 결과
        
        Returns:
            SCTSScores
        """
        # 결정 b: stage5_impact 전달해서 격리 여부 확인
        behavior_trust = self.calculate_behavior_trust(stage4_findings, stage5_impact)
        impact_trust = self.calculate_impact_trust(stage5_impact)
        final_scts = self.calculate_final_scts(behavior_trust, impact_trust)
        
        status = self.determine_analysis_status(behavior_trust, impact_trust)
        
        return SCTSScores(
            behavior_trust=behavior_trust,
            impact_trust=impact_trust,
            final_scts=final_scts,
            behavior_weight=self.behavior_weight,
            impact_weight=self.impact_weight,
            analysis_status=status,
        )
