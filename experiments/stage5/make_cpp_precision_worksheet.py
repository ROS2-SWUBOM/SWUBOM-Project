#!/usr/bin/env python3
"""
experiments/stage5/make_cpp_precision_worksheet.py

C++ 추출 precision 라벨링 워크시트 생성기 — 세연 담당(축2).

C++ 추출기가 잡은 리터럴 토픽이 '진짜 토픽 인자'인지, 아니면 frame_id/param/문자열
연결조각을 잘못 잡은 오탐인지 사람이 판정해야 precision 숫자가 나온다(문법 통과 ≠ 정답).
make_labeling_worksheet(경로 GT)의 축2 판. 각 토픽에 소스 파일/라인/스니펫을 붙여
세연이 `seyeon_label` 만 채우면 되게 한다.

라벨 값:
    topic      = 실제 토픽/서비스/액션 이름이 맞음 (정답)
    not_topic  = 토픽 아님 (frame_id, 파라미터명, 연결조각 등 오탐)
    unsure     = 소스 봐야 판단 가능

precision = topic / (topic + not_topic)   (unsure 제외)

사용법:
    python experiments/stage5/make_cpp_precision_worksheet.py
        [--stage2 output/stage2_metadata.json] [--src-root ~/ros2_ws/src/navigation2]
    # -> experiments/stage5/cpp_topic_precision_labeling.csv
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
import sys
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ros2_sbom.collectors.cpp_ros_interface_extractor import (
    build_type_scope, extract_from_cpp_source, is_valid_topic, _is_test_path, _resolve_source_dir,
)

COLUMNS = [
    "package",
    "kind",              # publishers / subscribers / services / ...
    "topic",             # 추출기가 잡은 문자열
    "message_type",      # 함께 잡힌 메시지 타입 (판단 근거)
    "source_file",       # nav2 src 기준 상대경로
    "source_line",       # 토픽 리터럴이 처음 나오는 줄
    "snippet",           # 그 줄 (판단용 컨텍스트)
    "occurrences",       # 이 (pkg,topic) 이 몇 군데서 나왔나
    "seyeon_label",      # ← 세연이 채움: topic / not_topic / unsure
    "notes",
]


def _find_context(files: list[Path], topic: str) -> tuple[str, int, str]:
    """토픽 리터럴 "<topic>" 이 처음 나오는 (파일, 줄번호, 스니펫)."""
    needle = f'"{topic}"'
    for f in files:
        try:
            lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for i, line in enumerate(lines, start=1):
            if needle in line:
                return str(f), i, line.strip()[:160]
    return (str(files[0]) if files else ""), 0, ""


def build_rows(stage2: dict, src_root: Path) -> list[dict]:
    rows = []
    for pkg in stage2.get("packages", []):
        if not isinstance(pkg, dict):
            continue
        srcdir = _resolve_source_dir(pkg, src_root)
        if srcdir is None:
            continue
        files = [f for f in (list(srcdir.rglob("*.cpp")) + list(srcdir.rglob("*.hpp")))
                 if not _is_test_path(f)]
        # 선언(헤더)과 사용(.cpp)이 갈리므로 패키지 단위 타입 스코프를 먼저 만든다
        # (create_client<ClientT> 의 ClientT 를 실제 타입으로 해소하기 위함)
        texts: list[str] = []
        for f in files:
            try:
                texts.append(f.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                texts.append("")
        scope = build_type_scope(texts)

        # (kind, topic) -> {message_type, occurrences}
        seen: dict[tuple[str, str], dict] = {}
        for text in texts:
            info = extract_from_cpp_source(text, scope=scope)
            for iface in info["interfaces"]:
                if iface["tier"] != "literal":
                    continue
                topic = iface["topic"]
                if not is_valid_topic(topic):
                    continue
                key = (iface["kind"], topic)
                rec = seen.setdefault(key, {"message_type": iface["message_type"], "n": 0})
                rec["n"] += 1

        rel_files = files
        for (kind, topic), rec in sorted(seen.items()):
            sf, ln, snip = _find_context(rel_files, topic)
            try:
                sf = str(Path(sf).relative_to(src_root))
            except ValueError:
                pass
            rows.append({
                "package": pkg.get("name", ""),
                "kind": kind,
                "topic": topic,
                "message_type": rec["message_type"],
                "source_file": sf,
                "source_line": ln,
                "snippet": snip,
                "occurrences": rec["n"],
                "seyeon_label": "",     # 세연이 채움
                "notes": "",
            })
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage2", type=Path, default=PROJECT_ROOT / "output" / "stage2_metadata.json")
    ap.add_argument("--src-root", type=Path,
                    default=Path.home() / "ros2_ws" / "src" / "navigation2")
    ap.add_argument("--out", type=Path,
                    default=PROJECT_ROOT / "experiments" / "stage5" / "cpp_topic_precision_labeling.csv")
    args = ap.parse_args()

    stage2 = json.loads(args.stage2.read_text(encoding="utf-8"))
    rows = build_rows(stage2, args.src_root)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="") as fp:
        w = csv.DictWriter(fp, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)

    filled = sum(1 for r in rows if r["seyeon_label"])
    print(f"C++ 토픽 precision 워크시트: {len(rows)} 행 -> {args.out}")
    print(f"  세연 라벨: {filled}/{len(rows)} 채움 (seyeon_label 열에 topic/not_topic/unsure 입력)")
    print(f"  라벨 후: precision = topic / (topic + not_topic)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
