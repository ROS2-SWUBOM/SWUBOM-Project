"""scripts/export_crg_v3_dashboard.py — CRG v3 → 대시보드 변환기 검증.

계획서 docs/week8_seyeon_prep/DASHBOARD_CRG_V3_PLAN.md 9-1.
실제 은아 R4·B3 입력(docs/week8_seyeon_prep/crg_v3_r4_b3)을 임시 폴더에 복사해 쓴다.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from scripts import export_crg_v3_dashboard as conv

ROOT = Path(__file__).resolve().parents[2]
WS = conv.WS_ID


@pytest.fixture()
def env(tmp_path):
    prep = tmp_path / "prep"
    shutil.copytree(conv.PREP, prep)
    out = tmp_path / "data"
    out.mkdir()
    existing = [{"id": "nav2", "name": "Nav2", "packages": 40, "hasDetail": True}]
    (out / "workspaces.json").write_text(json.dumps(existing))
    return prep, out, existing


def run(prep, out, monkeypatch, tmp_path, write=True):
    monkeypatch.setattr(conv, "WORKSPACES_DIR", tmp_path / "workspaces")
    return conv.export(prep, conv.RUN_DIR, conv.DEFAULT_SOURCE, out, out / "workspaces.json", write=write)


def test_paths_nodes_and_layout(env, monkeypatch, tmp_path):
    prep, out, _ = env
    impact = run(prep, out, monkeypatch, tmp_path)
    assert impact["kind"] == "crg_v3"
    assert len(impact["paths"]) == 6
    assert [p["k"] for p in impact["paths"]] == [1, 2, 3, 4, 5, 6]
    assert [p["role"] for p in impact["paths"]] == ["best", "alternative", "alternative"] * 2
    nodes = {n["id"]: n for n in impact["graph"]["nodes"]}
    assert len(nodes) == 9
    xs = sorted({n["x"] for n in nodes.values()})
    assert len(xs) == 6
    crit = [n for n in nodes.values() if n["type"] == "crit"]
    assert {n["label"] for n in crit} == {"/cmd_vel", "/cmd_vel_nav"}
    assert all(n["x"] == xs[-1] for n in crit)          # crit 는 마지막 열
    assert all(len(n["label"]) <= conv.LABEL_MAX for n in nodes.values())


def test_values_copied_not_recomputed(env, monkeypatch, tmp_path):
    prep, out, _ = env
    impact = run(prep, out, monkeypatch, tmp_path)
    stage5 = json.loads((prep / conv.REPRESENTATIVE / "stage5.json").read_text())
    assert impact["stats"]["nodes"] == stage5["graph_summary"]["node_count"] == 195
    assert impact["stats"]["edges"] == stage5["graph_summary"]["edge_count"] == 347
    src = stage5["packages"]["nav2_bringup"]
    assert [f["impactScore"] for f in impact["findings"]] == [f["impact_score"] for f in src]
    assert [p["evidenceStatus"] for p in impact["paths"]] == [
        p["evidence_status"] for f in src for p in [f["best_path"], *f["alternative_paths"]]
    ]
    consumed = [e for e in impact["graph"]["edges"] if e["kind"] == "configuration_consumed_by_node"]
    assert len(consumed) == 1 and consumed[0]["verification"] == "POSSIBLE" and consumed[0]["paths"] == [1, 2, 3, 4, 5, 6]
    assert impact["edgeSummary"]["verification"] == {"CONFIRMED": 320, "POSSIBLE": 27}
    assert impact["edgeSummary"]["validation"] == {"UNVERIFIED": 29, "VERIFIED": 320}
    assert not any("/home/" in e["artifact"] for edge in impact["graph"]["edges"] for e in edge["evidence"])


def test_summary_has_no_foreign_scts(env, monkeypatch, tmp_path):
    prep, out, _ = env
    run(prep, out, monkeypatch, tmp_path)
    summary = json.loads((out / "ws" / WS / "summary.json").read_text())
    assert summary["trust"]["status"] == "pending"
    assert summary["kpi"]["packages"] == 1
    assert summary["reachability"]["reachable"] == 1


def test_existing_workspaces_untouched_and_idempotent(env, monkeypatch, tmp_path):
    prep, out, existing = env
    run(prep, out, monkeypatch, tmp_path)
    first = {p.name: p.read_bytes() for p in (out / "ws" / WS).iterdir()}
    fleet_first = (out / "workspaces.json").read_bytes()
    run(prep, out, monkeypatch, tmp_path)
    assert {p.name: p.read_bytes() for p in (out / "ws" / WS).iterdir()} == first   # 결정성
    assert (out / "workspaces.json").read_bytes() == fleet_first                     # 중복 추가 없음
    fleet = json.loads(fleet_first)
    assert fleet[:-1] == existing and fleet[-1]["id"] == WS


def test_unknown_status_fails(env, monkeypatch, tmp_path):
    prep, out, _ = env
    p = prep / conv.REPRESENTATIVE / "graph.json"
    g = json.loads(p.read_text())
    g["edges"][0]["verification_status"] = "MAYBE"
    p.write_text(json.dumps(g))
    with pytest.raises(conv.ExportError, match="verification_status"):
        run(prep, out, monkeypatch, tmp_path, write=False)


def test_differing_run_fails(env, monkeypatch, tmp_path):
    prep, out, _ = env
    p = prep / "E2/run_02/stage5.json"
    s = json.loads(p.read_text())
    s["packages"]["nav2_bringup"][0]["impact_score"] = 0.1
    p.write_text(json.dumps(s))
    with pytest.raises(conv.ExportError, match="E2/run_02"):
        run(prep, out, monkeypatch, tmp_path, write=False)


def test_action_titles_distinct_per_finding():
    """같은 패키지의 finding 2건이 같은 제목의 조치 카드로 나오지 않는다 (D2)."""
    findings = {"cve": [], "config": [
        {"id": "S4-001", "status": {"label": {"en": "hash mismatch", "ko": "hash mismatch"}}},
        {"id": "S4-002", "status": {"label": {"en": "modified known package", "ko": "modified known package"}}},
    ]}
    base = {"title": {"en": "Quarantine p", "ko": "p 격리"}}
    actions = [dict(base, effect2={"en": "HIGH · S4-001", "ko": "HIGH · S4-001"}),
               dict(base, effect2={"en": "CRIT · S4-002", "ko": "CRIT · S4-002"})]
    out = conv._distinct_action_titles(actions, findings)
    assert len({a["title"]["ko"] for a in out}) == 2
    assert out[0]["title"]["en"].endswith("hash mismatch")
