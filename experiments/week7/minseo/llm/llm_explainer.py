import json
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parents[3]

SPEC_PATH = BASE / "experiments/week6/minseo/LLM_IO_SPEC.json"
OUTPUT_DIR = BASE / "experiments/week6/minseo/llm_results"

MODEL = "qwen3.5:4b"
API_URL = "http://127.0.0.1:11434/api/chat"


def load_spec():
    with open(SPEC_PATH, encoding="utf-8") as f:
        return json.load(f)


def validate_input(data):
    required = [
        "experiment_id",
        "run_id",
        "supply_chain_risk",
        "control_impact",
        "scts",
        "gnn"
    ]

    for key in required:
        if key not in data:
            raise ValueError("필수 입력 누락: " + key)

    if not isinstance(data["supply_chain_risk"], dict):
        raise ValueError("supply_chain_risk 형식 오류")

    if not isinstance(data["control_impact"], dict):
        raise ValueError("control_impact 형식 오류")

    if not isinstance(data["scts"], dict):
        raise ValueError("scts 형식 오류")

    if not isinstance(data["gnn"], dict):
        raise ValueError("gnn 형식 오류")


def make_prompt(data, spec):
    output_fields = list(spec["output"].keys())

    system_prompt = """
너는 ROS2 소프트웨어 공급망 분석 결과를 설명하는 도우미다.

규칙:
1. 입력 JSON에 존재하는 사실만 설명한다.
2. 새로운 CVE, 취약점, 경로, 수치, 런타임 결과를 만들지 않는다.
3. REACHABLE은 구조적 도달 가능성을 뜻하며 공격 성공을 뜻하지 않는다.
4. UNKNOWN과 미확인 값은 임의로 판단하지 않는다.
5. GNN이 experimental_poc이면 예측 결과로 표현하지 않는다.
6. SCTS와 CRG impact_score를 같은 의미로 취급하지 않는다.
7. 설명에 사용한 근거를 evidence_used에 기록한다.
8. 확인되지 않은 사항은 unknowns 또는 limitations에 기록한다.
9. 한국어로 작성한다.
10. 지정된 JSON 필드만 출력한다.

출력 필드:
""" + json.dumps(output_fields, ensure_ascii=False)

    user_prompt = """
다음 SWUBOM 분석 결과를 설명해라.

분석 입력:
""" + json.dumps(data, ensure_ascii=False, indent=2)

    return system_prompt, user_prompt


def call_ollama(system_prompt, user_prompt):
    payload = {
        "model": MODEL,
        "stream": False,
        "format": "json",
        "options": {
            "temperature": 0.1,
            "num_ctx": 1024,
            "num_batch": 64,
            "num_predict": 512
        },
        "messages": [
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": user_prompt
            }
        ]
    }

    request = urllib.request.Request(
        API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    with urllib.request.urlopen(request, timeout=240) as response:
        result = json.loads(response.read().decode("utf-8"))

    return result["message"]["content"]


def validate_output(result, spec):
    required = list(spec["output"].keys())

    for key in required:
        if key not in result:
            raise ValueError("LLM 출력 필드 누락: " + key)

    for key in ["summary", "supply_chain_explanation",
                "control_impact_explanation"]:
        if not isinstance(result[key], str):
            raise ValueError("문자열 형식 오류: " + key)

    for key in ["evidence_used", "limitations", "unknowns"]:
        if not isinstance(result[key], list):
            raise ValueError("배열 형식 오류: " + key)


def main():
    spec = load_spec()

    # 명세서에 포함된 예시 입력을 이용한 첫 연결 테스트
    data = spec["input"]

    validate_input(data)

    system_prompt, user_prompt = make_prompt(data, spec)

    print("===== Ollama LLM 호출 =====")
    print("Model:", MODEL)
    print("Experiment:", data["experiment_id"])
    print("Run:", data["run_id"])

    raw = call_ollama(system_prompt, user_prompt)
    result = json.loads(raw)

    validate_output(result, spec)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output = {
        "test_type": "LLM_IO_SPEC_fixture_test",
        "model": MODEL,
        "input": data,
        "output": result
    }

    output_path = OUTPUT_DIR / "E3_run_01_explanation.json"

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print("\n===== LLM 설명 결과 =====")
    print(json.dumps(result, ensure_ascii=False, indent=2))

    print("\n===== 검증 결과 =====")
    print("필수 출력 필드:", "통과")
    print("출력 자료형:", "통과")
    print("결과 저장:", output_path)


if __name__ == "__main__":
    main()
