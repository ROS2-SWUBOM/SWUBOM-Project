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
  - type_only(타입만) 고유 수, 고유 메시지 타입
  - 노드 소유권 분류 (아래)

⚠️ v3: '노드 귀속 실패' 지표 정정.
    이전 버전은 파일 단위로 "인터페이스는 있는데 그 파일에 Node(\"이름\") 이 없다"를
    세어 59건을 '실패'로 보고했다. 이는 두 가지 이유로 오해를 유발한다.
      (1) 추출기는 이미 패키지 단위로 여러 파일을 훑어 노드명을 해소한다 → 파일 단위는 과장.
      (2) ROS2 C++ 플러그인/라이브러리는 자기 노드를 소유하지 않는다. 호스트
          (controller_server 등)가 node 를 주입하고 플러그인은 node->create_publisher(...)
          를 호출한다. 즉 node=None 은 '실패'가 아니라 설계상 정상이다.
    그래서 패키지 단위 3분류로 바꾼다: 노드 보유 / 노드 미소유(플러그인·라이브러리, 정상)
    / 진짜 귀속 실패(독립 실행파일이 있는데도 노드명 미검출).
    도달성에는 영향이 없다 — merge_cpp_into_stage2 는 node_name 을 사용하지 않는다.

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

from ros2_sbom.collectors.cpp_ros_interface_extractor import (
    build_type_scope, extract_from_cpp_source,
)

_TEST_MARKERS = ("/test", "/tests", "/example", "/examples", "benchmark", "/gtest")
# ROS 토픽/서비스/액션 이름 문법: (~|/)? 로 시작, 글자로 시작, 끝이 '_' 면 연결조각으로 간주
_TOPIC_RE = re.compile(r"~?/?[A-Za-z][A-Za-z0-9_/]*$")

# 이 매크로가 있으면 그 패키지는 호스트 노드에 로드되는 플러그인/노드 라이브러리다
# (자기 노드를 소유하지 않음 → node=None 이 정상).
_PLUGIN_MARKERS = ("PLUGINLIB_EXPORT_CLASS", "BT_REGISTER_NODES")
# 비테스트 .cpp 의 main() = 독립 실행 노드를 가진다는 신호
_MAIN_RE = re.compile(r"\bint\s+main\s*\(")

# 노드 소유권 분류
OWN_HAS_NODE = "has_node"                  # 노드명 검출됨
OWN_PLUGIN = "plugin_no_own_node"          # 플러그인 → 노드 미소유 (정상)
OWN_LIBRARY = "library_no_own_node"        # 라이브러리(main 없음) → 노드 미소유 (정상)
OWN_FAILURE = "genuine_attribution_failure"  # 독립 실행파일이 있는데 노드명 미검출 (진짜 실패)
OWN_NO_IFACE = "no_interfaces"             # 추출물 자체 없음 (무관)


def is_test_path(path: Path) -> bool:
    s = str(path).lower()
    return any(m in s for m in _TEST_MARKERS)


def is_valid_topic(name: str | None) -> bool:
    """토픽 문법 통과 + 연결조각(_로 시작/끝) 배제."""
    if not name or name.startswith("_") or name.endswith("_"):
        return False
    return bool(_TOPIC_RE.fullmatch(name))


def _classify_ownership(has_iface: bool, node: str | None,
                        is_plugin: bool, has_main: bool) -> str:
    """패키지의 노드 소유권 분류.

    node=None 을 무조건 '실패'로 보지 않는다. ROS2 C++ 플러그인/노드 라이브러리는
    호스트가 node 를 주입하므로 자기 노드를 소유하지 않는 것이 정상이다.
    독립 실행파일(main)이 있는데도 노드명을 못 찾은 경우에만 진짜 실패로 본다.

    has_iface 는 '리터럴 토픽을 하나라도 뽑았는가'로 판단한다(type_only 제외).
    귀속의 대상은 실제로 stage2 에 병합되는 리터럴 토픽뿐이고, type_only 는
    토픽명이 없어 병합되지 않기 때문이다. 예: nav2_util 은 제네릭 헬퍼 템플릿의
    create_client<ActionT> 때문에 message_type 은 잡히지만 토픽이 0 개이고,
    main() 도 ROS 노드가 아니라 CLI 도구(lifecycle_bringup)라 '실패'가 아니다.
    """
    if not has_iface:
        return OWN_NO_IFACE
    if node:
        return OWN_HAS_NODE
    if is_plugin:
        return OWN_PLUGIN
    if not has_main:
        return OWN_LIBRARY
    return OWN_FAILURE


