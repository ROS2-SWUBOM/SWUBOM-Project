#!/usr/bin/env python3
"""
워크스페이스 1개에 대해 Stage 1 → 5 전체 파이프라인을 output/<ws_id>/ 로 실행한다.

기본 output/ 을 덮어쓰지 않으므로 여러 워크스페이스를 나란히 보관할 수 있고,
dashboard 는 output/<ws_id>/ 를 워크스페이스별 데이터 소스로 사용한다.

사용:
  source .venv/bin/activate && source /opt/ros/humble/setup.bash
  python scripts/run_workspace_pipeline.py --ws-id turtlebot4 --workspace ~/ws/turtlebot4 \\
      --product-name "TurtleBot4"
  # --workspace 는 src/ 와 install/ 을 가진 colcon 워크스페이스 루트 (colcon build 완료 상태)
  # --skip-build 를 빼면 colcon build 를 먼저 수행한다 (기본: 빌드 안 함)

산출물 (output/<ws_id>/):
  stage1_metadata.json · stage2_metadata.json · stage2_metadata.enriched.json
  static_interface_graph.json · ros2_sbom.nis.cdx.json · ros2_sbom.enriched.cdx.json
  nis_compliance_report.json · stage4_findings.json · cve_findings.json
  stage5_impact.json · scts_report.json · scts_scores.json · security_report.{md,json}
  + experiments/workspaces/<ws_id>/summary.json
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable


def run(step: str, cmd: list[str], cwd: Path | None = None, env: dict | None = None) -> bool:
    print(f"\n━━ {step} ━━\n$ {' '.join(str(c) for c in cmd)}", flush=True)
    t0 = time.time()
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, env=env)
    print(f"── {step}: {'OK' if r.returncode == 0 else f'FAILED ({r.returncode})'} · {time.time()-t0:.1f}s", flush=True)
    return r.returncode == 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ws-id", required=True, help="워크스페이스 식별자 (output/<ws_id>/, experiments/workspaces/<ws_id>/)")
    ap.add_argument("--workspace", required=True, help="colcon 워크스페이스 루트 (src/, install/)")
    ap.add_argument("--product-name", default=None, help="NIS ⑥ Product Name (기본: ws-id)")
    ap.add_argument("--product-version", default="ROS 2 Humble")
    ap.add_argument("--output-dir", default=None, help="기본 output/<ws_id>")
    ap.add_argument("--build", action="store_true", help="colcon build 를 먼저 수행 (실패 패키지는 건너뜀)")
    ap.add_argument("--write-baseline", action="store_true", help="Stage 1 을 2-pass 로: baseline 기록 후 다시 수집해 무결성 matched 판정 활성화")
    ap.add_argument("--no-llm", action="store_true", default=True)
    ap.add_argument("--continue-on-error", action="store_true", help="단계 실패 시에도 다음 단계 시도")
    args = ap.parse_args()

    ws = Path(args.workspace).expanduser().resolve()
    src, install = ws / "src", ws / "install"
    out = Path(args.output_dir).expanduser() if args.output_dir else ROOT / "output" / args.ws_id
    out.mkdir(parents=True, exist_ok=True)
    product = args.product_name or args.ws_id
    env = dict(os.environ)
    env.setdefault("PYTHONPATH", str(ROOT))

    steps_ok: dict[str, bool] = {}

    def step(name: str, cmd: list, **kw) -> bool:
        ok = run(name, cmd, **kw)
        steps_ok[name] = ok
        if not ok and not args.continue_on_error:
            print(f"\n[중단] {name} 실패 — --continue-on-error 로 강행 가능")
            sys.exit(2)
        return ok

    if args.build:
        if not src.exists():
            sys.exit(f"src 없음: {src}")
        step("colcon build", ["colcon", "build", "--symlink-install", "--continue-on-error",
                              "--cmake-args", "-DCMAKE_BUILD_TYPE=Release", "--event-handlers", "console_cohesion+"],
             cwd=ws, env=env)
    if not install.exists():
        sys.exit(f"install/ 없음: {install} — 먼저 colcon build (또는 --build)")

    # Stage 1 — 수집
    cmd = [PY, ROOT / "scripts/run_stage1.py", "--workspace-src", src, "--install-dir", install, "--output-dir", out]
    if args.write_baseline:
        # baseline 은 data/baselines/ 에 기록된 뒤 다음 수집에서 대조된다 → 기록 1회 + 대조 1회 (2-pass)
        step("Stage 1 baseline 기록", cmd + ["--write-baseline"], env=env)
    step("Stage 1 수집", cmd, env=env)

    # Stage 2 — 분류
    s1, s2 = out / "stage1_metadata.json", out / "stage2_metadata.json"
    cmd = [PY, ROOT / "scripts/run_stage2.py", "--input", s1, "--output", s2]
    if args.no_llm:
        cmd.append("--no-llm")
    step("Stage 2 분류", cmd, env=env)

    # Stage 2.5 — 정적 인터페이스 추출 (stage2.enriched + 그래프)
    s2e, graph = out / "stage2_metadata.enriched.json", out / "static_interface_graph.json"
    step("정적 인터페이스 추출", [PY, ROOT / "scripts/extract_static_interfaces.py", "--stage2", s2,
                                "--output", graph, "--emit-stage2", s2e, "--src-root", src], env=env)
    stage2_for_sbom = s2e if s2e.exists() else s2

    # Stage 3 — SBOM + CVE + NIS
    cdx = out / "ros2_sbom.nis.cdx.json"
    step("Stage 3 SBOM·NIS", [PY, ROOT / "scripts/run_stage3.py", "--input", stage2_for_sbom, "--output", cdx,
                              "--product-name", product, "--product-version", args.product_version], env=env)
    if cdx.exists():
        shutil.copyfile(cdx, out / "ros2_sbom.enriched.cdx.json")   # export_workspace_summary 호환

    # Stage 4 — 행위 진단
    s4 = out / "stage4_findings.json"
    step("Stage 4 행위 진단", [PY, ROOT / "scripts/run_stage4.py", "--stage2", stage2_for_sbom, "--out", s4], env=env)

    # CVE (pip 계열 OSV 조회)
    cve = out / "cve_findings.json"
    step("CVE 매칭", [PY, ROOT / "scripts/run_stage_cve.py", "--stage2", stage2_for_sbom, "--out", cve], env=env)

    # Stage 5 — 도달성
    s5 = out / "stage5_impact.json"
    cmd = [PY, ROOT / "scripts/run_stage5.py", "--stage2", stage2_for_sbom, "--findings", s4, "--output", s5]
    if graph.exists():
        cmd += ["--mode", "hybrid", "--runtime-graph", graph]
    step("Stage 5 도달성", cmd, env=env)

    # Stage 4.5 — 패키지별 SCTS, 최종 SCTS 점수
    step("Stage 4.5 SCTS 집계", [PY, ROOT / "scripts/run_stage4_5.py", "--stage2", stage2_for_sbom,
                                 "--impact", s5, "--output", out / "scts_report.json"], env=env)
    step("SCTS 최종·보안 리포트", [PY, ROOT / "scripts/generate_pdf_report.py", "--stage2", stage2_for_sbom,
                                   "--findings", s4, "--impact", s5, "--output-dir", out, "--no-pdf"], env=env)

    # 요약 (커밋 가능한 experiments/workspaces/<id>/summary.json)
    step("워크스페이스 요약", [PY, ROOT / "scripts/export_workspace_summary.py", "--name", args.ws_id,
                               "--output-dir", out], env=env)

    # 메타 기록 — 대시보드 export 가 읽는다
    meta = {
        "ws_id": args.ws_id, "product_name": product, "product_version": args.product_version,
        "workspace": str(ws), "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "steps": steps_ok,
    }
    (out / "workspace_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    failed = [k for k, v in steps_ok.items() if not v]
    print(f"\n완료: {out}  (실패 단계: {failed or '없음'})")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
