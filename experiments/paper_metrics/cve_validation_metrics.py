#!/usr/bin/env python3
"""
experiments/paper_metrics/cve_validation_metrics.py

논문용 CVE 매칭 검증 지표 산출 (은아 담당 — 축3 보조).

목적:
    PyYAML fixture 로 CVE 매칭(버전→취약점) 정확도를 측정하고,
    논문 Table 에 바로 넣을 수 있는 형태로 출력한다.
    단순 100% 가 아니라 "무엇을·어떤 조건에서 검증했는가"를 함께 기록.

측정 대상:
    version-aware CVE matching — 취약 버전은 탐지, 패치 버전은 미탐지.
    이것이 SCA(Software Composition Analysis)의 핵심 능력.

실행:
    python experiments/paper_metrics/cve_validation_metrics.py [--offline]
        --fixture experiments/vulnerability_fixtures/pyyaml_cve_2020_14343

출력:
    - 콘솔: 논문용 지표 표 + 한계 서술
    - output/paper_metrics/cve_validation.json (재현용 raw)
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ros2_sbom.vulns.matcher import CVEMatcher
from ros2_sbom.vulns.osv_client import OSVClient


def measure(fixture_dir: Path, offline: bool) -> dict:
    gt = json.loads((fixture_dir / "ground_truth.json").read_text(encoding="utf-8"))
    matcher = CVEMatcher(client=OSVClient(offline=offline))

    tp = tn = fp = fn = 0
    cve_correct = 0
    cve_expected = 0
    rows = []

    for case in gt.get("cases", []):
        req = fixture_dir / case["requirements"]
        expect_vuln = case["expect_vulnerable"]
        expected_cve = case.get("expected_cve")

        pinned, _ = matcher.parse_requirements(req)
        report = matcher.match(pinned)
        detected = len(report.matches) > 0
        detected_cves = sorted({m.primary_id for m in report.matches})

        # confusion matrix
        if expect_vuln and detected:
            tp += 1
        elif expect_vuln and not detected:
            fn += 1
        elif (not expect_vuln) and detected:
            fp += 1
        else:
            tn += 1

        # CVE ID 정확도 (취약으로 기대된 케이스만)
        cve_id_match = None
        if expect_vuln:
            cve_expected += 1
            if expected_cve and expected_cve in detected_cves:
                cve_correct += 1
                cve_id_match = True
            else:
                cve_id_match = False

        rows.append({
            "case": case["requirements"],
            "package": case.get("package"),
            "version": case.get("version"),
            "expected_vulnerable": expect_vuln,
            "detected_vulnerable": detected,
            "expected_cve": expected_cve,
            "detected_cves": detected_cves,
            "cve_id_match": cve_id_match,
            "outcome": (
                "TP" if (expect_vuln and detected) else
                "FN" if (expect_vuln and not detected) else
                "FP" if ((not expect_vuln) and detected) else "TN"
            ),
        })

    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall = tp / (tp + fn) if (tp + fn) else 1.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    accuracy = (tp + tn) / (tp + tn + fp + fn) if (tp + tn + fp + fn) else 0.0
    cve_id_accuracy = cve_correct / cve_expected if cve_expected else None

    return {
        "fixture": gt.get("fixture", fixture_dir.name),
        "cve": gt.get("cve"),
        "confusion": {"TP": tp, "TN": tn, "FP": fp, "FN": fn},
        "metrics": {
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "accuracy": accuracy,
            "cve_id_accuracy": cve_id_accuracy,
        },
        "cases": rows,
        "n_cases": len(rows),
    }


def print_paper_table(result: dict) -> None:
    m = result["metrics"]
    c = result["confusion"]
    print("=" * 78)
    print(f"논문용 CVE 매칭 검증 — {result['fixture']}  (CVE: {result['cve']})")
    print("=" * 78)

    # 케이스별 판정
    print(f"\n{'case':30} {'ver':8} {'정답':6} {'탐지':6} {'판정':4} {'CVE일치'}")
    print("-" * 78)
    for r in result["cases"]:
        exp = "취약" if r["expected_vulnerable"] else "안전"
        det = "탐지" if r["detected_vulnerable"] else "미탐"
        cve = "-" if r["cve_id_match"] is None else ("O" if r["cve_id_match"] else "X")
        print(f"{r['case']:30} {str(r['version']):8} {exp:6} {det:6} {r['outcome']:4} {cve}")
    print("-" * 78)

    # 지표 표 (논문 Table 형태)
    print(f"\n[논문 Table — CVE Matching Metrics]")
    print(f"  Confusion : TP={c['TP']} TN={c['TN']} FP={c['FP']} FN={c['FN']}")
    print(f"  Precision : {m['precision']:.3f}")
    print(f"  Recall    : {m['recall']:.3f}")
    print(f"  F1        : {m['f1']:.3f}")
    print(f"  Accuracy  : {m['accuracy']:.3f}")
    if m["cve_id_accuracy"] is not None:
        print(f"  CVE-ID acc: {m['cve_id_accuracy']:.3f}  (탐지된 취약점의 CVE ID 정확도)")

    # 한계 서술 (논문에 반드시 포함)
    print(f"\n[논문 서술용 한계 — 반드시 명시]")
    print(f"  · 검증 fixture {result['n_cases']}종 (PyYAML 취약/패치 pair)")
    print(f"    → '버전 인지 매칭(version-aware)이 정확함을 보인 최소 검증'으로 한정")
    print(f"  · PyPI 생태계 한정 (OSV.dev). ROS/apt 는 CVE 커버리지 낮아 행위기반이 담당")
    print(f"  · 데이터 소스 OSV.dev — 외부 DB 의존, 조회 시점에 따라 결과 변동 가능")
    print("=" * 78)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixture", type=Path,
                    default=ROOT / "experiments" / "vulnerability_fixtures" / "pyyaml_cve_2020_14343")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--out", type=Path,
                    default=ROOT / "output" / "paper_metrics" / "cve_validation.json")
    args = ap.parse_args()

    if not (args.fixture / "ground_truth.json").exists():
        print(f"[ERROR] fixture 없음: {args.fixture}")
        return 1

    result = measure(args.fixture, args.offline)
    result["measured_at"] = datetime.now(timezone.utc).isoformat()
    result["source"] = "OSV.dev"
    result["ecosystem"] = "PyPI"

    print_paper_table(result)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nraw 저장: {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())