import csv
import json
import hashlib
import subprocess
import sys
from pathlib import Path
from collections import Counter

BASE = Path(__file__).resolve().parents[1]
EUNA = BASE.parent

RESULTS = BASE / "results/model_comparison_v2"

HISTORICAL = (
    EUNA / "results/model_comparison/final_week8_v2"
)

OUT = BASE / "results/final_metrics"

MODELS = ("B2", "B3")
CONDITIONS = ("R0", "R1", "R2", "R3", "R4")
SCENARIOS = ("E2", "E3")

STATUS_MAP = {
    "critical_interface_reachable": "REACHABLE",
    "verified_not_reachable": "NOT_REACHABLE",
    "graph_evidence_missing": "UNKNOWN",
}

def read_csv(path):
    with path.open() as f:
        return list(csv.DictReader(f))

def load(path):
    return json.loads(path.read_text())

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def verify():
    subprocess.run(
        ["sha256sum", "-c",
         "input_freeze_manifest_v2.sha256"],
        cwd=BASE / "docs",
        check=True,
    )

    subprocess.run(
        [
            sys.executable,
            str(BASE / "scripts/"
                "verify_revalidation_input_freeze_v2.py"),
        ],
        check=True,
    )

def pct(n, d):
    return round(100 * n / d, 6) if d else None

def key(row):
    return (
        row["scenario"],
        row["run"],
        row["report_id"],
    )

def prediction(status):
    assert status in STATUS_MAP, status
    return STATUS_MAP[status]

def metrics(rows):
    counts = Counter(
        (r["gt"], r["prediction"])
        for r in rows
    )

    tp = counts["REACHABLE", "REACHABLE"]
    tn = counts["NOT_REACHABLE", "NOT_REACHABLE"]
    fp = counts["NOT_REACHABLE", "REACHABLE"]
    fn = counts["REACHABLE", "NOT_REACHABLE"]

    pa = counts["REACHABLE", "UNKNOWN"]
    na = counts["NOT_REACHABLE", "UNKNOWN"]

    known = sum(
        r["gt"] != "UNKNOWN" for r in rows
    )

    decided = tp + tn + fp + fn

    unknown = sum(
        r["prediction"] == "UNKNOWN"
        for r in rows
    )

    positive = tp + fn + pa
    negative = tn + fp + na

    return {
        "findings": len(rows),
        "gt_positive": positive,
        "gt_negative": negative,
        "gt_unknown": len(rows) - known,
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "explicit_fn": fn,
        "positive_abstention": pa,
        "negative_abstention": na,
        "known_gt": known,
        "decided_known_gt": decided,
        "precision": pct(tp, tp + fp),
        "recall": pct(tp, positive),
        "f1": pct(
            2 * tp,
            2 * tp + fp + fn + pa,
        ),
        "selective_accuracy": pct(
            tp + tn, decided
        ),
        "decision_coverage": pct(
            decided, known
        ),
        "unknown_rate": pct(
            unknown, len(rows)
        ),
        "specificity": pct(tn, negative),
    }

def write_csv(path, rows):
    assert rows
    with path.open("x", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(rows[0])
        )
        writer.writeheader()
        writer.writerows(rows)

verify()

old_path = HISTORICAL / "finding_comparison.csv"
old_metrics_path = HISTORICAL / "final_metrics.json"
new_path = RESULTS / "prediction_gt_audit.csv"
gt_path = BASE / "ground_truth/revalidation_finding_gt.csv"

old = read_csv(old_path)
new = read_csv(new_path)
gt = read_csv(gt_path)

old_metrics = load(old_metrics_path)

assert len(old) == 42
assert len(new) == 120
assert len(gt) == 12

assert len({
    (r["dataset"], *key(r))
    for r in old
}) == 42

assert len({
    (r["condition"], r["model"], *key(r))
    for r in new
}) == 120

assert len({key(r) for r in gt}) == 12

gt_index = {
    key(r): r for r in gt
}

for r in new:
    assert key(r) in gt_index
    g = gt_index[key(r)]

    assert r["gt_reachability"] == g["gt_reachability"]
    assert r["gt_behavior"] == g["gt_behavior"]
    assert r["gt_reachability"] == "REACHABLE"

old_e23 = [
    r for r in old
    if r["dataset"] == "week5"
    and r["scenario"] in SCENARIOS
]

