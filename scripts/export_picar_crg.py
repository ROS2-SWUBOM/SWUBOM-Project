#!/usr/bin/env python3
"""PiCar 실제 Stage5 결과 → 대시보드 CRG v3 영향 경로(impact.json) 변환기.

export_dashboard.py 가 PiCar 영향 경로에 '데모 그래프'를 복제하던 TODO 자리를
PiCar 자신의 실제 분석 결과로 대체한다. 데모 흐름:
    run_workspace_pipeline(picar) -> export_dashboard --ws picar -> (이 스크립트)

정직성 원칙:s
  · 엣지 라벨(CONFIRMED/POSSIBLE, VERIFIED/UNVERIFIED, 관측상태)은 stage5 가
    실제로 기록한 inference_method/evidence_source 로부터만 결정한다.
  · PiCar 는 지금 정적 분석이라 node->topic 도달 엣지는 POSSIBLE·STATIC_ONLY 로
    솔직하게 표시된다. 집에서 런타임을 수집하면 evidence_source 가 runtime 계열이
    되어 같은 로직이 자동으로 CONFIRMED·RUNTIME_ONLY 로 올려 준다. (하드코딩 없음)

사용:
  python3 scripts/export_picar_crg.py \
      --out-dir output/picar \
      --dashboard dashboard/public/data/ws/picar
"""
from __future__ import annotations
import argparse, json, hashlib
from pathlib import Path

# 레이어(열) 배치 — 대시보드 Impact.tsx 의 TORDER 와 같은 순서
LAYER_X = {"finding": 70, "file": 218, "comp": 366, "node": 514, "topic": 662, "crit": 810}
LAYERS = [
    {"label": "FINDING", "x": 70}, {"label": "FILE", "x": 218}, {"label": "PACKAGE", "x": 366},
    {"label": "ROS NODE", "x": 514}, {"label": "TOPIC", "x": 662}, {"label": "CRITICAL IF", "x": 810},
]
Y_TOP, Y_MID, Y_BOT = 110.0, 265.0, 420.0


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else ""


def node_type(node_id: str, target_iface: str) -> str:
    if node_id.startswith("finding:"): return "finding"
    if node_id.startswith("file:"):    return "file"
    if node_id.startswith("pkg:"):     return "comp"
    if node_id.startswith("node:"):    return "node"
    if node_id.startswith("topic:"):
        # 타깃 임계 인터페이스(예: /cmd_vel)면 crit, 중간 토픽이면 topic
        return "crit" if node_id.split("topic:", 1)[1] == target_iface else "topic"
    return "node"


def node_label(node_id: str, ntype: str) -> tuple[str, str | None]:
    """(label, sub) 반환."""
    if ntype == "finding":
        fid = node_id.split(":")[2].split("@")[0] if node_id.count(":") >= 2 else node_id
        return (fid[:18] + ("…" if len(fid) > 18 else ""), fid)
    if ntype == "file":
        tail = node_id.split(":", 2)[-1]
        pkg = node_id.split(":")[1] if node_id.count(":") >= 2 else ""
        return (Path(tail).name or tail, pkg or None)
    if ntype == "comp":
        return (node_id.split("pkg:", 1)[1], None)
    if ntype == "node":
        name = node_id.split("node:", 1)[1].split(":")[-1]
        return ("/" + name if not name.startswith("/") else name, None)
    # topic / crit — 원본 토픽명 그대로 (중간 cmd_vel 과 임계 /cmd_vel 을 구분)
    t = node_id.split("topic:", 1)[1]
    return (t, None)


def classify_edge(edge: dict) -> dict:
    """stage5 엣지 → CRG v3 검증 라벨. 오직 pipeline 기록값으로만 판단(정직)."""
    im = (edge.get("inference_method") or "").lower()
    src = (edge.get("evidence_source") or "").lower()
    conf = edge.get("confidence", 0.0)

    if "runtime" in src or im in ("runtime_observed", "runtime"):
        return {"verification": "CONFIRMED", "observation": "RUNTIME_ONLY", "validation": "VERIFIED",
                "ev_type": "RUNTIME_ROS_GRAPH"}
    if im == "explicit" and src.startswith("stage4"):
        # 변조 finding 자체의 근거 — 실측(해시 불일치)
        return {"verification": "CONFIRMED", "observation": "NOT_ASSESSED", "validation": "VERIFIED",
                "ev_type": "STAGE4_FINDING"}
    if im == "explicit":
        # 구조적 사실(패키지가 노드를 정의)인데 정적 근거 → 관측은 아님
        return {"verification": "CONFIRMED", "observation": "STATIC_ONLY", "validation": "UNVERIFIED",
                "ev_type": "STATIC_SOURCE_CALL"}
    # source_call / type_inferred / keyword 등 — 소스에서 추론
    return {"verification": "POSSIBLE", "observation": "STATIC_ONLY", "validation": "UNVERIFIED",
            "ev_type": "STATIC_SOURCE_CALL"}


