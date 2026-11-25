# Week7 Minseo Submission Package

## Included Documents

- `WEEK7_GNN_ANALYSIS.md`
- `WEEK7_E6_XZ_ROOT_CAUSE.md`
- `WEEK7_MINSEO_INTEGRATION.md`
- `LLM_IO_SPEC.json`
- `llm_evaluation/WEEK7_LLM_EVALUATION.md`
- `llm_evaluation/llm_quality_review.csv`
- `llm_evaluation/validation_report.txt`
- `llm_evaluation/input_audit_report.txt`

## Completed Work

### LLM Explanation Experiment

- Prepared 15 inference input cases across E1-E5.
- Obtained 15/15 planned explanation JSON outputs.
- Validated the legacy and new output schemas separately.
- E2/E3 new-format outputs passed required-key and type validation (6/6).
- Completed manual quality review of all 15 outputs.
- Total manual score: 125/150.
- Mean manual score: 8.33/10.
- Compared E2/E3 evidence references with prepared inputs:
  40/48 exact field-path/value matches, 8 missing or invalid paths,
  and 0 value mismatches.
- Identified package-count interpretation, reachability overstatement,
  and evidence-path traceability issues.
- Compared Prepared, Dedup, and Compact input variants for E2run01.
  This is a single-case observation, not a general performance claim.

### GNN Dataset Analysis

- Audited dataset graph structure, features, labels, and scenario diversity.
- Documented dataset size, label imbalance, and evaluation limitations.
- Training and generalization performance remain unvalidated.

### E6 XZ Utils Investigation

- Investigated XZ Utils 5.6.1 Generic PURL CVE enrichment limitations.
- Documented observed pipeline results and root cause investigation.
- No confirmed malware detection claim is made.

## Limitations

- LLM manual scores are not model accuracy or detection metrics.
- E2/E3 evidence path issues require correction and revalidation.
- E5 scores retain their provisional status pending complete direct
  input/output evidence rechecking.
- GNN is an exploratory PoC; reliable generalization is not established.
- E6 zero findings does not prove the package is safe.

## Status

Week7 analysis and documentation have been updated with the completed
E2/E3 inference outputs and 15-case manual review.

Further work includes evidence-path correction and revalidation,
final CRG comparison, Git review, and presentation preparation.