assert len(old_e23) == 12
assert {key(r) for r in old_e23} == set(gt_index)

for r in old_e23:
    assert r["gt_reachability"] == "REACHABLE"
    assert r["evaluation_scope"] == "ARTIFACT_LEVEL"
    assert r["b2_status"] == "graph_evidence_missing"
    assert r["b3_status"] == "graph_evidence_missing"

summary_files = (
    "full_summary.json",
    "prediction_audit_summary.json",
    "graph_audit_summary.json",
    "revalidation_locator_summary.json",
    "revalidation_process_binding_audit.json",
    "revalidation_status_summary.json",
)

audits = {}

for name in summary_files:
    data = load(RESULTS / name)
    assert data["status"] == "PASS", name
    audits[name] = {
        "status": data["status"],
        "sha256": sha(RESULTS / name),
    }

graph = load(RESULTS / "graph_audit_summary.json")
assert graph["matched_graph_pairs"] == 30
assert graph["passed_binding_cases"] == 6
assert graph["missing_evidence_edges"] == 0

pred_audit = load(
    RESULTS / "prediction_audit_summary.json"
)
assert pred_audit["matched_pairs"] == 60

condition_rows = []
scenario_rows = []
comparison_rows = []
supplemented_rows = []

for model in MODELS:
    for condition in CONDITIONS:
        selected = [
            r for r in new
            if r["model"] == model
            and r["condition"] == condition
        ]

        assert len(selected) == 12
        assert {key(r) for r in selected} == set(gt_index)

        converted = [
            {
                "gt": r["gt_reachability"],
                "prediction": prediction(
                    r["impact_status"]
                ),
            }
            for r in selected
        ]

        m = metrics(converted)

        expected = 100 if condition in ("R3", "R4") else 0
        assert m["recall"] == expected

        condition_rows.append({
            "model": model,
            "condition": condition,
            **m,
        })

        for scenario in SCENARIOS:
            subset = [
                {
                    "gt": r["gt_reachability"],
                    "prediction": prediction(
                        r["impact_status"]
                    ),
                }
                for r in selected
                if r["scenario"] == scenario
            ]

            assert len(subset) == 6

            scenario_rows.append({
                "model": model,
                "condition": condition,
                "scenario": scenario,
                **metrics(subset),
            })

    historical_rows = [
        {
            "gt": r["gt_reachability"],
            "prediction": prediction(
                r[model.lower() + "_status"]
            ),
        }
        for r in old
    ]

    a = metrics(historical_rows)

    reference = old_metrics["reachability"][
        model.lower()
    ]

    for field in (
        "tp", "tn", "fp", "explicit_fn",
        "positive_abstention",
        "negative_abstention",
        "known_gt", "decided_known_gt",
    ):
        assert a[field] == reference[field], field

    assert a["recall"] == 60
    assert a["f1"] == 75

    r4 = {
        key(r): r for r in new
        if r["model"] == model
        and r["condition"] == "R4"
    }

    assert len(r4) == 12

    b = metrics([
        {
            "gt": r["gt_reachability"],
            "prediction": prediction(
                r["impact_status"]
            ),
        }
        for r in r4.values()
    ])

    replacement_count = 0
    retained_count = 0
    combined = []

    for r in old:
        old_status = r[model.lower() + "_status"]
        old_score = r[model.lower() + "_score"]

        replace = (
            r["dataset"] == "week5"
            and r["scenario"] in SCENARIOS
        )

        if replace:
            n = r4[key(r)]
            assert n["gt_reachability"] == r["gt_reachability"]

            new_status = n["impact_status"]
            new_score = n["impact_score"]
            evidence = n["evidence_status"]

            source_dataset = "week8_revalidation"
            source_condition = "R4"
            replacement_count += 1

        else:
            new_status = old_status
            new_score = old_score

            evidence = (
                r["b3_evidence_status"]
                if model == "B3" else ""
            )

            source_dataset = r["dataset"]
            source_condition = "historical"
            retained_count += 1

        combined.append({
            "gt": r["gt_reachability"],
            "prediction": prediction(new_status),
        })

        supplemented_rows.append({
            "model": model,
            "original_dataset": r["dataset"],
            "source_dataset": source_dataset,
            "source_condition": source_condition,
            "scenario": r["scenario"],
            "run": r["run"],
            "report_id": r["report_id"],
            "gt_reachability": r["gt_reachability"],
            "evaluation_scope": r["evaluation_scope"],
            "historical_status": old_status,
            "supplemented_status": new_status,
            "historical_score": old_score,
            "supplemented_score": new_score,
            "evidence_status": evidence,
            "replaced": replace,
        })

    assert replacement_count == 12
    assert retained_count == 30
    assert len(combined) == 42

    c = metrics(combined)

    assert c["tp"] == 30
    assert c["tn"] == 6
    assert c["gt_unknown"] == 6
    assert c["positive_abstention"] == 0
    assert c["recall"] == 100

    for label, runs, result in (
        ("A_historical", 33, a),
        ("B_revalidation_R4", 6, b),
        ("C_supplemented", 33, c),
    ):
        comparison_rows.append({
            "model": model,
            "evaluation": label,
            "runs": runs,
            **result,
        })

    print("\n===== MODEL", model, "=====")
    print("Historical recall:", a["recall"])
    print("Revalidation recall:", b["recall"])
    print("Supplemented recall:", c["recall"])
    print("Supplemented coverage:", c["decision_coverage"])
    print("Supplemented unknown rate:", c["unknown_rate"])
    print("Replaced:", replacement_count)
    print("Retained:", retained_count)

