#!/usr/bin/env python3
"""
scripts/grade_cve_fixture.py

CVE fixture 자동 채점기.

ground_truth.json 의 각 case 에 대해 CVEMatcher 를 돌리고,
"취약하다고 예측했는가" vs "실제로 취약한가"를 비교해
TP / TN / FP / FN 과 정밀도/재현율을 출력한다.

실행:
    python scripts/grade_cve_fixture.py \
        experiments/vulnerability_fixtures/pyyaml_cve_2020_14343 [--offline]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ros2_sbom.vulns.matcher import CVEMatcher
from ros2_sbom.vulns.osv_client import OSVClient


def grade(fixture_dir: Path, offline: bool) -> int:
    gt_path = fixture_dir / "ground_truth.json"
    if not gt_path.exists():
        print(f"[ERROR] ground_truth.json 없음: {gt_path}")
        return 1

    gt = json.loads(gt_path.read_text(encoding="utf-8"))
    matcher = CVEMatcher(client=OSVClient(offline=offline))

    tp = tn = fp = fn = 0
    rows: list[tuple] = []

    for case in gt.get("cases", []):
        req = fixture_dir / case["requirements"]
        expect_vuln = case["expect_vulnerable"]
        expected_cve = case.get("expected_cve")

        pinned, _ = matcher.parse_requirements(req)
        report = matcher.match(pinned)

        detected = len(report.matches) > 0
        detected_cves = sorted({m.primary_id for m in report.matches})

        # 분류
        if expect_vuln and detected:
            # CVE까지 맞는지 확인
            cve_ok = (expected_cve is None) or (expected_cve in detected_cves)
            outcome = "TP" if cve_ok else "TP*"  # TP*: 취약 탐지 but CVE 불일치
            tp += 1
        elif expect_vuln and not detected:
            outcome = "FN"; fn += 1
        elif (not expect_vuln) and detected:
            outcome = "FP"; fp += 1
        else:
            outcome = "TN"; tn += 1

        rows.append((
            case["requirements"],
            case.get("package", "?"),
            case.get("version", "?"),
            "취약" if expect_vuln else "안전",
            "탐지" if detected else "미탐지",
            outcome,
            ",".join(detected_cves) or "-",
        ))

    # 출력
    print("=" * 88)
    print(f"CVE fixture 채점: {gt.get('fixture', fixture_dir.name)}")
    print("=" * 88)
    print(f"{'requirements':32} {'pkg':10} {'ver':8} {'정답':6} {'예측':8} {'판정':5} {'탐지CVE'}")
    print("-" * 88)
    for r in rows:
        print(f"{r[0]:32} {r[1]:10} {r[2]:8} {r[3]:6} {r[4]:8} {r[5]:5} {r[6]}")
    print("-" * 88)

    total = tp + tn + fp + fn
    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall = tp / (tp + fn) if (tp + fn) else 1.0
    accuracy = (tp + tn) / total if total else 0.0

    print(f"TP={tp}  TN={tn}  FP={fp}  FN={fn}")
    print(f"정밀도(Precision) = {precision:.2%}   "
          f"재현율(Recall) = {recall:.2%}   "
          f"정확도(Accuracy) = {accuracy:.2%}")
    print("=" * 88)

    # FP/FN 이 있으면 실패로 간주
    if fp or fn:
        print(f"결과: FAIL — 오탐(FP={fp}) 또는 미탐(FN={fn}) 발생")
        return 1
    print("결과: PASS — 모든 case 정답과 일치")
    return 0


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("fixture_dir", type=Path, help="fixture 디렉토리 (ground_truth.json 포함)")
    p.add_argument("--offline", action="store_true")
    args = p.parse_args()
    return grade(args.fixture_dir, args.offline)


if __name__ == "__main__":
    sys.exit(main())