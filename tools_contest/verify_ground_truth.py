#!/usr/bin/env python3
"""미해석 rosdep 키의 정답(생태계·정규화 이름)을 외부 근거로 대조한다.

LLM 을 쓰지 않는다. 다음 순서로만 판정하고, 어느 근거로 판정했는지 기록한다.

  1. 로컬 워크스페이스에 같은 이름의 소스 패키지 package.xml 이 있으면  -> ros
  2. upstream rosdep base.yaml / python.yaml / gazebo.yaml 에 키가 있으면 -> 그 yaml 이 지정한 생태계
  3. rosdistro distribution.yaml (humble/jazzy/rolling/noetic) 에 있으면   -> ros
  4. PyPI 에 python3- 접두사를 뗀 이름이 있으면                            -> pip
  5. 어느 것도 아니면                                                      -> unknown

실행:
    python3 tools_contest/verify_ground_truth.py \
        --input  experiments/contest/qwen_classification/inputs/unresolved_keys.json \
        --root ~/ws --root ~/ros2_ws --root ~/picar_ros2_ws \
        --out    experiments/contest/qwen_classification/inputs/ground_truth.json
"""
from __future__ import annotations

import argparse
import json
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from pathlib import Path

import yaml

KST = timezone(timedelta(hours=9))
ROSDEP_URLS = {
    "rosdep/base.yaml": "https://raw.githubusercontent.com/ros/rosdistro/master/rosdep/base.yaml",
    "rosdep/python.yaml": "https://raw.githubusercontent.com/ros/rosdistro/master/rosdep/python.yaml",
    "osrf-rosdep/gz/gazebo.yaml": "https://github.com/osrf/osrf-rosdep/raw/master/gz/gazebo.yaml",
}
DISTRO_URL = "https://raw.githubusercontent.com/ros/rosdistro/master/{d}/distribution.yaml"
DISTROS = ("humble", "jazzy", "rolling", "noetic")
SKIP_DIRS = {"build", "install", "log", ".git", "node_modules"}


def fetch(url: str, cache: Path) -> str:
    if cache.exists():
        return cache.read_text(encoding="utf-8")
    with urllib.request.urlopen(url, timeout=120) as resp:
        text = resp.read().decode("utf-8")
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(text, encoding="utf-8")
    return text


def local_source_packages(roots: list[Path]) -> dict[str, str]:
    out: dict[str, str] = {}
    for root in roots:
        if not root.exists():
            continue
        for path in root.rglob("package.xml"):
            if SKIP_DIRS & set(path.parts):
                continue
            try:
                name = (ET.parse(path).findtext("name") or "").strip()
            except ET.ParseError:
                continue
            if name:
                out.setdefault(name, str(path))
    return out


def pypi_exists(name: str) -> bool:
    req = urllib.request.Request(
        f"https://pypi.org/pypi/{name}/json",
        headers={"User-Agent": "rosdep-key-verifier/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status == 200
    except Exception:
        return False


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", required=True)
    ap.add_argument("--root", action="append", default=[])
    ap.add_argument("--out", required=True)
    ap.add_argument("--overrides", default=None,
                    help="자동 판정이 불가능해 사람이 근거를 확인해 지정한 항목")
    ap.add_argument("--cache", default=None, help="다운로드 캐시 디렉터리")
    args = ap.parse_args()

    out_path = Path(args.out)
    cache = Path(args.cache) if args.cache else out_path.parent / "_upstream_cache"

    rosdep: dict[str, tuple[str, dict]] = {}
    for label, url in ROSDEP_URLS.items():
        data = yaml.safe_load(fetch(url, cache / label.replace("/", "_"))) or {}
        for key, entry in data.items():
            rosdep.setdefault(key, (label, entry))

    distro_pkgs: dict[str, set[str]] = {}
    for distro in DISTROS:
        y = yaml.safe_load(fetch(DISTRO_URL.format(d=distro), cache / f"dist_{distro}.yaml")) or {}
        names = set(y.get("repositories", {}))
        for repo in y.get("repositories", {}).values():
            for section in ("release", "source"):
                names |= set(((repo.get(section) or {}).get("packages")) or [])
        distro_pkgs[distro] = names

    roots = [Path(r).expanduser().resolve() for r in args.root]
    local = local_source_packages(roots)

    overrides = {}
    if args.overrides:
        overrides = json.loads(
            Path(args.overrides).read_text(encoding="utf-8")
        ).get("overrides", {})

    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    rows = []
    for item in payload["items"]:
        key = item["key"]
        eco = name = None
        source = detail = None

        if key in local:
            eco, name, source, detail = "ros", key, "local_source_package", local[key]
        elif key in rosdep:
            label, entry = rosdep[key]
            ubuntu = (entry or {}).get("ubuntu")
            if isinstance(ubuntu, dict) and "pip" in ubuntu:
                eco = "pip"
                pkgs = ubuntu["pip"].get("packages") or [key]
            else:
                eco = "apt"
                pkgs = ubuntu if isinstance(ubuntu, list) else [key]
            name = pkgs[0] if pkgs else key
            source, detail = "upstream_rosdep", f"{label}: {json.dumps(ubuntu, ensure_ascii=False)}"
        else:
            hits = [d for d in DISTROS if key in distro_pkgs[d]]
            if hits:
                eco, name = "ros", key
                source, detail = "rosdistro_index", f"distribution.yaml: {', '.join(hits)}"
            else:
                stripped = key.split("-", 1)[1] if key.startswith(("python3-", "python-")) else None
                if stripped and pypi_exists(stripped):
                    eco, name = "pip", stripped
                    source, detail = "pypi", f"https://pypi.org/pypi/{stripped}/json -> 200"
                else:
                    eco, name = "unknown", key
                    source = "none"
                    detail = ("로컬 소스·upstream rosdep·rosdistro·PyPI 어디에도 없음"
                              + (f" (PyPI '{stripped}' 404)" if stripped else ""))

        manual = overrides.get(key)
        if manual:
            eco = manual["truth_ecosystem"]
            name = manual["truth_normalized_name"]
            source = manual["evidence_source"]
            detail = manual["evidence_detail"]

        rows.append({
            "key": key,
            "truth_ecosystem": eco,
            "truth_normalized_name": name,
            "evidence_source": source,
            "evidence_detail": detail,
            "required_by": item["required_by"],
        })

    counts: dict[str, int] = {}
    for row in rows:
        counts[row["truth_ecosystem"]] = counts.get(row["truth_ecosystem"], 0) + 1

    out = {
        "generated_at": datetime.now(KST).isoformat(),
        "generated_by": "tools_contest/verify_ground_truth.py",
        "llm_used": False,
        "evidence_order": ["local_source_package", "upstream_rosdep", "rosdistro_index", "pypi", "none"],
        "overrides_file": args.overrides,
        "reviewed_by": None,
        "reviewed_at": None,
        "review_note": "근거 열을 사람이 직접 확인한 뒤 reviewed_by/reviewed_at 를 채운다.",
        "class_counts": counts,
        "total": len(rows),
        "items": rows,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"[OK] 정답 {len(rows)}건 → {out_path}")
    print(f"     분포: {counts}")
    for row in rows:
        print(f"  {row['key']:34s} {row['truth_ecosystem']:8s} {row['truth_normalized_name']:28s} "
              f"[{row['evidence_source']}]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
