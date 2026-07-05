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
    behavior_trust: Optional[float]  # None=분석 미실행 또는 데이터 부족
    
    # Stage 5: 그 위험이 critical interface에 미치는 영향 (0~1)
    impact_trust: Optional[float]  # None=그래프 coverage 부족
    
    # 최종 통합 점수
    final_scts: Optional[float]  # None=양쪽 모두 None일 때만
    
    # 차원별 가중치
    behavior_weight: float = 0.4
    impact_weight: float = 0.6
    
    # 분석 상태 (사람이 읽을 설명)
    analysis_status: str = ""  # "complete" / "partial" / "insufficient"
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class SCTSCalculator:
    """
    SCTS 최종 점수 계산기
    
    의미:
      1.0 = 안전/신뢰 (위험 발견 안 됨, 또는 발견되어도 도달 경로 없음)
      0.0 = 위험 (critical interface까지 영향 있음)
    
    None vs 0.0 구분:
      - None = 분석 불가 (Stage 4 미실행 / Stage 5 coverage 부족)
                → weight 재정규화, SCTS 계산 제외
      - 0.0 = 분석했고 위험함 → 그대로 사용
    """
    
    # Stage 4 severity weight (behavior_trust 계산용)
    SEVERITY_WEIGHT = {
        "critical": 1.0,
        "high": 0.8,
        "medium": 0.5,
        "low": 0.2,
        "info": 0.1,
    }
    
    # Risk band (impact_score → risk level)
    RISK_BAND = {
        "critical": (0.70, 1.00),
        "high": (0.40, 0.69),
        "medium": (0.20, 0.39),
        "low": (0.01, 0.19),
        "none": (0.0, 0.0),
    }
    
    def __init__(self, 
                 behavior_weight: float = 0.4,
                 impact_weight: float = 0.6):
        """
        Args:
            behavior_weight: Stage 4 기여도 (기본 0.4)
            impact_weight: Stage 5 기여도 (기본 0.6)
        """
        assert 0 < behavior_weight + impact_weight <= 1.0
        self.behavior_weight = behavior_weight
        self.impact_weight = impact_weight
    
    def calculate_behavior_trust(self,
                                stage4_findings: list) -> Optional[float]:
        """
        Stage 4에서 behavior_trust 계산
        
        Args:
            stage4_findings: [{"severity": "high", "confidence": 0.9}, ...]
        
        Returns:
            trust (1.0 - max_risk) 또는 None
        """
        if not stage4_findings:
            return 1.0  # finding이 없으면 신뢰도 1.0
        
        max_risk = 0.0
        for finding in stage4_findings:
            severity = finding.get("severity", "info")
            confidence = finding.get("confidence", 1.0)
            
            severity_weight = self.SEVERITY_WEIGHT.get(severity, 0.1)
            risk = severity_weight * confidence
            max_risk = max(max_risk, risk)
        
        behavior_trust = 1.0 - max_risk
        return behavior_trust
    
    def calculate_impact_trust(self,
                              stage5_impact: Dict[str, Any]) -> Optional[float]:
        """
        Stage 5에서 impact_trust 계산
        
        Args:
            stage5_impact: stage5_impact.json 또는 ImpactReport.to_dict()
        
        Returns:
            trust (1.0 - max_impact_score) 또는 None
        """
        if not stage5_impact:
            return None
        
        # stage5_impact.json 구조:
        # {
        #   "packages": {
        #     "package_name": [
        #       {"impact_score": 0.144, "impact_status": "..."},
        #       ...
        #     ]
        #   }
        # }
        
        packages = stage5_impact.get("packages", {})
        if not packages:
            return None
        
        max_impact_score = 0.0
        found_reachable = False
        
        for pkg_name, results in packages.items():
            for result in results:
                impact_score = result.get("impact_score")
                impact_status = result.get("impact_status")
                
                # None은 분석 불가 → 이번 계산에 포함 안 함
                if impact_score is None:
                    continue
                
                found_reachable = True
                max_impact_score = max(max_impact_score, impact_score)
        
        if not found_reachable:
            # 분석은 했지만 도달 경로 없음 → 0.0 반환
            return 0.0
        
        impact_trust = 1.0 - max_impact_score
        return impact_trust
    
    def calculate_final_scts(self,
                            behavior_trust: Optional[float],
                            impact_trust: Optional[float]) -> Optional[float]:
        """
        Stage 4와 Stage 5 점수를 통합
        
        규칙:
          - 둘 다 None → SCTS = None (분석 불가)
          - behavior만 None → impact_trust 사용 (weight 재정규화 안 함, 이미 필수)
          - impact만 None → behavior_trust 사용
          - 둘 다 값 → weighted average
        """
        if behavior_trust is None and impact_trust is None:
            return None
        
        if behavior_trust is None:
            return impact_trust
        
        if impact_trust is None:
            return behavior_trust
        
        # 둘 다 있음 → weighted average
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
            return "insufficient"  # 둘 다 없음
        if behavior_trust is None or impact_trust is None:
            return "partial"  # 하나만 없음
        return "complete"  # 둘 다 있음
    
    def run(self,
            stage4_findings: list,
            stage5_impact: Dict[str, Any]) -> SCTSScores:
        """
        전체 계산 실행
        
        Args:
            stage4_findings: Stage 4 finding 목록 (JSON)
            stage5_impact: Stage 5 impact 분석 결과 (JSON)
        
        Returns:
            SCTSScores (final_scts, 상태, 근거 포함)
        """
        behavior_trust = self.calculate_behavior_trust(stage4_findings)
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
