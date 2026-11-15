import json
import random
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from sklearn.model_selection import StratifiedGroupKFold
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix
)

BASE = Path("gnn_poc")
DATA_DIR = BASE / "data"
RESULT_DIR = BASE / "results"
RESULT_DIR.mkdir(exist_ok=True)

SEED = 42
HIDDEN = 32
EPOCHS = 150

random.seed(SEED)
np.random.seed(SEED)
torch.manual_seed(SEED)

# --------------------------------------------------
# 1. 그래프 데이터 불러오기
# --------------------------------------------------

graphs = []

for path in sorted(DATA_DIR.glob("E*_run_*.json")):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)

    if not data.get("targets"):
        continue

    graph = {
        "name": path.stem,
        "scenario": data["metadata"]["scenario"],
        "x": torch.tensor(data["x"], dtype=torch.float32),
        "edge_index": torch.tensor(
            data["edge_index"], dtype=torch.long
        ),
        "edge_attr": torch.tensor(
            data["edge_attr"], dtype=torch.float32
        ),
        "targets": data["targets"]
    }

    graphs.append(graph)

samples = []

for graph_index, graph in enumerate(graphs):
    for target in graph["targets"]:
        samples.append({
            "graph_index": graph_index,
            "node_index": target["node_index"],
            "x": graph["x"][target["node_index"]].numpy(),
            "label": target["label"],
            "group": graph["name"]
        })

X = np.array([s["x"] for s in samples], dtype=np.float32)
y = np.array([s["label"] for s in samples])
groups = np.array([s["group"] for s in samples])

print("그래프 수:", len(graphs))
print("Finding 수:", len(samples))
print("Feature 차원:", X.shape[1])
print("양성:", int((y == 1).sum()))
print("음성:", int((y == 0).sum()))

# --------------------------------------------------
# 2. Edge-aware GNN 모델
# --------------------------------------------------

class EdgeGNN(nn.Module):
    def __init__(self, node_dim, edge_dim, hidden):
        super().__init__()

        self.node1 = nn.Linear(node_dim, hidden)
        self.edge1 = nn.Linear(edge_dim, hidden)
        self.update1 = nn.Linear(hidden * 2, hidden)

        self.node2 = nn.Linear(hidden, hidden)
        self.edge2 = nn.Linear(edge_dim, hidden)
        self.update2 = nn.Linear(hidden * 2, hidden)

        self.classifier = nn.Linear(hidden, 1)

    def aggregate(self, messages, dst, node_count):
        result = torch.zeros(
            (node_count, messages.shape[1]),
            dtype=messages.dtype
        )

        degree = torch.zeros(
            node_count, dtype=messages.dtype
        )

        if len(dst) > 0:
            result.index_add_(0, dst, messages)
            degree.index_add_(
                0, dst,
                torch.ones(len(dst), dtype=messages.dtype)
            )

        return result / degree.clamp(min=1).unsqueeze(1)

    def forward(self, x, edge_index, edge_attr, target_indices):
        src = edge_index[0]
        dst = edge_index[1]

        h = F.relu(self.node1(x))

        if len(src) > 0:
            messages = F.relu(
                self.node1(x[src]) + self.edge1(edge_attr)
            )
            agg = self.aggregate(messages, dst, len(x))
        else:
            agg = torch.zeros_like(h)

        h = F.relu(self.update1(torch.cat([h, agg], dim=1)))

        if len(src) > 0:
            messages = F.relu(
                self.node2(h[src]) + self.edge2(edge_attr)
            )
            agg = self.aggregate(messages, dst, len(x))
        else:
            agg = torch.zeros_like(h)

        h = F.relu(self.update2(torch.cat([h, agg], dim=1)))

        return self.classifier(h[target_indices]).squeeze(-1)


# --------------------------------------------------
# 3. 평가 함수
# --------------------------------------------------

def evaluate(y_true, y_pred):
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision": float(
            precision_score(y_true, y_pred, zero_division=0)
        ),
        "recall": float(
            recall_score(y_true, y_pred, zero_division=0)
        ),
        "f1": float(
            f1_score(y_true, y_pred, zero_division=0)
        ),
        "confusion_matrix": confusion_matrix(
            y_true, y_pred, labels=[0, 1]
        ).tolist()
    }


# --------------------------------------------------
# 4. 그래프 단위 3-fold 비교
# --------------------------------------------------

splitter = StratifiedGroupKFold(
    n_splits=3,
    shuffle=True,
    random_state=SEED
)

results = {
    "experiment": "finding_node_classification",
    "target": "structural reachability to /cmd_vel",
    "label_source": "integration_table.csv:manual_reachability_gt",
    "split": "StratifiedGroupKFold, graph-level grouping",
    "warning": (
        "Exploratory repeated-scenario evaluation. "
        "Not an unseen-scenario generalization estimate."
    ),
    "models": {
        "GNN": [],
        "LogisticRegression": [],
        "MLP": []
    }
}

