import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
INPUT_DIR = BASE / "prepared"
OUTPUT_DIR = BASE / "outputs"

REQUIRED_STRINGS = [
    "summary",
    "supply_chain_explanation",
    "control_impact_explanation",
]

REQUIRED_ARRAYS = [
    "evidence_used",
    "limitations",
    "unknowns",
]

inputs = sorted(INPUT_DIR.glob("E*_prepared.json"))

total = len(inputs)
passed = 0
failed = 0
missing = []
errors = []

print("===== WEEK7 LLM OUTPUT VALIDATION =====")
print("Expected inputs:", total)
print()

for file in inputs:
    output_file = OUTPUT_DIR / (file.stem.replace("_prepared", "") + "_explanation.json")

    if not output_file.exists():
        failed += 1
        missing.append(file.name)
        print("[MISSING]", file.name)
        continue

    try:
        with open(output_file, encoding="utf-8") as f:
            data = json.load(f)

        file_errors = []

        for key in REQUIRED_STRINGS:
            if key not in data:
                file_errors.append("missing key: " + key)
            elif not isinstance(data[key], str):
                file_errors.append("not string: " + key)
            elif not data[key].strip():
                file_errors.append("empty string: " + key)

        for key in REQUIRED_ARRAYS:
            if key not in data:
                file_errors.append("missing key: " + key)
            elif not isinstance(data[key], list):
                file_errors.append("not array: " + key)

        if file_errors:
            failed += 1
            errors.append(file.name + " | " + "; ".join(file_errors))
            print("[FAIL]", file.name, file_errors)
        else:
            passed += 1
            print("[PASS]", file.name)

    except Exception as e:
        failed += 1
        errors.append(file.name + " | JSON error: " + str(e))
        print("[ERROR]", file.name, e)

print()
print("===== SUMMARY =====")
print("Total:", total)
print("Passed:", passed)
print("Failed:", failed)

report = BASE / "validation_report.txt"
report.write_text(
    "Week7 LLM Output Validation\n"
    + "Total: " + str(total) + "\n"
    + "Passed: " + str(passed) + "\n"
    + "Failed: " + str(failed) + "\n\n"
    + "Missing files:\n"
    + "\n".join(missing)
    + "\n\nErrors:\n"
    + "\n".join(errors),
    encoding="utf-8"
)

print("Report saved:", report)