def find_source_dir(pkg: dict, src_root: Path) -> Path | None:
    name = pkg.get("name", "")
    cand = src_root / name
    if cand.is_dir():
        return cand
    rs = pkg.get("runtime_surface", {}) or {}
    for x in rs.get("plugin_xml_files", []) or []:
        for parent in Path(str(x)).parents:
            if parent.name == name and parent.is_dir():
                return parent
    # 중첩 배치(dwb_core 는 nav2_dwb_controller/dwb_core): package.xml 로 재귀 탐색
    if src_root.is_dir():
        for pkgxml in src_root.rglob("package.xml"):
            if pkgxml.parent.name == name:
                return pkgxml.parent
    return None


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
    own_counts: dict[str, int] = {}
    own_detail: dict[str, list[str]] = {}

    raw_literal: list[str] = []          # 중복 포함 (깔때기 top)
    prod_literal: list[str] = []         # 테스트 제외, 중복 포함
    prod_type_only_types: list[str] = []
    message_types: set[str] = set()
    generic_types: set[str] = set()
    param_topics_all: set[str] = set()
    per_pkg = []

    for pkg in pkgs:
        name = pkg.get("name", "?")
        srcdir = find_source_dir(pkg, args.src_root)
        if srcdir is None:
            n_nosrc += 1
            per_pkg.append({"package": name, "source": None})
            continue
        n_located += 1

        # 자식 패키지(자체 package.xml) 서브트리 제외 — 부모 메타디렉터리가 자식
        # 소스를 삼켜 인터페이스가 잘못 귀속되는 것을 막는다(nav2_dwb_controller).
        nested = [x.parent for x in srcdir.rglob("package.xml") if x.parent != srcdir]
        files = [f for f in (list(srcdir.rglob("*.cpp")) + list(srcdir.rglob("*.hpp")))
                 if not any(nd in f.parents for nd in nested)]
        pkg_topics: set[str] = set()
        pkg_types: set[str] = set()
        pkg_node = None
        pkg_is_plugin = False      # PLUGINLIB_EXPORT_CLASS / BT_REGISTER_NODES 존재
        pkg_has_main = False       # 비테스트 .cpp 에 main() 존재 = 독립 실행 노드

        # 1-pass: 텍스트 수집 + 플러그인/main 판정 (스코프를 먼저 만들어야 하므로)
        scanned: list[tuple[Path, str]] = []
        for f in files:
            is_test = is_test_path(f)
            if is_test and not args.include_tests:
                n_files_test_skipped += 1
                continue
            n_files_scanned += 1
            try:
                text = f.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if any(mk in text for mk in _PLUGIN_MARKERS):
                pkg_is_plugin = True
            if f.suffix == ".cpp" and not is_test and _MAIN_RE.search(text):
                pkg_has_main = True
            scanned.append((f, text))

        # 선언(헤더)과 사용(.cpp)이 갈리므로 패키지 단위 타입 스코프를 먼저 만든다
        scope = build_type_scope([t for _, t in scanned])

        # 2-pass: 스코프를 적용해 추출
        for f, text in scanned:
            r = extract_from_cpp_source(text, scope=scope)
            pkg_node = pkg_node or r["node_name"]
            for pt in r.get("param_topics", []):   # Tier3 회수 토픽
                param_topics_all.add(pt)
            if r["interfaces"] and not r["node_name"]:
                files_iface_no_node += 1
            for i in r["interfaces"]:
                if i["tier"] == "literal":
                    raw_literal.append(i["topic"])
                    prod_literal.append(i["topic"])
                    pkg_topics.add(i["topic"])
                elif not i.get("generic"):
                    prod_type_only_types.append(i["message_type"])

                # 제네릭(template 파라미터)은 실제 메시지 타입이 아니므로 타입 수에서 제외
                if i.get("generic"):
                    generic_types.add(i["message_type"])
                    continue
                message_types.add(i["message_type"])
                pkg_types.add(i["message_type"])

        ownership = _classify_ownership(
            has_iface=any(is_valid_topic(t) for t in pkg_topics),
            node=pkg_node,
            is_plugin=pkg_is_plugin,
            has_main=pkg_has_main,
        )
        own_counts[ownership] = own_counts.get(ownership, 0) + 1
        if ownership in (OWN_PLUGIN, OWN_LIBRARY, OWN_FAILURE):
            own_detail.setdefault(ownership, []).append(name)

        per_pkg.append({
            "package": name, "node": pkg_node,
            "node_ownership": ownership,
            "is_plugin": pkg_is_plugin,
            "has_standalone_main": pkg_has_main,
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
            "generic_template_types_excluded": len(generic_types),
            "generic_type_examples": sorted(generic_types),
            "tier3_param_recovered_topics": sorted(param_topics_all - set(clean_prod)),
            "tier3_param_recovered_count": len(param_topics_all - set(clean_prod)),
        },
        # v3: 파일 단위 '실패' 대신 패키지 단위 소유권 분류
        "node_attribution": {
            "packages_with_node": own_counts.get(OWN_HAS_NODE, 0),
            "plugin_no_own_node": own_counts.get(OWN_PLUGIN, 0),
            "library_no_own_node": own_counts.get(OWN_LIBRARY, 0),
            "genuine_attribution_failure": own_counts.get(OWN_FAILURE, 0),
            "packages_without_interfaces": own_counts.get(OWN_NO_IFACE, 0),
            "detail": {k: sorted(v) for k, v in own_detail.items()},
            "_files_interface_without_node": files_iface_no_node,
            "_note": ("_files_interface_without_node 는 파일 단위 참고값이다. 추출기는 "
                      "패키지 단위로 노드명을 해소하므로 이 값을 '실패'로 읽으면 안 된다."),
        },
        "before_after": {
            "before_explicit_interface_edges": 0,
            "before_keyword_ratio": "100%",
            "after_source_derived_topics": len(clean_prod),
        },
        "honest_caveats": [
            "clean_valid_topic_syntax 는 '문법 통과'지 '정답' 아님 — frame_id/param 이 섞일 수 있어 수동 라벨 필요.",
            "node=None 인 패키지는 대부분 pluginlib 플러그인/노드 라이브러리로, 호스트가 node 를 "
            "주입하므로 자기 노드를 소유하지 않는 것이 정상이다(귀속 실패 아님). 인터페이스는 "
            "패키지 단위로 귀속한다(제안2). merge_cpp_into_stage2 는 node_name 을 쓰지 않아 "
            "도달성에 영향 없음.",
            "unique_message_types 는 template<typename ActionT> 같은 제네릭 파라미터를 제외한 값이다. "
            "using 별칭(using ClientT = nav2_msgs::action::NavigateToPose)은 실제 타입으로 해소한다.",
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
    na = report["node_attribution"]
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
    print(f"  고유 메시지 타입               : {e['unique_message_types']} "
          f"(제네릭 파라미터 {e['generic_template_types_excluded']}개 제외: {e['generic_type_examples']})")
    print(f"  Tier3 param 회수 토픽          : {e['tier3_param_recovered_count']} "
          f"{e['tier3_param_recovered_topics']}")
    print("-" * 72)
    print("  노드 소유권 (패키지 단위) — 플러그인은 노드 미소유가 정상:")
    print(f"    노드 보유                    : {na['packages_with_node']}")
    print(f"    플러그인 (노드 미소유, 정상) : {na['plugin_no_own_node']}  "
          f"{na['detail'].get(OWN_PLUGIN, [])[:3]}{'...' if na['plugin_no_own_node'] > 3 else ''}")
    print(f"    라이브러리 (노드 미소유, 정상): {na['library_no_own_node']}  "
          f"{na['detail'].get(OWN_LIBRARY, [])}")
    print(f"    ⚠️ 진짜 귀속 실패            : {na['genuine_attribution_failure']}  "
          f"{na['detail'].get(OWN_FAILURE, [])}")
    print(f"    (인터페이스 없는 패키지      : {na['packages_without_interfaces']}, 무관)")
    print(f"    참고: 파일 단위 no-node 카운트 = {na['_files_interface_without_node']} "
          f"(패키지 단위 판정과 다름 — '실패' 아님)")
    print(f"\n  리포트: {args.out}")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
