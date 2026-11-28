import json
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parents[4]
DIR = BASE / "experiments/week7/minseo/llm"
INPUT_DIR = DIR / "prepared"
OUTPUT_DIR = DIR / "outputs"
LOG_DIR = DIR / "logs"
MODEL = "qwen3.5:4b"

SPEC = json.load(open(DIR / "LLM_IO_SPEC.json", encoding="utf-8"))
FIELDS = list(SPEC["output"].keys())

def make_prompt(data):
    system = f"""
ROS2 공급망 분석 설명 도우미다.
입력 JSON의 사실만 사용하고 사실을 창작하지 않는다.
REACHABLE은 공격 성공을 의미하지 않는다.
UNKNOWN은 임의로 판단하지 않는다.
GNN experimental_poc는 확정 예측으로 표현하지 않는다.
SCTS와 CRG impact_score를 혼동하지 않는다.
evidence_used에는 사용한 입력 근거를 기록한다.
limitations와 unknowns를 명시한다.
모든 출력은 한국어로 작성한다.
evidence_used, limitations, unknowns는 반드시 JSON 배열로 출력한다.
지정된 필드만 포함하고 JSON 이외의 텍스트는 출력하지 않는다.
출력 필드: {json.dumps(FIELDS, ensure_ascii=False)}
"""
    user = json.dumps(data, ensure_ascii=False)
    return system, user

def validate(data, result):
    errors = []
    for key in FIELDS:
        if key not in result:
            errors.append("missing: " + key)
    for key in ("summary", "supply_chain_explanation",
                "control_impact_explanation"):
        if key in result and not isinstance(result[key], str):
            errors.append("not string: " + key)
    for key in ("evidence_used", "limitations", "unknowns"):
        if key in result and (
            not isinstance(result[key], list)
            or not all(isinstance(x, str) for x in result[key])
        ):
            errors.append("not string array: " + key)
    return errors

def run(data):
    system, user = make_prompt(data)
    payload = {
        "model": MODEL,
        "think": False,
        "stream": False,
        "format": "json",
        "options": {
            "temperature": 0.1,
            "num_ctx": 4096,
            "num_batch": 64,
            "num_predict": 1024
        },
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user}
        ]
    }
    req = urllib.request.Request(
        "http://127.0.0.1:11434/api/chat",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=300) as res:
        raw = json.loads(res.read().decode())
    return json.loads(raw["message"]["content"])

def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    files = sorted(INPUT_DIR.glob("E*_prepared.json"))
    ok, fail = 0, 0
    failures = []

    for file in files:
        try:
            data = json.load(open(file, encoding="utf-8"))
            result = run(data)
            errors = validate(data, result)
            if errors:
                raise ValueError("; ".join(errors))

            out = OUTPUT_DIR / (file.stem.replace("_prepared", "") + "_explanation.json")
            json.dump(result, open(out, "w", encoding="utf-8"),
                      ensure_ascii=False, indent=2)
            ok += 1
        except Exception as e:
            fail += 1
            failures.append(file.name + ": " + str(e))

    (LOG_DIR / "run_errors.txt").write_text(
        "\n".join(failures), encoding="utf-8"
    )
    print(f"전체 {len(files)} | 성공 {ok} | 실패 {fail}")

if __name__ == "__main__":
    main()
