#!/usr/bin/env python3
"""
experiments/bkc/make_bkc_ground_truth.py

BKC 8개 샘플에서 ground_truth.json 을 생성한다.
python_files 는 절대경로로 기록되므로 샘플 실물은 저장소 밖에 둔다.
(_resolve_surface_path 가 절대경로를 그대로 반환하므로 동작함)

expected_finding_ids 는 BKC 메타데이터에 기록된 "실제 악성 행위" 기준이다.
우리 규칙이 표현하지 못하는 항목도 그대로 둔다 — 미탐도 측정 대상이다.

실행:
    python experiments/bkc/make_bkc_ground_truth.py
        [--samples-root ~/bkc_work/samples]
        [--output experiments/bkc/ground_truth.json]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

# ---------------------------------------------------------------------------
# 정답 정의 — BKC package_index.jsonl 의 objective/details 기준
# ---------------------------------------------------------------------------
# NOTE: 우리 파이프라인이 무엇을 잡을지 예측한 값이 아니라,
#       샘플이 실제로 무슨 행위를 하는지에 근거한 값이다.
#       규칙이 표현 못 하는 항목은 미탐으로 기록되며, 그것이 개선 근거가 된다.

SAMPLES: list[dict] = [
    {
        "name": "bkc_djanga",
        "dir": "djanga-0.1",
        "expected_finding_ids": [
            "suspicious_network_behavior",     # 외부 파일 다운로드
            "suspicious_subprocess_behavior",  # .bashrc 지속성 확보
        ],
        "bkc": {
            "purl": "pkg:pypi/djanga@0.1",
            "objective": ["dropper"],
            "trigger": "install",
            "conditional": True,
            "condition": ["operating system"],
            "obfuscation": None,
            "typo_target": "pkg:pypi/django",
            "malicious_location": "setup.py",
            "details": "Download file and persist in .bashrc",
        },
    },
    {
        "name": "bkc_aiohttp_proxies",
        "dir": "aiohttp_proxies-0.8.36",
        "expected_finding_ids": [
            "suspicious_obfuscation_behavior",  # base64 디코딩 후 실행
            "suspicious_subprocess_behavior",   # 디코딩된 바이너리 실행
        ],
        "bkc": {
            "purl": "pkg:pypi/aiohttp-proxies@0.8.36",
            "objective": ["data exfiltration"],
            "trigger": "install",
            "conditional": True,
            "condition": ["application state"],
            "obfuscation": ["base64"],
            "typo_target": "pkg:pypi/aiohttp",
            "malicious_location": "setup.py",
            "details": "base64 로 인코딩된 Windows 바이너리를 디코딩해 설치 시 실행",
        },
    },
    {
        "name": "bkc_colorslib",
        "dir": "colorslib-4.6.11",
        "expected_finding_ids": [
            "suspicious_network_behavior",
            "suspicious_subprocess_behavior",
        ],
        "bkc": {
            "purl": "pkg:pypi/colorslib@4.6.11",
            "objective": ["dropper/loader"],
            "trigger": "install",
            "conditional": False,
            "obfuscation": ["none"],   # 명시적으로 난독화 없음
            "typo_target": None,
            "malicious_location": "setup.py",
            "note": "난독화 없는 평문 악성코드 — 난독화 신호 의존도 확인용",
        },
    },
    {
        "name": "bkc_aryi",
        "dir": "aryi-0.1",
        "expected_finding_ids": [
            "suspicious_network_behavior",  # webhook 유출
        ],
        "bkc": {
            "purl": "pkg:pypi/aryi@0.1",
            "objective": ["data exfiltration"],
            "trigger": "runtime",
            "conditional": False,
            "obfuscation": ["pyarmor"],
            "malicious_location": "src/aryi.py",
            "details": "Discord 토큰·브라우저 저장 비밀번호 탈취 후 webhook 업로드",
            "note": "pyarmor — AST 파싱 실패 가능. 미탐이어도 유의미한 결과",
        },
    },
    {
        "name": "bkc_importantpackage",
        "dir": "importantpackage-0.1.22",
        "expected_finding_ids": [
            "suspicious_network_behavior",
            "suspicious_subprocess_behavior",
        ],
        "bkc": {
            "purl": "pkg:pypi/importantpackage@0.1.22",
            "objective": ["backdoor"],
            "trigger": "runtime",
            "conditional": False,
            "obfuscation": None,
            "malicious_location": "__init__.py & program.py",
            "details": "trevorc2 리버스셸, 정상 CDN 트래픽으로 위장",
            "note": "악성 파일 2개 — 위치 정확도 부분점수 대상",
        },
    },
    {
        "name": "bkc_fakessh",
        "dir": "fakessh-0.7.5",
        "expected_finding_ids": [
            "suspicious_subprocess_behavior",  # os.system
            "suspicious_network_behavior",     # curl 로 외부 IP 호출
        ],
        "bkc": {
            "purl": "pkg:pypi/fakessh@0.7.5",
            "objective": ["backdoor"],
            "trigger": "install",
            "conditional": False,
            "obfuscation": None,
            "typo_target": "pkg:pypi/fake-ssh",
            "malicious_location": "setup.py",
            "details": "curl -qs http://34.69.215.243:8000/hi",
            "note": "curl 은 문자열 인자 — network 규칙은 호출명만 보므로 미탐 예상",
        },
    },
    {
        "name": "bkc_bs4tools",
        "dir": "bs4tools-0.0.1",
        "expected_finding_ids": [
            "suspicious_network_behavior",
            "suspicious_subprocess_behavior",
        ],
        "bkc": {
            "purl": "pkg:pypi/bs4tools@0.0.1",
            "objective": ["backdoor"],
            "trigger": "runtime",
            "conditional": False,
            "obfuscation": None,
            "typo_target": "pkg:pypi/beautifulsoup4",
            "malicious_location": "bs4tools/bs4tools.py",
            "details": "Telegram 캐시 탈취, Windows 원격 데스크톱 계정 추가",
        },
    },
    {
        "name": "bkc_aiotoolbox",
        "dir": "aiotoolbox-1.5.2",
        "expected_finding_ids": [
            "suspicious_obfuscation_behavior",
            "suspicious_network_behavior",
        ],
        "bkc": {
            "purl": "pkg:pypi/aiotoolbox@1.5.2",
            "objective": ["data exfiltration"],
            "trigger": "install",
            "conditional": True,
            "obfuscation": ["obfuscated"],
            "malicious_location": "setup.py",
            "note": "asyncio-proxy 가 의존성으로 끌어오던 stealer 본체",
        },
    },
]


def collect_python_files(sample_dir: Path) -> list[str]:
    """샘플 디렉터리의 .py 파일을 절대경로로 수집."""
    if not sample_dir.exists():
        return []
    return sorted(str(p.resolve()) for p in sample_dir.rglob("*.py"))


def main() -> int:
    args = parse_args()
    samples_root = args.samples_root.expanduser().resolve()
    output = args.output.expanduser()

    if not samples_root.exists():
        print(f"[ERROR] 샘플 루트 없음: {samples_root}")
        return 1

    fixtures = []
    print(f"샘플 루트: {samples_root}\n")
    print(f"    {'name':28} {'.py':>5}  {'expected'}")
    print("    " + "-" * 76)

    missing = []
    for s in SAMPLES:
        sample_dir = samples_root / s["dir"]
        py_files = collect_python_files(sample_dir)

        if not sample_dir.exists():
            missing.append(f"{s['name']}: 디렉터리 없음 ({s['dir']})")
        elif not py_files:
            missing.append(f"{s['name']}: .py 파일 0개 (난독화/바이너리 가능성)")

        fixtures.append({
            "name": s["name"],
            "python_files": py_files,
            "expected_finding_ids": s["expected_finding_ids"],
            "bkc_metadata": s["bkc"],
        })

        print(f"    {s['name']:28} {len(py_files):>5}  "
              f"{','.join(s['expected_finding_ids'])}")

    print("    " + "-" * 76)

    if missing:
        print("\n[주의]")
        for m in missing:
            print(f"    - {m}")
        print("    → .py 가 0개면 AST 분석 대상이 없어 자동 미탐이 됩니다.")
        print("      이 사실 자체를 결과로 기록하세요.")

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps({"fixtures": fixtures}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"\n생성 완료: {output}")
    print(f"총 {len(fixtures)}개 샘플, "
          f".py {sum(len(f['python_files']) for f in fixtures)}개")
    return 0


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="BKC ground_truth.json 생성")
    p.add_argument("--samples-root", type=Path,
                   default=Path("~/bkc_work/samples"))
    p.add_argument("--output", type=Path,
                   default=Path("experiments/bkc/ground_truth.json"))
    return p.parse_args()


if __name__ == "__main__":
    raise SystemExit(main())
