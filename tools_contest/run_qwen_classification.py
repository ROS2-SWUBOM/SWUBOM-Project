#!/usr/bin/env python3
"""기존 패키지 분류 기능을 Qwen 으로 실제 실행하고 규칙 단독 결과와 비교한다.

분류 로직은 고치지 않는다. ros2_sbom/resolver/unknown_dependency_classifier.py 의
classify_dependency() 를 그대로 호출하고, client 만 다음 둘로 바꾼다.

  arm "rule"      client=None            -> 규칙만. 임계값 미달이면 rule_low_confidence
  arm "rule_llm"  client=OllamaJsonClient -> 규칙이 0.75 미만일 때만 Qwen 에 위임

실행:
    python3 tools_contest/run_qwen_classification.py \
        --input experiments/contest/qwen_classification/inputs/unresolved_keys.json \
        --truth experiments/contest/qwen_classification/inputs/ground_truth.json \
        --model qwen3.5:4b --host http://127.0.0.1:11435 \
        --outdir experiments/contest/qwen_classification/runs/$(date +%Y%m%d_%H%M%S)
"""
from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import asdict
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ros2_sbom.resolver.unknown_dependency_classifier import (  # noqa: E402
    ECOSYSTEMS,
    RULE_CONFIDENCE_THRESHOLD,
    classify_by_rule,
    classify_dependency,
)

# v1 = 저장소에 원래 있는 프롬프트(unknown_dependency_classifier.LLM_SYSTEM_PROMPT).
# v2 = v1 의 한 가지 문제만 고친 제안본. 분류 코드는 건드리지 않고, 클라이언트가
#      전달받은 프롬프트의 시스템 부분만 바꿔 보낸다.
#
#      고치는 문제: v1 은 사용자 메시지에 "이 키는 rosdep 에서 찾지 못했다" 는 note 를
#      그대로 실어 보낸다. 모델이 이 문장을 "그러므로 생태계도 알 수 없다" 는 근거로
#      읽어 거의 모든 키를 unknown 으로 답한다. v2 는 그 note 가 질문의 이유일 뿐
#      판정 근거가 아님을 명시하고, unknown 을 언제 쓰는지 규정한다.
#
#      평가 대상 키에 맞춘 힌트는 넣지 않는다. 특정 접두사·특정 프로젝트 이름을
#      가리키는 문장이 없어야 결과가 오염되지 않는다.
PROMPT_V2_SYSTEM = (
    "You classify ROS 2 rosdep dependency keys that failed to resolve. "
    "Decide whether the key refers to a PyPI package (pip), a Debian/Ubuntu "
    "apt package (apt), or a ROS 2 package distributed via source or a ROS "
    "repository (ros). "
    "The input states that the key was not found in rosdep base.yaml, python.yaml "
    "or rosdistro. That is the reason you are being asked; it is NOT evidence about "
    "which ecosystem the key belongs to. A key is routinely absent from those files "
    "because the rosdep snapshot is older than the package, because the package ships "
    "from its own repository, or because the maintainer wrote an upstream name directly. "
    "Judge from the key's naming convention and from what you know about the upstream "
    "project, not from its absence. "
    "Answer 'unknown' only when the key gives you no basis to prefer one ecosystem over "
    "another, or when you do not recognise the name at all. If you can name the upstream "
    "project the key refers to, do not answer 'unknown'. "
    "Also give the normalized upstream package name: for pip give the PyPI "
    "distribution name, for apt the Debian package name, for ros the package name. "
    "Set confidence to how sure you are of the ecosystem you chose. "
    "Return JSON only with keys: ecosystem, normalized_name, confidence, reason. "
    f"Allowed ecosystem values: {list(ECOSYSTEMS)}"
)


# v3 = v2 + rosdep 명명 관행(일반 지식). 평가 대상 키·프로젝트 이름은 넣지 않는다.
PROMPT_V3_NAMING = (
    "Naming conventions used by rosdep keys, which you should apply: "
    "(a) A key written in snake_case only (lowercase letters, digits and underscores, "
    "no hyphen) is almost always a ROS package name. ROS packages that are built from "
    "source inside a workspace are absent from rosdep and rosdistro by design, so their "
    "absence is expected and is not evidence against 'ros'. "
    "(b) A 'python-' or 'python3-' prefix does NOT by itself mean apt; such a key may be "
    "either apt or pip. When it is pip, the PyPI distribution name is usually the key with "
    "the prefix removed. "
    "(c) A key ending in '-pip' is an explicit pip key. "
    "(d) A key starting with 'lib' or ending in '-dev' is a Debian/Ubuntu development "
    "package (apt). "
    "(e) A key of the form 'ros-<distro>-<name>' is the Debian packaging of a ROS package (apt)."
)

