#!/usr/bin/env python3
"""4주차 — D8 로 비도달이 된 finding 전수 분류.

2주차에는 D8 로 지운 31건 중 8건만 표본 검사했다(오제거 0, 95% 상한 0.324 → 최대 10건 미확인).
이 스크립트는 31건 전부를 근거별로 나눈다.

분류 (위에서부터 먼저 걸리는 것)
  restored_by_source_evidence   D8 이후 최종 그래프(final)에서 실제 근거(source_call·plugin-host)로 다시 도달
  config_dependent              토픽 이름이 params yaml 로 정해져 소스로 판정 불가 (collision_monitor)
  no_runtime_node               런타임에 그 패키지의 노드가 없음 (라이브러리·메시지·메타·플러그인·도구)
  runtime_no_critical_use       노드는 있으나 관측된 critical 인터페이스 사용(발행·action 호출)이 없음
  possible_false_removal        노드가 critical 인터페이스를 실제로 쓰는데 final 에서도 비도달 → 사람 검토

  python3 scripts/audit_d8_removed.py --postfix stage5_postfix_frozen.json --final stage5_final_v2.json \
      --runtime nav2_idle_runtime_graph.json nav2_navigating_runtime_graph.json \
      --mapping node_package_map.json --output d8_removed_audit.json --markdown d8_removed_audit.md
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

NOT_REACHABLE = "verified_not_reachable"
CONFIG_DEPENDENT = {"nav2_collision_monitor": "cmd_vel_in_topic / cmd_vel_out_topic 파라미터 (params yaml)"}
# 제어 영향으로 보는 런타임 사용: critical topic 발행, critical action 호출
USE_FIELDS = {"topic": ("publishers",), "action": ("action_clients",)}


def statuses(stage5: dict) -> dict[str, dict]:
    out = {}
    for pkg, reps in (stage5.get("packages") or {}).items():
        for r in reps:
            out[pkg] = r
    return out


def critical_targets(*stage5s: dict) -> dict[str, str]:
    t = {}
    for s in stage5s:
        for reps in (s.get("packages") or {}).values():
            for r in reps:
                for p in [r.get("best_path")] + list(r.get("alternative_paths") or []):
                    if p:
                        t[p["target_interface"]] = p.get("interface_kind", "topic")
    return t


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--postfix", type=Path, required=True, help="D8 적용 후 stage5 (2주차 frozen postfix)")
    ap.add_argument("--final", type=Path, required=True, help="최종 stage5 (D8+D11+D9, v2 권장)")
    ap.add_argument("--runtime", type=Path, nargs="+", required=True)
    ap.add_argument("--mapping", type=Path, required=True)
    ap.add_argument("--decisions", type=Path, help="사람 판정 (json: {packages: {이름: {class, reason}}}) — 자동 분류를 덮어씀")
    ap.add_argument("--output", type=Path)
    ap.add_argument("--markdown", type=Path)
    a = ap.parse_args(argv)

    post, fin = json.loads(a.postfix.read_text()), json.loads(a.final.read_text())
    P, F = statuses(post), statuses(fin)
    targets = critical_targets(post, fin)
    mapping = json.loads(a.mapping.read_text())

    nodes_by_pkg: dict[str, set[str]] = {}
    uses: dict[str, set[str]] = {}
    for f in a.runtime:
        for n in json.loads(f.read_text()).get("nodes", []):
            name = n.get("node")
            pkg = mapping.get(name) or n.get("package")
            if not pkg:
                continue
            nodes_by_pkg.setdefault(pkg, set()).add(name)
            for iface, kind in targets.items():
                if any(iface in (n.get(fld) or []) for fld in USE_FIELDS.get(kind, ())):
                    tag = " (같은 노드가 action 서버이기도 함 — self client)" if iface in (n.get("action_servers") or []) else ""
                    uses.setdefault(pkg, set()).add(f"{name} → {iface}{tag}")

    removed = sorted(p for p, r in P.items() if r.get("impact_status") == NOT_REACHABLE)
    rows = []
    for pkg in removed:
        fr = F.get(pkg, {})
        if fr.get("impact_status") not in (None, NOT_REACHABLE):
            bp = fr.get("best_path") or {}
            cls, ev = "restored_by_source_evidence", f"final: {bp.get('target_interface')} · path {bp.get('path_confidence')}"
        elif pkg in CONFIG_DEPENDENT:
            cls, ev = "config_dependent", CONFIG_DEPENDENT[pkg]
        elif pkg not in nodes_by_pkg:
            cls, ev = "no_runtime_node", "런타임 캡처에 이 패키지 노드 없음"
        elif pkg not in uses:
            cls, ev = "runtime_no_critical_use", "노드 " + ", ".join(sorted(nodes_by_pkg[pkg]))
        else:
            cls, ev = "possible_false_removal", "; ".join(sorted(uses[pkg]))
        rows.append({"package": pkg, "class": cls, "evidence": ev})

    if a.decisions:
        dec = json.loads(a.decisions.read_text(encoding="utf-8")).get("packages", {})
        for r in rows:
            if r["package"] in dec:
                d = dec[r["package"]]
                r.update(auto_class=r["class"], **{"class": d["class"]}, evidence=f'{d["reason"]} (자동 근거: {r["evidence"]})')
    cnt = Counter(r["class"] for r in rows)
    out = {"schema": "d8-removed-audit-1.0", "removed_by_d8": len(rows), "critical_targets": targets,
           "counts": dict(cnt), "rows": rows,
           "inputs": {"postfix": str(a.postfix), "final": str(a.final), "runtime": [str(x) for x in a.runtime]}}
    if a.output:
        a.output.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    order = ["restored_by_source_evidence", "config_dependent", "no_runtime_node", "runtime_no_critical_use", "modeling_gap", "possible_false_removal"]
    ko = {"restored_by_source_evidence": "실제 근거로 복귀", "config_dependent": "설정 의존",
          "no_runtime_node": "런타임 노드 없음 (제거 타당)", "runtime_no_critical_use": "노드는 있으나 critical 사용 없음 (제거 타당)",
          "possible_false_removal": "오제거 의심 (사람 검토)", "modeling_gap": "모델링 공백 (BT/action 연쇄 미모델링)"}
    L = [f"# D8 제거 {len(rows)}건 전수 분류", "", "| 분류 | 건수 |", "| --- | --- |"]
    L += [f"| {ko[c]} | {cnt.get(c, 0)} |" for c in order]
    L += ["", f"critical 인터페이스: {', '.join(targets)}", "", "| 패키지 | 분류 | 근거 |", "| --- | --- | --- |"]
    L += [f"| `{r['package']}` | {ko[r['class']]} | {r['evidence']} |" for r in sorted(rows, key=lambda r: (order.index(r['class']), r['package']))]
    md = "\n".join(L) + "\n"
    if a.markdown:
        a.markdown.write_text(md, encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
