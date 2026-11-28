# Week7 LLM Explanation Evaluation

## 1. Purpose

This experiment evaluates the quality and consistency of LLM-generated
explanations based on prepared ROS2 supply-chain analysis evidence.
The LLM is an evidence-grounded explanation component, not an independent
vulnerability detector.

## 2. Experimental Setup

- Prepared input cases: 15
- Experiments: E1, E2, E3, E4, E5
- Runs: 3 per experiment (E5 uses run02, run04, run05)
- Generated explanation outputs: 15 JSON files
- Model used for the delegated E2/E3 inference: qwen3.5:4b
- E2/E3 inference settings: temperature 0, seed 42, num_ctx 16384
- Output formats: two experiment-group-specific JSON schemas

E1, E4, and E5 use the earlier explanation schema with
`summary`, `supply_chain_explanation`, `control_impact_explanation`,
`evidence_used`, `limitations`, and `unknowns`.

E2 and E3 use the newer schema with `experiment_id`, `run_id`, `summary`,
`evidence`, `alternative_paths`, and `limitations`.

## 3. Structural Validation

All 15 output files were successfully parsed as JSON.

- Legacy-format outputs (E1, E4, E5): 9
- New-format outputs (E2, E3): 6
- E2/E3 required-key and value-type validation: 6/6 PASS
- Total output files: 15

The two schemas were checked according to their respective required fields.
Structural validation does not establish factual correctness.

## 4. Manual Quality Review

Each output was scored using five criteria, each from 0 to 2:

| Criterion | Description |
|---|---|
| Evidence Consistency | Consistency with supplied evidence |
| Factual Correctness | Correctness of facts and numerical values |
| Reachability Interpretation | Appropriate interpretation of structural reachability |
| Uncertainty Handling | Avoidance of unsupported conclusions |
| Output Completeness | Presence and adequacy of explanation fields |

Maximum score: 10 points per output.

The review also recorded hallucination status as NO, YES, or UNCERTAIN.
The scores are manual evaluator judgments, not model accuracy or detection metrics.

## 5. Results

| Experiment | Runs | Total score | Mean |
|---|---:|---:|---:|
| E1 | 3 | 26 | 8.67/10 |
| E2 | 3 | 28 | 9.33/10 |
| E3 | 3 | 26 | 8.67/10 |
| E4 | 3 | 27 | 9.00/10 |
| E5 | 3 | 18 | 6.00/10 |

- Total reviewed outputs: 15
- Total score: 125/150
- Mean score: 8.33/10
- Structurally available outputs: 15/15

### Per-run results

| Experiment | Run | Score | Hallucination |
|---|---|---:|---|
| E1 | run01 | 9/10 | UNCERTAIN |
| E1 | run02 | 10/10 | NO |
| E1 | run03 | 7/10 | YES |
| E2 | run01 | 10/10 | NO |
| E2 | run02 | 9/10 | YES |
| E2 | run03 | 9/10 | YES |
| E3 | run01 | 10/10 | NO |
| E3 | run02 | 8/10 | YES |
| E3 | run03 | 8/10 | YES |
| E4 | run01 | 10/10 | NO |
| E4 | run02 | 7/10 | YES |
| E4 | run03 | 10/10 | NO |
| E5 | run02 | 6/10 | YES |
| E5 | run04 | 6/10 | UNCERTAIN |
| E5 | run05 | 6/10 | UNCERTAIN |

## 6. Evidence Comparison for E2/E3

The six new E2/E3 outputs were compared against their prepared input evidence.

- Total evidence entries checked: 48
- Exact field-path/value matches: 40
- Missing or invalid field paths: 8
- Value mismatches: 0

Issues identified:
- E2run02: one misspelled analysis-mode evidence path.
- E2run03: one invalid `SCTS.coverage.total_findings` path.
- E3run02: five invalid evidence paths caused by missing package-array indexing.
  The alternative-path references also incorrectly reused the first package's
  path references for the second finding.
- E3run03: one misspelled analysis-mode evidence path.

These issues concern evidence references and traceability. They should not be
described as eight incorrect evidence values: no value mismatches were observed
in the 48 checked entries.

## 7. Observed Error Patterns

### 7.1 Package-count interpretation

Some explanations confused `packages_in_graph` with `analyzed_packages`.
In E1run03 and E4run02, the source reported one package in the graph but zero
analyzed packages, while the explanation suggested that a package had been
analyzed.

### 7.2 Reachability overstatement

The `verified_not_reachable` status was sometimes described as definitive
proof that an attack path does not exist or that no real impact occurred.
Conclusions must remain limited to the observed graph and analysis scope.

Structural reachability does not prove successful runtime exploitation.
Likewise, absence of observed reachability does not prove universal impossibility.

### 7.3 Evidence path errors

The new E2/E3 outputs exposed misspelled JSON paths, invalid paths, and
array-indexing mistakes. A correct-looking value is not sufficient if its
source field cannot be traced to the prepared input.

### 7.4 Run-to-run variation

Similar evidence sometimes produced different wording and interpretations.
Repeated runs help reveal explanation inconsistency but are not independent
samples for general model-performance claims.

## 8. Input Optimization Observation

For E2run01, three input variants were compared in one delegated inference run:

| Variant | Input tokens | Wall time |
|---|---:|---:|
| Prepared | 9,905 | 274.47 s |
| Dedup | 6,255 | 172.11 s |
| Compact | 5,085 | 132.42 s |

Compared with Prepared, Dedup used approximately 36.9% fewer input tokens
and 37.3% less wall time. Compact used approximately 48.7% fewer input tokens
and 51.8% less wall time.

This is a single-case observation, not a statistically established performance
improvement. Output quality must also be considered when comparing variants.

## 9. Limitations

- The manual review covers only 15 prepared cases.
- Scores are subjective and depend on the review criteria.
- E5 scores retain their provisional status pending complete direct
  input/output evidence rechecking.
- E2/E3 contain evidence field-path issues that require correction.
- Structural JSON validation is not factual validation.
- Repeated runs are not independent test samples.
- The results are not model accuracy, precision, recall, or generalization metrics.

## 10. Conclusion

All 15 planned explanation outputs are now available and have been manually
reviewed, with a mean score of 8.33/10.

The results support a limited proof-of-concept for explaining existing ROS2
supply-chain analysis evidence. However, package-count interpretation,
reachability overstatement, and evidence-path traceability remain important
quality concerns.

The LLM should therefore be treated as an explanation component whose output
requires evidence-grounded validation, not as an autonomous vulnerability
detector.

## 11. Files

- `llm_quality_review.csv`: per-output manual scores and review notes
- `validation_report.txt`: structural validation summary
- `input_audit_report.txt`: input audit
- `outputs/`: generated explanation JSON files
- `logs/`: inference settings and execution summaries
