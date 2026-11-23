import json
import hashlib
from pathlib import Path
from collections import Counter, defaultdict

base = Path("experiments/week7/minseo/gnn/team_data/jaehee/seyeon_week7/gnn_data")

groups = defaultdict(list)
hashes = {}

for p in sorted(base.glob("*.json")):
    d = json.loads(p.read_text())
    scenario = d["metadata"]["scenario"]
    run = d["metadata"]["run"]

    labels = [t["label"] for t in d["targets"]]
    finding_ids = [t.get("node_id") for t in d["targets"]]

    feature_hash = hashlib.sha256(
        json.dumps(d["x"], sort_keys=True).encode()
    ).hexdigest()[:12]

    groups[scenario].append({
        "run": run,
        "labels": labels,
        "finding_ids": finding_ids,
        "nodes": len(d["x"]),
        "edges": len(d["edge_attr"]),
        "node_dim": len(d["x"][0]) if d["x"] else 0,
        "edge_dim": len(d["edge_attr"][0]) if d["edge_attr"] else 0,
        "feature_hash": feature_hash
    })

    hashes.setdefault(feature_hash, []).append(p.name)

print("=== SCENARIO GROUP AUDIT ===")
total_graphs = 0
total_targets = 0
label_total = Counter()

for scenario, items in sorted(groups.items()):
    labels = Counter()
    for item in items:
        labels.update(item["labels"])
    total_graphs += len(items)
    total_targets += sum(labels.values())
    label_total.update(labels)

    print(
        scenario,
        "graphs=", len(items),
        "targets=", sum(labels.values()),
        "labels=", dict(labels),
        "runs=", [x["run"] for x in items]
    )

print("\n=== TOTAL ===")
print("graphs:", total_graphs)
print("targets:", total_targets)
print("labels:", dict(label_total))

print("\n=== FEATURE DIMENSIONS ===")
for scenario, items in sorted(groups.items()):
    x = items[0]
    print(
        scenario,
        "node_dim=", x["node_dim"],
        "edge_dim=", x["edge_dim"],
        "nodes=", x["nodes"],
        "edges=", x["edges"]
    )

print("\n=== IDENTICAL NODE-FEATURE GRAPHS ===")
for h, names in hashes.items():
    if len(names) > 1:
        print(h, names)

print("\n=== SPLIT FEASIBILITY ===")
print("Independent scenario groups:", len(groups))
print("Positive scenario groups:",
      sum(any(1 in x["labels"] for x in items) for items in groups.values()))
print("Negative scenario groups:",
      sum(any(0 in x["labels"] for x in items) for items in groups.values()))
print("Conclusion: scenario-level generalization cannot be reliably evaluated "
      "with only these scenario groups.")
