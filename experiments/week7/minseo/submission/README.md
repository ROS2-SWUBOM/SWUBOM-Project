# Week7 Minseo Submission Package

## Included Documents
- WEEK7_GNN_ANALYSIS.md
- WEEK7_E6_XZ_ROOT_CAUSE.md
- WEEK7_MINSEO_INTEGRATION.md
- LLM_IO_SPEC.json
- llm_evaluation/WEEK7_LLM_EVALUATION.md
- llm_evaluation/llm_quality_review.csv
- llm_evaluation/validation_report.txt
- llm_evaluation/input_audit_report.txt

## Completed Work

### LLM Explanation Experiment
- Prepared 15 inference input cases.
- Obtained 9 generated explanation outputs.
- 9/9 generated outputs passed structural validation.
- Conducted manual quality review of 9 outputs.
- Total manual score: 71/90 (mean 7.89/10).
- Identified package-count interpretation and reachability overstatement errors.
- Documented 6 failed inference cases (E2/E3).

### GNN Dataset Analysis
- Audited dataset graph structure, features, labels, and scenario diversity.
- Documented dataset size, label imbalance, and evaluation limitations.
- Training and generalization performance remain unvalidated.

### E6 XZ Utils Investigation
- Investigated XZ Utils 5.6.1 Generic PURL CVE enrichment limitations.
- Documented observed pipeline results and root cause investigation.
- No confirmed malware detection claim is made.

## Limitations
- LLM results cover only 9 of 15 planned cases.
- Manual explanation scores are not model accuracy or detection metrics.
- Some E5 quality-review scores remain provisional.
- GNN is an exploratory PoC; reliable generalization is not established.
- E6 zero findings does not prove the package is safe.

## Status
Week7 analysis and documentation are substantially completed.
Remaining work includes evidence rechecking, final Git review,
report synchronization, and exhibition presentation preparation.
