#!/usr/bin/env python3
"""package.xml 의존성 키 중 프로젝트 rosdep 스냅샷으로 해석되지 않는 키를 모은다.

package format 3 의 `condition` 속성을 평가한다. 예를 들어
`<buildtool_depend condition="$ROS_VERSION == 1">catkin</buildtool_depend>` 는
ROS 2 빌드에서 **의존성으로 치지 않는다.** rosdep 도 이 조건을 보고 건너뛴다.
조건이 거짓인 키를 섞으면 "해석되지 않은 키"가 아닌 것을 분류 대상에 넣게 된다.

조건이 걸린 키도 버리지 않고 `condition`·`condition_met` 로 표시해 남긴다.
빌드 구성에 따라 참이 될 수 있으므로 판단 재료를 지우지 않는다.

이것이 패키지 분류 기능(unknown_dependency_classifier)의 입력이다.
LLM 을 쓰지 않으며, 네트워크도 쓰지 않는다. 로컬 워크스페이스만 읽는다.

실행:
    python3 tools_contest/collect_unresolved_keys.py \
        --root ~/ws --root ~/ros2_ws --root ~/picar_ros2_ws \
        --out experiments/contest/qwen_classification/inputs/unresolved_keys.json
"""
from __future__ import annotations

import argparse
import json
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DEP_TAGS = (
    "depend", "build_depend", "exec_depend", "run_depend",
    "build_export_depend", "test_depend", "buildtool_depend",
)
SKIP_DIRS = {"build", "install", "log", ".git", "node_modules"}

# package.xml condition 식에서 실제로 쓰이는 형태만 다룬다.
_COND = re.compile(r"^\s*\$(\w+)\s*(==|!=|>=|<=|>|<)\s*(\S+)\s*$")
_ROS_DISTRO_ORDER = [
    "ardent", "bouncy", "crystal", "dashing", "eloquent", "foxy", "galactic",
    "humble", "iron", "jazzy", "kilted", "lyrical", "rolling",
]


def eval_condition(expr: str | None, env: dict[str, str]) -> bool | None:
    """조건을 평가한다. 조건이 없으면 True, 해석할 수 없으면 None."""
    if not expr:
        return True
    match = _COND.match(expr)
    if not match:
        return None
    name, op, want = match.groups()
    have = env.get(name)
    if have is None:
        # 변수가 비어 있으면 package.xml 규격상 빈 문자열로 본다.
        have = ""
    want = want.strip('"\'')
    if name == "ROS_DISTRO" and op in (">", "<", ">=", "<="):
        try:
            left = _ROS_DISTRO_ORDER.index(have)
            right = _ROS_DISTRO_ORDER.index(want)
        except ValueError:
            return None
        return {">": left > right, "<": left < right,
                ">=": left >= right, "<=": left <= right}[op]
    if op == "==":
        return have == want
    if op == "!=":
        return have != want
    return None


def load_resolvable() -> tuple[set[str], dict]:
    """프로젝트가 보관 중인 rosdep 스냅샷 + rosdistro humble 인덱스."""
    keys: set[str] = set()
    provenance = {}
    for name in ("base.yaml", "python.yaml"):
        path = ROOT / "data" / name
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        keys |= set(data)
        provenance[name] = len(data)
    index = json.loads((ROOT / "data" / "rosdistro_humble.json").read_text(encoding="utf-8"))
    ros_pkgs = set(index) if isinstance(index, list) else set(index)
    keys |= ros_pkgs
    provenance["rosdistro_humble.json"] = len(ros_pkgs)
    return keys, provenance


def iter_package_xml(root: Path):
    for path in root.rglob("package.xml"):
        if SKIP_DIRS & set(path.parts):
            continue
        yield path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", action="append", required=True,
                    help="스캔할 워크스페이스 (여러 번 지정 가능)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--include-unmet-conditions", action="store_true",
                    help="조건이 거짓인 의존성도 결과에 포함한다 (표시는 남는다)")
    args = ap.parse_args()

    env = {
        "ROS_VERSION": os.getenv("ROS_VERSION", ""),
        "ROS_DISTRO": os.getenv("ROS_DISTRO", ""),
        "ROS_PYTHON_VERSION": os.getenv("ROS_PYTHON_VERSION", ""),
        "GZ_VERSION": os.getenv("GZ_VERSION", ""),
    }
    print(f"[조건 평가 환경] {env}")

    resolvable, provenance = load_resolvable()
    found: dict[str, dict] = {}
    skipped: dict[str, list] = {}
    scanned = 0

    for raw in args.root:
        root = Path(raw).expanduser().resolve()
        if not root.exists():
            print(f"[SKIP] 없음: {root}")
            continue
        for path in iter_package_xml(root):
            try:
                tree = ET.parse(path)
            except ET.ParseError:
                continue
            scanned += 1
            owner = (tree.findtext("name") or path.parent.name).strip()
            for tag in DEP_TAGS:
                for el in tree.getroot().iter(tag):
                    key = (el.text or "").strip()
                    if not key or key in resolvable:
                        continue
                    expr = el.get("condition")
                    met = eval_condition(expr, env)
                    if met is False and not args.include_unmet_conditions:
                        skipped.setdefault(key, []).append(
                            {"tag": tag, "condition": expr, "package": owner})
                        continue
                    item = found.setdefault(key, {
                        "key": key, "required_by": [], "evidence_package_xml": [],
                        "conditions": [],
                    })
                    if expr and {"tag": tag, "condition": expr} not in item["conditions"]:
                        item["conditions"].append(
                            {"tag": tag, "condition": expr, "condition_met": met})
                    if owner not in item["required_by"]:
                        item["required_by"].append(owner)
                        item["evidence_package_xml"].append(str(path))

    items = sorted(found.values(), key=lambda x: x["key"])
    out = {
        "collected_by": "tools_contest/collect_unresolved_keys.py",
        "roots": [str(Path(r).expanduser().resolve()) for r in args.root],
        "rosdep_snapshot": provenance,
        "condition_env": env,
        "include_unmet_conditions": args.include_unmet_conditions,
        "package_xml_scanned": scanned,
        "unresolved_count": len(items),
        "skipped_unmet_conditions": skipped,
        "skipped_count": len(skipped),
        "items": items,
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[OK] package.xml {scanned}개 스캔 → 미해석 키 {len(items)}개 → {out_path}")
    if skipped:
        print(f"[조건 거짓으로 제외] {len(skipped)}개")
        for key, uses in sorted(skipped.items()):
            print(f"  {key:30s} {uses[0]['condition']}")
    for item in items:
        print(f"  {item['key']:34s} <- {', '.join(item['required_by'][:3])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
