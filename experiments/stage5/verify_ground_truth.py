#!/usr/bin/env python3
"""
experiments/stage5/verify_ground_truth.py

Ground Truth construction-check — 세연 담당(순환 검증 완화).

문제:
    시나리오 GT 를 재희 구현(analyze_static_impact)을 보고 손으로 적었다.
    그래서 eval 이 1.0 이라도 "구현과 내 라벨이 일치"할 뿐, 라벨 자체가 규칙에
    맞는지는 별개다. 라벨을 손으로 옮기다 실수했을 수 있다(1인 GT 의 약점).

접근(비순환):
    analyze_static_impact 를 **실행하지 않고**, 시나리오 데이터 + 문서 규칙
    (ImpactStatus 정의, TOPIC_KEYWORDS, config)에서 각 GT 의 기대값이 구조적으로
    도출 가능한지 검증한다. 구현 출력이 아니라 "설계 규칙"과 대조하므로 순환이 아니다.
    불일치가 나오면 그건 GT 손라벨 실수(또는 시나리오 오작성) 후보다.

사용법:
    python experiments/stage5/verify_ground_truth.py
    # 종료코드 0 = 모든 GT 가 규칙과 일관 / 2 = 불일치 존재
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ros2_sbom.impact.input_contract import load_yaml  # noqa: E402
from ros2_sbom.impact.vd_graph import TOPIC_KEYWORDS  # noqa: E402
from ros2_sbom.models.impact import ImpactStatus  # noqa: E402

SCENARIOS = PROJECT_ROOT / "experiments" / "stage5" / "scenarios"
DEFAULT_CONFIG = PROJECT_ROOT / "config" / "critical_interfaces.yaml"

UNKNOWN_STATES = {
    ImpactStatus.GRAPH_EVIDENCE_MISSING.value,
    ImpactStatus.PACKAGE_NOT_IN_GRAPH.value,
    ImpactStatus.NO_CRITICAL_INTERFACE_CONFIGURED.value,
}
_EXPLICIT_KEYS = (
    "published_topics", "topics", "publishers", "subscriptions",
    "services", "service_clients", "actions", "action_servers", "action_clients",
)


def _base(name: str) -> str:
    return str(name).rstrip("/").rsplit("/", 1)[-1]


def _config_names(cfg: dict) -> set[str]:
    return {i.get("name") for i in cfg.get("interfaces", []) if i.get("name")}


def _pkg_of(scenario: dict, name: str) -> dict | None:
    for p in scenario.get("stage2", {}).get("packages", []):
        if p.get("name") == name:
            return p
    return None


def _runtime_active(scenario: dict) -> bool:
    return scenario.get("mode") in {"hybrid", "runtime"} and scenario.get("runtime_graph")


def _explicit_here(scenario: dict, pkg_name: str, target: str) -> bool:
    """이 패키지가 target(또는 base 일치)을 명시적으로 제공하는가."""
    pkg = _pkg_of(scenario, pkg_name)
    if pkg:
        rs = pkg.get("runtime_surface", {})
        for key in _EXPLICIT_KEYS:
            for v in rs.get(key, []) or []:
                if v == target or _base(v) == _base(target):
                    return True
    if _runtime_active(scenario):
        for n in scenario["runtime_graph"].get("nodes", []):
            if n.get("package") != pkg_name:
                continue
            for key in ("publishers", "subscribers", "services",
                        "service_clients", "action_servers", "action_clients"):
                for v in n.get(key, []) or []:
                    if v == target or _base(v) == _base(target):
                        return True
    return False


def _keyword_here(scenario: dict, pkg_name: str, target: str) -> bool:
    pkg = _pkg_of(scenario, pkg_name)
    if not pkg:
        return False
    text = " ".join(
        [str(pkg.get("name", ""))]
        + [str(x) for x in pkg.get("runtime_surface", {}).get("executables", [])]
    ).lower()
    return any(kw in text for kw in TOPIC_KEYWORDS.get(target, ()))


def _any_interface_evidence(scenario: dict, cfg: dict) -> bool:
    names = _config_names(cfg)
    for p in scenario.get("stage2", {}).get("packages", []):
        for name in names:
            if _explicit_here(scenario, p.get("name"), name) or _keyword_here(scenario, p.get("name"), name):
                return True
    return False


def verify_scenario(scenario: dict, default_cfg: dict) -> list[str]:
    cfg = scenario.get("critical_config") or default_cfg
    names = _config_names(cfg)
    stage2_names = {p.get("name") for p in scenario.get("stage2", {}).get("packages", [])}
    findings = {f.get("report_id"): f for f in scenario.get("findings", [])}
    issues: list[str] = []

    def flag(rid, msg):
        issues.append(f"[{scenario.get('scenario_id')}:{rid}] {msg}")

    for gt in scenario.get("ground_truth", []):
        rid = gt.get("report_id")
        status = gt.get("expected_status")
        iface = gt.get("expected_critical_interface")
        none_expected = bool(gt.get("score_is_none", False))
        finding = findings.get(rid, {})

        # R1: 유효 status
        if status not in {s.value for s in ImpactStatus}:
            flag(rid, f"유효하지 않은 status '{status}'")
            continue

        # R2: score_is_none <=> unknown 계열
        if none_expected != (status in UNKNOWN_STATES):
            flag(rid, f"score_is_none={none_expected} 인데 status='{status}' (unknown 계열과 불일치)")

        # R8/R9: 구조적으로 결정되는 status
        if status == ImpactStatus.PACKAGE_NOT_IN_GRAPH.value:
            if finding.get("package_name") in stage2_names:
                flag(rid, "package_not_in_graph 인데 package 가 stage2 에 존재함")
        elif status == ImpactStatus.NO_CRITICAL_INTERFACE_CONFIGURED.value:
            if names:
                flag(rid, "no_critical_interface_configured 인데 config 에 interface 가 있음")
        elif status == ImpactStatus.GRAPH_EVIDENCE_MISSING.value:
            # R7: 그래프에 interface 근거가 전혀 없어야
            if _any_interface_evidence(scenario, cfg):
                flag(rid, "graph_evidence_missing 인데 시나리오에 interface 근거가 존재함")
        elif status == ImpactStatus.VERIFIED_NOT_REACHABLE.value:
            # R3: interface null, score 0.0
            if iface is not None:
                flag(rid, "verified_not_reachable 인데 expected_critical_interface 가 있음")
            if gt.get("expected_score", 0.0) != 0.0:
                flag(rid, "verified_not_reachable 인데 expected_score 가 0.0 이 아님")
            # R6: 다른 곳에라도 interface 근거가 있어야(없으면 graph_evidence_missing 이어야)
            if not _any_interface_evidence(scenario, cfg):
                flag(rid, "verified_not_reachable 인데 그래프에 interface 근거가 전무 → graph_evidence_missing 이어야")
        elif status == ImpactStatus.CRITICAL_INTERFACE_REACHABLE.value:
            # R4: interface 는 config 에 존재하는 이름
            if iface is None:
                flag(rid, "reachable 인데 expected_critical_interface 가 null")
            elif iface not in names:
                flag(rid, f"reachable target '{iface}' 가 critical config 에 없음(오타?)")
            # R5: inferred_only 라벨이 keyword/explicit 근거와 일관되는가(패키지 로컬로 도출 가능할 때만)
            io = gt.get("expected_inferred_only")
            if io is not None and iface is not None:
                pkg = finding.get("package_name")
                exp = _explicit_here(scenario, pkg, iface)
                kw = _keyword_here(scenario, pkg, iface)
                if exp or kw:  # 로컬로 판정 가능한 경우만 체크(cross-package 는 skip)
                    derived_inferred = (not exp) and kw
                    if bool(io) != derived_inferred:
                        flag(rid, f"expected_inferred_only={io} 인데 근거상 {derived_inferred} "
                                  f"(explicit={exp}, keyword={kw})")
    return issues


def verify_all(scenarios_dir: Path = SCENARIOS, config_path: Path = DEFAULT_CONFIG) -> list[str]:
    default_cfg = load_yaml(config_path)
    issues: list[str] = []
    for path in sorted(scenarios_dir.glob("*.json")):
        scenario = json.loads(path.read_text(encoding="utf-8"))
        issues += verify_scenario(scenario, default_cfg)
    return issues


def main() -> int:
    issues = verify_all()
    if not issues:
        print("construction-check 통과: 모든 GT 가 규칙과 일관됨(구현 실행 없이 검증).")
        return 0
    print(f"construction-check 불일치 {len(issues)}건 — GT 손라벨 검토 필요:")
    for msg in issues:
        print(f"  ✗ {msg}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
