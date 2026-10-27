#!/usr/bin/env python3
"""3주차 재분류 — reconcile_runtime.py 결과 JSON 을 읽어 사유 2종을 더하고 요약을 다시 계산한다.

대조 스크립트 본체(세연 수정본 포함)를 건드리지 않도록 결과 파일만 다룬다.

추가 사유
  no_runtime_node_by_design  UNKNOWN 하위 사유. 플러그인·메타패키지·라이브러리처럼 자체 런타임 노드가
                             설계상 없는 패키지의 정적 엣지. mapping_unresolved 에서 떼어 내고 분모에서 뺀다.
                             목록은 사람이 관리한다 (config/week3_by_design.json).
  out_of_static_scope        RUNTIME_ONLY 하위 사유. 런타임에는 있으나 정적 그래프를 만든 빌드 조건
                             (15/40)에 그 패키지가 없던 endpoint. 정적 분석의 '놓침'이 아니라 조건 차이.

그리고 제어 경로 표: behavior_server → /cmd_vel 등 지정한 관계가 정적에서 확인됐는지, RUNTIME_ONLY 인지.

    python3 scripts/reclassify_week3.py output/reconcile/week3/nav2_src_nav2_navigating.json \
        --by-design config/week3_by_design.json \
        --static-built config/static_built_packages.txt \
        --output output/reconcile/week3/nav2_src_nav2_navigating.reclassified.json \
        --markdown output/reconcile/week3/nav2_src_nav2_navigating.reclassified.md
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

CONFIRMED, UNKNOWN = "CONFIRMED_ENDPOINT", "UNKNOWN"
R_MAPPING, R_SCOPE, R_NOT_STARTED = "mapping_unresolved", "out_of_scenario_scope", "node_not_started"
R_NOT_OBSERVED, R_BY_DESIGN = "not_observed_in_partial_capture", "no_runtime_node_by_design"
STRICT = {"exact", "remapping", "namespace_allowed"}

# 토픽 이름이 소스 리터럴이 아니라 파라미터(params yaml)로 정해지는 노드 — 제어 경로 표에 별도 표기
CONFIG_DEPENDENT_NODES = {"/collision_monitor": "cmd_vel_in_topic / cmd_vel_out_topic 파라미터"}

DEFAULT_CONTROL_PATHS = [
    # (런타임 노드, 방향, 토픽)
    ("/controller_server", "node_publishes_topic", "/cmd_vel_nav"),
    ("/velocity_smoother", "node_publishes_topic", "/cmd_vel"),
    ("/behavior_server", "node_publishes_topic", "/cmd_vel"),
    ("/collision_monitor", "node_subscribes_topic", "/cmd_vel"),
    ("/collision_monitor", "node_publishes_topic", "/cmd_vel_safe"),
]


def load_by_design(path: Path | None) -> dict[str, str]:
    if not path:
        return {}
    d = json.loads(path.read_text(encoding="utf-8"))
    pk = d.get("packages", d)
    return {k: (v if isinstance(v, str) else v.get("category", "by_design")) for k, v in pk.items()}


def load_list(path: Path | None) -> set[str] | None:
    if not path:
        return None
    txt = path.read_text(encoding="utf-8")
    if path.suffix == ".json":
        v = json.loads(txt)
        return set(v.get("packages", v) if isinstance(v, dict) else v)
    return {l.strip() for l in txt.splitlines() if l.strip() and not l.startswith("#")}


def rate(n: int, d: int):
    return round(n / d, 4) if d else None


def wilson(n: int, d: int, z: float = 1.96):
    """일치율 95% 구간 (Wilson). 표본이 작을 때 구간 폭을 같이 보고하기 위함."""
    if not d:
        return None
    p = n / d
    den = 1 + z * z / d
    c = (p + z * z / (2 * d)) / den
    h = z * ((p * (1 - p) / d + z * z / (4 * d * d)) ** 0.5) / den
    return [round(max(0.0, c - h), 3), round(min(1.0, c + h), 3)]


def summarize(edges: list[dict]) -> dict:
    groups = defaultdict(list)
    for e in edges:
        groups[e["grade"]].append(e)
    out = {}
    for g in sorted(groups) + ["__total__"]:
        rs = edges if g == "__total__" else groups[g]
        reasons = Counter(e["reason"] for e in rs if e["label"] == UNKNOWN)
        conf = [e for e in rs if e["label"] == CONFIRMED]
        strict = sum(1 for e in conf if e.get("match_method") in STRICT)
        in_scope = len(rs) - reasons[R_SCOPE]
        decidable = in_scope - reasons[R_NOT_STARTED] - reasons[R_MAPPING] - reasons[R_BY_DESIGN]
        out["계" if g == "__total__" else g] = {
            "static_edges": len(rs), "in_scope": in_scope, "decidable": decidable,
            "confirmed_strict": strict, "confirmed_lenient": len(conf),
            "not_observed": reasons[R_NOT_OBSERVED],
            "confirmation_rate_strict": rate(strict, decidable),
            "confirmation_rate_lenient": rate(len(conf), decidable),
            "ci95_strict": wilson(strict, decidable),
            "decidable_ratio": rate(decidable, in_scope),     # 대조 가능 비율 (은아 지표)
            "unknown_reasons": dict(reasons),
        }
    return out


def reclassify(report: dict, by_design: dict[str, str], static_built: set[str] | None,
               control_paths=DEFAULT_CONTROL_PATHS, out_of_scenario: dict[str, str] | None = None) -> dict:
    edges = [dict(e) for e in report["edges"]]
    moved = 0
    for e in edges:
        # 4주차: 시나리오에서 실행하지 않은 도구(RViz 등) — 매핑 승인 없이 범위 밖으로. 분모에서 빠진다.
        if out_of_scenario and e["label"] == UNKNOWN and e["reason"] == R_MAPPING and e.get("package") in out_of_scenario:
            e["reason"] = R_SCOPE
            e["note"] = out_of_scenario[e["package"]] + (f"; {e['note']}" if e.get("note") else "")
            continue
        if e["label"] == UNKNOWN and e["reason"] == R_MAPPING and e.get("package") in by_design:
            e["reason"] = R_BY_DESIGN
            e["note"] = f"{by_design[e['package']]}" + (f"; {e['note']}" if e.get("note") else "")
            moved += 1

    ro_all = list(report.get("runtime_only", [])) + list(report.get("runtime_only_outside_static_packages", []))
    in_scope_ro, out_scope_ro = [], []
    for x in ro_all:
        pkg = x.get("mapped_package")
        if static_built is not None and pkg not in static_built:
            out_scope_ro.append({**x, "reason": "out_of_static_scope"})
        elif static_built is None and x in report.get("runtime_only_outside_static_packages", []):
            out_scope_ro.append({**x, "reason": "out_of_static_scope"})
        else:
            in_scope_ro.append({**x, "reason": "missed_by_static"})

    # 제어 경로 표
    conf_idx = {(e.get("canonical_node"), e["kind"], e.get("runtime_interface")): e
                for e in edges if e["label"] == CONFIRMED}
    ro_idx = {(x["runtime_node"], x["kind"], x["runtime_interface"]): x for x in in_scope_ro + out_scope_ro}
    cp_rows = []
    for node, kind, topic in control_paths:
        k = (node, kind, topic)
        if k in conf_idx:
            st, how = "static_confirmed", conf_idx[k].get("match_method")
        elif k in ro_idx:
            st, how = "RUNTIME_ONLY", ro_idx[k]["reason"]
        else:
            st, how = "not_in_runtime_capture", None
        note = (f"설정 의존 인터페이스: {CONFIG_DEPENDENT_NODES[node]}"
                if st == "RUNTIME_ONLY" and node in CONFIG_DEPENDENT_NODES else None)
        cp_rows.append({"runtime_node": node, "kind": kind, "topic": topic, "status": st, "detail": how, "note": note})

    total = summarize(edges)
    built_note = (f"{len(static_built)} packages" if static_built is not None else
                  "not given (fell back to the report's static-package split)")
    return {
        "schema_version": "reclassify-week3-1.0",
        "source_report": {"scenario": report.get("scenario"), "provenance": report.get("provenance")},
        "coverage": report.get("coverage"),
        "static_built_packages": built_note,
        "moved_to_by_design": moved,
        "summary": total,
        "runtime_only_missed_by_static": in_scope_ro,
        "runtime_only_out_of_static_scope": out_scope_ro,
        "control_paths": cp_rows,
        "edges": edges,
    }


def fmt(x):
    return "—" if x is None else f"{x:.2f}"


def to_markdown(r: dict) -> str:
    L = [f"# 3주차 재분류 — `{r['source_report']['scenario']}`", ""]
    L += ["| 근거 | 정적 엣지 | 판정 가능 | 대조 가능 비율 | CONFIRMED | 일치율 (95% 구간) | 설계상 노드 없음 | mapping 미해결 |",
          "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for g, s in r["summary"].items():
        ci = s["ci95_strict"]
        ci_s = f" [{ci[0]:.2f}, {ci[1]:.2f}]" if ci else ""
        L.append(f"| {'**계**' if g == '계' else '`' + g + '`'} | {s['static_edges']} | {s['decidable']} | {fmt(s['decidable_ratio'])} | "
                 f"{s['confirmed_strict']} | {fmt(s['confirmation_rate_strict'])}{ci_s} | "
                 f"{s['unknown_reasons'].get(R_BY_DESIGN, 0)} | {s['unknown_reasons'].get(R_MAPPING, 0)} |")
    L += ["", "| RUNTIME_ONLY | 건수 |", "| --- | --- |",
          f"| 정적이 놓침 (`missed_by_static`) | {len(r['runtime_only_missed_by_static'])} |",
          f"| 빌드 조건 차이 (`out_of_static_scope`) | {len(r['runtime_only_out_of_static_scope'])} |",
          f"", f"정적 빌드 패키지 기준: {r['static_built_packages']}", "",
          "## 제어 경로", "", "| 관계 | 상태 | 근거 |", "| --- | --- | --- |"]
    for c in r["control_paths"]:
        arrow = "→" if c["kind"] == "node_publishes_topic" else "← 구독"
        L.append(f"| `{c['runtime_node']}` {arrow} `{c['topic']}` | {c['status']} | {c['detail'] or ''}{' — ' + c['note'] if c.get('note') else ''} |")
    by = Counter(x["runtime_node"] for x in r["runtime_only_missed_by_static"])
    if by:
        L += ["", "## 정적이 놓친 endpoint — 노드별", "",
              ", ".join(f"`{k}` {v}" for k, v in by.most_common())]
    cov = r.get("coverage") or {}
    L += ["", "```", f"node_activation_coverage {fmt(cov.get('node_activation_coverage'))} / assessment {cov.get('assessment')} / "
          f"observation_window_seconds {cov.get('observation_window_seconds')}", "```"]
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("report", type=Path)
    ap.add_argument("--by-design", type=Path)
    ap.add_argument("--static-built", type=Path, help="정적 그래프 빌드 조건의 패키지 목록 (txt 한 줄 하나, 또는 json)")
    ap.add_argument("--out-of-scenario", type=Path, help="시나리오 범위 밖 패키지 (json: {packages: {이름: 사유}})")
    ap.add_argument("--output", type=Path)
    ap.add_argument("--markdown", type=Path)
    a = ap.parse_args(argv)
    oos = None
    if a.out_of_scenario:
        d = json.loads(a.out_of_scenario.read_text(encoding="utf-8")); oos = d.get("packages", d)
        oos = {k: (v if isinstance(v, str) else v.get("reason", "out_of_scenario")) for k, v in oos.items()}
    r = reclassify(json.loads(a.report.read_text(encoding="utf-8")), load_by_design(a.by_design), load_list(a.static_built),
                   out_of_scenario=oos)
    md = to_markdown(r)
    if a.output:
        a.output.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    if a.markdown:
        a.markdown.write_text(md, encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
