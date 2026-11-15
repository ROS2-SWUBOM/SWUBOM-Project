#!/usr/bin/env python3
"""Week 6 마무리 — LLM 최소 연결 테스트 실행기 (세연 PC).

배경

민서는 `experiments/week6/minseo/llm_explainer.py`로 "CRG·SCTS 결과 JSON → LLM 설명"
최소 연결 테스트를 설계했으나, 본인 PC의 메모리 부족(필요 5.3GiB / 가용 4.3GiB)으로
Ollama 요청이 HTTP 500 실패했다. 6주차 체크리스트 5번이 이 때문에 열려 있다.

세연 PC는 총 12GiB / 가용 약 10GiB이고 Ollama가 이미 떠 있다.
따라서 같은 코드를 이 PC에서 그대로 실행해 연결 테스트를 마친다.

민서의 파일은 수정하지 않는다. 모듈을 불러온 뒤 `MODEL`과 `OUTPUT_DIR`만 바꿔
세연 디렉터리에 결과를 쓴다.

모델 주의

프로젝트 기준 모델은 `qwen3.5:4b`다. 이 PC에 받아둔 모델이 다르면
`--model`로 지정해 실행하고, 결과에 **어떤 모델로 테스트했는지 반드시 기록한다.**
기준 모델이 아닌 모델로 통과한 연결 테스트는 "파이프라인 연결 확인"이며
기준 모델의 응답 품질 검증이 아니다.

사용
  python3 tools_week6/run_llm_connection_test.py --model qwen3:8b
  python3 tools_week6/run_llm_connection_test.py --model qwen3.5:4b --num-ctx 4096
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

KST = timezone(timedelta(hours=9))
PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXPLAINER = PROJECT_ROOT / "experiments/week6/minseo/llm_explainer.py"
TAGS_URL = "http://127.0.0.1:11434/api/tags"


def load_explainer():
    spec = importlib.util.spec_from_file_location("minseo_llm_explainer", EXPLAINER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def memory_snapshot() -> dict[str, str]:
    snapshot: dict[str, str] = {}
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            key, _, value = line.partition(":")
            if key in {"MemTotal", "MemAvailable", "SwapTotal", "SwapFree"}:
                snapshot[key] = value.strip()
    except OSError:
        pass
    return snapshot


def available_models() -> list[dict[str, object]]:
    try:
        with urllib.request.urlopen(TAGS_URL, timeout=10) as response:
            data = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, json.JSONDecodeError):
        return []
    return [
        {
            "name": m.get("name"),
            "size_bytes": m.get("size"),
            "parameter_size": (m.get("details") or {}).get("parameter_size"),
            "quantization": (m.get("details") or {}).get("quantization_level"),
        }
        for m in data.get("models", [])
    ]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--model",
        default=None,
        help="사용할 Ollama 모델. 생략하면 민서 코드의 기준 모델(qwen3.5:4b)을 그대로 쓴다.",
    )
    parser.add_argument(
        "--num-ctx",
        type=int,
        default=None,
        help="컨텍스트 길이 재지정. 민서 기본값은 1024다.",
    )
    parser.add_argument(
        "--no-think",
        action="store_true",
        help=(
            "thinking 모델에 think=false 를 보낸다. qwen3 계열은 thinking이 num_predict를 "
            "다 써서 content가 비고 JSONDecodeError가 난다."
        ),
    )
    parser.add_argument(
        "--num-predict",
        type=int,
        default=None,
        help="응답 토큰 상한 재지정. 민서 기본값은 512다.",
    )
    parser.add_argument(
        "--out-dir",
        default=PROJECT_ROOT / "experiments/week6/seyeon/llm_connection_test",
        type=Path,
    )
    args = parser.parse_args()

    module = load_explainer()
    baseline_model = module.MODEL
    model = args.model or baseline_model

    installed = available_models()
    installed_names = [str(m["name"]) for m in installed]

    print("=== 환경 ===")
    memory = memory_snapshot()
    for key, value in memory.items():
        print(f"  {key:<14} {value}")
    print(f"  CPU            {platform.processor() or platform.machine()}")
    print(f"  설치된 모델    {installed_names or '(조회 실패)'}")
    print(f"  기준 모델      {baseline_model}")
    print(f"  테스트 모델    {model}")
    print()

    if installed_names and model not in installed_names:
        print(f"[중단] 모델 '{model}'이 이 PC에 없다. 먼저 `ollama pull {model}` 필요.")
        print(f"       사용 가능: {installed_names}")
        return 2

    # 민서 코드를 수정하지 않고 모델·출력 경로만 바꾼다.
    module.MODEL = model
    module.OUTPUT_DIR = args.out_dir
    if args.num_ctx is not None or args.no_think or args.num_predict is not None:

        def call_patched(system_prompt: str, user_prompt: str) -> str:
            options = {
                "temperature": 0.1,
                "num_batch": 64,
                "num_predict": args.num_predict if args.num_predict is not None else 512,
                "num_ctx": args.num_ctx if args.num_ctx is not None else 1024,
            }
            body: dict[str, object] = {
                "model": module.MODEL,
                "stream": False,
                "format": "json",
                "options": options,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            }
            if args.no_think:
                body["think"] = False
            print(f"  (옵션 재지정: {options}, think={body.get('think', 'default')})")
            request = urllib.request.Request(
                module.API_URL,
                data=json.dumps(body).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=900) as response:
                result = json.loads(response.read().decode("utf-8"))
            message = result.get("message") or {}
            content = message.get("content") or ""
            if not content.strip():
                raise RuntimeError(
                    "모델이 빈 content를 반환했다. "
                    f"done_reason={result.get('done_reason')}, "
                    f"thinking_chars={len(message.get('thinking') or '')}, "
                    "thinking 모델이면 --no-think 또는 num_predict 증가가 필요하다."
                )
            return content

        module.call_ollama = call_patched

    args.out_dir.mkdir(parents=True, exist_ok=True)

    # 민서 코드의 단계를 그대로 쓰되, 원시 응답을 반드시 저장한다.
    #   load_spec / validate_input / make_prompt / validate_output  → 민서 코드
    #   호출 자체                                                   → 모델·옵션만 교체
    spec = module.load_spec()
    fixture = spec["input"]
    module.validate_input(fixture)
    system_prompt, user_prompt = module.make_prompt(fixture, spec)

    print("===== Ollama 호출 =====")
    print(f"  Experiment {fixture['experiment_id']} / {fixture['run_id']}")

    started = time.monotonic()
    connection_status = "FAIL"
    schema_status = "NOT_REACHED"
    error: str | None = None
    raw_text: str | None = None
    parsed: object | None = None
    schema_error: str | None = None

    try:
        raw_text = module.call_ollama(system_prompt, user_prompt)
        connection_status = "PASS"
    except Exception as exc:  # noqa: BLE001 - 실패 원인을 그대로 기록한다
        error = f"{type(exc).__name__}: {exc}"
        print(f"  [연결 실패] {error}")

    if raw_text is not None:
        try:
            parsed = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            schema_status = "FAIL"
            schema_error = f"JSONDecodeError: {exc}"
        if parsed is not None:
            try:
                module.validate_output(parsed, spec)
                schema_status = "PASS"
            except Exception as exc:  # noqa: BLE001
                schema_status = "FAIL"
                schema_error = f"{type(exc).__name__}: {exc}"

    elapsed = round(time.monotonic() - started, 1)

    # 자료형 대조표 — 민서가 바로 쓸 수 있게 남긴다.
    field_report: list[dict[str, object]] = []
    if isinstance(parsed, dict):
        for key, expected in spec["output"].items():
            actual = parsed.get(key, "__MISSING__")
            field_report.append(
                {
                    "field": key,
                    "expected_type": type(expected).__name__,
                    "actual_type": "missing" if actual == "__MISSING__" else type(actual).__name__,
                    "ok": actual != "__MISSING__"
                    and type(actual).__name__ == type(expected).__name__,
                }
            )
        (args.out_dir / "model_output_raw.json").write_text(
            json.dumps(parsed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    status = "PASS" if connection_status == "PASS" and schema_status == "PASS" else "FAIL"

    record = {
        "generated_at": datetime.now(KST).isoformat(),
        "role": "세연",
        "week6_item": "체크리스트 5 — CRG·SCTS JSON → LLM 설명 기능 최소 연결 테스트",
        "why_run_here": (
            "민서 PC는 메모리 부족(필요 5.3GiB / 가용 4.3GiB)으로 HTTP 500 실패. "
            "세연 PC에서 동일 코드를 실행했다."
        ),
        "code_under_test": str(EXPLAINER.relative_to(PROJECT_ROOT)),
        "code_modified": False,
        "baseline_model": baseline_model,
        "model_used": model,
        "model_substituted": model != baseline_model,
        "num_ctx_override": args.num_ctx,
        "num_predict_override": args.num_predict,
        "think_disabled": args.no_think,
        "installed_models": installed,
        "memory": memory,
        "status": status,
        "connection_status": connection_status,
        "output_schema_status": schema_status,
        "elapsed_seconds": elapsed,
        "error": error,
        "schema_error": schema_error,
        "output_field_report": field_report,
        "input_fixture": "LLM_IO_SPEC.json 의 input 예시 (민서 설계 그대로)",
        "limitations": [
            "이 테스트는 파이프라인 연결과 출력 스키마 확인이다. 응답 내용의 사실성 검증이 아니다.",
            "기준 모델이 아닌 모델로 실행한 경우 기준 모델의 응답 품질을 보장하지 않는다.",
            "입력은 명세의 예시 fixture이며 E1~E5 실행별 프롬프트 15개 추론은 별도다.",
            "민서 기본 num_ctx는 1024다. 실행별 프롬프트는 6KB~39KB이므로 잘릴 수 있다.",
        ],
    }
    record_path = args.out_dir / "llm_connection_test.json"
    record_path.write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print()
    print(f"=== 연결 테스트   : {connection_status} ({elapsed}s) ===")
    print(f"=== 출력 스키마   : {schema_status} ===")
    if schema_error:
        print(f"    사유: {schema_error}")
    if field_report:
        print()
        print(f"    {'필드':<28} {'기대':<8} {'실제':<10} 판정")
        for row in field_report:
            print(
                f"    {str(row['field']):<28} {str(row['expected_type']):<8} "
                f"{str(row['actual_type']):<10} {'OK' if row['ok'] else 'MISMATCH'}"
            )
    print()
    print(f"기록: {record_path}")
    if model != baseline_model:
        print(f"주의: 기준 모델 {baseline_model} 이 아니라 {model} 으로 테스트했다.")
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
