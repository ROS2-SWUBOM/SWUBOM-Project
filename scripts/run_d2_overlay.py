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

    detected: dict[str, set[str]] = {}
    for fd in findings_data.get("findings", []):
        detected.setdefault(fd["package_name"], set()).add(fd["finding_id"])

    # ── 1) nav2 정상 패키지 오탐 검사 ──
    nav2_fp_pkgs = [n for n in nav2_names if detected.get(n)]
    print("\n[1] 실제 nav2 패키지 오탐 검사")
    if nav2_fp_pkgs:
        print(f"    ✗ 오탐 발생: {len(nav2_fp_pkgs)}개 패키지")
        for n in sorted(nav2_fp_pkgs)[:10]:
            print(f"        {n}: {sorted(detected[n])}")
    else:
        print(f"    ✓ nav2 {original_count}개 전부 finding 0 (오탐 없음)")

    # ── 2) fixture 탐지 채점 ──
    print("\n[2] fixture 탐지 채점")
    print(f"    {'fixture':30} {'expected':28} {'detected':28} {'결과'}")
    print("    " + "-" * 88)
    tp = fp = fn = 0
    clean_fp = 0
    for f in fixtures:
        name = f["name"]
        expected = set(f.get("expected_finding_ids", []))
        got = detected.get(name, set())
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
    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall = tp / (tp + fn) if (tp + fn) else 1.0
    n_clean = sum(1 for f in fixtures if not f.get("expected_finding_ids"))

    print(f"\n[종합]")
    print(f"    nav2 오탐         : {len(nav2_fp_pkgs)} / {original_count}")
    print(f"    fixture TP/FP/FN  : {tp} / {fp} / {fn}")
    print(f"    정밀도(Precision) : {precision:.2%}")
    print(f"    재현율(Recall)    : {recall:.2%}")
    print(f"    정상 fixture 오탐 : {clean_fp} / {n_clean}")
    print("=" * 92)

    fixtures_pass = all(
        detected.get(f["name"], set()) == set(f.get("expected_finding_ids", []))
        for f in fixtures
    )
    overall = (not nav2_fp_pkgs) and fixtures_pass
    if overall:
        print("결과: PASS — nav2 오탐 0, fixture 전부 정답 일치")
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