EV_ARTIFACT = {
    "STAGE4_FINDING": "output/picar/stage4_findings.json",
    "STATIC_SOURCE_CALL": "output/picar/static_interface_graph.json",
    "RUNTIME_ROS_GRAPH": "output/picar/runtime_graph.json",
}
KIND_STEP = {
    "finding_affects_file": {"en": "affects file", "ko": "파일 변조"},
    "file_belongs_to_package": {"en": "belongs to package", "ko": "패키지 소속"},
    "package_runs_node": {"en": "runs node", "ko": "노드 실행"},
    "node_subscribes_topic": {"en": "subscribes topic", "ko": "토픽 구독"},
    "node_publishes_topic": {"en": "publishes topic", "ko": "토픽 발행"},
    "topic_remapped_to": {"en": "remapped to", "ko": "토픽 리매핑"},
    "configuration_consumed_by_node": {"en": "config consumed by", "ko": "설정 소비"},
}
VERDICT = {
    "critical": {"cls": "crit", "label": {"en": "Structurally reachable", "ko": "구조적 도달"}},
    "high":     {"cls": "high", "label": {"en": "Structurally reachable", "ko": "구조적 도달"}},
    "medium":   {"cls": "med",  "label": {"en": "Structurally reachable", "ko": "구조적 도달"}},
}


