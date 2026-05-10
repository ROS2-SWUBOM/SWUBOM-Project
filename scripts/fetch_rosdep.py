#!/usr/bin/env python3
"""Fetch rosdep rule databases from ros/rosdistro.

SBOM 파이프라인의 Stage 1(rosdep_parser)이 apt/pip 매핑에 사용하는
base.yaml과 python.yaml을 공식 소스에서 다운로드합니다.

다운로드 후 data/rosdep_manifest.json에 출처·타임스탬프·커밋 해시를
기록하여 SBOM 생성 시 데이터 출처 추적(provenance)에 활용할 수 있습니다.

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

# ---------------------------------------------------------------------------
# 설정
# ---------------------------------------------------------------------------

ROSDISTRO_BASE = "https://raw.githubusercontent.com/ros/rosdistro/master"
ROSDISTRO_API  = "https://api.github.com/repos/ros/rosdistro/commits/master"

TARGETS = {
    "base.yaml":   f"{ROSDISTRO_BASE}/rosdep/base.yaml",
    "python.yaml": f"{ROSDISTRO_BASE}/rosdep/python.yaml",
}

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR     = PROJECT_ROOT / "data"
MANIFEST     = DATA_DIR / "rosdep_manifest.json"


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
        for filename, url in TARGETS.items():
            print(f"  {filename:15s} <- {url}")
        return

    # 이미 존재하는 파일 확인
    if not args.force:
        existing = [f for f in TARGETS if (DATA_DIR / f).exists()]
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

    for filename, url in TARGETS.items():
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

    MANIFEST.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"\n[INFO] 출처 기록 저장: {MANIFEST}")
    print(f"       rosdistro commit: {commit}")
    print(f"       fetched_at:       {fetched_at}")
    print("\n완료. Stage 1 rosdep_parser에서 사용할 준비가 됐습니다.")


if __name__ == "__main__":
    main()
