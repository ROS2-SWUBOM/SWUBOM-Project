import json, csv, hashlib
from pathlib import Path
from collections import Counter

base = Path("experiments/week7/minseo/gnn/team_data/jaehee/seyeon_week7")
gdir = base / "gnn_data"

print("=== INDEPENDENT GT ===")
gt = base / "independent_structural_gt.csv"
if gt.exists():
    with open(gt, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    print("rows:", len(rows))
    if rows:
        print("columns:", list(rows[0]))
        for key in rows[0]:
            vals = Counter(r.get(key, "") for r in rows)
            if len(vals) <= 12:
                print(key, dict(vals))

print("\n=== GRAPH TARGET LABELS ===")
label_counts = Counter()
seen_hash = {}
for p in sorted(gdir.glob("*.json")):
    d = json.loads(p.read_text())
    targets = d.get("targets", [])
    labs = Counter(str(t.get("label")) for t in targets)
    label_counts.update(labs)
    h = hashlib.sha256(p.read_bytes()).hexdigest()
    duplicate = seen_hash.get(h)
    if duplicate:
        print("DUPLICATE:", p.name, "==", duplicate)
    seen_hash[h] = p.name
    print(p.name, "nodes", len(d.get("node_ids", [])),
          "edges", len(d.get("edge_attr", [])),
          "targets", len(targets), "labels", dict(labs),
          "meta", d.get("metadata", {}))

print("\nTOTAL LABELS:", dict(label_counts))

print("\n=== TRAIN SCRIPT SPLIT / LABEL SOURCE ===")
p = Path("gnn_poc/train_gnn_torch.py")
lines = p.read_text(errors="ignore").splitlines()
for i, line in enumerate(lines, 1):
    if any(k in line.lower() for k in ["groups", "scenario", "splitter", "stratified", "target", "label_source", "samples.append", "fold"]):
        print(f"{i}: {line.strip()[:200]}")
