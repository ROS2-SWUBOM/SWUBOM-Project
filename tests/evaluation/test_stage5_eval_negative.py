"""
tests/evaluation/test_stage5_eval_negative.py

Stage 5 평가기의 "판별력(discriminative power)" 테스트 — 세연 담당.

문제의식:
    골든셋(S1~S9)이 전부 1.0 으로 통과한다는 것만으로는 "이 평가가 오류를
    잡아낸다"는 증명이 안 된다. 항상 통과하는 벤치마크는 좋은 구현과 나쁜 구현을
    구분하지 못한다.

접근:
    골든셋에 '일부러 실패하는 시나리오'를 넣어 9/9 불변식을 깨지 않는다. 대신
    올바른 ImpactReport 를 만든 뒤 **일부러 오염**(status flip / interface 변경 /
    score None↔숫자)시켜 재채점하면, 채점기가 그 오류를 잡아 case 를 fail 시키고
    헤드라인 지표가 떨어지는지 검증한다. 즉 "구현이 틀렸다면 우리 지표가 잡아낸다"를
    증명한다.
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
)
from ros2_sbom.impact.input_contract import load_yaml  # noqa: E402
from ros2_sbom.models.impact import ImpactStatus  # noqa: E402


@pytest.fixture(scope="module")
def runner() -> Stage5EvaluationRunner:
    return Stage5EvaluationRunner(load_yaml(DEFAULT_CONFIG))


@pytest.fixture(scope="module")
def scenarios(runner) -> dict:
    return {s["scenario_id"]: s for s in runner.load_scenarios(DEFAULT_SCENARIOS)}


def _find(report, report_id):
    for results in report.packages.values():
        for result in results:
            if result.report_id == report_id:
                return result
    raise AssertionError(f"result 없음: {report_id}")


# ---------------------------------------------------------------------------
# 0) sanity — 오염 전 올바른 리포트는 통과해야(판별력 테스트의 대조군)
# ---------------------------------------------------------------------------

def test_clean_report_passes(runner, scenarios):
    s = scenarios["S1"]
    cases = runner.score_report(s, runner.build_report(s))
    assert all(c.passed for c in cases)


# ---------------------------------------------------------------------------
# 1) status 오염 감지 — reachable 을 not_reachable 로 뒤집으면 fail
# ---------------------------------------------------------------------------

def test_flipped_status_is_caught(runner, scenarios):
    s = scenarios["S1"]
    report = runner.build_report(s)
    _find(report, "s1_direct").impact_status = ImpactStatus.VERIFIED_NOT_REACHABLE

    case = runner.score_report(s, report)[0]
    assert case.checks["status_exact"] is False
    assert case.passed is False


# ---------------------------------------------------------------------------
# 2) interface 오염 감지 — 도달은 맞지만 다른 topic 을 가리키면 fail
# ---------------------------------------------------------------------------

def test_wrong_interface_is_caught(runner, scenarios):
    s = scenarios["S1"]
    report = runner.build_report(s)
    _find(report, "s1_direct").best_path.target_interface = "/brake"

    case = runner.score_report(s, report)[0]
    assert case.checks["interface_exact"] is False
    assert case.passed is False


# ---------------------------------------------------------------------------
# 3) None vs 0.0 오염 감지 — 양방향
# ---------------------------------------------------------------------------

def test_none_where_number_expected_is_caught(runner, scenarios):
    """분석됐어야(숫자) 하는데 None(분석불가)로 오염 -> 잡아야 함."""
    s = scenarios["S1"]
    report = runner.build_report(s)
    _find(report, "s1_direct").impact_score = None

    case = runner.score_report(s, report)[0]
    assert case.checks["score_none_correct"] is False
    assert case.passed is False


def test_number_where_none_expected_is_caught(runner, scenarios):
    """분석불가(None)여야 하는데 숫자로 오염 -> 잡아야 함(S6 graph_evidence_missing)."""
    s = scenarios["S6"]
    report = runner.build_report(s)
    res = _find(report, "s6_unknown")
    res.impact_score = 0.5
    res.impact_status = ImpactStatus.CRITICAL_INTERFACE_REACHABLE

    case = runner.score_report(s, report)[0]
    assert case.checks["score_none_correct"] is False
    assert case.passed is False


# ---------------------------------------------------------------------------
# 4) 헤드라인 지표 판별력 — 전체 세트를 오염시키면 지표가 떨어져야
# ---------------------------------------------------------------------------

def test_metrics_degrade_under_corruption(runner, scenarios):
    clean_cases, corrupt_cases = [], []

    for s in scenarios.values():
        report = runner.build_report(s)
        clean_cases += runner.score_report(s, report)

        # 오염: 도달(reachable) 결과의 status/score 를 전부 뒤집는다
        for results in report.packages.values():
            for res in results:
                if res.impact_status == ImpactStatus.CRITICAL_INTERFACE_REACHABLE:
                    res.impact_status = ImpactStatus.VERIFIED_NOT_REACHABLE
                    res.impact_score = 0.0
        corrupt_cases += runner.score_report(s, report)

    clean = runner.metrics_for_cases(clean_cases)
    corrupt = runner.metrics_for_cases(corrupt_cases)

    # 대조군: 깨끗한 세트는 만점
    assert clean["path_reachability_recall"] == 1.0
    assert clean["status_exact_accuracy"] == 1.0

    # 판별력: 오염되면 반드시 떨어진다
    assert corrupt["path_reachability_recall"] < 1.0
    assert corrupt["status_exact_accuracy"] < 1.0
    assert corrupt["path_reachability_recall"] < clean["path_reachability_recall"]
