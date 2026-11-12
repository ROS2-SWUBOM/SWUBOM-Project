import json
from pathlib import Path
import numpy as np

DATA_DIR = Path("gnn_poc/data")
RESULT_DIR = Path("gnn_poc/results")
RESULT_DIR.mkdir(parents=True, exist_ok=True)

TRAIN_SCENARIOS = {"E2", "E5"}
TEST_SCENARIOS = {"E3"}

EPOCHS = 3000
LEARNING_RATE = 0.03
REGULARIZATION = 0.001


def load_graph(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)

    x = np.asarray(data["x"], dtype=float)
    edge_attr = np.asarray(data["edge_attr"], dtype=float)

    edge_index = np.asarray(data["edge_index"], dtype=int)

    if edge_index.size == 0:
        edge_index = np.empty((2, 0), dtype=int)
    elif edge_index.shape[0] != 2 and edge_index.shape[1] == 2:
        edge_index = edge_index.T

    if edge_index.shape[0] != 2:
        raise ValueError("edge_index shape 오류: " + str(edge_index.shape))

    return x, edge_index, edge_attr, data["targets"]


def make_finding_features(x, edge_index, edge_attr, node_index):
    incoming_nodes = []
    outgoing_nodes = []
    incoming_edges = []
    outgoing_edges = []

    for i in range(edge_index.shape[1]):
        src = int(edge_index[0, i])
        dst = int(edge_index[1, i])

        if dst == node_index:
            incoming_nodes.append(x[src])
            incoming_edges.append(edge_attr[i])

        if src == node_index:
            outgoing_nodes.append(x[dst])
            outgoing_edges.append(edge_attr[i])

    def mean_or_zero(values, size):
        if len(values) == 0:
            return np.zeros(size)
        return np.mean(np.asarray(values), axis=0)

    incoming_node_mean = mean_or_zero(incoming_nodes, x.shape[1])
    outgoing_node_mean = mean_or_zero(outgoing_nodes, x.shape[1])

    incoming_edge_mean = mean_or_zero(incoming_edges, edge_attr.shape[1])
    outgoing_edge_mean = mean_or_zero(outgoing_edges, edge_attr.shape[1])

    return np.concatenate([
        x[node_index],
        incoming_node_mean,
        outgoing_node_mean,
        incoming_edge_mean,
        outgoing_edge_mean
    ])


def sigmoid(value):
    value = np.clip(value, -30, 30)
    return 1.0 / (1.0 + np.exp(-value))


samples = []

for path in sorted(DATA_DIR.glob("*.json")):
    scenario = path.name.split("_")[0]

    if scenario not in TRAIN_SCENARIOS | TEST_SCENARIOS:
        continue

    x, edge_index, edge_attr, targets = load_graph(path)

    for target in targets:
        feature = make_finding_features(
            x,
            edge_index,
            edge_attr,
            int(target["node_index"])
        )

        samples.append({
            "scenario": scenario,
            "run": path.stem,
            "node_id": target["node_id"],
            "label": int(target["label"]),
            "feature": feature
        })

train = [s for s in samples if s["scenario"] in TRAIN_SCENARIOS]
test = [s for s in samples if s["scenario"] in TEST_SCENARIOS]

if not train or not test:
    raise ValueError("학습 또는 테스트 데이터가 없습니다.")

X_train = np.asarray([s["feature"] for s in train])
y_train = np.asarray([s["label"] for s in train], dtype=float)

X_test = np.asarray([s["feature"] for s in test])
y_test = np.asarray([s["label"] for s in test], dtype=int)

if len(set(y_train)) < 2:
    raise ValueError("학습 데이터에 두 종류의 라벨이 모두 필요합니다.")

# 학습 데이터 기준 정규화
mean = X_train.mean(axis=0)
std = X_train.std(axis=0)
std[std < 1e-8] = 1.0

X_train = (X_train - mean) / std
X_test = (X_test - mean) / std

# 로지스틱 분류기 학습
# 입력은 Finding과 이웃 노드/엣지의 집계 표현
weights = np.zeros(X_train.shape[1])
bias = 0.0

for epoch in range(EPOCHS):
    probabilities = sigmoid(X_train @ weights + bias)

    error = probabilities - y_train

    grad_w = (X_train.T @ error) / len(y_train)
    grad_w += REGULARIZATION * weights
    grad_b = np.mean(error)

    weights -= LEARNING_RATE * grad_w
    bias -= LEARNING_RATE * grad_b

# 테스트 예측
test_probabilities = sigmoid(X_test @ weights + bias)
test_predictions = (test_probabilities >= 0.5).astype(int)

tp = int(np.sum((y_test == 1) & (test_predictions == 1)))
tn = int(np.sum((y_test == 0) & (test_predictions == 0)))
fp = int(np.sum((y_test == 0) & (test_predictions == 1)))
fn = int(np.sum((y_test == 1) & (test_predictions == 0)))

accuracy = (tp + tn) / len(y_test)
recall = tp / (tp + fn) if tp + fn else 0
precision = tp / (tp + fp) if tp + fp else 0

report = {
    "model": "NumPy one-layer message aggregation + logistic classifier",
    "train_scenarios": sorted(TRAIN_SCENARIOS),
    "test_scenarios": sorted(TEST_SCENARIOS),
    "train_samples": len(train),
    "test_samples": len(test),
    "feature_dimension": int(X_train.shape[1]),
    "epochs": EPOCHS,
    "threshold": 0.5,
    "confusion_matrix": {
        "TP": tp,
        "TN": tn,
        "FP": fp,
        "FN": fn
    },
    "accuracy": accuracy,
    "precision": precision,
    "recall": recall,
    "predictions": []
}

for sample, probability, prediction in zip(
    test, test_probabilities, test_predictions
):
    report["predictions"].append({
        "scenario": sample["scenario"],
        "run": sample["run"],
        "node_id": sample["node_id"],
        "actual": sample["label"],
        "predicted": int(prediction),
        "probability": float(probability)
    })

with open(
    RESULT_DIR / "numpy_gnn_evaluation.json",
    "w",
    encoding="utf-8"
) as f:
    json.dump(report, f, ensure_ascii=False, indent=2)

np.savez(
    RESULT_DIR / "numpy_gnn_model.npz",
    weights=weights,
    bias=bias,
    mean=mean,
    std=std
)

print("===== NumPy GNN PoC 결과 =====")
print("학습 시나리오:", sorted(TRAIN_SCENARIOS))
print("테스트 시나리오:", sorted(TEST_SCENARIOS))
print("학습 샘플:", len(train))
print("테스트 샘플:", len(test))
print("입력 특성 차원:", X_train.shape[1])
print("")

print("===== 혼동 행렬 =====")
print("TP:", tp, "TN:", tn)
print("FP:", fp, "FN:", fn)

print("")
print("Accuracy:", round(accuracy, 4))
print("Precision:", round(precision, 4))
print("Recall:", round(recall, 4))

print("")
print("===== Finding별 예측 =====")
for item in report["predictions"]:
    print(
        item["run"],
        item["node_id"],
        "| GT:", item["actual"],
        "| 예측:", item["predicted"],
        "| 확률:", round(item["probability"], 4)
    )

print("")
print("결과 저장:", RESULT_DIR / "numpy_gnn_evaluation.json")
print("모델 저장:", RESULT_DIR / "numpy_gnn_model.npz")
print("NUMPY_GNN_POC_COMPLETE")
