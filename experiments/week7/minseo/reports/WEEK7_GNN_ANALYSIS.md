# Week7 GNN Dataset and Evaluation Analysis

## 1. Purpose

This report audits the Week7 graph dataset and examines
whether the available data supports GNN generalization
performance evaluation.

## 2. Dataset Overview

The dataset audit was rerun using final_dataset_audit.py.

- Graph JSON files: 12
- Target rows: 24
- Independent scenario groups: 4
- Node feature dimension: 15
- Edge feature dimension: 16

## 3. Scenario-level Audit

| Scenario | Graphs | Targets | Labels | Nodes | Edges |
|---|---:|---:|---|---:|---:|
| E13A | 3 | 6 | Positive 6 | 197 | 363 |
| E13B1 | 3 | 6 | Negative 6 | 187 | 327 |
| E14 | 3 | 6 | Positive 6 | 197 | 363 |
| E7 | 3 | 6 | Positive 6 | 197 | 363 |
| Total | 12 | 24 | Positive 18 / Negative 6 | - | - |

## 4. Label Distribution

- Positive: 18 (75%)
- Negative: 6 (25%)

The labels are not distributed across independent scenarios.
Three scenario groups contain positive labels, while only
one scenario group contains negative labels.

Therefore, scenario identity and label distribution are
strongly confounded in this dataset.

## 5. Feature Hash Audit

Identical node-feature hashes were observed in the following
groups:

- ba5a3ec30727:
  E13A_run_01, E13A_run_02,
  E14_run_01, E14_run_02, E14_run_03

- e895af681a69:
  E13B1_run_02, E13B1_run_03

- 13a317fc8717:
  E7_run_01, E7_run_02, E7_run_03

The audit hashes the node feature matrix only.
Identical node feature hashes do not prove that graph
topology or edge features are identical.

## 6. Dataset Limitations

1. Only four independent scenario groups are available.
2. The negative class appears in only one scenario group.
3. Label and scenario identity are strongly confounded.
4. Repeated runs are not independent scenario samples.
5. Identical node-feature matrices appear across multiple runs.
6. Graph data coverage is partial.
7. A random row-level split risks data leakage and overestimating
   performance.

## 7. Evaluation Feasibility

Scenario-level generalization cannot be reliably evaluated
with only four scenario groups, especially when only one
scenario represents the negative class.

The current dataset is insufficient to establish reliable
generalization performance.

## 8. Week6 Metric Reference

Previously recorded Week6 metrics:

- GNN Accuracy: 0.5556 +/- 0.1571
- GNN Precision: 0.4444 +/- 0.3143
- GNN Recall: 0.6667 +/- 0.4714
- GNN F1: 0.5333 +/- 0.3771

These values are historical reference metrics and were not
recomputed by this Week7 dataset audit.

Previous evaluation issues included constant 0.5 predictions.
These metrics must not be interpreted as validated model
effectiveness or reliable generalization.

## 9. Evaluation Decision

The GNN is classified as an exploratory proof of concept (PoC).

Week7 work completed:

- Dataset structure audit
- Label distribution audit
- Feature dimension audit
- Node-feature hash comparison
- Evaluation feasibility assessment

A valid generalization evaluation is not claimed.

## 10. Future Work

- Collect additional independent scenarios.
- Include positive and negative cases across multiple scenarios.
- Expand graph export coverage.
- Use scenario-grouped train/test separation.
- Avoid repeated-run data leakage.
- Compare with baseline models.
- Verify model predictions against runtime evidence.

## 11. Conclusion

The Week7 GNN dataset audit was completed and reproduced.

The dataset contains 12 graphs and 24 targets, but only four
independent scenario groups, with negative samples limited
to one scenario.

Consequently, the available data is not sufficient for
reliable scenario-level generalization evaluation.

The GNN remains an exploratory PoC.
