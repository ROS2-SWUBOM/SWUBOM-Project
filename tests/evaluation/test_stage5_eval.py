"""
tests/evaluation/test_stage5_eval.py

Stage 5 평가 러너(eval_stage5_runner)와 채점 로직 자체의 단위 테스트 — 세연 담당.
"채점기를 채점"한다. 특히:
  * S1~S8 시나리오 fixture 가 모두 통과하는지 (회귀 감시)
  * None(분석불가) != 0.0(안전) 을 러너가 구분하는지
  * verified_not_reachable != graph_evidence_missing 를 구분하는지
  * PACKAGE_NOT_IN_GRAPH / NO_CRITICAL_INTERFACE_CONFIGURED 도 다루는지
  * status 가 틀리면 case 가 fail 로 잡히는지 (채점기가 관대하지 않은지)
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tests.evaluation.eval_stage5_runner import (  # noqa: E402
    DEFAULT_CONFIG,
    DEFAULT_SCENARIOS,
    Stage5EvaluationRunner,
    status_class,
)
from ros2_sbom.impact.input_contract import load_yaml  # noqa: E402


@pytest.fixture(scope="module")
def config() -> dict:
    return load_yaml(DEFAULT_CONFIG)


@pytest.fixture(scope="module")
def runner(config) -> Stage5EvaluationRunner:
    return Stage5EvaluationRunner(config)


# ---------------------------------------------------------------------------
# 시나리오 fixture 회귀 — 8종 전부 통과해야 함
# ---------------------------------------------------------------------------

def test_all_scenarios_present(runner):
    scenarios = runner.load_scenarios(DEFAULT_SCENARIOS)
    ids = {s["scenario_id"] for s in scenarios}
    # S1~S8 합성 시나리오는 항상 존재. S9(D2 실측)는 build_d2_dataset 로 생성되는
    # 선택 산출물이므로 있으면 함께 채점한다.
    assert {f"S{i}" for i in range(1, 9)} <= ids


def test_ground_truth_is_construction_consistent():
    """GT 가 구현이 아니라 '설계 규칙'과 일관되는지(순환 검증 완화). 구현 실행 안 함."""
    from experiments.stage5.verify_ground_truth import verify_all

    issues = verify_all()
    assert not issues, "GT construction-check 불일치:\n" + "\n".join(issues)


def test_all_scenarios_pass(runner):
    scenarios = runner.load_scenarios(DEFAULT_SCENARIOS)
    report = runner.run_all(scenarios)
    failed = [s["scenario_id"] for s in report["scenarios"] if not s["passed"]]
    assert not failed, f"실패 시나리오: {failed}"


def test_headline_metrics_are_perfect_on_golden_set(runner):
    scenarios = runner.load_scenarios(DEFAULT_SCENARIOS)
    m = runner.run_all(scenarios)["metrics"]
    assert m["path_reachability_precision"] == 1.0
    assert m["path_reachability_recall"] == 1.0
    assert m["critical_interface_recall"] == 1.0
    assert m["none_vs_zero_discrimination"] == 1.0
    # ranking: S1(rank1) 이 S3(rank2)보다 높은 score 여야 concordant
    assert m["impact_ranking_accuracy"] == 1.0


# ---------------------------------------------------------------------------
# status_class 매핑 — "없는 것" vs "못 찾은 것" 축 분리
# ---------------------------------------------------------------------------

def test_status_class_separates_verified_from_missing():
    assert status_class("verified_not_reachable") == "not_reachable"
    assert status_class("graph_evidence_missing") == "unknown"
    assert status_class("package_not_in_graph") == "unknown"
    assert status_class("critical_interface_reachable") == "reachable"


# ---------------------------------------------------------------------------
# None != 0.0 : 러너가 score 유무를 구분해 채점하는지
# ---------------------------------------------------------------------------

def _run_single(runner, scenario):
    return runner.run_scenario(scenario)["_cases"][0]


def test_runner_flags_none_when_zero_expected(runner):
    """impl 이 score=None 을 주는데 GT 가 0.0(safe)을 기대하면 fail 나야 한다."""
    scenario = {
        "scenario_id": "T1",
        "stage2": {"packages": [{"name": "u", "runtime_surface": {"executables": ["h"]}}]},
        "findings": [{"report_id": "t1", "finding_id": "x", "package_name": "u",
                      "severity": "high", "confidence": 0.9}],
        "ground_truth": [{
            "report_id": "t1",
            "expected_status": "verified_not_reachable",  # 틀린 기대
            "expected_critical_interface": None,
            "score_is_none": False,
            "expected_score": 0.0,
        }],
    }
    case = _run_single(runner, scenario)
    # 실제로는 graph_evidence_missing + None 이므로 채점기가 fail 로 잡아야 함
    assert case.actual_status == "graph_evidence_missing"
    assert case.checks["status_exact"] is False
    assert case.checks["score_none_correct"] is False
    assert case.passed is False


def test_runner_accepts_correct_none_expectation(runner):
    scenario = {
        "scenario_id": "T2",
        "stage2": {"packages": [{"name": "u", "runtime_surface": {"executables": ["h"]}}]},
        "findings": [{"report_id": "t2", "finding_id": "x", "package_name": "u",
                      "severity": "high", "confidence": 0.9}],
        "ground_truth": [{
            "report_id": "t2",
            "expected_status": "graph_evidence_missing",
            "expected_critical_interface": None,
            "score_is_none": True,
        }],
    }
    case = _run_single(runner, scenario)
    assert case.checks["score_none_correct"] is True
    assert case.passed is True


# ---------------------------------------------------------------------------
# 남은 두 ImpactStatus (시나리오에 없는 것) 도 러너가 정확히 채점
# ---------------------------------------------------------------------------

def test_package_not_in_graph(runner):
    scenario = {
        "scenario_id": "T3",
        "stage2": {"packages": [{"name": "known", "runtime_surface": {"executables": ["h"]}}]},
        "findings": [{"report_id": "t3", "finding_id": "x", "package_name": "ghost_pkg",
                      "severity": "high", "confidence": 0.9}],
        "ground_truth": [{
            "report_id": "t3",
            "expected_status": "package_not_in_graph",
            "expected_critical_interface": None,
            "score_is_none": True,
        }],
    }
    case = _run_single(runner, scenario)
    assert case.actual_status == "package_not_in_graph"
    assert case.passed is True


def test_no_critical_interface_configured():
    """critical config 가 비면 어떤 finding 도 NO_CRITICAL_INTERFACE_CONFIGURED."""
    empty_runner = Stage5EvaluationRunner({"interfaces": []})
    scenario = {
        "scenario_id": "T4",
        "stage2": {"packages": [{"name": "p", "runtime_surface": {"executables": ["h"],
                                 "published_topics": ["/cmd_vel"]}}]},
        "findings": [{"report_id": "t4", "finding_id": "x", "package_name": "p",
                      "severity": "high", "confidence": 0.9}],
        "ground_truth": [{
            "report_id": "t4",
            "expected_status": "no_critical_interface_configured",
            "expected_critical_interface": None,
            "score_is_none": True,
        }],
    }
    case = empty_runner.run_scenario(scenario)["_cases"][0]
    assert case.actual_status == "no_critical_interface_configured"
    assert case.passed is True


# ---------------------------------------------------------------------------
# 채점기가 관대하지 않은지: 틀린 interface 는 fail
# ---------------------------------------------------------------------------

def test_wrong_expected_interface_fails(runner):
    scenario = {
        "scenario_id": "T5",
        "stage2": {"packages": [{"name": "base_output", "runtime_surface":
                   {"executables": ["base_output_node"], "published_topics": ["/cmd_vel"]}}]},
        "findings": [{"report_id": "t5", "finding_id": "x", "package_name": "base_output",
                      "severity": "high", "confidence": 0.9}],
        "ground_truth": [{
            "report_id": "t5",
            "expected_status": "critical_interface_reachable",
            "expected_critical_interface": "/brake",  # 실제는 /cmd_vel
            "score_is_none": False,
            "min_impact_score": 0.0,
        }],
    }
    case = _run_single(runner, scenario)
    assert case.checks["interface_exact"] is False
    assert case.passed is False
