#!/usr/bin/env python3
"""Run the supplied week-2 workflow in an isolated CRG-based worktree."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tarfile
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
BASE_COMMIT = "3c7b34c3c8ecfcb7aadf6085f7dc1a42e47ed95b"
POST_SHA = "db2f4509d15b3ba0d54519d91f49eb14c8abdeaf77eef01eed728e063ad957cd"
REQUIRED_FINDINGS = {
    "nav2_amc1:suspicious_network_behavior",
    "picar_b_bridge:hash_mismatch",
    "picar_b_bridge:modified_known_package",
}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def header(label):
    print("\n=================== " + label + " ===================", flush=True)


def command(argv, capture=False, cwd=ROOT, allowed_codes=(0,)):
    print("$ " + shlex.join([str(x) for x in argv]), flush=True)
    result = subprocess.run([str(x) for x in argv], cwd=cwd, text=True,
                            stdout=subprocess.PIPE if capture else None,
                            stderr=subprocess.STDOUT if capture else None, check=False)
    if result.returncode not in allowed_codes:
        raise subprocess.CalledProcessError(result.returncode, argv, output=result.stdout)
    if capture:
        print(result.stdout, end="", flush=True)
        return result.stdout.strip()
    return result


def verify_worktree():
    branch = command(["git", "branch", "--show-current"], capture=True)
    if branch != "feature/week2-reconcile":
        raise ValueError("Run this workflow only in feature/week2-reconcile")
    command(["git", "merge-base", "--is-ancestor", BASE_COMMIT, "HEAD"])


def source_snapshot(source):
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=source).decode().split("\0")
    files = {source / name for name in tracked if name}
    files.update((source / "output").rglob("*"))
    files.update((source / "evidence/nav2_week2/2026-10-10_extended_run03").rglob("*"))
    files.update([source / "docs/swubom_week2_install.tar.gz", source / "docs/install_week2.sh"])
    return {str(path.relative_to(source)): digest(path) for path in sorted(files) if path.is_file()}


def check_source(source, expected):
    changed = [name for name, sha in expected.items()
               if not (source / name).is_file() or digest(source / name) != sha]
    if changed:
        raise ValueError("Original input changed: " + ", ".join(changed[:10]))
    print(f"기존 코드·output·채택 Nav2 원자료 {len(expected)}개 해시 유지", flush=True)


def originals_match(source):
    capture = source / "evidence/nav2_week2/2026-10-10_extended_run03"
    pairs = []
    for scenario in ("idle", "navigating"):
        pairs.extend([
            (ROOT / f"tests/data/seyeon_nav2/nav2_{scenario}_runtime_graph.json", capture / f"nav2_{scenario}/runtime_graph.json"),
            (ROOT / f"tests/data/seyeon_nav2/nav2_{scenario}_metadata.yaml", capture / f"nav2_{scenario}/metadata.yaml"),
        ])
    for name in ("node_package_map.json", "effective_remappings.json"):
        pairs.append((ROOT / "tests/data/seyeon_nav2" / name,
                      capture / ("reference/" + name if name.startswith("node_") else name)))
    for scenario in ("idle", "cmd_vel_estop"):
        pairs.append((ROOT / f"tests/data/seyeon_notion/picar_runtime_graph_{scenario}.json",
                      source / f"output/picar_runtime_graph_{scenario}.json"))
    for copy, original in pairs:
        if digest(copy) != digest(original):
            raise ValueError(f"Supplied fixture differs from original: {copy}")
        print(f"원자료 사본 일치: {copy.name}")


def reconcile(static, runtime, mapping, scenario, output, remappings=None):
    argv = [sys.executable, ROOT / "scripts/reconcile_runtime.py", "--static", static,
            "--runtime", runtime, "--mapping", mapping, "--scenario", scenario,
            "--output", output.with_suffix(".json"), "--markdown", output.with_suffix(".md")]
    if remappings:
        argv.extend(["--remappings", remappings])
    command(argv)
    return read(output.with_suffix(".json"))


def finding_ids(stage4):
    return {f"{f['package_name']}:{f['finding_id']}" for f in stage4["findings"]}


def comparable(value):
    """Compare result records independently of frozen graph serialization order."""
    if isinstance(value, list):
        return sorted(json.dumps(row, sort_keys=True) for row in value)
    return value


def pytest_audit(path):
    document = ET.parse(path).getroot()
    failures = {}
    cases = document.findall(".//testcase")
    skipped = sum(case.find("skipped") is not None for case in cases)
    for case in cases:
        if case.find("error") is not None:
            raise ValueError("Test collection/runtime error: " + str(case.attrib))
        failure = case.find("failure")
        if failure is not None:
            failures[case.attrib["classname"] + "::" + case.attrib["name"]] = failure.attrib.get("message", "")
    return {"tests": len(cases), "passed": len(cases) - len(failures) - skipped, "skipped": skipped, "failures": failures}


def make_picar_bundle(source, out):
    destination = Path("/home/swubom/handoff_to_jaehee_picar")
    archive = Path("/home/swubom/handoff_to_jaehee_picar.tar.gz")
    if destination.exists() and archive.exists():
        provenance = read(destination / "PROVENANCE.json")
        for name, item in provenance["files"].items():
            if digest(item["source"]) != item["sha256"] or digest(destination / name) != item["sha256"]:
                raise ValueError("Existing handoff source differs: " + name)
        checksums = dict(line.split("  ", 1)[::-1] for line in (destination / "SHA256SUMS.txt").read_text().splitlines())
        with tarfile.open(archive, "r:gz") as bundle:
            for name, sha in checksums.items():
                if hashlib.sha256(bundle.extractfile(destination.name + "/" + name).read()).hexdigest() != sha:
                    raise ValueError("Existing handoff checksum differs: " + name)
        ids = finding_ids(read(source / "output/picar-b/stage4_findings.json"))
        for finding in sorted(REQUIRED_FINDINGS):
            print(f"1주차 3건 포함 여부: {finding} = {finding in ids}")
        if not REQUIRED_FINDINGS.issubset(ids):
            raise ValueError("Original required findings missing")
        result = {"path": str(archive), "sha256": digest(archive), "verified_files": len(checksums), "finding_ids": sorted(ids)}
        write(out / "picar_handoff.json", result)
        print("기존 PiCar 인계 묶음: 원본·압축 파일 해시 재검증 후 재사용")
        print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
        return
    if destination.exists() or archive.exists():
        raise FileExistsError("Incomplete existing PiCar handoff; preserve it and use a new destination")
    original = source / "output/picar-b"
    ids = finding_ids(read(original / "stage4_findings.json"))
    for finding in sorted(REQUIRED_FINDINGS):
        print(f"1주차 3건 포함 여부: {finding} = {finding in ids}")
    if not REQUIRED_FINDINGS.issubset(ids):
        raise ValueError("Original PiCar Stage 4 does not contain the required three findings")
    destination.mkdir()
    names = ["stage2_metadata.enriched.json", "stage4_findings.json", "static_interface_graph.json",
             "stage5_impact_idle.json", "stage5_impact_cmd_vel_estop.json",
             "stage5_graph_idle.json", "stage5_graph_cmd_vel_estop.json", "scts_scores.json"]
    sources = {name: original / name for name in names}
    for scenario in ("idle", "cmd_vel_estop"):
        sources[f"picar_runtime_graph_{scenario}.json"] = source / f"output/picar_runtime_graph_{scenario}.json"
    sources["picar_node_package_map.json"] = source / "config/picar_node_package_map.json"
    for scenario in ("a_idle", "b_cmd_vel_estop"):
        name = f"scenario_{scenario}_metadata.yaml"
        sources[name] = ROOT / "tests/data/seyeon_notion" / name
    sources["critical_interfaces_capture.yaml"] = source / "config/critical_interfaces.yaml"
    sources["critical_interfaces_postfix.yaml"] = ROOT / "config/critical_interfaces.yaml"
    manifest = {}
    for name, path in sources.items():
        shutil.copyfile(path, destination / name)
        manifest[name] = {"source": str(path), "sha256": digest(path)}
    for scenario in ("idle", "cmd_vel_estop"):
        raw = source / f"evidence/picar_bridge_{scenario}"
        if raw.is_dir():
            shutil.copytree(raw, destination / "raw_evidence" / scenario)
    write(destination / "PROVENANCE.json", {"source_workspace": str(source), "crg_commit": BASE_COMMIT,
          "required_findings": sorted(REQUIRED_FINDINGS), "files": manifest,
          "scenario_metadata_source": "Supplied Notion copies; runtime copies verified byte-identical to VM originals"})
    checksums = {str(path.relative_to(destination)): digest(path)
                 for path in sorted(destination.rglob("*")) if path.is_file()}
    (destination / "SHA256SUMS.txt").write_text("".join(f"{sha}  {name}\n" for name, sha in checksums.items()))
    with tarfile.open(archive, "x:gz") as bundle:
        bundle.add(destination, arcname=destination.name)
    with tarfile.open(archive, "r:gz") as bundle:
        for name, sha in checksums.items():
            payload = bundle.extractfile(destination.name + "/" + name).read()
            if hashlib.sha256(payload).hexdigest() != sha:
                raise ValueError("PiCar bundle integrity mismatch: " + name)
    result = {"path": str(archive), "sha256": digest(archive), "verified_files": len(checksums), "finding_ids": sorted(ids)}
    write(out / "picar_handoff.json", result)
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)


def run(source, out):
    if out.exists():
        raise FileExistsError("Result directory already exists; choose a new --output")
    out.mkdir(parents=True)
    header("0. 환경")
    verify_worktree()
    snapshot = source_snapshot(source)
    write(out / "original_input_hashes.json", snapshot)
    originals_match(source)
    header("1. 단위 테스트")
    for pattern in ("test_*reconcile*.py", "test_analysis_mode.py", "test_nav2_seyeon.py"):
        command([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", pattern])
    header("2. 재희 수정 전·후 그래프")
    frozen = ROOT / "evidence/week2_crg_semantics"
    for version in ("prefix", "postfix"):
        shutil.copyfile(frozen / f"graph_{version}.json", out / f"graph_{version}.json")
        print(f"{version} 경로: {frozen / f'graph_{version}.json'}")
        print(f"{version} SHA-256: {digest(out / f'graph_{version}.json')}")
    if digest(out / "graph_postfix.json") != POST_SHA:
        raise ValueError("Postfix graph hash differs from Jaehee's announcement")
    print("postfix 해시: 재희 공지와 일치")
    header("3. 수정 전후 엣지 집합")
    graphs = {v: read(out / f"graph_{v}.json") for v in ("prefix", "postfix")}
    edges = {v: {(e["src"], e["dst"], e["kind"]) for e in graphs[v]["edges"]} for v in graphs}
    for version, graph in graphs.items():
        print(f"{version}: 전체 엣지 {len(graph['edges'])}")
    print(f"수정 전후 엣지 집합 차이: 전에만 {len(edges['prefix'] - edges['postfix'])} / 후에만 {len(edges['postfix'] - edges['prefix'])}")
    if edges["prefix"] != edges["postfix"]:
        raise ValueError("Frozen interface edge sets differ")
    header("4. Nav2 대조 4벌")
    nav = ROOT / "tests/data/seyeon_nav2"
    reports = {}
    for version in graphs:
        for scenario in ("nav2_idle", "nav2_navigating"):
            name = f"nav2_{version}_{scenario}"
            reports[name] = reconcile(out / f"graph_{version}.json", nav / f"{scenario}_runtime_graph.json",
                                      nav / "node_package_map.json", nav / f"{scenario}_metadata.yaml",
                                      out / name, nav / "effective_remappings.json")
    for scenario in ("nav2_idle", "nav2_navigating"):
        a, b = (reports[f"nav2_{v}_{scenario}"] for v in ("prefix", "postfix"))
        for key in ("summary", "edges", "runtime_only", "runtime_only_outside_static_packages"):
            if comparable(a[key]) != comparable(b[key]):
                raise ValueError(f"Prefix/postfix reconciliation differs: {scenario} {key}")
        print(f"prefix/postfix 동일: {scenario}")
    header("5. Nav2 미해결·미관측")
    report = reports["nav2_prefix_nav2_navigating"]
    for reason in ("mapping_unresolved", "not_observed_in_partial_capture"):
        rows = [row for row in report["edges"] if row["reason"] == reason]
        print(reason, len(rows), dict(Counter(row["static_node"] for row in rows)))
    header("6. PiCar A·B 대조")
    picar = ROOT / "tests/data/seyeon_notion"
    for runtime, scenario in (("idle", "a_idle"), ("cmd_vel_estop", "b_cmd_vel_estop")):
        reports[f"picar_{runtime}"] = reconcile(source / "output/picar-b/static_interface_graph.json",
             source / f"output/picar_runtime_graph_{runtime}.json", source / "config/picar_node_package_map.json",
             picar / f"scenario_{scenario}_metadata.yaml", out / f"picar_{runtime}")
    header("7. 재희 PiCar 원본 묶음")
    make_picar_bundle(source, out)
    check_source(source, snapshot)
    conditions = {"crg_commit": BASE_COMMIT, "runtime_capture": "2026-10-10_extended_run03",
                  "static_build_condition_reported": "15/40; team-reported restored provenance",
                  "runtime_installed_packages": 38, "runtime_declared_packages": 40,
                  "runtime_profile": "extended20", "human_mapping_approval": None,
                  "comparison_type": "cross-condition scenario-bounded endpoint confirmation"}
    write(out / "conditions.json", conditions)
    write(out / "run_complete.json", {"completed_at": datetime.now(ZoneInfo("Asia/Seoul")).isoformat(),
          "reports": {name: {"summary": report["summary"], "runtime_only": len(report["runtime_only"]),
          "runtime_only_outside_static_packages": len(report["runtime_only_outside_static_packages"])}
          for name, report in reports.items()}, "conditions": conditions})
    print("Nav2 4벌 + PiCar A·B + PiCar 원본 묶음: 완료", flush=True)


def finish(source, out, push):
    if not (out / "run_complete.json").is_file():
        raise ValueError("Complete week2_run before finish")
    header("1. 작업트리")
    verify_worktree()
    header("2. 기존 입력 보존")
    check_source(source, read(out / "original_input_hashes.json"))
    header("3. analysis_mode 통합")
    command([sys.executable, "-m", "pytest", "tests/unit/test_analysis_mode_integration.py", "tests/test_analysis_mode.py", "-q"])
    print("적용 완료: Stage 5 네 분류 + legacy 보존 + 모델 직렬화 호환")
    header("4. PiCar 실입력 Stage 5 확인")
    for scenario in ("idle", "cmd_vel_estop"):
        runtime = source / f"output/picar_runtime_graph_{scenario}.json"
        target = out / f"stage5_picar_{scenario}_integrated.json"
        command([sys.executable, ROOT / "scripts/run_stage5.py", "--stage2", source / "output/picar-b/stage2_metadata.enriched.json",
                 "--findings", source / "output/picar-b/stage4_findings.json", "--critical-config", ROOT / "config/critical_interfaces.yaml",
                 "--mode", "hybrid", "--runtime-graph", runtime, "--output", target])
        data = read(target)
        print(f"{scenario}: analysis_mode = {data['analysis_mode']}  legacy = {data['analysis_mode_legacy']}")
        if data["analysis_mode"] != "runtime_observed_only" or data["analysis_mode_legacy"] != "hybrid":
            raise ValueError("PiCar input analysis-mode verification failed")
        command([sys.executable, ROOT / "scripts/analysis_mode.py", target, "--runtime-graph", runtime])
    header("5. 전체 테스트·검사")
    unit_xml = out / "pytest_unit_reconcile.xml"
    command([sys.executable, "-m", "pytest", "tests/unit", "tests/test_reconcile_runtime.py",
             "tests/test_analysis_mode.py", "tests/test_nav2_seyeon.py", "-q", "--junitxml", unit_xml])
    baseline = Path("/home/swubom/ros2_sbom_crg_semantics_week2")
    if command(["git", "rev-parse", "HEAD"], capture=True, cwd=baseline) != BASE_COMMIT:
        raise ValueError("Full-suite baseline is not the approved CRG commit")
    if subprocess.check_output(["git", "status", "--porcelain=v1"], cwd=baseline).strip():
        raise ValueError("Baseline worktree is not clean")
    baseline_xml, current_xml = out / "pytest_baseline_full.xml", out / "pytest_current_full.xml"
    command([sys.executable, "-m", "pytest", "-q", "--junitxml", baseline_xml], cwd=baseline, allowed_codes=(0, 1))
    command([sys.executable, "-m", "pytest", "-q", "--junitxml", current_xml], allowed_codes=(0, 1))
    baseline_audit, current_audit = pytest_audit(baseline_xml), pytest_audit(current_xml)
    if current_audit["failures"] != baseline_audit["failures"]:
        raise ValueError("New or changed full-suite test failures")
    write(out / "test_audit.json", {"baseline_commit": BASE_COMMIT, "baseline": baseline_audit,
          "current": current_audit, "new_failures": [], "unit_and_reconciliation_suite": pytest_audit(unit_xml)})
    print(f"전체 범위: 기준본 {baseline_audit['passed']} passed / {len(baseline_audit['failures'])} failed; 통합본 {current_audit['passed']} passed / {len(current_audit['failures'])} failed")
    print("기존 S8 평가 실패 3건 동일; 신규 실패 0건. 전체 범위 실패는 test_audit.json에 기록.")
    command([sys.executable, "-m", "ruff", "check", "--select", "F", "scripts/analysis_mode.py",
             "scripts/reconcile_runtime.py", "scripts/run_stage5.py", "ros2_sbom/models/impact.py",
             "tools_week2/run_week2.py", "tests/unit/test_analysis_mode_integration.py"])
    command(["git", "diff", "--check"])
    check_source(source, read(out / "original_input_hashes.json"))
    header("7. 재희 SCTS 작업 준비")
    crg = Path("/home/swubom/crg_week2")
    if crg.exists():
        if command(["git", "rev-parse", "HEAD"], capture=True, cwd=crg) != BASE_COMMIT:
            raise ValueError("Existing crg_week2 points to a different commit")
    else:
        command(["git", "worktree", "add", "--detach", crg, BASE_COMMIT])
    print("SCTS 코드: ros2_sbom/report/scts_calculator.py (SCTSCalculator.run)")
    print("팀 공지 수정 전 값: final SCTS 0.602 / behavior_trust 0.320 / impact_trust 0.789")
    print("수정 후 SCTS: 재희 재측정 대기")
    frozen_text = (ROOT / "evidence/week2_crg_semantics/comparison.md").read_text()
    print("Nav2 frozen 입력 해시와 현재 VM 입력:")
    for name, line_prefix in (("stage2_metadata.enriched.json", "- Stage 2 SHA-256:"), ("stage4_findings.json", "- Stage 4 SHA-256:")):
        expected = next(line.split('`')[1] for line in frozen_text.splitlines() if line.startswith(line_prefix))
        actual = digest(source / "output/nav2" / name)
        print(f"{name}: frozen={expected} VM={actual} 일치={expected == actual}")
    write(out / "finish_checks.json", {"integration_verified": True, "original_inputs_preserved": True,
          "scts_remeasurement": "assigned_to_jaehee", "crg_worktree": str(crg), "base_commit": BASE_COMMIT})
    header("6. 커밋·푸시")
    paths = ["scripts/__init__.py", "scripts/analysis_mode.py", "scripts/reconcile_runtime.py", "scripts/run_stage5.py",
             "ros2_sbom/models/impact.py", "tests/test_analysis_mode.py", "tests/test_reconcile_runtime.py",
             "tests/test_nav2_seyeon.py", "tests/unit/test_analysis_mode_integration.py",
             "tests/unit/test_week2_workflow.py",
             "tests/data/seyeon_notion", "tests/data/seyeon_nav2",
             "tools_week2/README.md", "tools_week2/run_week2.py",
             "tools_week2/week2_run.sh", "tools_week2/week2_finish.sh", str(out.relative_to(ROOT))]
    command(["git", "add", "-f", "--", *paths])
    # Supplied raw fixtures and JUnit failure traces retain their original bytes.
    command(["git", "diff", "--cached", "--check", "--", ".",
             ":(exclude)tests/data/seyeon_notion/**",
             ":(exclude)evidence/week2_reconcile/pytest_*.xml"])
    command(["git", "diff", "--cached", "--stat"])
    command(["git", "commit", "-m", "feat(week2): reconcile Nav2/PiCar captures and integrate four analysis modes"])
    if push:
        command(["git", "push", "-u", "origin", "HEAD:refs/heads/feature/week2-reconcile"])
        head = command(["git", "rev-parse", "HEAD"], capture=True)
        remote = command(["git", "ls-remote", "--heads", "origin", "refs/heads/feature/week2-reconcile"], capture=True).split()[0]
        if head != remote:
            raise ValueError("Pushed branch head verification failed")
    print("마무리 완료", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("run", "finish"))
    parser.add_argument("--source-root", type=Path, default=Path("/home/swubom/ros2_sbom_project"))
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/week2_reconcile")
    parser.add_argument("--push", action="store_true", help="Publish the explicitly requested new branch")
    args = parser.parse_args()
    source, out = args.source_root.resolve(), args.output.resolve()
    if source == ROOT or not out.is_relative_to(ROOT) or out == ROOT:
        raise ValueError("Source must be separate; output must be a dedicated folder in the new worktree")
    if args.step == "run":
        run(source, out)
    else:
        finish(source, out, args.push)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
