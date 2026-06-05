from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]

SCENARIOS = [
    {"id": 1, "name": "clean_baseline", "mutate": None, "expected_findings": []},
    {"id": 2, "name": "launch_inject", "mutate": "inject_execute_process", "expected_findings": ["suspicious_launch_behavior"]},
    {"id": 3, "name": "plugin_mismatch", "mutate": "patch_plugin_xml_path", "expected_findings": ["plugin_library_mismatch"]},
    {"id": 4, "name": "network_keyword", "mutate": "inject_network_keyword", "expected_findings": ["suspicious_network_behavior"]},
    {"id": 5, "name": "binary_patch", "mutate": "patch_binary_byte", "expected_findings": ["hash_mismatch", "modified_known_package"]},
    {"id": 6, "name": "cmd_vel_publisher", "mutate": "inject_cmd_vel_node", "expected_findings": ["runtime_surface_changed"]},
]


@dataclass
class ScenarioResult:
    scenario_id: int
    name: str
    expected_findings: list[str]
    actual_findings: list[str]
    true_positive: int
    false_positive: int
    false_negative: int
    mutation_status: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "scenario_id": self.scenario_id,
            "name": self.name,
            "expected_findings": list(self.expected_findings),
            "actual_findings": list(self.actual_findings),
            "true_positive": self.true_positive,
            "false_positive": self.false_positive,
            "false_negative": self.false_negative,
            "mutation_status": self.mutation_status,
        }


class EvaluationScenarioRunner:
    """Run mutation scenarios and compute finding precision/recall."""

    def __init__(self, root: Path = ROOT) -> None:
        self.root = root

    def run_all(self, scenarios: list[dict[str, Any]] | None = None, dry_run: bool = False) -> dict[str, Any]:
        results = [self.run_scenario(scenario, dry_run=dry_run) for scenario in (scenarios or SCENARIOS)]
        report = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "scenario_count": len(results),
            "metrics": self._metrics(results),
            "scenarios": [result.to_dict() for result in results],
        }
        return report

    def run_scenario(self, scenario: dict[str, Any], dry_run: bool = False) -> ScenarioResult:
        expected = list(scenario.get("expected_findings", []))
        mutation_status = self._run_mutation(str(scenario.get("mutate") or ""), dry_run=dry_run)
        try:
            if dry_run or mutation_status.startswith(("missing_script:", "failed:")):
                actual = []
            else:
                actual = self._run_stage4_and_read_findings()
        finally:
            if not dry_run and mutation_status in {"applied", "not_applicable"}:
                self._restore_originals()

        actual_set = set(actual)
        expected_set = set(expected)
        true_positive = len(actual_set & expected_set)
        false_positive = len(actual_set - expected_set)
        false_negative = len(expected_set - actual_set)

        return ScenarioResult(
            scenario_id=int(scenario["id"]),
            name=str(scenario["name"]),
            expected_findings=expected,
            actual_findings=sorted(actual_set),
            true_positive=true_positive,
            false_positive=false_positive,
            false_negative=false_negative,
            mutation_status=mutation_status,
        )

    def _run_mutation(self, mutation: str, dry_run: bool = False) -> str:
        if not mutation:
            return "not_applicable"
        script = self.root / "ros2_sbom" / "configs" / "test_mutation" / f"{mutation}.py"
        if dry_run:
            return "dry_run"
        if not script.exists():