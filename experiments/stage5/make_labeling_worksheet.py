#!/usr/bin/env python3
"""
experiments/stage5/make_labeling_worksheet.py

GT 2인 라벨링 워크시트 생성기 — 세연 담당(문서 #F).

경로 Ground Truth 는 자동 생성만 믿지 않는다. 이 스크립트는 시나리오(S1~S9)에서
평가 단위 (report_id, expected_critical_interface) 를 뽑아 라벨링 워크시트(CSV)를
만든다. 세연의 라벨(=시나리오에 이미 넣은 GT 초안)은 `seyeon_*` 열에 채워지고,
팀원 1명이 `labeler2_*` 를 독립적으로 채운 뒤 불일치를 `consensus_*` 에서 합의한다.

세연 혼자 할 수 있는 부분(워크시트 준비 + 본인 라벨)까지가 이 스크립트의 몫이고,
2인 합의는 구조적으로 팀원이 필요하므로 여기서 멈춘다.

사용법:
    python experiments/stage5/make_labeling_worksheet.py
    # -> experiments/stage5/ground_truth_labeling.csv
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCENARIOS = PROJECT_ROOT / "experiments" / "stage5" / "scenarios"
OUTPUT = PROJECT_ROOT / "experiments" / "stage5" / "ground_truth_labeling.csv"

COLUMNS = [
    "scenario_id",
    "report_id",
    "package",
    "finding_id",
    "seyeon_status",          # 세연 독립 라벨 (시나리오 GT 초안에서 자동 채움)
    "seyeon_interface",
    "labeler2_status",        # 팀원 독립 라벨 (빈칸 — 직접 채움)
    "labeler2_interface",
    "consensus_status",       # 불일치 시 합의 결과 (빈칸)
    "consensus_interface",
    "agree",                  # 자동: 두 라벨 일치 여부 (labeler2 채운 뒤 재생성 시)
    "notes",
]


def _finding_lookup(scenario: dict) -> dict[str, dict]:
    return {f.get("report_id"): f for f in scenario.get("findings", [])}


def build_rows() -> list[dict]:
    rows = []
    for path in sorted(SCENARIOS.glob("*.json")):
        scenario = json.loads(path.read_text(encoding="utf-8"))
        findings = _finding_lookup(scenario)
        for gt in scenario.get("ground_truth", []):
            rid = gt.get("report_id")
            finding = findings.get(rid, {})
            labeler2 = gt.get("labeler2_status", "")
            seyeon = gt.get("expected_status", "")
            rows.append({
                "scenario_id": scenario.get("scenario_id", path.stem),
                "report_id": rid,
                "package": finding.get("package_name", ""),
                "finding_id": finding.get("finding_id", ""),
                "seyeon_status": seyeon,
                "seyeon_interface": gt.get("expected_critical_interface") or "",
                "labeler2_status": labeler2,
                "labeler2_interface": gt.get("labeler2_interface", ""),
                "consensus_status": gt.get("consensus_status", ""),
                "consensus_interface": gt.get("consensus_interface", ""),
                "agree": ("yes" if labeler2 and labeler2 == seyeon else
                          "no" if labeler2 else ""),
                "notes": gt.get("_note", ""),
            })
    return rows


def main() -> int:
    rows = build_rows()
    with OUTPUT.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    filled = sum(1 for r in rows if r["labeler2_status"])
    print(f"라벨링 워크시트 생성: {len(rows)} 행 -> {OUTPUT}")
    print(f"  세연 라벨(1열): {len(rows)}/{len(rows)} 채움")
    print(f"  팀원 라벨(2열): {filled}/{len(rows)} 채움  (0이면 팀원 라벨링 대기)")
    print("  다음: 팀원이 labeler2_* 를 독립적으로 채운 뒤, 불일치 행을 consensus_* 로 합의.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
