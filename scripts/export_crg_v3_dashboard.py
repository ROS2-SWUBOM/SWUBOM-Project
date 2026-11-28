#!/usr/bin/env python3
"""CRG v3 Stage 5 출력 → 대시보드 워크스페이스 (impact/findings/summary/sbom).

계획서: docs/week8_seyeon_prep/DASHBOARD_CRG_V3_PLAN.md

원칙
- 상태(verification/observation/evidence_status)는 CRG 출력 필드를 그대로 쓴다. 다시 계산하지 않는다 (D7).
- 알 수 없는 상태값이나 스키마 불일치는 기본값으로 채우지 않고 실패한다 (D14).
- SCTS 는 입력이 없으면 pending 으로 둔다. 다른 워크스페이스 값을 복사하지 않는다 (D4).
- 같은 입력이면 출력 바이트가 같다 (현재 시각을 쓰지 않음).

사용:
    python scripts/export_crg_v3_dashboard.py            # 기본 입력 → dashboard/public/data/ws/nav2-e3/
    python scripts/export_crg_v3_dashboard.py --check    # 쓰지 않고 검증만
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import hashlib
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.export_dashboard import (  # noqa: E402
    DATA_DIR,
    WORKSPACES_DIR,
    _strip_root,
    build_actions,
    build_findings,
    build_sbom,
    load_critical_interfaces,
)

WS_ID = "nav2-e3"
WS_NAME = "Nav2 · E3 변조 재검증"
PREP = PROJECT_ROOT / "docs/week8_seyeon_prep/crg_v3_r4_b3"
REVAL_DIR = PROJECT_ROOT / "experiments/week8/seyeon/e2_e3_runtime_revalidation"
RUN_DIR = REVAL_DIR / "E3/run_01"
LLM_DIR = PROJECT_ROOT / "docs/week8_seyeon_prep/llm_r4"
# 시연 대본 ⑤ 주행 영상 (7주차 RViz 녹화, 측정 실행 아님). README 에 적힌 SHA-256 과 같아야 복사한다
VIDEO = PROJECT_ROOT / "experiments/week7/seyeon/video/E1_vs_E3_side_by_side.mp4"
VIDEO_SHA256 = "806a35994c37349bb697a7d80e7d412c11d5df98c68bd1332b4497c3f8e99e34"
DEFAULT_SOURCE = {
    "branch": "origin/feature/e2-e3-runtime-revalidation",
    "commit": "2f8de0c",
    "path": "experiments/week8/euna/e2_e3_revalidation/results/model_comparison_v2/R4/{E2,E3}/run_0{1,2,3}/B3",
    "condition": "R4",
    "model": "B3",
}
RUNS = [f"{e}/run_0{r}" for e in ("E2", "E3") for r in (1, 2, 3)]
REPRESENTATIVE = "E3/run_01"

VERIFICATION = {"CONFIRMED", "POSSIBLE", "UNRESOLVED"}
OBSERVATION = {"RUNTIME_ONLY", "STATIC_ONLY", "BOTH", "NOT_ASSESSED"}
VALIDATION = {"VERIFIED", "UNVERIFIED"}
# verdict.cls 는 대시보드 BadgeCls(crit|high|med|low|ok) 안에서만 쓴다
IMPACT_STATUS = {
    "critical_interface_reachable": ("crit", {"en": "Structurally reachable", "ko": "구조적 도달"}),
    "verified_not_reachable": ("ok", {"en": "Not reachable (verified)", "ko": "도달 불가(검증)"}),
    "graph_evidence_missing": ("med", {"en": "Inconclusive", "ko": "판단 유보"}),
    "no_critical_interface_configured": ("low", {"en": "Not assessable", "ko": "판정 불가"}),
    "package_not_in_graph": ("low", {"en": "Not assessable", "ko": "판정 불가"}),
}
EDGE_KIND = {
    "finding_affects_file": ("affects file", "변조 파일"),
    "configuration_consumed_by_node": ("config consumed by", "설정 소비"),
    "node_publishes_topic": ("publishes", "발행"),
    "node_subscribes_topic": ("subscribes", "구독"),
    "topic_subscribed_by_node": ("subscribed by", "구독됨"),
    "package_runs_node": ("runs", "실행"),
}
# 화면 열 배치 (목업 좌표계 880×470, Impact.tsx 가 1200×560 으로 확대)
COL_X0, COL_DX, Y_TOP, Y_BOTTOM = 70, 148, 110, 420
LABEL_MAX = 18


class ExportError(RuntimeError):
    pass


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path) -> dict:
    if not path.is_file():
        raise ExportError(f"입력 없음: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def edge_key(e: dict) -> tuple[str, str, str]:
    return (e["src"], e["dst"], e["kind"])


def node_kind(node_id: str, critical: set[str]) -> str:
    prefix, _, name = node_id.partition(":")
    if prefix == "finding":
        return "finding"
    if prefix == "file":
        return "file"
    if prefix == "node":
        return "node"
    if prefix in {"topic", "service", "action"}:
        return "crit" if name in critical else "topic"
    raise ExportError(f"알 수 없는 노드 종류: {node_id}")


def node_label(node_id: str) -> tuple[str, str]:
    """(표시 라벨, 전체 이름). file 은 basename, finding 은 finding_id."""
    prefix, _, rest = node_id.partition(":")
    if prefix == "finding":
        full = rest.split(":", 1)[-1].split("@", 1)[0]            # nav2_bringup:hash_mismatch@x → hash_mismatch
    elif prefix == "file":
        full = _strip_root(rest.split(":", 1)[-1])                  # file:pkg:/abs/path → rel/path
        return _clip(Path(full).name), full
    else:
        full = rest
    return _clip(full), full


def _clip(text: str) -> str:
    return text if len(text) <= LABEL_MAX else text[: LABEL_MAX - 1] + "…"


def semantic(stage5: dict) -> str:
    """run 간 비교용: 판정·점수·경로·상태만 (경로 문자열의 run 별 근거 위치는 제외)."""
    out = {}
    for pkg, findings in stage5["packages"].items():
        out[pkg] = [
            {
                k: f[k]
                for k in ("report_id", "impact_status", "impact_score", "risk_band", "evidence_status", "factor")
            }
            | {
                "paths": [
                    {
                        "nodes": p["nodes"],
                        "evidence_status": p["evidence_status"],
                        "edges": [
                            (e["src"], e["dst"], e["kind"], e["verification_status"], e["observation_status"])
                            for e in p["edges"]
                        ],
                    }
                    for p in [f["best_path"], *f["alternative_paths"]]
                ]
            }
            for f in findings
        ]
    return json.dumps(out, sort_keys=True)


def check_statuses(where: str, edge: dict) -> None:
    if edge.get("verification_status") not in VERIFICATION:
        raise ExportError(f"{where}: verification_status={edge.get('verification_status')!r}")
    if edge.get("observation_status") not in OBSERVATION:
        raise ExportError(f"{where}: observation_status={edge.get('observation_status')!r}")
    for ev in edge.get("evidence") or []:
        if ev.get("validation") not in VALIDATION:
            raise ExportError(f"{where}: evidence validation={ev.get('validation')!r}")


def evidence_ref(ev: dict) -> dict:
    return {
        "type": ev["type"],
        "artifact": _strip_root(ev["artifact"]),
        "locator": ev["locator"],
        "observed": bool(ev["observed"]),
        "validation": ev["validation"],
        "runId": ev.get("run_id"),
        "collectedAt": ev.get("collected_at"),
    }


def build_impact(stage5: dict, graph: dict, critical: set[str], source: dict) -> dict:
    graph_edges = {edge_key(e): e for e in graph["edges"]}
    for e in graph["edges"]:
        check_statuses(f"graph edge {edge_key(e)}", e)

    paths, findings_out = [], []
    k = 0
    pkgs = sorted(stage5["packages"])
    for pkg in pkgs:
        for f in stage5["packages"][pkg]:
            if f["impact_status"] not in IMPACT_STATUS:
                raise ExportError(f"impact_status={f['impact_status']!r}")
            if f["evidence_status"] not in VERIFICATION:
                raise ExportError(f"finding evidence_status={f['evidence_status']!r}")
            file_nodes = [n for n in f["best_path"]["nodes"] if n.startswith("file:")]
            findings_out.append({
                "reportId": f["report_id"],
                "findingId": f["finding_id"],
                "pkg": f["package_name"],
                "severity": f["severity"],
                "impactStatus": f["impact_status"],
                "impactScore": f["impact_score"],
                "riskBand": f["risk_band"],
                "evidenceStatus": f["evidence_status"],
                "factor": f["factor"],
                "file": node_label(file_nodes[0])[1] if file_nodes else "",
            })
            cls, label = IMPACT_STATUS[f["impact_status"]]
            for role, p in [("best", f["best_path"])] + [("alternative", a) for a in f["alternative_paths"]]:
                k += 1
                if p["evidence_status"] not in VERIFICATION:
                    raise ExportError(f"path evidence_status={p['evidence_status']!r}")
                if len(p["edges"]) != len(p["nodes"]) - 1:
                    raise ExportError(f"P-{k}: 엣지 수와 노드 수 불일치")
                steps_en, steps_ko = [], []
                for i, e in enumerate(p["edges"]):
                    if (e["src"], e["dst"]) != (p["nodes"][i], p["nodes"][i + 1]):
                        raise ExportError(f"P-{k}: 엣지 {i} 가 노드 순서와 다름")
                    check_statuses(f"P-{k} edge {i}", e)
                    g = graph_edges.get(edge_key(e))
                    if g is None:
                        raise ExportError(f"P-{k}: 경로 엣지가 graph.json 에 없음 {edge_key(e)}")
                    for field in ("verification_status", "observation_status"):
                        if g[field] != e[field]:
                            raise ExportError(f"P-{k}: {field} 가 graph.json 과 다름 {edge_key(e)}")
                    en, ko = EDGE_KIND.get(e["kind"], (e["kind"], e["kind"]))
                    if e["kind"] not in EDGE_KIND:
                        print(f"[경고] 표시 이름 없는 엣지 kind: {e['kind']}", file=sys.stderr)
                    types = ", ".join(f"{ev['type']}({ev['validation']})" for ev in e.get("evidence") or [])
                    detail = f"{e['verification_status']} · {e['observation_status']} · {types}"
                    a, b = node_label(e["src"])[1], node_label(e["dst"])[1]
                    steps_en.append([en, f"{a} → {b} — {detail}"])
                    steps_ko.append([ko, f"{a} → {b} — {detail}"])
                paths.append({
                    "k": k,
                    "confidence": p["path_confidence"],
                    "verdict": {"cls": cls, "label": label},
                    "route": " → ".join(node_label(n)[1] for n in p["nodes"]),
                    "steps": {"en": steps_en, "ko": steps_ko},
                    "finding": f["report_id"],
                    "role": role,
                    "evidenceStatus": p["evidence_status"],
                    "distance": p["distance"],
                    "target": p["target_interface"],
                    "_nodes": p["nodes"],
                    "_edges": p["edges"],
                })
    if not paths:
        raise ExportError("경로가 없음")

    # 열 배치: 경로에서 나오는 위치 중 최댓값, crit 는 항상 마지막 열
    kinds, col = {}, {}
    for p in paths:
        for i, n in enumerate(p["_nodes"]):
            kinds[n] = node_kind(n, critical)
            col[n] = max(col.get(n, 0), i)
    last = max(col.values())
    for n, kd in kinds.items():
        if kd == "crit":
            col[n] = last
    nodes = []
    for c in range(last + 1):
        members = sorted(n for n in col if col[n] == c)
        for j, n in enumerate(members):
            y = (Y_TOP + Y_BOTTOM) / 2 if len(members) == 1 else Y_TOP + j * (Y_BOTTOM - Y_TOP) / (len(members) - 1)
            label, full = node_label(n)
            node = {"id": n, "x": COL_X0 + c * COL_DX, "y": round(y, 1), "type": kinds[n], "label": label}
            if full != label or kinds[n] == "file":
                node["sub"] = full if kinds[n] != "file" else n.split(":")[1]
            nodes.append(node)
    layer_name = {"finding": "FINDING", "file": "ARTIFACT", "node": "ROS NODE", "topic": "TOPIC", "crit": "CRITICAL IF"}
    layers = []
    for c in range(last + 1):
        ks = {kinds[n] for n in col if col[n] == c}
        name = " / ".join(layer_name[x] for x in sorted(ks, key=list(layer_name).index))
        layers.append({"label": name, "x": COL_X0 + c * COL_DX})

    merged: dict[tuple, dict] = {}
    for p in paths:
        for e in p["_edges"]:
            key = edge_key(e)
            if key not in merged:
                merged[key] = {
                    "from": e["src"], "to": e["dst"], "paths": [],
                    "kind": e["kind"],
                    "verification": e["verification_status"],
                    "observation": e["observation_status"],
                    "confidence": e["confidence"],
                    "evidence": [evidence_ref(ev) for ev in e.get("evidence") or []],
                }
            elif (merged[key]["verification"], merged[key]["observation"]) != (e["verification_status"], e["observation_status"]):
                raise ExportError(f"같은 엣지가 경로마다 상태가 다름: {key}")
            merged[key]["paths"].append(p["k"])
    for p in paths:
        del p["_nodes"], p["_edges"]

    def count(values) -> dict:
        out: dict[str, int] = {}
        for v in values:
            out[v] = out.get(v, 0) + 1
        return dict(sorted(out.items()))

    cap = stage5["input_provenance"].get("runtime_capture") or {}
    first = paths[0]
    return {
        "kind": "crg_v3",
        "stats": {
            "nodes": stage5["graph_summary"]["node_count"],
            "edges": stage5["graph_summary"]["edge_count"],
            "coverage": round(stage5["coverage"]["findings_mapped_to_file"] / stage5["coverage"]["total_findings"], 3)
            if stage5["coverage"]["total_findings"] else 1.0,
            "candidatePaths": len(paths),
            "target": first["target"],
        },
        "focus": {
            "pkg": ", ".join(pkgs),
            "cve": " · ".join(sorted({f["findingId"] for f in findings_out})),
        },
        "graph": {"layers": layers, "nodes": nodes, "edges": list(merged.values())},
        "paths": paths,
        "findings": findings_out,
        "edgeSummary": {
            "total": len(graph["edges"]),
            "verification": count(e["verification_status"] for e in graph["edges"]),
            "observation": count(e["observation_status"] for e in graph["edges"]),
            "validation": count(ev["validation"] for e in graph["edges"] for ev in e.get("evidence") or []),
        },
        "analysisMode": stage5["analysis_mode"],
        "runtimeCapture": {
            "coverage": cap.get("coverage"),
            "phase": cap.get("phase"),
            "startedAt": cap.get("started_at"),
            "finishedAt": cap.get("finished_at"),
        },
        "limitations": list(stage5.get("analysis_limitations") or []),
        "source": source,
    }


def build_behavior(reval_dir: Path) -> dict:
    """P1 동작 패널: Gazebo 재검증 run 의 실측값 (CRG 출력이 아님)."""
    scen = {}
    for exp in ("E2", "E3"):
        runs = []
        for rec_path in sorted((reval_dir / exp).glob("run_0*/record.json")):
            r = load(rec_path)
            if r["validity"] != "VALID":
                continue
            runs.append({
                "run": r["run_id"],
                "cmdVelP95": r["cmd_vel_p95"],
                "goalTimeS": round(r["goal_time_s"], 1) if r.get("goal_time_s") is not None else None,
                "navigation": r["navigation_result"],
            })
        if len(runs) != 3:
            raise ExportError(f"{exp}: VALID run 이 3개가 아님 ({len(runs)})")
        p95s = {x["cmdVelP95"] for x in runs}
        if len(p95s) != 1:
            raise ExportError(f"{exp}: run 간 p95 가 다름 {p95s} — 대표값 하나로 표시하지 않음")
        scen[exp] = {"runs": runs, "cmdVelP95": p95s.pop()}
    e2, e3 = scen["E2"]["cmdVelP95"], scen["E3"]["cmdVelP95"]
    return {
        "change": {"E2": "comment only", "E3": "velocity_smoother.max_velocity[0] 0.26 → 0.078"},
        "scenarios": scen,
        "p95ReductionPct": round((1 - e3 / e2) * 100),
        "source": _strip_root(str(reval_dir / "REPORT.md")),
    }


def build_video(out_root: Path, write: bool) -> dict:
    """동작 패널의 주행 영상: public/media/ 로 복사(오프라인 시연용)하고 해시를 기록한다."""
    if sha256(VIDEO) != VIDEO_SHA256:
        raise ExportError("주행 영상 해시가 README 기록과 다름 — 다른 파일을 보여주지 않음")
    poster = VIDEO.with_suffix(".poster.jpg").name
    has_poster = False
    if write:
        media = out_root.parent / "media"
        media.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(VIDEO, media / VIDEO.name)
        # 재생 전 검은 화면 대신 15초 지점 프레임을 보여준다 (ffmpeg 없으면 생략)
        if shutil.which("ffmpeg"):
            r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "15", "-i", str(VIDEO), "-frames:v", "1",
                                "-q:v", "4", str(media / poster)], check=False)
            has_poster = r.returncode == 0
    out = {"src": f"/media/{VIDEO.name}", "sha256": VIDEO_SHA256, "source": _strip_root(str(VIDEO.parent / "README.md"))}
    if has_poster:
        out["poster"] = f"/media/{poster}"
    return out


def build_llm(llm_dir: Path) -> dict:
    """P1 LLM 카드: 재희 R4 LLM 재검증 결과 (모델 문장 그대로, 수치는 validation_totals 그대로)."""
    linked = load(llm_dir / "linked/E3run01.linked.result.json")
    totals = load(llm_dir / "validation_totals.json")
    settings = load(llm_dir / "settings.json")
    if totals["runs_passed"] + totals["runs_failed"] + totals["runs_pending"] != 6:
        raise ExportError("LLM validation_totals 의 run 수가 6이 아님")
    return {
        "run": f"{linked['experiment_id']}/{linked['run_id']}",
        "summary": linked["summary"],
        "limitations": linked.get("limitations") or [],
        "model": settings["model"],
        "temperature": settings["options"]["temperature"],
        "runsPassed": totals["runs_passed"],
        "runsFailed": totals["runs_failed"],
        "linkedTop": [totals["linked_top_matched"], totals["linked_top_cited"]],
        "linkedAlt": [totals["linked_alt_matched"], totals["linked_alt_cited"]],
        "rawTop": [totals["raw_top_matched"], totals["raw_top_cited"]],
        "rawAlt": [totals["raw_alt_matched"], totals["raw_alt_cited"]],
        "source": "SWUBOM_E2_E3_R4_LLM_2f8de0c.zip (재희, 11/27) → docs/week8_seyeon_prep/llm_r4",
    }


def build_validation(prep: Path) -> dict:
    """P1 지표 패널: 은아 final_revalidation_metrics.json 의 B3 값 그대로."""
    m = load(prep / "final_revalidation_metrics.json")
    if m.get("status") != "PASS":
        raise ExportError("final_revalidation_metrics.status 가 PASS 가 아님")
    keep = ("tp", "positive_abstention", "recall", "f1", "precision", "decision_coverage")
    # 입력 구성: 은아 final_revalidation_report.md 9장 표
    inputs = {"R0": (False, False, False), "R1": (True, False, False), "R2": (False, True, False),
              "R3": (True, True, False), "R4": (True, True, True)}
    conds = [{"condition": c["condition"],
              "runtime": inputs[c["condition"]][0], "consumerMap": inputs[c["condition"]][1],
              "processBinding": inputs[c["condition"]][2],
              **{k: c[k] for k in keep}}
             for c in m["condition_metrics"] if c["model"] == "B3"]
    evals = [{"evaluation": e["evaluation"], "runs": e["runs"], "findings": e["findings"], **{k: e[k] for k in keep}}
             for e in m["evaluation_metrics"] if e["model"] == "B3"]
    b2 = [(e["evaluation"], e["recall"]) for e in m["evaluation_metrics"] if e["model"] == "B2"]
    b3 = [(e["evaluation"], e["recall"]) for e in m["evaluation_metrics"] if e["model"] == "B3"]
    if [c["condition"] for c in conds] != ["R0", "R1", "R2", "R3", "R4"] or len(evals) != 3:
        raise ExportError("조건 R0~R4 또는 평가 A/B/C 구성이 예상과 다름")
    if b2 != b3:
        # 화면 문구(imValNote)가 "B2 도 같은 값" 이라고 쓰므로, 다르면 문구를 고치기 전에는 내보내지 않는다
        raise ExportError(f"B2 와 B3 평가 결과가 다름: {b2} vs {b3} — imValNote 문구 수정 필요")
    return {
        "conditions": conds,
        "evaluations": evals,
        "b2EqualsB3": b2 == b3,
        "source": _strip_root(str(prep / "final_revalidation_metrics.json")),
    }


def build_summary(stage2: dict, stage4: dict, stage5: dict, findings: dict, interfaces: list[str], scanned_at: str) -> dict:
    """템플릿을 복사하지 않고 필요한 필드만 만든다 (D4: 다른 워크스페이스 값 섞임 방지)."""
    sev_full = {"crit": "critical", "high": "high", "med": "medium", "low": "low"}
    severity = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    per_pkg: dict[str, int] = {}
    rows = findings["cve"] + findings["config"]
    for row in rows:
        severity[sev_full[row["severity"]]] += 1
        per_pkg[row["pkg"]] = per_pkg.get(row["pkg"], 0) + 1
    n_pkg = len(stage2["packages"])
    eco = {"ros": 0, "apt": 0, "pip": 0, "unknown": 0}
    for p in stage2["packages"]:
        e = p.get("ecosystem") or "unknown"
        eco[e if e in eco else "unknown"] += 1
    gs = stage5["graph_summary"]
    cov = stage5["coverage"]
    label = scanned_at[5:10]
    return {
        "scan": {
            "scanId": 1,
            "workspace": WS_NAME,
            "workspacePath": "integrity scope: nav2_bringup/nav2_params.yaml",
            "rosDistro": "HUMBLE",
            "os": "UBUNTU 22.04",
            "scannedAt": scanned_at,
            "graphNodes": gs["node_count"],
            "graphEdges": gs["edge_count"],
            "evidenceCoverage": round(cov["findings_mapped_to_file"] / cov["total_findings"], 3) if cov["total_findings"] else 1.0,
        },
        "kpi": {
            "packages": n_pkg, "packagesSpark": [n_pkg],
            "components": n_pkg, "componentsSpark": [n_pkg],
            "openFindings": len(rows), "criticalFindings": severity["critical"], "findingsSpark": [len(rows)],
        },
        "trust": dict(PENDING_TRUST),
        "severity": severity,
        "topAffected": [{"name": k, "findings": v} for k, v in sorted(per_pkg.items(), key=lambda kv: -kv[1])[:4]],
        "ecosystems": eco,
        # 분석 범위가 변조 파일 1개라 실행 표면은 수집하지 않았다 — 0 은 자리 채움이므로 화면은 "범위 밖"으로 표시
        "runtimeSurface": {"executables": 0, "libraries": 0, "launchFiles": 0, "pluginLibs": 0, "msgInterfaces": 0},
        "runtimeSurfaceMeasured": False,
        "reachability": {
            "reachable": findings["triage"]["reachable"],
            "verifiedNotReachable": findings["triage"]["verifiedNotReachable"],
            "evidenceMissing": findings["triage"]["needsEvidence"],
            "interfaces": interfaces[:8],
        },
        "trend": {
            "labels": [label], "openFindings": [len(rows)], "criticalFindings": [severity["critical"]],
            "scts": [0], "behavior": [0], "impact": [0],
        },
        "sctsEvidence": {"behavior": [], "impact": []},
        "actions": build_actions(findings),   # 같은 패키지 finding 여럿이면 제목에 종류가 붙는다 (export_dashboard.build_actions)
    }


def build_fleet_entry(stage2: dict, stage4: dict, stage5: dict, scanned_at: str, commit: str) -> dict:
    by_sev: dict[str, int] = {}
    for f in stage4["findings"]:
        by_sev[f["severity"]] = by_sev.get(f["severity"], 0) + 1
    pc = stage5["package_classification"]
    return {
        "id": WS_ID,
        "name": WS_NAME,
        "exportedAt": scanned_at[:19],
        "gitCommit": commit,
        "packages": len(stage2["packages"]),
        "components": len(stage2["packages"]),
        "ecosystems": {"ros": len(stage2["packages"])},
        "findings": len(stage4["findings"]),
        "findingsBySeverity": dict(sorted(by_sev.items())),
        "findingsDetail": [
            {"package": f["package_name"], "finding": f["finding_id"], "severity": f["severity"], "confidence": f["confidence"]}
            for f in stage4["findings"]
        ],
        "nisScore": None,
        "graphNodes": stage5["graph_summary"]["node_count"],
        "graphEdges": stage5["graph_summary"]["edge_count"],
        "reachable": pc["reachable_packages"],
        "hasDetail": True,
        "productName": WS_NAME,
    }


PENDING_TRUST = {"scts": 0, "behavior": 0, "impact": 0, "behaviorWeight": 0.4, "impactWeight": 0.6, "delta": 0, "status": "pending"}


def build_trust(scts: dict | None) -> dict:
    """민서가 계산한 SCTS 값(--scts-json)을 summary.trust 로 옮긴다. 값은 다시 계산하지 않는다 (C2).

    입력 형식 (docs/week8_seyeon_prep/scts_input_template.json):
      공통: scts(0~1), model("2factor"|"v2.1"), source(출처 문자열)
      2factor: behavior, impact, behaviorWeight, impactWeight  → 기존 게이지·막대 화면 그대로
      v2.1:    factors=[{key, label_ko, label_en, value(0~1), weight}]  → 6요소 막대 화면
    없으면 pending (화면에 "미산출").
    """
    if scts is None:
        return dict(PENDING_TRUST)

    def unit(name, v):
        if not isinstance(v, (int, float)) or not 0 <= v <= 1:
            raise ExportError(f"SCTS 입력 {name}={v!r} — 0~1 숫자여야 함")
        return float(v)

    model = scts.get("model")
    if not scts.get("source"):
        raise ExportError("SCTS 입력에 source(누가·어떤 파일로 계산했는지)가 없음")
    trust = {"scts": unit("scts", scts.get("scts")), "delta": 0, "status": "measured", "model": model, "source": scts["source"]}
    if model == "2factor":
        trust.update({
            "behavior": unit("behavior", scts.get("behavior")), "impact": unit("impact", scts.get("impact")),
            "behaviorWeight": unit("behaviorWeight", scts.get("behaviorWeight", 0.4)),
            "impactWeight": unit("impactWeight", scts.get("impactWeight", 0.6)),
        })
    elif model == "v2.1":
        factors = scts.get("factors") or []
        if not factors:
            raise ExportError("SCTS v2.1 입력에 factors 가 없음")
        trust.update({"behavior": 0, "impact": 0, "behaviorWeight": 0, "impactWeight": 0, "factors": [
            {"key": f["key"], "label": {"ko": f.get("label_ko", f["key"]), "en": f.get("label_en", f["key"])},
             "value": unit(f"factors.{f['key']}.value", f.get("value")), "weight": unit(f"factors.{f['key']}.weight", f.get("weight"))}
            for f in factors
        ]})
    else:
        raise ExportError(f"SCTS 입력 model={model!r} — '2factor' 또는 'v2.1'")
    return trust


def export(prep: Path, run_dir: Path, source_meta: dict, out_root: Path, workspaces_json: Path, write: bool = True,
           scts: dict | None = None) -> dict:
    stage5s = {r: load(prep / r / "stage5.json") for r in RUNS}
    ref = semantic(stage5s[REPRESENTATIVE])
    differing = [r for r in RUNS if semantic(stage5s[r]) != ref]
    if differing:
        raise ExportError(f"대표 run 과 판정·경로가 다른 run: {differing} — 하나만 골라 표시하지 않음 (D2)")

    stage5 = stage5s[REPRESENTATIVE]
    graph_path = prep / REPRESENTATIVE / "graph.json"
    graph = load(graph_path)
    if (len(graph["nodes"]), len(graph["edges"])) != (stage5["graph_summary"]["node_count"], stage5["graph_summary"]["edge_count"]):
        raise ExportError("graph.json 크기가 stage5.graph_summary 와 다름")
    stage2 = load(run_dir / "integrity/scan_run/stage2_metadata.json")
    stage4 = load(run_dir / "integrity/scan_run/stage4_findings.json")
    critical = load_critical_interfaces(PROJECT_ROOT / "config/critical_interfaces.yaml")
    if not critical:
        raise ExportError("critical interface 목록이 비어 있음")

    source = dict(source_meta)
    source.update({
        "run": REPRESENTATIVE,
        "identicalRuns": len(RUNS),
        "stage5Sha256": sha256(prep / REPRESENTATIVE / "stage5.json"),
        "graphSha256": sha256(graph_path),
    })
    impact = build_impact(stage5, graph, set(critical), source)
    impact["behavior"] = build_behavior(REVAL_DIR)
    impact["behavior"]["video"] = build_video(out_root, write)
    impact["llm"] = build_llm(LLM_DIR)
    impact["validation"] = build_validation(prep)

    # 출력 수치 = 원본 (5-4 #4, #5)
    node_ids = {n["id"] for n in impact["graph"]["nodes"]}
    for e in impact["graph"]["edges"]:
        if e["from"] not in node_ids or e["to"] not in node_ids:
            raise ExportError(f"엣지 끝점이 노드 집합에 없음: {e['from']} → {e['to']}")
    scores = {(f["report_id"], f["impact_score"]) for fs in stage5["packages"].values() for f in fs}
    if {(f["reportId"], f["impactScore"]) for f in impact["findings"]} != scores:
        raise ExportError("finding 점수가 원본과 다름")

    findings = build_findings(stage4, None, stage5)
    scanned_at = stage5["generated_at"]
    summary = build_summary(stage2, stage4, stage5, findings, critical, scanned_at)
    summary["trust"] = build_trust(scts)
    if scts is not None:
        summary["trend"].update(scts=[summary["trust"]["scts"]], behavior=[summary["trust"]["behavior"]], impact=[summary["trust"]["impact"]])
    sbom = build_sbom(stage2, None, {})
    entry = build_fleet_entry(stage2, stage4, stage5, scanned_at, source_meta["commit"])

    if write:
        ws_dir = out_root / "ws" / WS_ID
        ws_dir.mkdir(parents=True, exist_ok=True)
        for name, data in (("impact", impact), ("findings", findings), ("summary", summary), ("sbom", sbom)):
            (ws_dir / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        # 워크스페이스 목록: 기존 항목은 그대로 두고 nav2-e3 만 추가·교체 (계획서 8장 단계 2)
        fleet = json.loads(workspaces_json.read_text(encoding="utf-8")) if workspaces_json.exists() else []
        fleet = [w for w in fleet if w["id"] != WS_ID] + [entry]
        workspaces_json.write_text(json.dumps(fleet, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        # 향후 export_dashboard.py --workspaces 재생성 시에도 같은 항목이 나오도록 원천 요약도 남긴다
        src = WORKSPACES_DIR / WS_ID
        src.mkdir(parents=True, exist_ok=True)
        (src / "summary.json").write_text(json.dumps({
            "workspace": WS_ID,
            "exported_at": entry["exportedAt"],
            "git_commit": entry["gitCommit"],
            "source_dir": source_meta["path"],
            "stage1_2": {"packages": entry["packages"], "ecosystems": entry["ecosystems"]},
            "stage3_sbom": {"components": entry["components"]},
            "stage4_findings": {"total": entry["findings"], "by_severity": entry["findingsBySeverity"], "detail": entry["findingsDetail"]},
            "stage5_impact": {"graph_summary": stage5["graph_summary"], "package_classification": stage5["package_classification"]},
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return impact


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prep", type=Path, default=PREP)
    ap.add_argument("--run-dir", type=Path, default=RUN_DIR)
    ap.add_argument("--out", type=Path, default=DATA_DIR)
    ap.add_argument("--branch", default=DEFAULT_SOURCE["branch"])
    ap.add_argument("--commit", default=DEFAULT_SOURCE["commit"])
    ap.add_argument("--check", action="store_true", help="파일을 쓰지 않고 검증만")
    ap.add_argument("--scts-json", type=Path, default=None,
                    help="민서 SCTS 계산 결과 (형식: docs/week8_seyeon_prep/scts_input_template.json). 없으면 '미산출'")
    args = ap.parse_args(argv)
    meta = dict(DEFAULT_SOURCE, branch=args.branch, commit=args.commit)
    try:
        scts = json.loads(args.scts_json.read_text(encoding="utf-8")) if args.scts_json else None
        impact = export(args.prep, args.run_dir, meta, args.out, args.out / "workspaces.json", write=not args.check, scts=scts)
    except ExportError as exc:
        print(f"[실패] {exc}", file=sys.stderr)
        return 1
    print(f"[ok] {WS_ID}: 경로 {len(impact['paths'])} · 노드 {len(impact['graph']['nodes'])} · "
          f"엣지 {len(impact['graph']['edges'])} · 동일 run {impact['source']['identicalRuns']}"
          + (" (검증만)" if args.check else f" → {_strip_root(str(args.out / 'ws' / WS_ID))}"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
