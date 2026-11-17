#!/usr/bin/env python3
"""실행 중 저장한 터미널 출력(.log)을 PNG 로 렌더링한다.

캡처 도구가 아니라 렌더러다. 원본은 항상 같은 폴더의 .log 파일이며,
PNG 는 그 파일의 내용을 그대로 그린 것이다. 내용을 지어내지 않는다.

실행:
    python3 tools_contest/render_terminal_png.py --log <run>/logs/run_classification.log \
        --out <run>/captures/01_classification.png --title "규칙 vs 규칙+Qwen 실행"
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
FONT_INDEX = 6  # Noto Sans Mono CJK KR
BG = (22, 26, 33)
TITLEBAR = (38, 44, 54)
FG = (223, 228, 236)
DIM = (140, 150, 165)
GREEN = (126, 211, 143)
RED = (233, 123, 123)
YELLOW = (226, 192, 120)
CYAN = (122, 196, 219)
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def colorize(line: str):
    stripped = line.strip()
    if stripped.startswith("=" * 10) or stripped.startswith("-" * 10):
        return DIM
    if "[PASS]" in line or "통과" in line or "[OK]" in line:
        return GREEN
    if "[FAIL]" in line or "환각" in line or "llm_error" in line:
        return RED
    if stripped.startswith("$ "):
        return CYAN
    if "정확도" in line or "요약" in line or "결과" in line:
        return YELLOW
    return FG


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--log", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="terminal")
    ap.add_argument("--font-size", type=int, default=15)
    ap.add_argument("--max-lines", type=int, default=0, help="0 이면 전체")
    args = ap.parse_args()

    raw = Path(args.log).read_text(encoding="utf-8", errors="replace")
    lines = [ANSI.sub("", ln).rstrip() for ln in raw.splitlines()]
    if args.max_lines and len(lines) > args.max_lines:
        head = args.max_lines // 2
        tail = args.max_lines - head - 1
        lines = lines[:head] + [f"  … (중략 {len(lines) - head - tail}줄) …"] + lines[-tail:]

    font = ImageFont.truetype(FONT, args.font_size, index=FONT_INDEX)
    bold = ImageFont.truetype(
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", args.font_size, index=FONT_INDEX)

    pad = 18
    bar = 34
    line_h = args.font_size + 7
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    width = max([probe.textlength(ln, font=font) for ln in lines] + [420]) + pad * 2
    height = bar + pad * 2 + line_h * len(lines)

    img = Image.new("RGB", (int(width), int(height)), BG)
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, width, bar], fill=TITLEBAR)
    for index, color in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
        cx = 16 + index * 18
        draw.ellipse([cx, bar / 2 - 6, cx + 12, bar / 2 + 6], fill=color)
    draw.text((78, bar / 2 - args.font_size / 2 - 1), args.title, font=bold, fill=DIM)

    y = bar + pad
    for line in lines:
        draw.text((pad, y), line, font=font, fill=colorize(line))
        y += line_h

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    print(f"[OK] {out}  ({img.width}x{img.height}, {len(lines)}줄, 원본 {args.log})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
