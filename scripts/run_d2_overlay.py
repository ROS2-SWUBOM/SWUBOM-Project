#!/usr/bin/env python3
"""
scripts/run_d2_overlay.py

D2 — Synthetic Unknown Overlay (실제 nav2 위에 fixture 주입).

이것이 D2의 핵심 검증이다:
  - 실제 nav2 40개 패키지는 그대로 두고 (오탐 0 이어야 함)
  - fixture 4종(unknown)을 얹어서
  - 각 fixture 는 ground_truth 의 expected finding 만 탐지되어야 함

원본 output/stage2_metadata.json 은 절대 수정하지 않는다 (복사본에만 주입).
fixture 코드는 텍스트로만 분석되며 실행되지 않는다.

실행:
    python scripts/run_d2_overlay.py
        [--stage2 output/stage2_metadata.json]
        [--fixtures experiments/d2/fixtures]
        [--run-stage4 scripts/run_stage4.py]

산출물:
    output/_audit/d2_stage2_overlay.json   (nav2 + fixture 주입 메타데이터)
    output/_audit/d2_stage4_overlay.json   (실제 run_stage4 결과)
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_STAGE2 = ROOT / "output" / "stage2_metadata.json"
DEFAULT_FIXTURES = ROOT / "experiments" / "d2" / "fixtures"
DEFAULT_RUN_STAGE4 = ROOT / "scripts" / "run_stage4.py"
AUDIT_DIR = ROOT / "output" / "_audit"

# Stage 4 finding 중 악성 행위를 뜻하지 않고 검증 상태만 나타내는 항목.
# finding 자체는 산출물에 보존하되 D2 축 1 confusion matrix에서는 제외한다.
NON_SCORABLE_FINDING_IDS = frozenset({
    "unverified_known_package",
})


def classify_findings(findings: list[dict]) -> tuple[
    dict[str, set[str]],
    dict[str, set[str]],
    dict[str, set[str]],
]:
    """finding을 전체/채점 대상/상태 경고로 패키지별 분류한다."""
    detected_all: dict[str, set[str]] = {}
    detected_scored: dict[str, set[str]] = {}
    detected_status: dict[str, set[str]] = {}

    for finding in findings:
        package_name = finding["package_name"]
        finding_id = finding["finding_id"]
        detected_all.setdefault(package_name, set()).add(finding_id)

        target = (
            detected_status
            if finding_id in NON_SCORABLE_FINDING_IDS
            else detected_scored
        )
        target.setdefault(package_name, set()).add(finding_id)

    return detected_all, detected_scored, detected_status


def calculate_package_confusion(
    malicious_pkgs: set[str],
    negative_pkgs: set[str],
    detected_scored: dict[str, set[str]],
) -> tuple[int, int, int, int]:
    """채점 대상 finding만 사용해 패키지 단위 TP/FP/FN/TN을 계산한다."""
    tp = sum(1 for name in malicious_pkgs if detected_scored.get(name))
    fn = sum(1 for name in malicious_pkgs if not detected_scored.get(name))
    fp = sum(1 for name in negative_pkgs if detected_scored.get(name))
    tn = sum(1 for name in negative_pkgs if not detected_scored.get(name))
    return tp, fp, fn, tn


def build_fixture_pkg(name: str, fixtures_dir: Path, py_rel_files: list[str]) -> dict:
    abs_files = [str((fixtures_dir / rel).resolve()) for rel in py_rel_files]
    return {
        "name": name,
        "ecosystem": "unknown",
        "rosdep": [],
        "resolved": {},
        "installed": True,
        "install_metadata": {
            "name": name,
            "version": "0.0.0",
            "discovery_method": "d2_fixture",
        },
        "runtime_surface": {
            "executables": [],
            "libraries": [],
            "launch_files": [],
            "plugin_xml_files": [],
            "plugin_libraries": [],
            "python_files": abs_files,
            "message_interfaces": [],
        },
        "file_hashes": [],
        "security_status": {
            "provenance_status": "unknown",
            "integrity_status": "no_baseline",
            "runtime_surface_status": "unknown",
            "behavior_evidence_status": "weak",
            "derived_label": "unknown_unverified_package",
        },
    }


def run_stage4(run_stage4_path: Path, stage2_path: Path, out_path: Path) -> dict:
    cmd = [sys.executable, str(run_stage4_path),
           "--stage2", str(stage2_path), "--out", str(out_path)]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print("[run_stage4 stderr]", result.stderr)
        raise RuntimeError(f"run_stage4 실패 (code={result.returncode})")
    return json.loads(out_path.read_text(encoding="utf-8"))


def main() -> int:
    args = parse_args()
    stage2_path = Path(args.stage2)
    fixtures_dir = Path(args.fixtures)
    gt_path = fixtures_dir / "ground_truth.json"

    for p, label in [(stage2_path, "stage2 메타데이터"),
                     (gt_path, "ground_truth.json"),
                     (Path(args.run_stage4), "run_stage4.py")]:
        if not p.exists():
            print(f"[ERROR] {label} 없음: {p}")
            return 1

    AUDIT_DIR.mkdir(parents=True, exist_ok=True)

    # 원본 복사 + fixture 주입
    data = json.loads(stage2_path.read_text(encoding="utf-8"))
    nav2_names = {p.get("name") for p in data.get("packages", [])}
    original_count = len(data.get("packages", []))

    gt = json.loads(gt_path.read_text(encoding="utf-8"))
    fixtures = gt.get("fixtures", [])
    for fixture in fixtures:
        expected = set(fixture.get("expected_finding_ids", []))
        invalid = expected & NON_SCORABLE_FINDING_IDS
        if invalid:
            print(
                f"[ERROR] {fixture['name']}: 채점 제외 finding이 "
                f"expected에 포함됨: {sorted(invalid)}"
            )
            return 1

    fixture_names = set()
    for f in fixtures:
        pkg = build_fixture_pkg(f["name"], fixtures_dir, f["python_files"])
        data["packages"].append(pkg)
        fixture_names.add(f["name"])

    overlay_path = AUDIT_DIR / "d2_stage2_overlay.json"
    out_path = AUDIT_DIR / "d2_stage4_overlay.json"
    overlay_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    print("=" * 92)
    print("D2 — Synthetic Unknown Overlay (실제 nav2 + fixture 주입)")
    print("=" * 92)
    print(f"실제 nav2 패키지 : {original_count}")
    print(f"주입 fixture     : {len(fixtures)}")
    print(f"총 분석 대상     : {len(data['packages'])}")
    print("-" * 92)

    findings_data = run_stage4(Path(args.run_stage4), overlay_path, out_path)

    detected_all, detected_scored, detected_status = classify_findings(
        findings_data.get("findings", [])
    )

    # ── 1) nav2 정상 패키지 오탐 검사 ──
    nav2_fp_pkgs = [n for n in nav2_names if detected_scored.get(n)]
    nav2_status_pkgs = {
        n: detected_status[n]
        for n in nav2_names
        if detected_status.get(n)
    }
    print("\n[1] 실제 nav2 패키지 오탐 검사")
    if nav2_fp_pkgs:
        print(f"    ✗ 악성 탐지 오탐: {len(nav2_fp_pkgs)}개 패키지")
        for n in sorted(nav2_fp_pkgs)[:10]:
            print(f"        {n}: {sorted(detected_scored[n])}")
    else:
        print(f"    ✓ nav2 악성 탐지 오탐: 0 / {original_count}")
    print(
        f"    ℹ baseline 미설정 상태 경고: "
        f"{len(nav2_status_pkgs)} / {original_count}"
    )

    # ── 2) fixture 탐지 채점 ──
    print("\n[2] fixture 탐지 채점")
    print(f"    {'fixture':30} {'expected':28} {'detected':28} {'결과'}")
    print("    " + "-" * 88)
    tp = fp = fn = 0
    clean_fp = 0
    for f in fixtures:
        name = f["name"]
        expected = set(f.get("expected_finding_ids", []))
        got = detected_scored.get(name, set())
        tp += len(expected & got)
        fp += len(got - expected)
        fn += len(expected - got)
        if not expected:
            clean_fp += len(got - expected)
        verdict = "PASS" if expected == got else (
            "MISS" if (expected - got) and not (got - expected) else
            "FALSE+" if (got - expected) and not (expected - got) else "MIXED")
        print(f"    {name:30} {','.join(sorted(expected)) or '(none)':28} "
              f"{','.join(sorted(got)) or '(none)':28} {verdict}")

    print("    " + "-" * 88)

    # ── 3) 축1 지표: 패키지 단위 탐지 confusion matrix ──
    # 표본 = 패키지 1개.
    #   Positive = finding 이 나와야 하는 악성 fixture
    #   Negative = 실제 nav2 패키지 + clean fixture (finding 0 이어야 함)
    # finding-id 단위(tp/fp/fn)는 유형 일치까지 보지만 nav2 negative 를 포함하지
    # 못해 FPR 을 낼 수 없다. 그래서 패키지 단위로 TN 까지 세어 F1/FPR 을 산출한다.
    # scoring_class 로 명시 분류. 미지정 시 expected 유무로 추론(하위호환).
    #   malicious          : finding 이 나와야 하는 악성 샘플
    #   clean              : finding 이 0 이어야 하는 대조군
    #   known_undetectable : 악성이나 관찰 가능한 신호가 없는 사례.
    #                        clean 으로 세면 탐지 실패가 TN 이 되어 지표가 왜곡되므로
    #                        confusion matrix 에서 제외하고 별도 보고한다.
    def _cls(f: dict) -> str:
        explicit = f.get("scoring_class")
        if explicit:
            return explicit
        return "malicious" if f.get("expected_finding_ids") else "clean"

    malicious_pkgs = {f["name"] for f in fixtures if _cls(f) == "malicious"}
    clean_pkgs = {f["name"] for f in fixtures if _cls(f) == "clean"}
    undetectable_pkgs = {f["name"] for f in fixtures if _cls(f) == "known_undetectable"}
    negative_pkgs = set(nav2_names) | clean_pkgs  # 안 잡혀야 하는 샘플 전체

    tp_pkg, fp_pkg, fn_pkg, tn_pkg = calculate_package_confusion(
        malicious_pkgs,
        negative_pkgs,
        detected_scored,
    )
    total_pkg = tp_pkg + fp_pkg + fn_pkg + tn_pkg

    def _ratio(num: float, den: float) -> float:
        return num / den if den else 0.0

    precision = _ratio(tp_pkg, tp_pkg + fp_pkg)
    recall = _ratio(tp_pkg, tp_pkg + fn_pkg)
    f1 = _ratio(2 * precision * recall, precision + recall)
    fpr = _ratio(fp_pkg, fp_pkg + tn_pkg)
    n_clean = len(clean_pkgs)

    # finding-id 단위(유형 일치까지 본) 집계 — 기존 지표 유지
    print("\n[종합] — finding-id 단위 (유형 일치)")
    print(f"    nav2 악성 탐지 오탐: {len(nav2_fp_pkgs)} / {original_count}")
    print(f"    nav2 상태 경고     : {len(nav2_status_pkgs)} / {original_count}")
    print(f"    fixture TP/FP/FN  : {tp} / {fp} / {fn}")
    print(f"    정상 fixture 오탐 : {clean_fp} / {n_clean}")

    print(f"\n[축 1 지표] — 패키지 단위 탐지 성능 (표본 {total_pkg}개)")
    print(f"    Positive(악성 fixture)  : {len(malicious_pkgs)}")
    if undetectable_pkgs:
        print(f"    제외(탐지불가 확인)     : {len(undetectable_pkgs)} "
              f"→ {sorted(undetectable_pkgs)}")
    print(f"    Negative(nav2+clean)    : {len(negative_pkgs)}")
    print(f"    Confusion TP/FP/FN/TN   : {tp_pkg} / {fp_pkg} / {fn_pkg} / {tn_pkg}")
    print(f"    Precision = TP/(TP+FP)  : {tp_pkg}/{tp_pkg + fp_pkg} = {precision:.3f}")
    print(f"    Recall    = TP/(TP+FN)  : {tp_pkg}/{tp_pkg + fn_pkg} = {recall:.3f}")
    print(f"    F1        = 2PR/(P+R)   : {f1:.3f}")
    print(f"    FPR       = FP/(FP+TN)  : {fp_pkg}/{fp_pkg + tn_pkg} = {fpr:.3f}")
    print(f"    한계: fixture {len(fixtures)}종(controlled synthetic, Python AST 한정)")
    print(f"          → '{len(fixtures)}개 대표 유형에서 오탐·미탐 0'으로 한정 서술")

    # ── 4) 축1 지표 machine-readable 산출 (재현성) ──
    metrics = {
        "experiment": "D2_synthetic_unknown_overlay",
        "sample_unit": "package",
        "scoring_policy": {
            "excluded_finding_ids": sorted(NON_SCORABLE_FINDING_IDS),
            "exclusion_reason": (
                "Verification-status findings do not assert malicious behavior."
            ),
        },
        "counts": {
            "nav2_packages": original_count,
            "fixtures_total": len(fixtures),
            "positives_malicious": sorted(malicious_pkgs),
            "excluded_undetectable": sorted(undetectable_pkgs),
            "negatives": {"nav2": original_count, "clean_fixture": len(clean_pkgs)},
            "total_samples": total_pkg,
        },
        "confusion_matrix": {"tp": tp_pkg, "fp": fp_pkg, "fn": fn_pkg, "tn": tn_pkg},
        "metrics": {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "fpr": round(fpr, 4),
        },
        "metrics_fraction": {
            "precision": f"{tp_pkg}/{tp_pkg + fp_pkg}",
            "recall": f"{tp_pkg}/{tp_pkg + fn_pkg}",
            "fpr": f"{fp_pkg}/{fp_pkg + tn_pkg}",
        },
        "status_findings": {
            "packages_total": len(detected_status),
            "nav2_packages": len(nav2_status_pkgs),
            "findings_total": sum(len(ids) for ids in detected_status.values()),
            "by_package": {
                name: sorted(ids)
                for name, ids in sorted(detected_status.items())
            },
        },
        "per_fixture": [
            {
                "name": f["name"],
                "expected": sorted(f.get("expected_finding_ids", [])),
                "detected": sorted(detected_scored.get(f["name"], set())),
                "detected_all": sorted(detected_all.get(f["name"], set())),
                "excluded_status": sorted(
                    detected_status.get(f["name"], set())
                ),
                "class": "malicious" if f.get("expected_finding_ids") else "clean",
            }
            for f in fixtures
        ],
        "finding_id_level": {"tp": tp, "fp": fp, "fn": fn, "clean_fp": clean_fp},
        "limitations": [
            f"fixture {len(fixtures)}종뿐 → 통계적 대표성 제한, "
            f"'{len(fixtures)}개 대표 유형에서 오탐·미탐 0'으로 한정 서술",
            "controlled synthetic fixture 기준 (실환경 수집 악성 패키지 아님)",
            "탐지기 Python AST 한정 → 실제 nav2 C++ 코드는 keyword 추론 100% "
            "(measure_real_nav2 참조)",
        ],
    }
    metrics_path = AUDIT_DIR / "d2_axis1_metrics.json"
    metrics_path.write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n    축1 지표 저장: {metrics_path}")
    print("=" * 92)

    fixtures_pass = all(
        detected_scored.get(f["name"], set())
        == set(f.get("expected_finding_ids", []))
        for f in fixtures
    )
    overall = (not nav2_fp_pkgs) and fixtures_pass
    if overall:
        print("결과: PASS — nav2 악성 탐지 오탐 0, fixture 전부 정답 일치")
        rc = 0
    else:
        print("결과: FAIL — 위 [1]/[2] 의 오탐/미탐 확인")
        rc = 1
    print(f"\n원본 {stage2_path} 는 수정되지 않았습니다.")
    return rc


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="D2 Overlay: nav2 + fixture 주입 실험")
    p.add_argument("--stage2", type=Path, default=DEFAULT_STAGE2)
    p.add_argument("--fixtures", type=Path, default=DEFAULT_FIXTURES)
    p.add_argument("--run-stage4", type=Path, default=DEFAULT_RUN_STAGE4)
    return p.parse_args()


if __name__ == "__main__":
    sys.exit(main())
