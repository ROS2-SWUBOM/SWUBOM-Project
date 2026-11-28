import csv
from pathlib import Path

BASE = Path(__file__).resolve().parent
INPUT_DIR = BASE / "prepared"
OUT = BASE / "llm_quality_review.csv"

criteria = [
    "evidence_consistency",
    "factual_correctness",
    "reachability_interpretation",
    "uncertainty_handling",
    "output_completeness",
]

files = sorted(INPUT_DIR.glob("E*_prepared.json"))

with open(OUT, "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow([
        "experiment",
        "run",
        *criteria,
        "total_score_10",
        "hallucination",
        "review_notes",
    ])

    for file in files:
        name = file.stem.replace("_prepared", "")
        experiment = name[:2]
        run = name[2:]
        writer.writerow([
            experiment,
            run,
            "", "", "", "", "",
            "",
            "",
            ""
        ])

print("Created:", OUT)
print("Cases:", len(files))
print("Score: each criterion 0-2, total 0-10")
