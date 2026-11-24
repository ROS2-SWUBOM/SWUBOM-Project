# Week7 Minseo Work Integration Report

## 1. Work Overview

Week7 work focused on LLM-based security explanation evaluation, GNN
dataset auditing, and root cause investigation of the E6 XZ Utils case.

The objective was to evaluate the feasibility of explaining existing
ROS2 supply-chain analysis results using an LLM, examine the limitations
of the current GNN dataset, and investigate why the E6 XZ Utils case
was not identified through the current CVE enrichment pipeline.

---

## 2. LLM Explanation Experiment

### 2.1 Objective

The LLM was used as an explanation component for existing analysis results.
The experiment was not designed to independently detect vulnerabilities.

The evaluation focused on whether generated explanations accurately
reflect input evidence, interpret reachability correctly, acknowledge
limitations, and produce the required output structure.

### 2.2 Input Preparation and Execution

- Prepared input JSON files: 15
- Prepared and audited LLM input data.
- Reviewed LLM IO specification.
- Created Week7 inference and output validation scripts.
- Obtained external inference results for execution because local VM
  memory was insufficient for the attempted model configuration.
- Generated outputs: 9/15
- Failed inference cases: 6/15

Successful outputs:
- E1run01
- E1run02
- E1run03
- E4run01
- E4run02
- E4run03
- E5run02
- E5run04
- E5run05

Failed outputs:
- E2run01, E2run02, E2run03
- E3run01, E3run02, E3run03

The failures were recorded as HTTP 400 errors.

### 2.3 Structural Validation

- Expected output cases: 15
- Generated output files: 9
- Structurally valid outputs: 9/9
- Missing outputs: 6
- Required JSON fields and output structure were checked.

Structural validation confirms output format compliance.
It does not establish factual correctness.

### 2.4 Manual Quality Review

Nine generated outputs were reviewed using five criteria:

1. Evidence consistency
2. Factual correctness
3. Reachability interpretation
4. Uncertainty handling
5. Output completeness

Each criterion was scored from 0 to 2, for a maximum of 10 points.

- Total score: 71/90
- Mean score: 7.89/10
- Reviewed outputs: 9

The scores represent manual explanation-quality assessment,
not model accuracy, precision, recall, or generalization performance.

### 2.5 Observed Error Patterns

- Some outputs confused packages present in the graph with packages
  actually analyzed, resulting in incorrect package-count explanations.
- Some outputs interpreted verified_not_reachable too broadly,
  implying definitive absence of attack paths or impact.
- Explanation quality varied between runs.
- Some E5 assessments remain provisional because direct input-output
  verification was incomplete.

### 2.6 LLM Assessment

The LLM successfully produced structured explanations for the nine
completed cases. However, factual interpretation errors show that
the generated explanations require evidence-grounded validation.

The current experiment supports a limited proof-of-concept for
explaining existing analysis results. It does not demonstrate
autonomous vulnerability detection or reliable model performance.

Detailed results:
- WEEK7_LLM_EVALUATION.md
- llm_quality_review.csv
- validation_report.txt

---

## 3. GNN Dataset Analysis

### 3.1 Dataset Structure

- Graph files: 12
- Target rows: 24
- Node feature dimension: 15
- Edge feature dimension: 16
- Scenario groups: 4

### 3.2 Label Distribution

- Positive labels: 18
- Negative labels: 6

The dataset is imbalanced and contains limited scenario diversity.
Repeated runs cannot be treated as independent scenarios.

### 3.3 Assessment and Limitations

- Small dataset size
- Limited scenario diversity
- Label imbalance
- Risk of data leakage when splitting repeated runs
- Insufficient evidence for generalization evaluation
- Training and performance validation not completed

The GNN is considered an exploratory PoC.
The current dataset audit does not support claims of reliable
generalization or validated detection performance.

Detailed report:
- WEEK7_GNN_ANALYSIS.md

---

## 4. E6 XZ Utils Root Cause Analysis

### 4.1 Case Information

- Package: XZ Utils
- Version: 5.6.1
- PURL: pkg:generic/xz@5.6.1

### 4.2 Observed Pipeline Results

- Stage3 SBOM: PASS
- Stage4 findings: 0
- NIS-SBOM score: 78.9%
- CVE match: NOT_APPLICABLE
- Stage5: NOT_APPLICABLE

### 4.3 Root Cause and Limitation

The examined XZ package used a Generic PURL.
The current CVE enrichment path was found to have limitations
for this package identifier type, including the examined OSV lookup
path and PyPI-focused enrichment behavior.

The NOT_APPLICABLE result could not be fully traced to a single
reproducible internal cause.

A zero-finding result does not prove that the package is safe
or that the backdoor is absent.

This case was documented as a metadata and pipeline coverage
limitation investigation, not a confirmed malware detection result.

Detailed report:
- WEEK7_E6_XZ_ROOT_CAUSE.md

---

## 5. Week7 Contributions

- Prepared 15 LLM explanation inputs.
- Audited and prepared inference data.
- Developed and organized the inference workflow.
- Obtained and organized external inference outputs.
- Validated the structure of 9 generated JSON outputs.
- Conducted manual explanation-quality review.
- Identified package-count interpretation errors.
- Identified reachability overstatement errors.
- Documented incomplete inference cases and evaluation limitations.
- Audited GNN dataset size, features, labels, and scenario diversity.
- Investigated the E6 XZ Utils Generic PURL/CVE enrichment limitation.
- Consolidated experiment evidence and limitations.

---

## 6. Remaining Work

- Review the six failed E2/E3 inference cases and determine whether
  reruns are possible.
- Complete direct evidence comparison for provisional E5 evaluations.
- Review the GNN and E6 reports for consistency with final findings.
- Synchronize reports between reports/ and submission/.
- Finalize Week7 Git commits and verify repository status.
- Prepare presentation and demonstration materials for the exhibition.
- Ensure claims in the PPT are supported by documented evidence.

---

## 7. Overall Status

LLM input preparation, partial inference, structural validation,
manual quality review, GNN dataset auditing, and E6 XZ Utils
root cause investigation have been completed at the current
experimental scope.

The LLM experiment produced 9 structurally valid outputs out of
15 planned cases. Manual review identified interpretation errors,
so evidence-grounded validation remains necessary.

The GNN remains an exploratory PoC due to limited dataset size
and diversity.

The E6 XZ Utils case identified limitations in the current
CVE enrichment and package identifier handling, but does not
establish a successful malware detection result.

Week7 analysis and documentation are substantially complete.
Remaining work focuses on evidence review, report synchronization,
Git finalization, and exhibition preparation.
