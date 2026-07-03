#!/usr/bin/env python3
"""
experiments/stage5/build_d2_dataset.py

D2 실측 데이터셋 빌더 — 세연 담당(평가/Ground Truth).

목적:
    S1~S8 은 손으로 만든 합성 stage2 로 채점한다. 이 스크립트는 그 중 finding
    부분을 "실측"으로 대체한다. sbom_fixtures 의 실제 소스 파일을 **진짜 Stage 4
    (StaticEvidenceExtractor AST 스캔)** 로 돌려 실제 finding(affected_files 포함)을
    만들고, 그것으로 Stage 5 평가 시나리오(s9)를 생성한다.

무엇이 실측이고 무엇이 authored 인가 (정직한 경계):
    * finding            : 실측. 실제 소스를 Stage 4 AST 스캐너가 스캔해 생성.
    * affected_files     : 실측. Stage 4 가 실제로 탐지한 파일.
    * interface 도달성   :
        - keyword 경로   : 실측. vd_graph 가 실제 이름 기반 추론(inferred_only).
        - explicit 경로  : authored. published_topics 는 Stage 1 runtime_surface
          collector 의 산출물이어야 하지만 그 collector 가 아직 없음(문서 #12).
          그전까지 stage2 에 직접 기입한다. collector 생기면 이 부분이 실측으로 바뀜.

report_id 안정화:
    Stage 4 는 report_id 를 매 실행 랜덤 uuid 로 준다(재현 불가). Stage 4 는
    (package_name, finding_id) 로 중복제거하므로 이 조합은 패키지 내 고유하다.
    평가 재현성을 위해 report_id 를 f"{package}::{finding_id}" 안정 ID 로 재작성한다.

빌드/실행 불필요:
    Stage 4 는 runtime_surface.python_files 의 파일을 절대경로/ install_path 로
    직접 읽는다. 따라서 colcon 빌드 없이 소스만 있으면 실제 스캔이 돈다.

사용법:
    python experiments/stage5/build_d2_dataset.py
    # -> experiments/workspaces/nav2_injected/output/{stage2,stage4}.json
    # -> experiments/stage5/scenarios/s9_d2_realscan.json  (eval 러너가 자동 채점)
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OVERLAY = PROJECT_ROOT / "experiments" / "workspaces" / "nav2_injected"
FIXTURES = OVERLAY / "src" / "sbom_fixtures"
OUT_DIR = OVERLAY / "output"
SCENARIO_OUT = PROJECT_ROOT / "experiments" / "stage5" / "scenarios" / "s9_d2_realscan.json"


# 각 fixture 패키지 스펙.
#   source          : sbom_fixtures/<pkg>/<pkg>/node.py (실제 스캔 대상)
#   executables     : stage2 runtime_surface.executables (이름이 keyword 추론에 쓰임)
#   published_topics: authored explicit interface (collector 대체). None 이면 없음.
#   ground_truth    : (finding_id -> {expected_status, interface, ...}) 세연 라벨 초안
FIXTURE_SPECS = [
    {
        "package": "fixture_subprocess_reachable",
        "source": "node.py",
        "executables": ["base_output_node"],
        "published_topics": ["/cmd_vel"],
        "ground_truth": {
            "suspicious_subprocess_behavior": {
                "expected_status": "critical_interface_reachable",
                "expected_critical_interface": "/cmd_vel",
                "expected_interface_kind": "topic",
                "score_is_none": False,
                "min_impact_score": 0.0,
                "expected_inferred_only": False,
            }
        },
    },
    {
        "package": "fixture_subprocess_isolated",
        "source": "node.py",
        "executables": ["log_rotator"],
        "published_topics": None,
        "ground_truth": {
            "suspicious_subprocess_behavior": {
                "expected_status": "verified_not_reachable",
                "expected_critical_interface": None,
                "expected_interface_kind": None,
                "score_is_none": False,
                "expected_score": 0.0,
            }
        },
    },
    {
        "package": "fixture_network_keyword",
        "source": "node.py",
        "executables": ["diff_drive_teleop_node"],  # 이름 keyword -> /cmd_vel 추론
        "published_topics": None,
        "ground_truth": {
            "suspicious_network_behavior": {
                "expected_status": "critical_interface_reachable",
                "expected_critical_interface": "/cmd_vel",
                "expected_interface_kind": "topic",
                "score_is_none": False,
                "min_impact_score": 0.0,
                "expected_inferred_only": True,  # 이름 추론만 -> 약한 경로
            }
        },
    },
    {
        "package": "fixture_obfuscation_isolated",
        "source": "node.py",
        "executables": ["plugin_loader"],
        "published_topics": None,
        "ground_truth": {
            "suspicious_obfuscation_behavior": {
                "expected_status": "verified_not_reachable",
                "expected_critical_interface": None,
                "expected_interface_kind": None,
                "score_is_none": False,
                "expected_score": 0.0,
            }
        },
    },
    {
        "package": "fixture_clean",
        "source": "node.py",
        "executables": ["healthcheck"],
        "published_topics": None,
        "ground_truth": {},  # 정상 -> finding 없어야 함(등장하면 오탐)
    },
]

PACKAGE_XML = """<?xml version="1.0"?>
<package format="3">
  <name>{name}</name>
  <version>0.0.0</version>
  <description>Stage 5 D2 evaluation fixture (injected). Not for production.</description>
  <maintainer email="swubom.project@gmail.com">swubom</maintainer>
  <license>Apache-2.0</license>
  <depend>rclpy</depend>
  <depend>geometry_msgs</depend>