assert len(condition_rows) == 10
assert len(scenario_rows) == 20
assert len(comparison_rows) == 6
assert len(supplemented_rows) == 84

verify()

OUT.mkdir(parents=True, exist_ok=False)

write_csv(
    OUT / "condition_metrics.csv",
    condition_rows,
)

write_csv(
    OUT / "scenario_metrics.csv",
    scenario_rows,
)

write_csv(
    OUT / "historical_vs_revalidation.csv",
    comparison_rows,
)

write_csv(
    OUT / "supplemented_finding_comparison.csv",
    supplemented_rows,
)

metric_rows = []

for group, rows in (
    ("condition", condition_rows),
    ("scenario", scenario_rows),
    ("evaluation", comparison_rows),
):
    for r in rows:
        for metric, value in r.items():
            if metric in {
                "model", "condition",
                "scenario", "evaluation",
            }:
                continue

            metric_rows.append({
                "group": group,
                "model": r["model"],
                "condition": r.get("condition", ""),
                "scenario": r.get("scenario", ""),
                "evaluation": r.get("evaluation", ""),
                "metric": metric,
                "value": value,
            })

write_csv(
    OUT / "final_revalidation_metrics.csv",
    metric_rows,
)

report = {
    "status": "PASS",
    "historical_findings": 42,
    "revalidation_unique_findings": 12,
    "revalidation_predictions": 120,
    "replaced_findings_per_model": 12,
    "retained_findings_per_model": 30,
    "condition_metrics": condition_rows,
    "scenario_metrics": scenario_rows,
    "evaluation_metrics": comparison_rows,
    "audits": audits,
    "source_sha256": {
        str(p.relative_to(EUNA)): sha(p)
        for p in (
            old_path,
            old_metrics_path,
            new_path,
            gt_path,
        )
    },
    "limitations": [
        "Evaluation A is retained without modification.",
        "Evaluation B contains positive GT only.",
        "Evaluation C replaces historical E2/E3 findings.",
        "Evaluation C is not an independent new dataset.",
        "Recall includes positive abstentions.",
        "UNKNOWN GT is excluded from binary accuracy.",
        "Finding records are not independent interventions.",
        "Consumer mappings are supplied inputs.",
        "Runtime availability and analysis mode vary together.",
        "Input supplementation is not a model improvement.",
        "Structural reachability is not causal validation.",
        "Package binding confirmation is edge-level only.",
        "R4 reachable findings remain POSSIBLE.",
    ],
}

with (OUT / "final_revalidation_metrics.json").open("x") as f:
    json.dump(report, f, indent=2)
    f.write("\n")

print("\n===== FINAL METRICS =====")
print("Condition rows:", len(condition_rows))
print("Scenario rows:", len(scenario_rows))
print("Evaluation rows:", len(comparison_rows))
print("Supplemented rows:", len(supplemented_rows))
print("Output:", OUT)
print("FINAL METRICS: PASS")
