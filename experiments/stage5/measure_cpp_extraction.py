#!/usr/bin/env python3
"""
experiments/stage5/measure_cpp_extraction.py

Step 3 — C++ 추출기를 실제 Nav2 소스 전체에 돌려 '정직한' 커버리지를 측정한다.

측정하는 것 (과장 없이):
  - 소스를 찾은 패키지 / cpp·hpp 파일 수
  - 추출된 인터페이스: literal(토픽까지) vs type_only(타입만)
  - 고유 메시지 타입, 노드명 추출 수
  - 리터럴 토픽 수  ← 실제 Nav2에선 파라미터화라 0에 가까울 것으로 예상

측정하지 '않는' 것 (denominator 없음):
  - 진짜 recall(전체 인터페이스 대비 비율) — 실제 인터페이스 GT(runtime)가 없으므로
    "type-inferred N개 추출"까지만 정직하게 보고한다.

사용:
    python experiments/stage5/measure_cpp_extraction.py [--stage2 output/stage2_metadata.json]
                                                        [--src-root ~/ros2_ws/src/navigation2]
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from ros2_sbom.collectors.cpp_ros_interface_extractor import extract_from_cpp_source


def find_source_dir(pkg: dict, src_root: Path) -> Path | None:
    """패키지의 소스 디렉터리를 찾는다: plugin_xml 앵커 → 이름 매칭."""
    rs = pkg.get("runtime_surface", {}) or {}
    for x in rs.get("plugin_xml_files", []) or []:
        m = re.search(r"(.*/src/navigation2/[^/]+)/", str(x))
        if m:
            p = Path(m.group(1))
            if p.is_dir():
                return p
    cand = src_root / pkg.get("name", "")
    return cand if cand.is_dir() else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage2", type=Path, default=Path("output/stage2_metadata.json"))
    ap.add_argument("--src-root", type=Path,
                    default=Path.home() / "ros2_ws" / "src" / "navigation2")
    ap.add_argument("--out", type=Path,
                    default=Path("output/_audit/cpp_extraction_report.json"))
    args = ap.parse_args()

    stage2 = json.loads(args.stage2.read_text())
    pkgs = stage2.get("packages", [])

    n_located = n_nosrc = n_cpp_files = 0
    pkgs_with_iface = 0
    total_literal = total_type_only = 0
    message_types: set[str] = set()
    node_names = 0
    per_pkg = []

    for pkg in pkgs:
        name = pkg.get("name", "?")
        srcdir = find_source_dir(pkg, args.src_root)
        if srcdir is None:
            n_nosrc += 1
            per_pkg.append({"package": name, "source": None})
            continue
        n_located += 1

        files = list(srcdir.rglob("*.cpp")) + list(srcdir.rglob("*.hpp"))
        n_cpp_files += len(files)
        pkg_literal = pkg_type_only = 0
        pkg_node = None
        pkg_types: set[str] = set()

        for f in files:
            try:
                r = extract_from_cpp_source(f.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                continue
            pkg_node = pkg_node or r["node_name"]
            for t in r["message_types"]:
                pkg_types.add(t)
            for iface in r["interfaces"]:
                if iface["tier"] == "literal":
                    pkg_literal += 1
                else:
                    pkg_type_only += 1

        if pkg_literal or pkg_type_only:
            pkgs_with_iface += 1
        if pkg_node:
            node_names += 1
        total_literal += pkg_literal
        total_type_only += pkg_type_only
        message_types |= pkg_types
        per_pkg.append({
            "package": name, "cpp_files": len(files), "node": pkg_node,
            "literal_topics": pkg_literal, "type_only": pkg_type_only,
            "message_types": sorted(pkg_types),
        })

    report = {
        "coverage": {
            "packages_total": len(pkgs),
            "packages_source_located": n_located,
            "packages_source_missing": n_nosrc,
            "cpp_hpp_files_scanned": n_cpp_files,
        },
        "extraction": {
            "packages_with_interface": pkgs_with_iface,
            "node_names_extracted": node_names,
            "interfaces_literal_topic": total_literal,   # Tier2 성공
            "interfaces_type_only": total_type_only,     # Tier1 만 (토픽 미해소)
            "unique_message_types": len(message_types),
        },
        "before_after": {
            "before_explicit_interface_edges": 0,        # measure_real_nav2 실측
            "before_keyword_ratio": "100%",
            "after_type_inferred_interfaces": total_literal + total_type_only,
            "after_literal_topics_resolved": total_literal,
        },
        "honest_caveats": [
            "type_only 는 토픽 이름 미해소(타입만). 실제 도달성 연결엔 type→interface 매핑(Step4) 또는 Tier3 필요.",
            "literal_topics 가 0/저조하면 실제 Nav2 토픽은 여전히 파라미터화 = Tier3 미구현 한계.",
            "진짜 recall(전체 인터페이스 대비)은 runtime GT 부재로 미측정. '추출 수'만 보고.",
        ],
        "per_package": per_pkg,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False))

    c, e = report["coverage"], report["extraction"]
    print("=" * 70)
    print("C++ 추출 실측 (Step 3) — 정직한 커버리지")
    print("=" * 70)
    print(f"  소스 찾은 패키지     : {c['packages_source_located']}/{c['packages_total']} "
          f"(못찾음 {c['packages_source_missing']})")
    print(f"  스캔한 cpp/hpp 파일  : {c['cpp_hpp_files_scanned']}")
    print(f"  인터페이스 있는 pkg  : {e['packages_with_interface']}")
    print(f"  노드명 추출          : {e['node_names_extracted']}")
    print(f"  고유 메시지 타입     : {e['unique_message_types']}")
    print("-" * 70)
    print(f"  [Tier1] type_only(타입만)   : {e['interfaces_type_only']}")
    print(f"  [Tier2] literal(토픽까지)   : {e['interfaces_literal_topic']}  ← 실제 토픽 해소")
    print("-" * 70)
    total = e["interfaces_type_only"] + e["interfaces_literal_topic"]
    lit_pct = (e["interfaces_literal_topic"] / total * 100) if total else 0.0
    print(f"  before: explicit 0, keyword 100%")
    print(f"  after : type-inferred {total}개, 그중 토픽해소 {e['interfaces_literal_topic']} "
          f"({lit_pct:.0f}%)")
    print(f"\n  → 리포트: {args.out}")
    print("=" * 70)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
