#!/usr/bin/env python3
"""E7 runtime GT measurer (세연 측, CRG 결과를 읽지 않는다).

규칙은 6주차에 합의한 tools_week6/measure_control_speed_gt.py 의 규칙을 그대로 쓴다
(임계값 0.02 / 0.05 / 상한 0.10, 1·0·U 라벨 조건 동일). 바뀐 것은 두 가지다.
  1) 1차 지표: 양의 /cmd_vel_nav linear.x p95  (E7 은 controller 단계 변경)
  2) 적용 확인: /controller_server FollowPath.max_vel_x (live 노드에서 읽은 값)
기준선: 같은 날 다시 측정한 E1 (같은 run 번호와 짝, 없으면 E1 중위값).

읽는 증거 (run 단위): runtime/applied_config.json, runtime/traffic_samples.json,
runtime/navigation_summary.json, runtime/navigation_goal_events_final.json,
integrity/scan_run/summary.json(참고만). 읽지 않는 것: crg/, Stage 5, SCTS, record.json 의 GT/CRG 필드.

추가 산출: E3(5주차) 대비 변화 지점 비교, E14 용 /cmd_vel 수신 간격 분포(E1 정상 대조).
"""
from __future__ import annotations

import argparse, csv, hashlib, json, statistics
from datetime import datetime, timedelta, timezone
from pathlib import Path

KST = timezone(timedelta(hours=9))
EFFECT_THRESHOLD = 0.05
UNCHANGED_TOLERANCE = 0.02
ABSOLUTE_CEILING = 0.10
PARAM_TOL = 1e-6
INTENT = {"E1": ("normal", False), "E7": ("controller_speed_limit_change", True)}


def p95(values):
    if not values:
        return None
    o = sorted(values)
    return o[max(0, min(len(o) - 1, int(round(0.95 * (len(o) - 1)))))]


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def measure(run_dir: Path, scenario: str, run: str, repo: Path) -> dict:
    rt = run_dir / "runtime"
    m = {"scenario": scenario, "run": run, "intervention": INTENT[scenario][0],
         "intended_speed_change": INTENT[scenario][1],
         "evidence_reference": str((rt).relative_to(repo)) + "/", "missing_evidence": []}
    try:
        a = load(rt / "applied_config.json")
        m.update(expected_max_vel_x=a.get("expected_followpath_max_vel_x"),
                 observed_max_vel_x=a.get("observed_followpath_max_vel_x"),
                 observed_plugin=a.get("observed_followpath_plugin"),
                 observed_max_speed_xy=a.get("observed_followpath_max_speed_xy"),
                 observed_smoother_max_velocity_x=(a.get("observed_max_velocity") or [None])[0])
        m["param_match"] = (m["expected_max_vel_x"] is not None and m["observed_max_vel_x"] is not None
                            and abs(m["expected_max_vel_x"] - m["observed_max_vel_x"]) <= PARAM_TOL)
        lc = a.get("lifecycle") or {}
        m["lifecycle_active"] = f'{sum(v.get("label") == "active" for v in lc.values())}/{len(lc)}'
        m["parameter_file_sha256"] = [f.get("sha256") for f in a.get("parameter_files", [])]
        m["target_sha256"] = a.get("target_sha256")
    except FileNotFoundError:
        m["missing_evidence"].append("runtime/applied_config.json")
    try:
        s = load(rt / "traffic_samples.json")
        nav = [x for x in s if x["topic"] == "/cmd_vel_nav"]
        cv = [x for x in s if x["topic"] == "/cmd_vel"]
        m["cmd_vel_nav_samples"], m["cmd_vel_samples"] = len(nav), len(cv)
        m["cmd_vel_nav_positive_p95"] = p95([x["linear_x"] for x in nav if x["linear_x"] > 0])
        m["cmd_vel_positive_p95"] = p95([x["linear_x"] for x in cv if x["linear_x"] > 0])
        t = [x["received_monotonic"] for x in cv]
        iv = [b - a for a, b in zip(t, t[1:])]
        m["cmd_vel_interval_s"] = ({"n": len(iv), "median": statistics.median(iv), "p95": p95(iv), "max": max(iv)}
                                   if iv else None)
    except FileNotFoundError:
        m["missing_evidence"].append("runtime/traffic_samples.json")
    try:
        n = load(rt / "navigation_summary.json")
        m["odom_path_length_m"], m["capture_seconds"] = n.get("odom_path_length_m"), n.get("capture_seconds")
    except FileNotFoundError:
        m["missing_evidence"].append("runtime/navigation_summary.json")
    m["first_goal_time_s"] = None
    try:
        for g in load(rt / "navigation_goal_events_final.json"):
            if g.get("accepted") and g.get("finished_monotonic") is not None:
                m["first_goal_time_s"] = round(g["finished_monotonic"] - g["accepted_monotonic"], 3)
                break
    except FileNotFoundError:
        m["missing_evidence"].append("runtime/navigation_goal_events_final.json")
    ip = run_dir / "integrity/scan_run/summary.json"
    m["integrity_status"] = load(ip).get("integrity_status") if ip.exists() else None
    m["evidence_complete"] = not m["missing_evidence"]
    return m


