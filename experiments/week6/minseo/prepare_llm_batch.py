import json
from pathlib import Path

BASE = Path("experiments/week6/minseo/llm_inputs")
PROMPT_DIR = Path("experiments/week6/minseo/llm_prompts")
RESULT_DIR = Path("experiments/week6/minseo/llm_results")

MODEL = "qwen3.5:4b"

OUTPUT_KEYS = [
    "summary",
    "supply_chain_explanation",
    "control_impact_explanation",
    "evidence_used",
    "limitations",
    "unknowns"
]

GUARDRAILS = [
    "Use only facts explicitly present in the input.",
    "Do not invent CVE, package, path, runtime, or vulnerability facts.",
    "Structural reachability does not prove successful attack execution.",
    "Do not interpret UNKNOWN or NOT_APPLICABLE as a confirmed result.",
    "Do not present experimental GNN values as validated predictions.",
    "Do not confuse SCTS with CRG impact_score.",
    "Distinguish missing evidence from evidence of absence.",
    "Return valid JSON only, without Markdown code fences."
]

def make_prompt(data):
    evidence = data["supply_chain_risk"]["evidence"]
    impact = data["control_impact"]

    compact_input = {
        "experiment_id": data["experiment_id"],
        "run_id": data["run_id"],
        "supply_chain_risk": evidence,
        "control_impact": {
            "critical_interface": impact.get("critical_interface"),
            "node_count": impact.get("node_count"),
            "edge_count": impact.get("edge_count"),
            "graph_source": data["provenance"].get("graph_file"),
            "graph_available": data["provenance"].get("graph_available")
        },
        "SCTS": data["SCTS"],
        "GNN": data["GNN"],
        "unknowns": data["unknowns"]
    }

    request = {
        "task": "Explain the ROS2 software supply-chain analysis using the supplied evidence.",
        "required_output_keys": OUTPUT_KEYS,
        "guardrails": GUARDRAILS,
        "input": compact_input
    }

    return (
        "You are a technical assistant explaining ROS2 SBOM analysis results.\n"
        "Follow the task, output keys, and guardrails exactly.\n"
        "The output must be a JSON object with all required keys.\n"
        "evidence_used, limitations, and unknowns must be JSON arrays of strings.\n\n"
        + json.dumps(request, ensure_ascii=False, indent=2)
    )

def validate_output(data):
    errors = []

    if not isinstance(data, dict):
        return ["Output must be a JSON object."]

    for key in OUTPUT_KEYS:
        if key not in data:
            errors.append("Missing key: " + key)

    for key in [
        "summary",
        "supply_chain_explanation",
        "control_impact_explanation"
    ]:
        if key in data and not isinstance(data[key], str):
            errors.append(key + " must be a string.")

    for key in ["evidence_used", "limitations", "unknowns"]:
        if key in data:
            if not isinstance(data[key], list):
                errors.append(key + " must be an array.")
            elif not all(isinstance(x, str) for x in data[key]):
                errors.append(key + " must contain only strings.")

    return errors

def main():
    PROMPT_DIR.mkdir(parents=True, exist_ok=True)
    RESULT_DIR.mkdir(parents=True, exist_ok=True)

    files = sorted(BASE.glob("E*_run_*.json"))
    manifest = []

    for path in files:
        data = json.loads(path.read_text(encoding="utf-8"))

        required = [
            "experiment_id", "run_id", "supply_chain_risk",
            "control_impact", "SCTS", "GNN", "provenance", "unknowns"
        ]

        missing = [key for key in required if key not in data]
        if missing:
            print("입력 누락:", path.name, missing)
            continue

        prompt = make_prompt(data)
        prompt_path = PROMPT_DIR / (path.stem + "_prompt.txt")
        prompt_path.write_text(prompt, encoding="utf-8")

        manifest.append({
            "experiment_id": data["experiment_id"],
            "run_id": data["run_id"],
            "input_file": str(path),
            "prompt_file": str(prompt_path),
            "model": MODEL,
            "inference_status": "NOT_RUN",
            "output_validation": "PENDING"
        })

        print("프롬프트 생성:", prompt_path.name)

    manifest_path = PROMPT_DIR / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("\n===== 배치 준비 결과 =====")
    print("입력 파일:", len(files))
    print("프롬프트 생성:", len(manifest))
    print("모델:", MODEL)
    print("추론 상태: NOT_RUN")
    print("Manifest:", manifest_path)

if __name__ == "__main__":
    main()