</package>
"""


def scaffold_package_xml() -> None:
    """overlay 를 실제 ROS 패키지 트리로 만들기 위해 package.xml 을 보강(없을 때만)."""
    for spec in FIXTURE_SPECS:
        pkg = spec["package"]
        xml = FIXTURES / pkg / "package.xml"
        if not xml.exists():
            xml.parent.mkdir(parents=True, exist_ok=True)
            xml.write_text(PACKAGE_XML.format(name=pkg), encoding="utf-8")


def build_stage2() -> dict:
    """실제 소스 파일을 가리키는 stage2_metadata 를 만든다(interface 는 authored)."""
    packages = []
    for spec in FIXTURE_SPECS:
        pkg = spec["package"]
        pkg_dir = FIXTURES / pkg
        source_rel = f"{pkg}/{spec['source']}"          # <pkg>/node.py
        if not (pkg_dir / source_rel).exists():
            raise FileNotFoundError(f"fixture source 없음: {pkg_dir / source_rel}")

        surface = {
            "executables": spec.get("executables", []),
            "libraries": [],
            "launch_files": [],
            "plugin_xml_files": [],
            "plugin_libraries": [],
            "python_files": [source_rel],
        }
        topics = spec.get("published_topics")
        if topics:
            # authored explicit interface (Stage 1 collector 대체, 문서 #12)
            surface["published_topics"] = list(topics)

        packages.append({
            "name": pkg,
            "ecosystem": "unknown",
            "install_metadata": {"install_path": str(pkg_dir)},
            "runtime_surface": surface,
        })
    return {"packages": packages}


def run_real_stage4(stage2_path: Path, stage4_path: Path) -> dict:
    """진짜 run_stage4.py 를 돌려 실제 finding 을 생성한다."""
    cmd = [
        sys.executable,
        str(PROJECT_ROOT / "scripts" / "run_stage4.py"),
        "--stage2", str(stage2_path),
        "--out", str(stage4_path),
    ]
    completed = subprocess.run(cmd, cwd=PROJECT_ROOT, capture_output=True, text=True)
    if completed.returncode != 0:
        raise RuntimeError(f"Stage 4 실패:\n{completed.stderr}")
    return json.loads(stage4_path.read_text(encoding="utf-8"))


def stabilize_report_ids(stage4: dict) -> list[dict]:
    """report_id 를 f'{package}::{finding_id}' 안정 ID 로 재작성."""
    findings = []
    for f in stage4.get("findings", []):
        stable = f"{f['package_name']}::{f['finding_id']}"
        g = dict(f)
        g["report_id"] = stable
        findings.append(g)
    return findings


def build_ground_truth(findings: list[dict]) -> list[dict]:
    """FIXTURE_SPECS 의 세연 라벨 초안을 실제로 나온 finding 에 매칭."""
    gt_index = {
        (spec["package"], fid): label
        for spec in FIXTURE_SPECS
        for fid, label in spec["ground_truth"].items()
    }
    ground_truth = []
    for f in findings:
        key = (f["package_name"], f["finding_id"])
        if key not in gt_index:
            # 라벨 초안에 없는 finding = 예상 못한 탐지(오탐 후보) → 도달없음 기대로 기록
            ground_truth.append({
                "report_id": f["report_id"],
                "expected_status": "verified_not_reachable",
                "expected_critical_interface": None,
                "score_is_none": False,
                "_note": "라벨 초안에 없던 finding — 검토 필요",
            })
            continue
        label = dict(gt_index[key])
        label["report_id"] = f["report_id"]
        ground_truth.append(label)
    return ground_truth


def main() -> int:
    scaffold_package_xml()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    stage2 = build_stage2()
    stage2_path = OUT_DIR / "stage2_metadata.json"
    stage2_path.write_text(json.dumps(stage2, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    stage4_raw_path = OUT_DIR / "stage4_findings_raw.json"
    stage4 = run_real_stage4(stage2_path, stage4_raw_path)
    findings = stabilize_report_ids(stage4)

    stage4_path = OUT_DIR / "stage4_findings.json"
    stage4_path.write_text(
        json.dumps({"generated_at": stage4.get("generated_at", ""),
                    "total_findings": len(findings),
                    "findings": findings}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    ground_truth = build_ground_truth(findings)

    scenario = {
        "scenario_id": "S9",
        "name": "d2_real_stage4_scan",
        "description": (
            "D2 실측: sbom_fixtures 의 실제 소스를 진짜 Stage 4 AST 스캐너로 돌려 만든 "
            "finding(affected_files 실측)으로 Stage 5 를 채점. 도달성 pair(동일 finding, "
            "reachable vs isolated) + keyword 추론(inferred_only) 포함. interface 중 "
            "explicit(published_topics)은 Stage 1 collector 대체용 authored(문서 #12)."
        ),
        "mode": "static",
        "provenance": {
            "findings": "real (scripts/run_stage4.py on sbom_fixtures source)",
            "affected_files": "real",
            "explicit_interface": "authored (pending runtime_surface publisher collector, #12)",
            "keyword_interface": "real (vd_graph name inference)",
            "report_id": "stabilized to '{package}::{finding_id}' for reproducibility",
        },
        "stage2": stage2,
        "findings": findings,
        "runtime_graph": None,
        "ground_truth": ground_truth,
    }
    SCENARIO_OUT.write_text(json.dumps(scenario, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # 정리: raw 는 남겨두지 않음(안정 ID 버전만 정본)
    if stage4_raw_path.exists():
        stage4_raw_path.unlink()

    print("=== D2 실측 데이터셋 생성 완료 ===")
    print(f"  실측 finding 수: {len(findings)}")
    for f in findings:
        print(f"    - {f['report_id']}  (sev={f['severity']}, files={f.get('affected_files')})")
    print(f"  stage2 : {stage2_path}")
    print(f"  stage4 : {stage4_path}")
    print(f"  scenario: {SCENARIO_OUT}")
    print("  -> 이제 eval_stage5_runner 가 S9 로 자동 채점합니다.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