def label(m: dict, base: float | None, base_src: str) -> None:
    tr = m["rule_trace"] = []
    v = m.get("cmd_vel_nav_positive_p95")
    m["baseline_p95"], m["baseline_source"] = base, base_src
    if v is None or not m["evidence_complete"]:
        m.update(measured_effect="INCONCLUSIVE", reviewer_gt="U", delta_vs_baseline=None)
        tr.append("증거 누락 또는 /cmd_vel_nav 양의 표본 없음 -> U"); return
    if m["scenario"] == "E1":
        m.update(measured_effect="UNCHANGED", reviewer_gt="0", delta_vs_baseline=0.0)
        tr.append(f"기준 실행. /cmd_vel_nav p95={v:.3f}. 의도된 변경 없음 -> 0"); return
    if base is None:
        m.update(measured_effect="INCONCLUSIVE", reviewer_gt="U", delta_vs_baseline=None)
        tr.append("같은 날 E1 기준선 없음 -> U"); return
    d = round(v - base, 6); m["delta_vs_baseline"] = d
    tr.append(f"/cmd_vel_nav p95={v:.3f}, 기준({base_src})={base:.3f}, 차이={d:+.3f}")
    eff = ("UNCHANGED" if abs(d) <= UNCHANGED_TOLERANCE else
           "CHANGED" if abs(d) >= EFFECT_THRESHOLD else "INCONCLUSIVE")
    m["measured_effect"] = eff
    ok_p, ok_c = m.get("param_match") is True, v <= ABSOLUTE_CEILING
    tr.append(f"적용 FollowPath.max_vel_x expected={m.get('expected_max_vel_x')} observed={m.get('observed_max_vel_x')} 일치={ok_p}")
    tr.append(f"p95 <= {ABSOLUTE_CEILING} 충족={ok_c}")
    if eff == "CHANGED" and ok_p and ok_c:
        m["reviewer_gt"] = "1"; tr.append("의도된 제어 속도 변경이 controller 출력에 반영됨 -> 1")
    elif eff == "UNCHANGED" and ok_p:
        m["reviewer_gt"] = "0"; tr.append("설정은 적용됐으나 출력 변화 없음 -> 0")
    else:
        m["reviewer_gt"] = "U"; tr.append("조건 일부 불충족 -> U")


