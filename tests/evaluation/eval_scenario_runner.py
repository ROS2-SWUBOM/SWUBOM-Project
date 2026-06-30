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
MUTATION_DIR = ROOT / "config" / "test_mutation"

SCENARIOS = [
    {"id": 1, "name": "clean_baseline", "mutate": None, "expected_findings": []},
    {
        "id": 2,
        "name": "launch_inject",
        "mutate": "inject_execute_process",
        "expected_findings": ["suspicious_launch_behavior"],
    },
    {
        "id": 3,
        "name": "plugin_mismatch",
        "mutate": "patch_plugin_xml_path",
        "expected_findings": ["plugin_library_mismatch"],
    },
    {
        "id": 4,
        "name": "network_keyword",
        "mutate": "inject_network_keyword",
        "expected_findings": ["suspicious_network_behavior"],
    },
    {
        "id": 5,
        "name": "binary_patch",
        "mutate": "patch_binary_byte",
        "expected_findings": ["hash_mismatch", "modified_known_package"],
    },
    {
        "id": 6,
        "name": "cmd_vel_publisher",
        "mutate": "inject_cmd_vel_node",
        "expected_findings": ["runtime_surface_changed"],
    },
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
    """Run mutation scenarios and compute Stage 4 finding precision/recall."""

    def __init__(self, root: Path = ROOT) -> None:
        self.root = root

    def run_all(
        self,
        scenarios: list[dict[str, Any]] | None = None,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        results = [
            self.run_scenario(scenario, dry_run=dry_run)
            for scenario in (scenarios or SCENARIOS)
        ]
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "scenario_count": len(results),
            "metrics": self._metrics(results),
            "scenarios": [result.to_dict() for result in results],
        }

    def run_scenario(
        self,
        scenario: dict[str, Any],
        dry_run: bool = False,
    ) -> ScenarioResult:
        expected = list(scenario.get("expected_findings", []))
        mutation_status = self._run_mutation(
            str(scenario.get("mutate") or ""),
            dry_run=dry_run,
        )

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
        return ScenarioResult(
            scenario_id=int(scenario["id"]),
            name=str(scenario["name"]),
            expected_findings=expected,
            actual_findings=sorted(actual_set),
            true_positive=len(actual_set & expected_set),
            false_positive=len(actual_set - expected_set),
            false_negative=len(expected_set - actual_set),
            mutation_status=mutation_status,
        )

    def _run_mutation(self, mutation: str, dry_run: bool = False) -> str:
        if not mutation:
            return "not_applicable"
        if dry_run:
            return "dry_run"

        script = MUTATION_DIR / f"{mutation}.py"
        if not script.exists():
            return f"missing_script:{script}"

        completed = subprocess.run([sys.executable, str(script)], cwd=self.root, check=False)
        return "applied" if completed.returncode == 0 else f"failed:{completed.returncode}"

    def _restore_originals(self) -> None:
        script = MUTATION_DIR / "restore_originals.py"
        if script.exists():
            subprocess.run([sys.executable, str(script)], cwd=self.root, check=False)

    def _run_stage4_and_read_findings(self) -> list[str]:
        stage4 = self.root / "scripts" / "run_stage4.py"
        output = self.root / "output" / "stage4_findings.json"
        if not stage4.exists():
            raise FileNotFoundError(f"Stage 4 script not found: {stage4}")

        completed = subprocess.run([sys.executable, str(stage4)], cwd=self.root, check=False)
        if completed.returncode != 0:
            raise RuntimeError(f"Stage 4 failed with exit code {completed.returncode}")
        if not output.exists():
            raise FileNotFoundError(f"Stage 4 output not found: {output}")

        data = json.loads(output.read_text(encoding="utf-8"))
        findings = data.get("findings", [])
        if not isinstance(findings, list):
            raise ValueError("Stage 4 output must contain a findings list.")

        return sorted(
            {
                str(finding.get("finding_id"))
                for finding in findings
                if isinstance(finding, dict) and finding.get("finding_id")
            }
        )

    def _metrics(self, results: list[ScenarioResult]) -> dict[str, float]:
        true_positive = sum(result.true_positive for result in results)
        false_positive = sum(result.false_positive for result in results)
        false_negative = sum(result.false_negative for result in results)

        return {
            "precision": round(_safe_divide(true_positive, true_positive + false_positive), 4),
            "recall": round(_safe_divide(true_positive, true_positive + false_negative), 4),
            "false_positive_count": false_positive,
            "false_negative_count": false_negative,
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Stage 4 mutation evaluation scenarios.")
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "output" / "evaluation_report.json",
        help="Evaluation report JSON output path.",
    )
    parser.add_argument("--dry-run", action="store_true", help="Validate scenario wiring only.")
    args = parser.parse_args(argv)

    report = EvaluationScenarioRunner().run_all(dry_run=args.dry_run)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        "Generated evaluation report: "
        f"precision={report['metrics']['precision']}, "
        f"recall={report['metrics']['recall']} -> {args.output}"
    )
    return 0


def _safe_divide(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return numerator / denominator


if __name__ == "__main__":
    raise SystemExit(main())
