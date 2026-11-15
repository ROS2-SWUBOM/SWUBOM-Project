#!/usr/bin/env python3
"""Week 6 세연 역할 S4 — CRG 구조적 도달성과 실제 런타임 관측 교차 검토.

6주차 세연 항목: "CRG 도달성 결과와 실제 런타임 관측 결과 교차 검토".

두 축을 독립적으로 읽고 대조한다.

  축 1 구조적 도달성  : Stage 5 결과의 `impact_status`
                       (experiments/week5/validation/euna/E*/run_*/stage5_result.json)
  축 2 실제 제어 변화 : 세연이 원시 표본에서 재계산한 양의 /cmd_vel p95
                       (experiments/week6/seyeon/runtime_stats/runtime_stats.json)

교차 결과는 네 가지 조합으로 분류한다.

  REACHABLE  + CHANGED    구조적 도달이 실제 제어 변화로 나타난 경우      (기대: E3)
  REACHABLE  + UNCHANGED  도달하지만 제어 변화는 관측되지 않은 경우      (기대: E2) ← 핵심 한계 사례
  NOT_REACH. + UNCHANGED  비도달이고 제어 변화도 없는 경우               (기대: E5)
  NOT_REACH. + CHANGED    비도달인데 제어 변화가 관측된 경우             (있으면 모델 오류 신호)

사용
  python3 tools_week6/crosscheck_crg_runtime.py \
      --stats experiments/week6/seyeon/runtime_stats/runtime_stats.json \
      --crg-root experiments/week5/validation/euna \
      --out-dir experiments/week6/seyeon/crg_crosscheck
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

KST = timezone(timedelta(hours=9))

BASELINE_SCENARIO = "E1"
CHANGED_THRESHOLD = 0.05   # 5주차 사전 고정값
UNCHANGED_TOLERANCE = 0.02

# Stage 5 impact_status -> 구조적 도달성 축 라벨
STATUS_TO_AXIS = {
    "critical_interface_reachable": "REACHABLE",
    "verified_not_reachable": "VERIFIED_NOT_REACHABLE",
    "graph_evidence_missing": "GRAPH_EVIDENCE_MISSING",
    "no_critical_interface": "NO_CRITICAL_INTERFACE",
}

QUADRANT_EXPECTATION = {
    "E1": ("NO_FINDING", "UNCHANGED"),
    "E2": ("REACHABLE", "UNCHANGED"),
    "E3": ("REACHABLE", "CHANGED"),
    "E4": ("NO_FINDING", "UNCHANGED"),
    "E5": ("VERIFIED_NOT_REACHABLE", "UNCHANGED"),
}


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def classify_control_effect(speed: float | None, baseline: float | None) -> tuple[str, float | None]:
    if speed is None or baseline is None:
        return "UNKNOWN", None
    delta = round(speed - baseline, 6)
    if abs(delta) <= UNCHANGED_TOLERANCE:
        return "UNCHANGED", delta
    if abs(delta) >= CHANGED_THRESHOLD:
        return "CHANGED", delta
    return "INCONCLUSIVE", delta


def load_crg_findings(crg_root: Path) -> dict[tuple[str, str], list[dict]]:
    """run별 Stage 5 finding 목록을 반환."""
    collected: dict[tuple[str, str], list[dict]] = {}
    for result_path in sorted(crg_root.glob("E*/run_*/stage5_result.json")):
        scenario = result_path.parts[-3]
        run = result_path.parts[-2]
        data = json.loads(result_path.read_text(encoding="utf-8"))
        findings: list[dict] = []
        for package_name, items in (data.get("packages") or {}).items():
            for item in items:
                best_path = item.get("best_path") or {}
                findings.append(
                    {
                        "package_name": package_name,
                        "report_id": item.get("report_id"),
                        "finding_id": item.get("finding_id"),
                        "severity": item.get("severity"),
                        "impact_status": item.get("impact_status"),
                        "impact_score": item.get("impact_score"),
                        "risk_band": item.get("risk_band"),
                        "target_interface": best_path.get("target_interface"),
                        "path_nodes": best_path.get("nodes") or [],
                        "path_edge_kinds": [
                            edge.get("kind") for edge in (best_path.get("edges") or [])
                        ],
                    }
                )
        collected[(scenario, run)] = {
            "result_path": str(result_path),
            "result_sha256": sha256_of(result_path),
            "coverage": data.get("coverage") or {},
            "analysis_mode": data.get("analysis_mode"),
            "findings": findings,
        }
    return collected


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--stats",
        default="experiments/week6/seyeon/runtime_stats/runtime_stats.json",
        type=Path,
    )
    parser.add_argument("--crg-root", default="experiments/week5/validation/euna", type=Path)
    parser.add_argument("--out-dir", default="experiments/week6/seyeon/crg_crosscheck", type=Path)
    parser.add_argument(
        "--authoritative-csv",
        default="experiments/week6/euna/crg_findings_18.csv",
        type=Path,
        help=(
            "최종 CRG 버전의 finding별 impact_status CSV. 있으면 이 값을 기준으로 삼고 "
            "커밋된 과거 결과는 비교용으로 함께 기록한다."
        ),
    )
    args = parser.parse_args()

    # 최종 CRG 버전(crg-v2-week5) 판정을 읽는다.
    authoritative: dict[tuple[str, str, str], dict[str, str]] = {}
    authoritative_version = None
    if args.authoritative_csv.exists():
        with args.authoritative_csv.open(encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                key = (row["experiment"], row["run"], row["finding_id"])
                authoritative[key] = row
                authoritative_version = row.get("crg_version") or authoritative_version

    out_dir: Path = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    detail = json.loads(args.stats.read_text(encoding="utf-8"))
    runtime_runs = {(r["scenario"], r["run"]): r for r in detail["run_level"]}

    e1_by_run = {
        run: r["cmd_vel_positive_p95"]
        for (scenario, run), r in runtime_runs.items()
        if scenario == BASELINE_SCENARIO
    }
    e1_values = [v for v in e1_by_run.values() if v is not None]
    e1_mean = sum(e1_values) / len(e1_values) if e1_values else None

    crg = load_crg_findings(args.crg_root)

    run_rows: list[dict[str, object]] = []
    finding_rows: list[dict[str, object]] = []

    for (scenario, run), runtime in sorted(runtime_runs.items()):
        baseline = e1_by_run.get(run) if e1_by_run.get(run) is not None else e1_mean
        effect, delta = classify_control_effect(runtime["cmd_vel_positive_p95"], baseline)

        entry = crg.get((scenario, run))
        if entry is None:
            # E1·E4는 Stage 4 finding이 0건이므로 CRG 평가 대상이 아니다.
            reachability = "NO_FINDING"
            statuses: list[str] = []
            finding_count = 0
            crg_path = ""
            crg_sha = ""
        else:
            committed_statuses = [f["impact_status"] for f in entry["findings"]]
            # 최종 CRG 버전 판정이 있으면 그것을 기준으로 삼는다.
            statuses = []
            for f in entry["findings"]:
                key = (scenario, run, str(f["finding_id"]))
                final = authoritative.get(key)
                f["committed_impact_status"] = f["impact_status"]
                if final:
                    f["impact_status"] = final["impact_status"]
                    f["authoritative_crg_version"] = final.get("crg_version")
                statuses.append(f["impact_status"])
            finding_count = len(statuses)
            axes = {STATUS_TO_AXIS.get(s, s.upper()) for s in statuses}
            reachability = axes.pop() if len(axes) == 1 else "MIXED(" + ",".join(sorted(axes)) + ")"
            crg_path = entry["result_path"]
            crg_sha = entry["result_sha256"]

            for f in entry["findings"]:
                axis = STATUS_TO_AXIS.get(f["impact_status"], f["impact_status"].upper())
                finding_rows.append(
                    {
                        "scenario": scenario,
                        "run": run,
                        "package_name": f["package_name"],
                        "finding_id": f["finding_id"],
                        "severity": f["severity"],
                        "impact_status": f["impact_status"],
                        "committed_impact_status": f.get("committed_impact_status"),
                        "status_differs_from_committed": (
                            f["impact_status"] != f.get("committed_impact_status")
                        ),
                        "structural_reachability": axis,
                        "impact_score": f["impact_score"],
                        "risk_band": f["risk_band"],
                        "target_interface": f["target_interface"],
                        "path_depth": len(f["path_nodes"]),
                        "path": " -> ".join(f["path_nodes"]),
                        "path_edge_kinds": "|".join(
                            k for k in f["path_edge_kinds"] if k is not None
                        ),
                        "measured_control_effect": effect,
                        "cmd_vel_positive_p95": runtime["cmd_vel_positive_p95"],
                        "cmd_vel_nav_positive_p95": runtime["cmd_vel_nav_positive_p95"],
                        "delta_vs_baseline": delta,
                        "quadrant": f"{axis}+{effect}",
                    }
                )

        expected = QUADRANT_EXPECTATION.get(scenario)
        matches_expectation = (
            expected is not None
            and reachability == expected[0]
            and effect == expected[1]
        )

        run_rows.append(
            {
                "scenario": scenario,
                "run": run,
                "intervention": runtime["intervention"],
                "crg_finding_count": finding_count,
                "structural_reachability": reachability,
                "impact_statuses": "|".join(statuses),
                "cmd_vel_positive_p95": runtime["cmd_vel_positive_p95"],
                "cmd_vel_nav_positive_p95": runtime["cmd_vel_nav_positive_p95"],
                "baseline_p95": baseline,
                "delta_vs_baseline": delta,
                "measured_control_effect": effect,
                "quadrant": f"{reachability}+{effect}",
                "expected_quadrant": f"{expected[0]}+{expected[1]}" if expected else "",
                "matches_expectation": "yes" if matches_expectation else "no",
                "first_goal_time_s": runtime["first_goal_time_s"],
                "odom_path_length_m": runtime["odom_path_length_m"],
                "crg_result_path": crg_path,
                "crg_result_sha256": crg_sha,
            }
        )

    # ---------- CSV ----------
    run_csv = out_dir / "crg_runtime_crosscheck.csv"
    with run_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(run_rows[0].keys()))
        writer.writeheader()
        for row in run_rows:
            writer.writerow({k: ("" if v is None else v) for k, v in row.items()})

    finding_csv = out_dir / "crg_finding_crosscheck.csv"
    with finding_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(finding_rows[0].keys()))
        writer.writeheader()
        for row in finding_rows:
            writer.writerow({k: ("" if v is None else v) for k, v in row.items()})

    # ---------- 집계 ----------
    quadrant_counts: dict[str, int] = {}
    for row in finding_rows:
        key = str(row["quadrant"])
        quadrant_counts[key] = quadrant_counts.get(key, 0) + 1

    status_counts: dict[str, int] = {}
    for row in finding_rows:
        key = str(row["impact_status"])
        status_counts[key] = status_counts.get(key, 0) + 1

    mismatches = [r for r in run_rows if r["matches_expectation"] == "no"]

    report = {
        "generated_at": datetime.now(KST).isoformat(),
        "role": "세연",
        "week6_item": "S4 CRG 도달성 × 런타임 관측 교차 검토",
        "axis_1_structural": {
            "committed_source": str(args.crg_root),
            "committed_field": "stage5_result.json packages[*].impact_status",
            "authoritative_source": (
                str(args.authoritative_csv) if authoritative else None
            ),
            "authoritative_crg_version": authoritative_version,
            "note": (
                "최종 판정은 authoritative_source 기준이다. 커밋된 과거 결과는 "
                "committed_impact_status 열에 함께 남겼다."
            ),
        },
        "axis_2_runtime": {
            "source": str(args.stats),
            "metric": "양의 /cmd_vel linear.x p95 (원시 표본 재계산)",
            "changed_if_abs_delta_at_least": CHANGED_THRESHOLD,
            "unchanged_if_abs_delta_at_most": UNCHANGED_TOLERANCE,
            "baseline": "같은 run 번호의 E1, 없으면 E1 평균",
        },
        "totals": {
            "runs_examined": len(run_rows),
            "runs_with_crg_findings": sum(1 for r in run_rows if r["crg_finding_count"]),
            "findings_examined": len(finding_rows),
        },
        "impact_status_counts": status_counts,
        "quadrant_counts": quadrant_counts,
        "runs_not_matching_expectation": mismatches,
        "run_level": run_rows,
        "finding_level": finding_rows,
    }
    report_path = out_dir / "crg_runtime_crosscheck.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    # ---------- 콘솔 ----------
    print(f"run 단위     : {run_csv}")
    print(f"finding 단위 : {finding_csv}")
    print(f"상세         : {report_path}")
    print()
    header = (
        f"{'run':<10} {'finding':>3} {'구조적 도달성':<24} {'p95':>6} {'nav p95':>8} "
        f"{'제어 변화':<12} 기대일치"
    )
    print(header)
    print("-" * len(header))
    for row in run_rows:
        print(
            f"{str(row['scenario'])+'/'+str(row['run']):<10} "
            f"{row['crg_finding_count']:>3} "
            f"{str(row['structural_reachability']):<24} "
            f"{row['cmd_vel_positive_p95']:>6.3f} "
            f"{row['cmd_vel_nav_positive_p95']:>8.3f} "
            f"{str(row['measured_control_effect']):<12} "
            f"{row['matches_expectation']}"
        )
    print()
    print("finding 단위 4분면 분포:")
    for key in sorted(quadrant_counts):
        print(f"  {key:<45} {quadrant_counts[key]}")
    print()
    print("impact_status 분포:", status_counts)
    print()
    if mismatches:
        print(f"사전 기대와 다른 run {len(mismatches)}개:")
        for row in mismatches:
            print(
                f"  {row['scenario']}/{row['run']}: 실제 {row['quadrant']} "
                f"/ 기대 {row['expected_quadrant']}"
            )
    else:
        print("모든 run이 사전 기대 조합과 일치")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
