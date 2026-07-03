"""
tests/evaluation/eval_stage5_runner.py

Stage 5 (VDGraph impact) 평가 러너 — 세연 담당.

Stage 4 용 eval_scenario_runner.py 와 분리한다. Stage 4 는 finding_id 집합의
precision/recall 을 채점하지만, Stage 5 는 "finding 이 critical interface 까지
도달하는 경로"를 채점한다. 따라서:

  * 평가 단위 = (report_id, expected_critical_interface) 쌍.
    finding_id 집합 비교 금지 (문서 #19).
  * 채점 입력 = ImpactResult.to_dict() (재희 구현이 만든 stage5_impact 계약).
    dict 를 직접 조립/파싱하지 않고 모델을 거친다.
  * ImpactStatus 로 "없는 것(verified_not_reachable)"과 "못 찾은 것
    (graph_evidence_missing)"을 다르게 채점한다.
  * impact_score 는 None(분석 불가)과 0.0(분석했고 위험 없음)을 구분해 채점.

각 시나리오는 experiments/stage5/scenarios/*.json 의 self-contained fixture:
  {
    "scenario_id", "name", "description", "mode",
    "stage2": {...}, "findings": [...], "runtime_graph": {...}|null,
    "ground_truth": [ { report_id, expected_status, ... } ]
  }

러너는 각 시나리오에 대해 analyze_static_impact 를 직접 호출해 ImpactReport 를
만들고(실제 Nav2 빌드/subprocess 불필요), ground_truth 와 대조한다.

CLI:
    python tests/evaluation/eval_stage5_runner.py \
        --scenarios experiments/stage5/scenarios \
        --critical-config config/critical_interfaces.yaml \
        --output output/stage5_evaluation_report.json
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ros2_sbom.impact.input_contract import load_yaml  # noqa: E402
from ros2_sbom.impact.static import analyze_static_impact  # noqa: E402
from ros2_sbom.models.impact import ImpactResult, ImpactStatus  # noqa: E402


DEFAULT_SCENARIOS = PROJECT_ROOT / "experiments" / "stage5" / "scenarios"
DEFAULT_CONFIG = PROJECT_ROOT / "config" / "critical_interfaces.yaml"

# ImpactStatus -> 도달성 3-class (문서 #13 package_classification 과 동일한 축)
REACHABLE = {ImpactStatus.CRITICAL_INTERFACE_REACHABLE.value}
NOT_REACHABLE = {ImpactStatus.VERIFIED_NOT_REACHABLE.value}
UNKNOWN = {
    ImpactStatus.GRAPH_EVIDENCE_MISSING.value,
    ImpactStatus.PACKAGE_NOT_IN_GRAPH.value,
    ImpactStatus.NO_CRITICAL_INTERFACE_CONFIGURED.value,
}


def status_class(status: str) -> str:
    if status in REACHABLE:
        return "reachable"
    if status in NOT_REACHABLE:
        return "not_reachable"
    return "unknown"


@dataclass
class CaseScore:
    """(report_id, expected_interface) 하나의 채점 결과."""
    scenario_id: str
    report_id: str
    expected_status: str
    actual_status: str
    impact_score: float | None = None
    expected_rank: int | None = None
    checks: dict[str, bool] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        # 필수 체크만 통과하면 case pass (optional 체크는 통계용)
        required = ("status_exact", "interface_exact", "score_none_correct", "score_bound_ok")
        return all(self.checks.get(name, True) for name in required)

    def to_dict(self) -> dict[str, Any]:
        return {
            "scenario_id": self.scenario_id,
            "report_id": self.report_id,
            "expected_status": self.expected_status,
            "actual_status": self.actual_status,
            "impact_score": self.impact_score,
            "expected_rank": self.expected_rank,
            "passed": self.passed,
            "checks": self.checks,
            "notes": self.notes,
        }


class Stage5EvaluationRunner:
    def __init__(self, critical_config: dict[str, Any]) -> None:
        self.critical_config = critical_config

    # -- 시나리오 로딩 ------------------------------------------------------
    def load_scenarios(self, scenarios_dir: Path) -> list[dict[str, Any]]:
        files = sorted(scenarios_dir.glob("*.json"))
        scenarios = []
        for path in files:
            data = json.loads(path.read_text(encoding="utf-8"))
            data["_file"] = path.name
            scenarios.append(data)
        return scenarios

    # -- 실행 --------------------------------------------------------------
    def run_all(self, scenarios: list[dict[str, Any]]) -> dict[str, Any]:
        scenario_reports = [self.run_scenario(s) for s in scenarios]
        cases = [c for r in scenario_reports for c in r["_cases"]]
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "scenario_count": len(scenario_reports),
            "case_count": len(cases),
            "metrics": self._aggregate_metrics(scenario_reports, cases),
            "scenarios": [self._public_scenario(r) for r in scenario_reports],
        }

    def build_report(self, scenario: dict[str, Any]):
        """시나리오 -> ImpactReport (재희 구현 실행). 채점과 분리되어 있어
        판별력 테스트가 이 리포트를 오염시킨 뒤 score_report 로 재채점할 수 있다."""
        mode = scenario.get("mode", "static")
        runtime_graph = scenario.get("runtime_graph") if mode in {"runtime", "hybrid"} else None
        critical_config = scenario.get("critical_config") or self.critical_config
        return analyze_static_impact(
            scenario.get("stage2", {}),
            scenario.get("findings", []),
            critical_config,
            runtime_graph=runtime_graph,
            top_k=int(scenario.get("top_k", 3)),
            max_depth=int(scenario.get("max_depth", 8)),
        )

    def score_report(self, scenario: dict[str, Any], report) -> list[CaseScore]:
        """(이미 만들어진) ImpactReport 를 시나리오 GT 로 채점한다."""
        by_report: dict[str, ImpactResult] = {}
        for results in report.packages.values():
            for result in results:
                by_report[result.report_id] = result
        return [
            self._score_case(scenario, gt, by_report.get(gt["report_id"]))
            for gt in scenario.get("ground_truth", [])
        ]

    def metrics_for_cases(self, cases: list[CaseScore]) -> dict[str, Any]:
        """CaseScore 목록만으로 헤드라인 지표 계산(edge/unmapped 는 0 스텁)."""
        stub = [{
            "total_findings": len(cases), "unmapped_findings": 0,
            "explicit_interface_edges": 0, "inferred_interface_edges": 0,
            "_cases": cases,
        }]
        return self._aggregate_metrics(stub, cases)

    def run_scenario(self, scenario: dict[str, Any]) -> dict[str, Any]:
        report = self.build_report(scenario)
        cases = self.score_report(scenario, report)
        coverage = report.coverage
        return {
            "scenario_id": scenario.get("scenario_id", scenario.get("_file", "?")),
            "name": scenario.get("name", ""),
            "mode": scenario.get("mode", "static"),
            "unmapped_findings": len(report.unmapped_findings),
            "total_findings": coverage.total_findings,
            "explicit_interface_edges": coverage.explicit_interface_edges,
            "inferred_interface_edges": coverage.inferred_interface_edges,
            "_cases": cases,
        }

    # -- 한 case 채점 ------------------------------------------------------
    def _score_case(
        self,
        scenario: dict[str, Any],
        gt: dict[str, Any],
        result: ImpactResult | None,
    ) -> CaseScore:
        scenario_id = str(scenario.get("scenario_id", "?"))
        report_id = str(gt["report_id"])
        expected_status = str(gt["expected_status"])

        if result is None:
            cs = CaseScore(scenario_id, report_id, expected_status, "missing_result")
            cs.checks["status_exact"] = False
            cs.checks["interface_exact"] = False
            cs.checks["score_none_correct"] = False
            cs.checks["score_bound_ok"] = False
            cs.notes.append("report_id 에 해당하는 ImpactResult 가 리포트에 없음 (unmapped 가능).")
            return cs

        actual_status = result.impact_status.value
        cs = CaseScore(
            scenario_id,
            report_id,
            expected_status,
            actual_status,
            impact_score=result.impact_score,
            expected_rank=gt.get("expected_rank"),
        )

        # 1) status 정확도 (verified_not_reachable != graph_evidence_missing)
        cs.checks["status_exact"] = actual_status == expected_status
        cs.checks["class_correct"] = status_class(actual_status) == status_class(expected_status)

        # 2) interface 정확도 (도달 기대 시 target_interface 일치)
        expected_iface = gt.get("expected_critical_interface")
        actual_iface = result.best_path.target_interface if result.best_path else None
        if expected_iface is None:
            cs.checks["interface_exact"] = actual_iface is None
        else:
            cs.checks["interface_exact"] = actual_iface == expected_iface
            expected_kind = gt.get("expected_interface_kind")
            if expected_kind is not None and result.best_path is not None:
                cs.checks["interface_kind_correct"] = result.best_path.interface_kind == expected_kind

        # 3) top-k recall (best + alternatives 중 하나라도 기대 interface 포함)
        if expected_iface is not None:
            targets = set()
            if result.best_path:
                targets.add(result.best_path.target_interface)
            targets.update(p.target_interface for p in result.alternative_paths)
            cs.checks["topk_hit"] = expected_iface in targets

        # 4) None(분석불가) vs 0.0/실수(분석됨) 구분
        expect_none = bool(gt.get("score_is_none", False))
        cs.checks["score_none_correct"] = (result.impact_score is None) == expect_none

        # 5) score 범위/정확값
        if expect_none:
            cs.checks["score_bound_ok"] = result.impact_score is None
        elif "expected_score" in gt and gt["expected_score"] is not None:
            cs.checks["score_bound_ok"] = (
                result.impact_score is not None
                and abs(result.impact_score - float(gt["expected_score"])) < 1e-6
            )
        elif gt.get("min_impact_score") is not None:
            cs.checks["score_bound_ok"] = (
                result.impact_score is not None
                and result.impact_score > float(gt["min_impact_score"])
            )
        else:
            cs.checks["score_bound_ok"] = True

        # 6) inferred_only (keyword 추론 경로 표시) — optional
        if gt.get("expected_inferred_only") is not None and result.best_path is not None:
            cs.checks["inferred_only_correct"] = (
                result.best_path.inferred_only == bool(gt["expected_inferred_only"])
            )

        # 7) alternative 중 inferred_only 경로 존재 (multi-path 시나리오) — optional
        if gt.get("expect_inferred_alternative") is not None:
            has_inferred_alt = any(p.inferred_only for p in result.alternative_paths)
            cs.checks["inferred_alternative_present"] = (
                has_inferred_alt == bool(gt["expect_inferred_alternative"])
            )

        # 8) best_path 에 특정 근거 edge 종류 존재 (remap/dependency 등) — optional
        kind = gt.get("expected_path_contains_kind")
        if kind is not None:
            edges = result.best_path.edges if result.best_path else []
            cs.checks["path_contains_kind"] = any(e.kind == kind for e in edges)

        return cs

    # -- 집계 --------------------------------------------------------------
    def _aggregate_metrics(
        self,
        scenario_reports: list[dict[str, Any]],
        cases: list[CaseScore],
    ) -> dict[str, Any]:
        total = len(cases)
        status_exact = sum(1 for c in cases if c.checks.get("status_exact"))
        class_correct = sum(1 for c in cases if c.checks.get("class_correct"))
        none_correct = sum(1 for c in cases if c.checks.get("score_none_correct"))

        # 도달성(reachable positive, interface-aware) precision/recall
        tp = fp = fn = 0
        for c in cases:
            exp_reachable = status_class(c.expected_status) == "reachable"
            act_reachable = status_class(c.actual_status) == "reachable"
            iface_ok = c.checks.get("interface_exact", False)
            hit = act_reachable and iface_ok
            if exp_reachable and hit:
                tp += 1
            elif act_reachable and not (exp_reachable and iface_ok):
                fp += 1
            if exp_reachable and not hit:
                fn += 1

        # critical interface recall / top-k recall (기대 도달 case 대상)
        reach_cases = [c for c in cases if status_class(c.expected_status) == "reachable"]
        iface_recall = _safe_div(
            sum(1 for c in reach_cases if c.checks.get("interface_exact")), len(reach_cases)
        )
        topk_recall = _safe_div(
            sum(1 for c in reach_cases if c.checks.get("topk_hit", False)), len(reach_cases)
        )

        # unmapped rate / edge ratio (시나리오 리포트 합)
        total_findings = sum(r["total_findings"] for r in scenario_reports)
        unmapped = sum(r["unmapped_findings"] for r in scenario_reports)
        explicit_edges = sum(r["explicit_interface_edges"] for r in scenario_reports)
        inferred_edges = sum(r["inferred_interface_edges"] for r in scenario_reports)

        return {
            "path_reachability_precision": round(_safe_div(tp, tp + fp), 4),
            "path_reachability_recall": round(_safe_div(tp, tp + fn), 4),
            "critical_interface_recall": round(iface_recall, 4),
            "topk_path_recall": round(topk_recall, 4),
            "status_exact_accuracy": round(_safe_div(status_exact, total), 4),
            "status_class_accuracy": round(_safe_div(class_correct, total), 4),
            "none_vs_zero_discrimination": round(_safe_div(none_correct, total), 4),
            "impact_ranking_accuracy": _ranking_accuracy(scenario_reports, cases),
            "unmapped_finding_rate": round(_safe_div(unmapped, total_findings), 4),
            "explicit_edge_ratio": round(
                _safe_div(explicit_edges, explicit_edges + inferred_edges), 4
            ),
            "inferred_edge_ratio": round(
                _safe_div(inferred_edges, explicit_edges + inferred_edges), 4
            ),
            "scenarios_passed": sum(
                1 for r in scenario_reports if all(c.passed for c in r["_cases"])
            ),
            "cases_passed": sum(1 for c in cases if c.passed),
            "case_count": total,
        }

    def _public_scenario(self, report: dict[str, Any]) -> dict[str, Any]:
        return {
            "scenario_id": report["scenario_id"],
            "name": report["name"],
            "mode": report["mode"],
            "passed": all(c.passed for c in report["_cases"]),
            "unmapped_findings": report["unmapped_findings"],
            "cases": [c.to_dict() for c in report["_cases"]],
        }


def _ranking_accuracy(scenario_reports: list[dict[str, Any]], cases: list[CaseScore]) -> float | None:
    """
    expected_rank 가 부여된 case 들의 실제 impact_score 정렬이 기대 순서와
    얼마나 일치하는지(pairwise concordance). rank=1 이 가장 위험(높은 score).
    rank+score 를 모두 가진 case 가 2개 미만이면 None(측정 불가).
    """
    ranked = [
        (c.expected_rank, c.impact_score)
        for c in cases
        if c.expected_rank is not None and c.impact_score is not None
    ]
    if len(ranked) < 2:
        return None
    concordant = total = 0
    for i in range(len(ranked)):
        for j in range(i + 1, len(ranked)):
            ri, si = ranked[i]
            rj, sj = ranked[j]
            if ri == rj:
                continue
            total += 1
            higher_rank_first = si > sj if ri < rj else sj > si
            if higher_rank_first:
                concordant += 1
    return round(_safe_div(concordant, total), 4) if total else None


def _safe_div(num: float, den: float) -> float:
    return num / den if den else 0.0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Stage 5 impact-path evaluation scenarios.")
    parser.add_argument("--scenarios", type=Path, default=DEFAULT_SCENARIOS)
    parser.add_argument("--critical-config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--output", type=Path, default=PROJECT_ROOT / "output" / "stage5_evaluation_report.json")
    args = parser.parse_args(argv)

    critical_config = load_yaml(args.critical_config)
    runner = Stage5EvaluationRunner(critical_config)
    scenarios = runner.load_scenarios(args.scenarios)
    if not scenarios:
        print(f"[ERROR] 시나리오가 없습니다: {args.scenarios}")
        return 1

    report = runner.run_all(scenarios)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    m = report["metrics"]
    print(f"Stage 5 평가 완료 -> {args.output}")
    print(f"  시나리오 통과: {m['scenarios_passed']}/{report['scenario_count']}")
    print(f"  case 통과: {m['cases_passed']}/{m['case_count']}")
    print(f"  path reachability P/R: {m['path_reachability_precision']}/{m['path_reachability_recall']}")
    print(f"  critical interface recall: {m['critical_interface_recall']}")
    print(f"  None vs 0.0 판별 정확도: {m['none_vs_zero_discrimination']}")
    print(f"  explicit/inferred edge ratio: {m['explicit_edge_ratio']}/{m['inferred_edge_ratio']}")
    failed = [s["scenario_id"] for s in report["scenarios"] if not s["passed"]]
    if failed:
        print(f"  [실패 시나리오] {', '.join(failed)}")
    return 0 if not failed else 2


if __name__ == "__main__":
    raise SystemExit(main())
