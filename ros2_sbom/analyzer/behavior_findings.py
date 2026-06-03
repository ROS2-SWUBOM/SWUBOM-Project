"""
ros2_sbom/analyzer/behavior_findings.py

Stage 4 C파트 — 행동 기반 finding 생성기
ContextRuleEngine을 감싸는 thin wrapper.
rule 중복 구현을 피하고, config/finding_rules.yaml의 rule 정의를 단일 출처로 유지한다.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ros2_sbom.analyzer.context_rule_engine import ContextRuleEngine
from ros2_sbom.models.finding import EvidenceItem, FindingReport


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RULES_PATH = PROJECT_ROOT / "config" / "finding_rules.yaml"
DEFAULT_ALLOWLIST_PATH = PROJECT_ROOT / "config" / "allowlist.yaml"


class BehaviorFindingGenerator:
    """
    행동 기반 finding 5종 생성:
      - suspicious_launch_behavior
      - suspicious_network_behavior
      - unexpected_native_extension
      - plugin_library_mismatch
      - runtime_surface_changed

    내부적으로 ContextRuleEngine.evaluate()를 호출하므로
    finding rule 로직은 config/finding_rules.yaml 한 곳에서만 관리된다.
    """

    def __init__(
        self,
        rules_path: str | Path = DEFAULT_RULES_PATH,
        allowlist_path: str | Path = DEFAULT_ALLOWLIST_PATH,
    ):
        self.engine = ContextRuleEngine(
            rules_path=rules_path,
            allowlist_path=allowlist_path,
        )

    def generate(
        self,
        pkg: dict[str, Any],
        evidence: list[EvidenceItem],
    ) -> list[FindingReport]:
        return self.engine.evaluate(pkg, evidence)
