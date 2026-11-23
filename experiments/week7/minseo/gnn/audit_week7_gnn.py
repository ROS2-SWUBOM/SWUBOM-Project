import json
import csv
from pathlib import Path
from collections import Counter

base = Path("experiments/week7/minseo/gnn/team_data/jaehee")
data_dir = base / "seyeon_week7" / "gnn_data"

files = sorted(data_dir.glob("*.json"))
print("=== GRAPH DATA AUDIT ===")
print("graphs:", len(files))

for f in files:
    try:
        d = json.load(open(f))
        print(f"\n{f.name}")
        print("top_keys:", list(d.keys())[:12] if isinstance(d, dict) else type(d).__name__)
        if isinstance(d, dict):
            for k, v in d.items():
                if isinstance(v, list):
                    print(f"  {k}: list({len(v)})")
    except Exception as e:
        print(f"{f.name}: ERROR {e}")

print("\n=== CSV SUMMARY ===")
for f in sorted(base.glob("*.csv")):
    print("\n--", f.name)
    with open(f, newline="", encoding="utf-8-sig") as fp:
        rows = list(csv.reader(fp))
    print("rows:", max(0, len(rows)-1))
    if rows:
        print("header:", rows[0][:12])
        for row in rows[1:4]:
            print(" ", row[:8])

print("\n=== RESULTS DOC KEY LINES ===")
f = base / "RESULTS.md"
if f.exists():
    for line in f.read_text(errors="ignore").splitlines():
        if any(x in line.lower() for x in ["accuracy", "precision", "recall", "f1", "split", "label", "graph", "target", "결과", "한계"]):
            print(line[:220])

print("\n=== GNN CODE SETTINGS ===")
for f in [Path("gnn_poc/train_gnn_torch.py"), Path("gnn_poc/train_gnn_numpy.py"), base / "seyeon_week7/convert_week7_gnn.py"]:
    if f.exists():
        print("\n--", f)
        lines = f.read_text(errors="ignore").splitlines()
        for i, line in enumerate(lines, 1):
            if any(x in line.lower() for x in ["split", "fold", "label", "target", "epoch", "seed", "feature", "train_test", "accuracy", "precision", "recall"]):
                print(f"{i}: {line[:180]}")