def build(out_dir: Path) -> dict:
    s5 = json.loads((out_dir / "stage5_impact.json").read_text(encoding="utf-8"))
    pkgs = s5.get("packages", {})
    results = [r for rs in pkgs.values() for r in rs if r.get("best_path")]
    if not results:
        return None  # 정상 상태(변조 없음)·미도달 — impact.json 을 건드리지 않는다

    target = results[0]["best_path"].get("target_interface", "/cmd_vel")

    # ── 노드 수집(경로 합집합) ──
    nodes: dict[str, dict] = {}
    cols: dict[int, list[str]] = {}
    for r in results:
        for nid in r["best_path"]["nodes"]:
            if nid in nodes:
                continue
            ty = node_type(nid, target)
            lab, sub = node_label(nid, ty)
            x = LAYER_X[ty]
            nodes[nid] = {"id": nid, "x": x, "y": Y_MID, "type": ty, "label": lab}
            if sub:
                nodes[nid]["sub"] = sub
            cols.setdefault(x, []).append(nid)
    # 같은 열 여러 노드 → y 분산
    for x, ids in cols.items():
        if len(ids) == 1:
            nodes[ids[0]]["y"] = Y_MID
        else:
            step = (Y_BOT - Y_TOP) / (len(ids) - 1)
            for i, nid in enumerate(ids):
                nodes[nid]["y"] = round(Y_TOP + i * step, 1)

    # ── 엣지 수집(경로 멤버십 누적) ──
    edges: dict[tuple, dict] = {}
    paths_out = []
    ev_counts = {"CONFIRMED": 0, "POSSIBLE": 0, "UNRESOLVED": 0}
    obs_counts: dict[str, int] = {}
    val_counts = {"VERIFIED": 0, "UNVERIFIED": 0}

    for pi, r in enumerate(results, start=1):
        bp = r["best_path"]
        step_rows_en, step_rows_ko = [], []
        weakest = "CONFIRMED"
        for e in bp["edges"]:
            key = (e["src"], e["dst"], e["kind"])
            cls = classify_edge(e)
            if key not in edges:
                ev_type = cls["ev_type"]
                edges[key] = {
                    "from": e["src"], "to": e["dst"], "paths": [],
                    "kind": e["kind"], "verification": cls["verification"],
                    "observation": cls["observation"], "confidence": e.get("confidence", 0.0),
                    "evidence": [{
                        "type": ev_type, "artifact": EV_ARTIFACT.get(ev_type, ""),
                        "locator": f"$.packages.{r['package_name']}[*].best_path.edges",
                        "observed": cls["observation"] == "RUNTIME_ONLY",
                        "validation": cls["validation"], "runId": None, "collectedAt": None,
                    }],
                }
            if pi not in edges[key]["paths"]:
                edges[key]["paths"].append(pi)
            # 경로 스텝 문자열
            lab = KIND_STEP.get(e["kind"], {"en": e["kind"], "ko": e["kind"]})
            tag = f"{cls['verification']} · {cls['observation']} · {cls['ev_type']}({cls['validation']})"
            sfrom = nodes[e["src"]]["label"]; sto = nodes[e["dst"]]["label"]
            step_rows_en.append([lab["en"], f"{sfrom} → {sto} — {tag}"])
            step_rows_ko.append([lab["ko"], f"{sfrom} → {sto} — {tag}"])
            order = {"CONFIRMED": 0, "POSSIBLE": 1, "UNRESOLVED": 2}
            if order[cls["verification"]] > order[weakest]:
                weakest = cls["verification"]

        route = " → ".join(nodes[n]["label"] for n in bp["nodes"])
        band = r.get("risk_band", "high")
        paths_out.append({
            "k": pi, "confidence": round(bp.get("path_confidence", 0.0), 4),
            "verdict": VERDICT.get(band, VERDICT["high"]),
            "route": route, "steps": {"en": step_rows_en, "ko": step_rows_ko},
            "finding": r["finding_id"], "role": "best", "evidenceStatus": weakest,
            "distance": bp.get("distance"), "target": target,
        })

    edge_list = list(edges.values())
    for e in edge_list:
        ev_counts[e["verification"]] = ev_counts.get(e["verification"], 0) + 1
        obs_counts[e["observation"]] = obs_counts.get(e["observation"], 0) + 1
        v = e["evidence"][0]["validation"]
        val_counts[v] = val_counts.get(v, 0) + 1

    # ── findings ──
    findings_out = []
    for r in results:
        bp = r["best_path"]
        weakest = "CONFIRMED"; order = {"CONFIRMED": 0, "POSSIBLE": 1, "UNRESOLVED": 2}
        for e in bp["edges"]:
            vc = classify_edge(e)["verification"]
            if order[vc] > order[weakest]:
                weakest = vc
        findings_out.append({
            "reportId": r["report_id"], "findingId": r["finding_id"], "pkg": r["package_name"],
            "severity": r["severity"], "impactStatus": r["impact_status"],
            "impactScore": r["impact_score"], "riskBand": r["risk_band"],
            "evidenceStatus": weakest, "factor": r.get("factor", {}),
            "file": next((n.split(":", 2)[-1] for n in bp["nodes"] if n.startswith("file:")), ""),
        })

    cov = s5.get("coverage", {})
    runtime_obs = cov.get("runtime_nodes_observed", 0)
    mode = "runtime_observed_only" if runtime_obs else "static"
    pkg_name = results[0]["package_name"]
    cves = " · ".join(sorted({r["finding_id"] for r in results}))

    out = {
        "kind": "crg_v3",
        "stats": {"nodes": len(nodes), "edges": len(edge_list),
                  "coverage": round(cov.get("packages_in_graph", 0) and 1.0 or 0.0, 2),
                  "candidatePaths": len(paths_out), "target": target},
        "focus": {"pkg": pkg_name, "cve": cves},
        "graph": {"layers": LAYERS, "nodes": list(nodes.values()), "edges": edge_list},
        "paths": paths_out,
        "findings": findings_out,
        "edgeSummary": {"total": len(edge_list),
                        "verification": {k: v for k, v in ev_counts.items() if v},
                        "observation": {k: v for k, v in obs_counts.items() if v},
                        "validation": {k: v for k, v in val_counts.items() if v}},
        "analysisMode": mode,
        "runtimeCapture": None if not runtime_obs else {"coverage": "partial", "phase": "driving",
                                                        "startedAt": None, "finishedAt": None},
        "limitations": ([] if runtime_obs else
                        ["정적 분석 기반 — 런타임 관측 없음(runtime_nodes_observed=0). "
                         "node→topic 도달 엣지는 소스 코드에서 추론됨(POSSIBLE). "
                         "런타임 수집 시 CONFIRMED 로 상향됨."]),
        "source": {
            "branch": "feature/dashboard-v2", "commit": "", "path": "output/picar",
            "condition": "picar-live", "model": "stage5-hybrid",
            "run": "picar/attack-demo", "identicalRuns": 1,
            "stage5Sha256": sha256(out_dir / "stage5_impact.json"),
            "graphSha256": sha256(out_dir / "static_interface_graph.json"),
        },
    }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default="output/picar", help="파이프라인 산출물 폴더")
    ap.add_argument("--dashboard", default="dashboard/public/data/ws/picar", help="대시보드 ws 폴더")
    a = ap.parse_args()
    out_dir = Path(a.out_dir)
    dash = Path(a.dashboard); dash.mkdir(parents=True, exist_ok=True)
    data = build(out_dir)
    if data is None:
        print("[picar-crg] 도달 경로 없음(정상 상태) — impact.json 미변경")
        return
    dest = dash / "impact.json"
    dest.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    es = data["edgeSummary"]
    print(f"[picar-crg] impact.json 작성: 노드 {data['stats']['nodes']} · 엣지 {es['total']} "
          f"· 검증 {es['verification']} · 모드 {data['analysisMode']} → {dest}")


if __name__ == "__main__":
    main()

