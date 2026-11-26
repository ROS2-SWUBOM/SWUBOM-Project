# CRG v3 Independent Evaluation Report

## 1. Evaluation Objective

Evaluate whether Evidence-aware CRG preserves existing
structural reachability results while improving evidence
traceability, auditability, and uncertainty representation.

## 2. Experimental Configuration

- GT freeze: week8-gt-v1
- Input freeze: week8-input-v1
- Evaluation batch: final_week8_v1
- B2: 8d5c7813758356acbf7174430986e57ef031518d
- B3: 6a1d240264845f2517682f2e554c7fac1c5a5049
- Valid runs: 33
- Model executions: 66
- Findings: 42
- Static runs: 12
- Hybrid runs: 21

## 3. Independent Ground Truth

Ground truth was frozen before the new model comparison.

Run-level GT:
- REACHABLE: 15
- NOT_REACHABLE: 3
- UNKNOWN: 3
- NOT_APPLICABLE: 12

Finding-level GT:
- REACHABLE: 30
- NOT_REACHABLE: 6
- UNKNOWN: 6

The E5 negative labels are restricted to the annotated
artifact region and available observation scope.

## 4. Legacy Preservation

| Metric | Result |
|---|---|
| Execution success | 66/66 |
| Graph node preservation | 33/33 |
| Legacy edge preservation | 33/33 |
| Impact status preservation | 42/42 |
| Impact score preservation | 42/42 |
| Best path preservation | 42/42 |
| Alternative path preservation | 42/42 |
| Overall legacy result preservation | 42/42 |

All measured legacy preservation rates were 100%.

## 5. Evidence Quality

| Metric | Result |
|---|---|
| Edge evidence completeness | 21347/21365 (99.9158%) |
| Locator resolution | 21800/21800 (100%) |
| Manifest binding | 21800/21800 (100%) |
| Source hash integrity | 21800/21800 (100%) |
| VERIFIED relation audit coverage | 6306/6306 (100%) |
| VERIFIED relation source match | 6306/6306 (100%) |
| Runtime relation match | 6258/6258 (100%) |
| Stage4 relation match | 48/48 (100%) |
| Best path evidence completeness | 54/54 (100%) |

Evidence validation distribution:
- VERIFIED: 6306
- UNVERIFIED: 15494

Source matching validates consistency with recorded
evidence, not independent causal correctness.

## 6. Status Consistency

| Metric | Result |
|---|---|
| Edge status invariants | 21365/21365 |
| Graph-path evidence consistency | 234/234 |
| Path status aggregation | 54/54 |
| Finding status aggregation | 42/42 |
| Unsupported CONFIRMED edges | 0 |

Edge verification distribution:
- CONFIRMED: 5906
- POSSIBLE: 15441
- UNRESOLVED: 18

Observation distribution:
- STATIC_ONLY: 14937
- RUNTIME_ONLY: 5861
- NOT_ASSESSED: 567
- BOTH: 0

Finding evidence status:
- POSSIBLE: 18
- NO_PATH: 24
- CONFIRMED: 0

## 7. Structural Reachability Evaluation

B2 and B3 produced identical reachability predictions.

| Metric | B2 | B3 |
|---|---|---|
| Precision | 100% | 100% |
| Recall including positive abstentions | 60% | 60% |
| F1-score | 75% | 75% |
| Selective accuracy | 100% | 100% |
| Decision coverage | 66.67% | 66.67% |
| Unknown rate | 42.86% | 42.86% |
| Confirmed reachable coverage | N/A | 0% |
| Confirmed precision | N/A | N/A |

Confusion counts:
- True positive: 18
- Scoped true negative: 6
- False positive: 0
- Explicit false negative: 0
- Positive abstention: 12
- UNKNOWN GT and UNKNOWN prediction: 6

No-finding controls are excluded from finding-level
classification metrics.

## 8. Remaining Issue

18 edges without evidence were identified in E5 run_04
and run_05.

The affected relations originate from the
week5_recorded_imu_graph source.

A source attribution issue is suspected.
A corrected model must be evaluated in a new batch
without modifying the existing evaluation results.

## 9. Limitations

- Structural reachability does not establish exploitability
  or actual attack causality.
- Finding records and repeated runs are not independent
  interventions.
- E2 and E3 lack corresponding runtime graph inputs.
- E5 negative labels are region-scoped.
- E5 run_04 and run_05 have identical IMU graph hashes;
  independent capture identity is not established.
- Consumer and region mappings are supplied inputs.
- UNVERIFIED evidence has not been fully validated
  for semantic correctness.
- No BOTH observation cases occur in this evaluation.
- No fully CONFIRMED reachable paths occur.
- Some evidence records rely on external manifests
  for run attribution.
- CLI execution time is not isolated graph build time.
- B1 and ablation results are outside this B2/B3 report.

## 10. Conclusion

The evaluated CRG v3 implementation preserves all measured
legacy graph and finding analysis results while adding
traceable evidence records and consistent hierarchical
verification states.

The results support improved auditability and explicit
uncertainty representation, rather than improved
reachability classification accuracy.

## 11. Integrity Verification

- GT freeze: 31 files verified, PASS
- Input freeze: 141 files verified, PASS
- Evaluation batch: 280 files verified, PASS

Report status: DRAFT_PENDING_FINAL_MODEL_REVALIDATION
