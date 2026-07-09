#!/usr/bin/env python3
"""
experiments/stage5/measure_cpp_extraction.py

Step 3 — C++ 추출기를 실제 Nav2 소스 전체에 돌려 '정직한' 커버리지를 측정한다.

⚠️ v2 (적대적 검증 반영): 초기 버전은 숫자를 3겹으로 부풀렸다.
    (1) 파일별 occurrence 합산 = 중복 카운트
    (2) 테스트/예제 디렉터리를 실제 Nav2 인터페이스로 착각
    (3) 문자열 연결 조각("clear_around_" + layer)을 토픽으로 오인
  이 버전은 raw→unique→production→clean 깔때기로 각 단계 손실을 드러낸다.

측정하는 것:
  - 소스를 찾은 패키지 / cpp·hpp 파일 수 (테스트 제외)
  - 리터럴 토픽: raw → 중복제거 → 테스트제외 → 문법필터 (깔때기)
  - type_only(타입만) 고유 수, 고유 메시지 타입, 노드 귀속 실패 수

측정하지 '않는' 것:
  - 진짜 recall(전체 인터페이스 대비) — runtime GT 부재. '추출 수'만 보고.
  - clean 통과 = '정답' 아님. frame_id/param 이 토픽 문법을 통과할 수 있음(수동 라벨 필요).

사용:
    python experiments/stage5/measure_cpp_extraction.py
        [--stage2 output/stage2_metadata.json] [--src-root ~/ros2_ws/src/navigation2]
        [--include-tests]   # 기본은 테스트/예제 제외
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from ros2_sbom.collectors.cpp_ros_interface_extractor import extract_from_cpp_source

_TEST_MARKERS = ("/test", "/tests", "/example", "/examples", "benchmark", "/gtest")
# ROS 토픽/서비스/액션 이름 문법: (~|/)? 로 시작, 글자로 시작, 끝이 '_' 면 연결조각으로 간주
_TOPIC_RE = re.compile(r"~?/?[A-Za-z][A-Za-z0-9_/]*$")


def is_test_path(path: Path) -> bool:
    s = str(path).lower()
    return any(m in s for m in _TEST_MARKERS)


def is_valid_topic(name: str | None) -> bool:
    """토픽 문법 통과 + 연결조각(_로 시작/끝) 배제."""
    if not name or name.startswith("_") or name.endswith("_"):
        return False
    return bool(_TOPIC_RE.fullmatch(name))


def find_source_dir(pkg: dict, src_root: Path) -> Path | None:
    rs = pkg.get("runtime_surface", {}) or {}
    for x in rs.get("plugin_xml_files", []) or []:
        m = re.search(r"(.*/src/navigation2/[^/]+)/", str(x))
        if m and Path(m.group(1)).is_dir():
            return Path(m.group(1))
    cand = src_root / pkg.get("name", "")
    return cand if cand.is_dir() else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage2", type=Path, default=Path("output/stage2_metadata.json"))
    ap.add_argument("--src-root", type=Path,
                    default=Path.home() / "ros2_ws" / "src" / "navigation2")
    ap.add_argument("--out", type=Path,
                    default=Path("output/_audit/cpp_extraction_report.json"))
    ap.add_argument("--include-tests", action="store_true",
                    help="테스트/예제 디렉터리도 포함(기본 제외)")
    args = ap.parse_args()

    stage2 = json.loads(args.stage2.read_text())
    pkgs = stage2.get("packages", [])

    n_located = n_nosrc = 0
    n_files_scanned = n_files_test_skipped = 0
    files_iface_no_node = 0

    raw_literal: list[str] = []          # 중복 포함 (깔때기 top)
    prod_literal: list[str] = []         # 테스트 제외, 중복 포함
    prod_type_only_types: list[str] = []
    message_types: set[str] = set()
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
        pkg_topics: set[str] = set()
        pkg_types: set[str] = set()
        pkg_node = None

        for f in files:
            is_test = is_test_path(f)
            if is_test and not args.include_tests:
                n_files_test_skipped += 1
                continue
            n_files_scanned += 1
            try:
                r = extract_from_cpp_source(f.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                continue
            pkg_node = pkg_node or r["node_name"]
            if r["interfaces"] and not r["node_name"]:
                files_iface_no_node += 1
            for i in r["interfaces"]:
                if i["tier"] == "literal":
                    raw_literal.append(i["topic"])
                    prod_literal.append(i["topic"])
                    pkg_topics.add(i["topic"])
                else:
                    prod_type_only_types.append(i["message_type"])
                message_types.add(i["message_type"])
                pkg_types.add(i["message_type"])

        per_pkg.append({
            "package": name, "node": pkg_node,
            "unique_topics": sorted(pkg_topics),
            "clean_topics": sorted(t for t in pkg_topics if is_valid_topic(t)),
            "message_types": sorted(pkg_types),
        })

    # ── 깔때기: raw → unique → clean ──
    unique_prod = sorted(set(prod_literal))
    clean_prod = sorted(t for t in unique_prod if is_valid_topic(t))
    noise_prod = sorted(set(unique_prod) - set(clean_prod))

    report = {
        "coverage": {
            "packages_total": len(pkgs),
            "packages_source_located": n_located,
            "packages_source_missing": n_nosrc,
            "files_scanned": n_files_scanned,
            "files_test_skipped": n_files_test_skipped,
        },
        "literal_topic_funnel": {
            "raw_occurrences": len(raw_literal),
            "unique_after_dedup": len(set(raw_literal)),
            "unique_production_non_test": len(unique_prod),
            "clean_valid_topic_syntax": len(clean_prod),
            "noise_filtered": len(noise_prod),
        },
        "extraction_honest": {
            "clean_production_topics": len(clean_prod),
            "type_only_unique_types": len(set(prod_type_only_types)),
            "unique_message_types": len(message_types),
            "files_interface_without_node": files_iface_no_node,
        },
        "before_after": {
            "before_explicit_interface_edges": 0,
            "before_keyword_ratio": "100%",
            "after_source_derived_topics": len(clean_prod),
        },
        "honest_caveats": [
            "clean_valid_topic_syntax 는 '문법 통과'지 '정답' 아님 — frame_id/param 이 섞일 수 있어 수동 라벨 필요.",
            "files_interface_without_node 는 C++ 파일≠노드 구조 문제 — Step4 노드 귀속 설계 전제.",
            "type_only 는 토픽 미해소(파라미터화) — Tier3 별도 스프린트.",
            "진짜 recall 은 runtime GT 부재로 미측정.",
        ],
        "noise_examples": noise_prod[:15],
        "clean_topic_examples": clean_prod[:20],
        "per_package": per_pkg,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False))

    c, fn, e = report["coverage"], report["literal_topic_funnel"], report["extraction_honest"]
    print("=" * 72)
    print("C++ 추출 실측 (Step 3 v2) — 부풀리기 제거 정직 버전")
    print("=" * 72)
    print(f"  소스 찾은 패키지  : {c['packages_source_located']}/{c['packages_total']} "
          f"(못찾음 {c['packages_source_missing']})")
    print(f"  스캔 파일         : {c['files_scanned']} (테스트/예제 {c['files_test_skipped']}개 제외)")
    print("-" * 72)
    print("  리터럴 토픽 깔때기 (부풀리기가 어디서 생겼나):")
    print(f"    raw occurrence          : {fn['raw_occurrences']}")
    print(f"    → 중복 제거             : {fn['unique_after_dedup']}")
    print(f"    → 테스트 제외(프로덕션) : {fn['unique_production_non_test']}")
    print(f"    → 문법 필터(clean)      : {fn['clean_valid_topic_syntax']}   ← 정직한 숫자")
    print(f"       (노이즈 {fn['noise_filtered']}개 제거: {report['noise_examples'][:6]})")
    print("-" * 72)
    print(f"  [정직 headline] 소스 근거 토픽 : {e['clean_production_topics']}  (before: 0)")
    print(f"  type_only(토픽 미해소) 타입    : {e['type_only_unique_types']}")
    print(f"  ⚠️ 노드 귀속 실패 파일         : {e['files_interface_without_node']} (Step4 전제 문제)")
    print(f"\n  리포트: {args.out}")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
