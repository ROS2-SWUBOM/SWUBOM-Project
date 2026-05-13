#!/usr/bin/env python3
"""Fetch rosdep rule databases and rosdistro index from ros/rosdistro.

SBOM 파이프라인이 사용하는 세 가지 데이터 파일을 공식 소스에서 다운로드합니다.

  data/base.yaml              — rosdep apt 매핑 DB    (Stage 1 rosdep_parser)
  data/python.yaml            — rosdep pip 매핑 DB    (Stage 1 rosdep_parser)
  data/rosdistro_humble.json  — ROS Humble 패키지 목록 (Stage 2 classifier)

다운로드 후 data/rosdep_manifest.json에 출처·타임스탬프·커밋 해시를 기록하여
SBOM 생성 시 데이터 출처 추적(provenance)에 활용할 수 있습니다.

사용법:
    python3 scripts/fetch_rosdep.py            # 기본 (data/ 저장)
    python3 scripts/fetch_rosdep.py --force    # 이미 있어도 덮어쓰기
    python3 scripts/fetch_rosdep.py --dry-run  # 다운로드 없이 URL만 확인
"""

from __future__ import annotations

import argparse
import datetime
import json
import sys
import urllib.request
from pathlib import Path

try:
    import yaml
except ImportError:
    print("[ERROR] PyYAML이 없습니다. pip install pyyaml", file=sys.stderr)
    sys.exit(1)

# ---------------------------------------------------------------------------
# 설정
# ---------------------------------------------------------------------------

ROSDISTRO_BASE = "https://raw.githubusercontent.com/ros/rosdistro/master"
ROSDISTRO_API  = "https://api.github.com/repos/ros/rosdistro/commits/master"

# rosdep apt/pip 매핑 DB
ROSDEP_TARGETS = {
    "base.yaml":   f"{ROSDISTRO_BASE}/rosdep/base.yaml",
    "python.yaml": f"{ROSDISTRO_BASE}/rosdep/python.yaml",
}

# ROS Humble 패키지 목록
HUMBLE_DISTRIBUTION_URL = f"{ROSDISTRO_BASE}/humble/distribution.yaml"
HUMBLE_OUTPUT_FILE      = "rosdistro_humble.json"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR     = PROJECT_ROOT / "data"
MANIFEST     = DATA_DIR / "rosdep_manifest.json"

ALL_FILES = list(ROSDEP_TARGETS.keys()) + [HUMBLE_OUTPUT_FILE]


# ---------------------------------------------------------------------------
# 헬퍼
# ---------------------------------------------------------------------------

def _fetch_text(url: str) -> str:
    try:
        with urllib.request.urlopen(url, timeout=30) as resp:
            return resp.read().decode("utf-8")
    except Exception as exc:
        print(f"[ERROR] 다운로드 실패: {url}\n       {exc}", file=sys.stderr)
        sys.exit(1)


def _get_rosdistro_commit() -> str:
    """rosdistro master 브랜치의 최신 커밋 해시를 반환합니다."""
    try:
        req = urllib.request.Request(
            ROSDISTRO_API,
            headers={"Accept": "application/vnd.github.v3+json"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read())
            return data["sha"][:12]
    except Exception:
        return "unknown"


def _fetch_humble_package_list() -> tuple[list[str], int]:
    """Humble distribution.yaml에서 실제 ROS 패키지 이름 목록을 추출합니다.

    저장소(repository) 이름이 아닌 release.packages 하위의 실제 패키지 이름을
    수집합니다. 예: 저장소 'navigation2' → 패키지 'nav2_amcl', 'nav2_planner' 등

    Returns:
        (패키지 이름 목록, 원본 YAML 줄 수)
    """
    print(f"[INFO] 다운로드 중: {HUMBLE_DISTRIBUTION_URL}")
    raw = _fetch_text(HUMBLE_DISTRIBUTION_URL)
    data = yaml.safe_load(raw)

    pkg_names: set[str] = set()
    for repo_name, repo_info in data.get("repositories", {}).items():
        release = repo_info.get("release", {})
        packages = release.get("packages")
        if packages:
            # 저장소에 여러 패키지가 있는 경우 (예: navigation2)
            pkg_names.update(packages)
        elif release:
            # 저장소명 = 패키지명인 단일 패키지 저장소
            pkg_names.add(repo_name)

    return sorted(pkg_names), raw.count("\n")


# ---------------------------------------------------------------------------
# 메인
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--force", action="store_true",
        help="기존 파일이 있어도 덮어쓰기"
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="실제 다운로드 없이 대상 URL만 출력"
    )
    args = parser.parse_args()

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    if args.dry_run:
        print("=== dry-run: 실제 다운로드하지 않습니다 ===")
        for filename, url in ROSDEP_TARGETS.items():
            print(f"  {filename:30s} <- {url}")
        print(f"  {HUMBLE_OUTPUT_FILE:30s} <- {HUMBLE_DISTRIBUTION_URL}")
        return

    # 이미 존재하는 파일 확인
    if not args.force:
        existing = [f for f in ALL_FILES if (DATA_DIR / f).exists()]
        if existing:
            print(f"[INFO] 이미 존재합니다: {existing}")
            print("       덮어쓰려면 --force 옵션을 사용하세요.")
            return

    print("[INFO] rosdistro 커밋 해시 확인 중...")
    commit = _get_rosdistro_commit()
    fetched_at = datetime.datetime.utcnow().isoformat() + "Z"

    manifest: dict = {
        "fetched_at": fetched_at,
        "rosdistro_commit": commit,
        "source": ROSDISTRO_BASE,
        "files": {},
    }

    # 1. rosdep apt/pip 매핑 DB
    for filename, url in ROSDEP_TARGETS.items():
        dest = DATA_DIR / filename
        print(f"[INFO] 다운로드 중: {url}")
        content = _fetch_text(url)
        dest.write_text(content, encoding="utf-8")
        lines = content.count("\n")
        print(f"       저장 완료: {dest} ({lines:,}줄)")
        manifest["files"][filename] = {
            "url": url,
            "lines": lines,
            "path": str(dest.relative_to(PROJECT_ROOT)),
        }

    # 2. ROS Humble 패키지 목록
    pkg_names, raw_lines = _fetch_humble_package_list()
    dest = DATA_DIR / HUMBLE_OUTPUT_FILE
    dest.write_text(
        json.dumps(pkg_names, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"       저장 완료: {dest} ({len(pkg_names):,}개 패키지)")
    manifest["files"][HUMBLE_OUTPUT_FILE] = {
        "url": HUMBLE_DISTRIBUTION_URL,
        "distro": "humble",
        "package_count": len(pkg_names),
        "path": str(dest.relative_to(PROJECT_ROOT)),
    }

    # 3. manifest 저장
    MANIFEST.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"\n[INFO] 출처 기록 저장: {MANIFEST}")
    print(f"       rosdistro commit: {commit}")
    print(f"       fetched_at:       {fetched_at}")
    print(f"\n완료.")
    print(f"  rosdep apt/pip DB : data/base.yaml, data/python.yaml")
    print(f"  ROS Humble 패키지 : data/rosdistro_humble.json ({len(pkg_names):,}개)")


if __name__ == "__main__":
    main()