PROMPT_V3_SYSTEM = PROMPT_V2_SYSTEM.replace(
    "Also give the normalized upstream package name:",
    PROMPT_V3_NAMING + " Also give the normalized upstream package name:",
)

PROMPT_SYSTEMS = {"v2": PROMPT_V2_SYSTEM, "v3": PROMPT_V3_SYSTEM}


def rewrite_prompt(prompt: str, system: str) -> str:
    """v1 프롬프트에서 사용자 payload 만 떼어 주어진 시스템 프롬프트에 붙인다."""
    marker = "\n\nUser: "
    user = prompt.split(marker, 1)[1] if marker in prompt else prompt
    return f"System: {system}{marker}{user}"


def rewrite_prompt_v2(prompt: str) -> str:
    return rewrite_prompt(prompt, PROMPT_V2_SYSTEM)


KST = timezone(timedelta(hours=9))


class OllamaJsonClient:
    """prompt(str) -> dict. unknown_dependency_classifier 가 기대하는 형태."""

    def __init__(self, host: str, model: str, timeout: float,
                 num_ctx: int, num_predict: int, seed: int, think: bool,
                 prompt_version: str = "v1"):
        self.host = host.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.num_ctx = num_ctx
        self.num_predict = num_predict
        self.seed = seed
        self.think = think
        self.prompt_version = prompt_version
        self.transcript: list[dict] = []

    def __call__(self, prompt: str) -> dict:
        if self.prompt_version in PROMPT_SYSTEMS:
            prompt = rewrite_prompt(prompt, PROMPT_SYSTEMS[self.prompt_version])
        body = {
            "model": self.model,
            "prompt": prompt,
            "format": "json",
            "stream": False,
            "think": self.think,
            "options": {
                "temperature": 0,
                "seed": self.seed,
                "num_ctx": self.num_ctx,
                "num_predict": self.num_predict,
            },
        }
        req = urllib.request.Request(
            f"{self.host}/api/generate",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        record: dict = {"prompt": prompt, "prompt_version": self.prompt_version,
                        "request_options": body["options"]}
        started = time.monotonic()
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            record.update(elapsed_seconds=round(time.monotonic() - started, 3),
                          transport_error=f"{type(exc).__name__}: {exc}",
                          raw_response=None, parsed=None)
            self.transcript.append(record)
            raise

        elapsed = round(time.monotonic() - started, 3)
        raw = data.get("response", "")
        record.update(
            elapsed_seconds=elapsed,
            raw_response=raw,
            eval_count=data.get("eval_count"),
            prompt_eval_count=data.get("prompt_eval_count"),
            total_duration_ns=data.get("total_duration"),
            done_reason=data.get("done_reason"),
        )
        try:
            parsed = json.loads(raw.strip())
        except json.JSONDecodeError as exc:
            record.update(parsed=None, parse_error=f"JSONDecodeError: {exc}")
            self.transcript.append(record)
            raise
        record.update(parsed=parsed)
        self.transcript.append(record)
        return parsed


def model_meta(host: str, model: str) -> dict:
    try:
        req = urllib.request.Request(
            f"{host.rstrip('/')}/api/show",
            data=json.dumps({"model": model}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        details = data.get("details", {})
        return {
            "family": details.get("family"),
            "parameter_size": details.get("parameter_size"),
            "quantization_level": details.get("quantization_level"),
            "format": details.get("format"),
            "digest": (data.get("model_info") or {}).get("general.basename"),
        }
    except Exception as exc:
        return {"error": f"{type(exc).__name__}: {exc}"}


def server_version(host: str) -> str | None:
    try:
        with urllib.request.urlopen(f"{host.rstrip('/')}/api/version", timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8")).get("version")
    except Exception:
        return None


def run_arm(items: list[dict], client) -> list[dict]:
    out = []
    for index, item in enumerate(items, start=1):
        key = item["key"]
        required_by = item.get("required_by", [])
        started = time.monotonic()
        result = classify_dependency(key, required_by, client)
        elapsed = round(time.monotonic() - started, 3)
        row = asdict(result)
        row["required_by"] = required_by
        row["elapsed_seconds"] = elapsed
        out.append(row)
        print(f"  [{index:2d}/{len(items)}] {key:34s} -> {row['ecosystem']:8s} "
              f"{row['confidence']:.2f}  ({row['method']}, {elapsed:.1f}s)")
    return out


def grade(arm_rows: list[dict], truth: dict[str, dict]) -> dict:
    stats = {"total": 0, "graded": 0, "correct_ecosystem": 0, "wrong_ecosystem": 0,
             "correct_name": 0, "answered_unknown": 0, "llm_error": 0, "no_truth": 0}
    per_class: dict[str, dict] = {}
    rows = []
    for row in arm_rows:
        key = row["key"]
        t = truth.get(key)
        stats["total"] += 1
        if row["method"] == "llm_error":
            stats["llm_error"] += 1
        if row["ecosystem"] == "unknown":
            stats["answered_unknown"] += 1
        entry = dict(row)
        if not t:
            stats["no_truth"] += 1
            entry["correct"] = None
            rows.append(entry)
            continue
        stats["graded"] += 1
        ok = row["ecosystem"] == t["truth_ecosystem"]
        name_ok = row["normalized_name"] == t["truth_normalized_name"]
        entry.update(truth_ecosystem=t["truth_ecosystem"],
                     truth_normalized_name=t["truth_normalized_name"],
                     evidence_source=t["evidence_source"],
                     correct=ok, normalized_name_correct=name_ok)
        stats["correct_ecosystem"] += ok
        stats["wrong_ecosystem"] += not ok
        stats["correct_name"] += name_ok
        bucket = per_class.setdefault(t["truth_ecosystem"], {"n": 0, "correct": 0})
        bucket["n"] += 1
        bucket["correct"] += ok
        rows.append(entry)
    if stats["graded"]:
        stats["ecosystem_accuracy"] = round(stats["correct_ecosystem"] / stats["graded"], 4)
        stats["normalized_name_accuracy"] = round(stats["correct_name"] / stats["graded"], 4)
    for bucket in per_class.values():
        bucket["accuracy"] = round(bucket["correct"] / bucket["n"], 4)
    return {"stats": stats, "per_truth_class": per_class, "rows": rows}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", required=True)
    ap.add_argument("--truth", required=True)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--model", default="qwen3.5:4b")
    ap.add_argument("--host", default="http://127.0.0.1:11435")
    ap.add_argument("--timeout", type=float, default=300.0)
    ap.add_argument("--num-ctx", type=int, default=4096)
    ap.add_argument("--num-predict", type=int, default=512)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--think", action="store_true",
                    help="thinking 을 켠다. 기본은 꺼짐(qwen3 계열은 끄지 않으면 JSON 이 비어 온다)")
    ap.add_argument("--prompt-version", choices=("v1", "v2", "v3"), default="v1",
                    help="v1=저장소 원본 프롬프트, v2=제안 수정본")
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    items = payload["items"][: args.limit] if args.limit else payload["items"]
    truth_doc = json.loads(Path(args.truth).read_text(encoding="utf-8"))
    truth = {row["key"]: row for row in truth_doc["items"]}

    started_at = datetime.now(KST)
    print("=" * 78)
    print(f"패키지 분류 실행  대상 {len(items)}건   임계값 {RULE_CONFIDENCE_THRESHOLD}")
    print(f"모델 {args.model}   서버 {args.host}   seed {args.seed}  temperature 0")
    print(f"프롬프트 {args.prompt_version}"
          f"  ({ {'v1': '저장소 원본', 'v2': 'note 문장 교정', 'v3': 'note 교정 + 명명 관행 주입'}[args.prompt_version] })")
    print("=" * 78)

    print("\n[arm 1/2] 규칙만 (client=None)")
    rule_rows = run_arm(items, None)

    print(f"\n[arm 2/2] 규칙 + Qwen ({args.model})")
    client = OllamaJsonClient(args.host, args.model, args.timeout,
                              args.num_ctx, args.num_predict, args.seed, args.think,
                              args.prompt_version)
    llm_rows = run_arm(items, client)

    finished_at = datetime.now(KST)
    rule_graded = grade(rule_rows, truth)
    llm_graded = grade(llm_rows, truth)

    delegated = [r["key"] for r in items
                 if (classify_by_rule(r["key"]) is None
                     or classify_by_rule(r["key"]).confidence < RULE_CONFIDENCE_THRESHOLD)]
    flips = []
    rule_by_key = {r["key"]: r for r in rule_rows}
    for row in llm_rows:
        before = rule_by_key[row["key"]]
        if before["ecosystem"] != row["ecosystem"] or before["normalized_name"] != row["normalized_name"]:
            t = truth.get(row["key"], {})
            flips.append({
                "key": row["key"],
                "rule": f"{before['ecosystem']}/{before['normalized_name']}@{before['confidence']:.2f}",
                "rule_llm": f"{row['ecosystem']}/{row['normalized_name']}@{row['confidence']:.2f}",
                "truth": f"{t.get('truth_ecosystem')}/{t.get('truth_normalized_name')}",
                "direction": (
                    "교정" if before["ecosystem"] != t.get("truth_ecosystem")
                    and row["ecosystem"] == t.get("truth_ecosystem")
                    else "개악" if before["ecosystem"] == t.get("truth_ecosystem")
                    and row["ecosystem"] != t.get("truth_ecosystem")
                    else "이름만 변경" if before["ecosystem"] == row["ecosystem"]
                    else "변경(정오 동일)"
                ),
            })

    meta = {
        "started_at": started_at.isoformat(),
        "finished_at": finished_at.isoformat(),
        "wall_seconds": round((finished_at - started_at).total_seconds(), 1),
        "input_file": args.input,
        "truth_file": args.truth,
        "classifier": "ros2_sbom/resolver/unknown_dependency_classifier.py::classify_dependency",
        "classifier_modified": False,
        "rule_confidence_threshold": RULE_CONFIDENCE_THRESHOLD,
        "model": args.model,
        "prompt_version": args.prompt_version,
        "prompt_source": ("ros2_sbom/resolver/unknown_dependency_classifier.py::"
                          "LLM_SYSTEM_PROMPT" if args.prompt_version == "v1"
                          else f"tools_contest/run_qwen_classification.py::PROMPT_{args.prompt_version.upper()}_SYSTEM"),
        "ollama_host": args.host,
        "ollama_server_version": server_version(args.host),
        "model_details": model_meta(args.host, args.model),
        "decoding": {"temperature": 0, "seed": args.seed, "num_ctx": args.num_ctx,
                     "num_predict": args.num_predict, "think": args.think},
        "delegated_to_llm": delegated,
        "delegated_count": len(delegated),
        "machine": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "cpu_count": __import__("os").cpu_count(),
            "git_commit": _git_commit(),
        },
    }

    (outdir / "run_meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (outdir / "arm_rule_only.json").write_text(
        json.dumps(rule_graded, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (outdir / "arm_rule_plus_qwen.json").write_text(
        json.dumps(llm_graded, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (outdir / "model_io.json").write_text(
        json.dumps({"model": args.model, "prompt_version": args.prompt_version,
                    "calls": client.transcript},
                   indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (outdir / "flips.json").write_text(
        json.dumps(flips, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("\n" + "=" * 78)
    print("결과 요약")
    print("=" * 78)
    for label, graded in (("규칙만", rule_graded), ("규칙+Qwen", llm_graded)):
        s = graded["stats"]
        print(f"  {label:10s} 생태계 정확도 {s['correct_ecosystem']}/{s['graded']} = "
              f"{s.get('ecosystem_accuracy', 0):.1%}   "
              f"정규화 이름 {s['correct_name']}/{s['graded']} = "
              f"{s.get('normalized_name_accuracy', 0):.1%}   "
              f"unknown {s['answered_unknown']}  llm_error {s['llm_error']}")
    print(f"\n  LLM 위임 {len(delegated)}건 / 전체 {len(items)}건")
    print(f"  판정이 바뀐 키 {len(flips)}건")
    for flip in flips:
        print(f"    {flip['key']:34s} {flip['rule']:34s} -> {flip['rule_llm']:38s} "
              f"[{flip['direction']}] 정답 {flip['truth']}")
    print(f"\n저장: {outdir}")
    return 0


def _git_commit() -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                              capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return None


if __name__ == "__main__":
    raise SystemExit(main())
