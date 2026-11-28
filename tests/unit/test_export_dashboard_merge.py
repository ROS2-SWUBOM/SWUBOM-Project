"""export_dashboard --ws 가 다른 워크스페이스 행을 되돌리지 않는지 (시연 스크립트 demo/analyze.sh 경로)."""
from __future__ import annotations

import json

from scripts import export_dashboard as ed


def _row(i, packages, **kw):
    return {"id": i, "name": kw.get("name", i), "packages": packages, "findings": kw.get("findings", 0), "hasDetail": True}


def test_merge_keeps_other_rows_and_updates_exported(tmp_path, monkeypatch):
    data = tmp_path / "data"
    for i in ("nav2", "nav2-e3", "picar"):
        (data / "ws" / i).mkdir(parents=True)
        (data / "ws" / i / "summary.json").write_text("{}")
    monkeypatch.setattr(ed, "DATA_DIR", data)
    existing = [_row("nav2", 40, findings=6, name="Nav2 Navigation Stack"), _row("nav2-e3", 1, name="Nav2 · E3 변조 재검증")]
    path = data / "workspaces.json"
    path.write_text(json.dumps(existing))
    fresh = [_row("nav2", 40, findings=4), _row("nav2-e3", 1, name="nav2-e3"), _row("picar", 2, findings=3)]
    rows = ed.merge_workspace_rows(path, fresh, ["picar"])
    by = {r["id"]: r for r in rows}
    assert by["nav2"]["findings"] == 6                       # 오래된 요약으로 되돌아가지 않음
    assert by["nav2-e3"]["name"] == "Nav2 · E3 변조 재검증"   # 이름 유지
    assert by["picar"]["findings"] == 3                       # export 한 행은 추가
    assert [r["id"] for r in rows] == ["nav2", "picar", "nav2-e3"]


def test_merge_without_existing_file_uses_fresh(tmp_path, monkeypatch):
    monkeypatch.setattr(ed, "DATA_DIR", tmp_path)
    fresh = [_row("a", 1)]
    assert ed.merge_workspace_rows(tmp_path / "none.json", fresh, ["a"]) == fresh