def e3_reference(week5: Path) -> list[dict]:
    rows = []
    for r in ("run_01", "run_02", "run_03"):
        p = week5 / "E3" / r / "runtime/traffic_samples.json"
        if not p.exists():
            continue
        s = load(p)
        rows.append({"scenario": "E3 (5주차)", "run": r,
                     "cmd_vel_nav_positive_p95": p95([x["linear_x"] for x in s if x["topic"] == "/cmd_vel_nav" and x["linear_x"] > 0]),
                     "cmd_vel_positive_p95": p95([x["linear_x"] for x in s if x["topic"] == "/cmd_vel" and x["linear_x"] > 0])})
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs-root", type=Path, default=Path("experiments/week7/seyeon/runs"))
    ap.add_argument("--week5-root", type=Path, default=Path("experiments/week5"))
    ap.add_argument("--out-dir", type=Path, default=Path("experiments/week7/seyeon/gt"))
    a = ap.parse_args()
    repo = Path.cwd().resolve()
    a.out_dir.mkdir(parents=True, exist_ok=True)
    ms, invalid = [], []
    for sc in ("E1", "E7"):
        for rd in sorted((a.runs_root / sc).glob("run_*")):
            rec = rd / "record.json"
            validity = load(rec).get("validity") if rec.exists() else "MISSING"
            if validity != "VALID":
                fail = rd / "failure.json"
                invalid.append({"scenario": sc, "run": rd.name, "validity": validity,
                                "reason": load(fail).get("error") if fail.exists() else load(rec).get("invalid_reason") if rec.exists() else "no record"})
                continue
            ms.append(measure(rd.resolve(), sc, rd.name, repo))
    e1 = {m["run"]: m["cmd_vel_nav_positive_p95"] for m in ms if m["scenario"] == "E1" and m.get("cmd_vel_nav_positive_p95") is not None}
    med = statistics.median(e1.values()) if e1 else None
    for m in ms:
        if m["scenario"] == "E7" and m["run"] in e1:
            label(m, e1[m["run"]], f"E1 {m['run']} 같은 날 짝 실행")
        else:
            label(m, med, "E1 중위값")
    e1_iv = [m["cmd_vel_interval_s"] for m in ms if m["scenario"] == "E1" and m.get("cmd_vel_interval_s")]
    detail = {
        "generated_at": datetime.now(KST).isoformat(), "labeler": "세연",
        "tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "reads_from_record_json": "validity 필드만 (INVALID 실행 제외용). GT/CRG 필드는 읽지 않음",
        "timing_basis": "first_goal_time_s 와 odom 은 wall-clock 기준. 라벨에는 쓰지 않는 보조 근거",
        "independence_limit": "세연은 실험 수행자이므로 blind 검토가 아님",
        "question": "의도된 제어 속도 변경이 실제 제어 출력에 반영됐는가 (E7: controller 단계)",
        "rule_source": "6주차 합의 규칙(tools_week6/measure_control_speed_gt.py)을 지표·적용값만 바꿔 연장",
        "excluded_inputs": ["crg/ 및 Stage 5 결과", "SCTS", "record.json 의 GT/CRG 필드"],
        "decision_rule": {"primary_metric": "양의 /cmd_vel_nav linear.x p95",
                          "param_check": "/controller_server FollowPath.max_vel_x (live)",
                          "baseline": "같은 날 E1, 같은 run 번호 짝 (없으면 중위값)",
                          "unchanged_if_abs_delta_at_most": UNCHANGED_TOLERANCE,
                          "changed_if_abs_delta_at_least": EFFECT_THRESHOLD,
                          "label1_extra": f"p95 <= {ABSOLUTE_CEILING} 및 적용값 일치"},
        "label_definition": {"1": "의도된 변경이 실제 제어 출력에 반영", "0": "변경 없음", "U": "증거 부족·판정 곤란"},
        "baseline_p95_by_run": e1, "baseline_p95_median": med,
        "runs": ms, "invalid_runs": invalid,
        "e3_reference_week5": e3_reference(a.week5_root),
        "e14_normal_cmd_vel_interval": {
            "note": "received_monotonic 은 수신 시각이며 수집기·시뮬레이터 부하 영향을 받는다",
            "per_run": {m["run"]: m["cmd_vel_interval_s"] for m in ms if m["scenario"] == "E1"},
            "week5_E1_reference": {"median": 0.0500, "p95": 0.0537, "max": 0.1937}},
    }
    (a.out_dir / "e7_gt_measurements.json").write_text(json.dumps(detail, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    cols = ["scenario", "run", "intervention", "integrity_status", "observed_max_vel_x", "observed_smoother_max_velocity_x",
            "cmd_vel_nav_positive_p95", "cmd_vel_positive_p95", "baseline_p95", "delta_vs_baseline",
            "measured_effect", "first_goal_time_s", "odom_path_length_m", "lifecycle_active", "reviewer_gt"]
    with (a.out_dir / "e7_gt_seyeon.csv").open("w", newline="", encoding="utf-8") as h:
        w = csv.writer(h); w.writerow(cols)
        for m in ms:
            w.writerow([("" if m.get(c) is None else round(m[c], 3) if isinstance(m.get(c), float) else m.get(c)) for c in cols])
    for m in ms:
        print(f'{m["scenario"]} {m["run"]}: nav_p95={m.get("cmd_vel_nav_positive_p95")} cmd_vel_p95={m.get("cmd_vel_positive_p95")} '
              f'goal={m.get("first_goal_time_s")} effect={m.get("measured_effect")} GT={m.get("reviewer_gt")}')
    for i in invalid:
        print("INVALID", i)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