for fold, (train_idx, test_idx) in enumerate(
    splitter.split(X, y, groups), start=1
):
    print("\n===== Fold", fold, "=====")

    train_graphs = sorted(set(
        samples[i]["graph_index"] for i in train_idx
    ))

    test_graphs = sorted(set(
        samples[i]["graph_index"] for i in test_idx
    ))

    train_y = y[train_idx]
    test_y = y[test_idx]

    print("Train graphs:", len(train_graphs))
    print("Test graphs:", len(test_graphs))
    print("Train labels:", np.bincount(train_y, minlength=2))
    print("Test labels:", np.bincount(test_y, minlength=2))

    # ----------------------------------------------
    # Logistic Regression
    # ----------------------------------------------

    lr = make_pipeline(
        StandardScaler(),
        LogisticRegression(
            class_weight="balanced",
            max_iter=1000,
            random_state=SEED
        )
    )

    lr.fit(X[train_idx], train_y)
    lr_pred = lr.predict(X[test_idx])

    results["models"]["LogisticRegression"].append(
        evaluate(test_y, lr_pred)
    )

    # ----------------------------------------------
    # MLP
    # ----------------------------------------------

    mlp = make_pipeline(
        StandardScaler(),
        MLPClassifier(
            hidden_layer_sizes=(16, 8),
            alpha=0.01,
            max_iter=1000,
            random_state=SEED
        )
    )

    mlp.fit(X[train_idx], train_y)
    mlp_pred = mlp.predict(X[test_idx])

    results["models"]["MLP"].append(
        evaluate(test_y, mlp_pred)
    )

    # ----------------------------------------------
    # GNN
    # ----------------------------------------------

    torch.manual_seed(SEED + fold)

    model = EdgeGNN(
        node_dim=X.shape[1],
        edge_dim=graphs[0]["edge_attr"].shape[1],
        hidden=HIDDEN
    )

    optimizer = torch.optim.Adam(
        model.parameters(), lr=0.01, weight_decay=0.001
    )

    # 양성/음성 불균형 보정
    positive = float((train_y == 1).sum())
    negative = float((train_y == 0).sum())
    pos_weight = torch.tensor([negative / positive])

    criterion = nn.BCEWithLogitsLoss(
        pos_weight=pos_weight
    )

    model.train()

    for epoch in range(EPOCHS):
        optimizer.zero_grad()
        losses = []

        for graph_index in train_graphs:
            graph = graphs[graph_index]

            indices = [
                t["node_index"] for t in graph["targets"]
            ]

            labels = torch.tensor(
                [t["label"] for t in graph["targets"]],
                dtype=torch.float32
            )

            logits = model(
                graph["x"],
                graph["edge_index"],
                graph["edge_attr"],
                torch.tensor(indices, dtype=torch.long)
            )

            losses.append(criterion(logits, labels))

        loss = torch.stack(losses).mean()
        loss.backward()
        optimizer.step()

    # 테스트 그래프 예측
    model.eval()
    predictions = []

    with torch.no_grad():
        for sample_index in test_idx:
            sample = samples[sample_index]
            graph = graphs[sample["graph_index"]]

            logits = model(
                graph["x"],
                graph["edge_index"],
                graph["edge_attr"],
                torch.tensor(
                    [sample["node_index"]],
                    dtype=torch.long
                )
            )

            predictions.append(
                int(torch.sigmoid(logits).item() >= 0.5)
            )

    results["models"]["GNN"].append(
        evaluate(test_y, np.array(predictions))
    )

    print("LR:", results["models"]["LogisticRegression"][-1])
    print("MLP:", results["models"]["MLP"][-1])
    print("GNN:", results["models"]["GNN"][-1])


# --------------------------------------------------
# 5. 결과 저장
# --------------------------------------------------

summary = {}

for model_name, folds in results["models"].items():
    summary[model_name] = {}

    for metric in ["accuracy", "precision", "recall", "f1"]:
        values = [fold[metric] for fold in folds]

        summary[model_name][metric + "_mean"] = float(
            np.mean(values)
        )
        summary[model_name][metric + "_std"] = float(
            np.std(values)
        )

results["summary"] = summary

output = RESULT_DIR / "torch_gnn_comparison.json"

with open(output, "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=2)

print("\n===== 최종 비교 결과 =====")

for model_name, metrics in summary.items():
    print("\n", model_name)

    for metric, value in metrics.items():
        print(metric, ":", round(value, 4))

print("\n결과 저장:", output)
print("실제 PyTorch GNN 비교 실험 완료")
