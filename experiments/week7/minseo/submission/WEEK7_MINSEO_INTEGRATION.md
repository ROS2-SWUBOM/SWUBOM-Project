# Week7 Minseo Work Integration Report

## 1. Work Overview

This week's work focused on LLM-based security explanation,
GNN dataset analysis, and root cause investigation of the
Week6 E6 XZ Utils case.

The work includes preparing LLM input data, examining
evaluation feasibility, and documenting pipeline limitations.

## 2. LLM Explanation Experiment

### Completed
- Prepared 15 input JSON files.
- Generated preprocessed inputs for model inference.
- Reviewed the LLM IO specification.
- Prepared the Week7 inference script.
- Attempted local inference using Qwen 3.5 4B.

### Local Execution Issue
Local inference failed because the VM had insufficient memory
for the model and requested context configuration.

The recorded memory requirement was approximately 5.4 GiB,
while available memory was approximately 3.9 GiB.

### Pending
- Full 15-case inference.
- Output JSON validation.
- Explanation quality review.
- Hallucination and evidence consistency review.
- Experiment-level analysis.

## 3. GNN Dataset Analysis

### Dataset
- Graph JSON files: 12
- Target rows: 24
- Node feature dimension: 15
- Edge feature dimension: 16
- Scenario groups: 4

### Labels
- Positive: 18
- Negative: 6

### Assessment
The dataset has limited scenario diversity and an imbalanced
label distribution. Repeated runs are not equivalent to
independent scenario groups.

A reliable generalization evaluation cannot be established
from the current dataset.

The GNN is treated as an exploratory PoC.

## 4. E6 XZ Utils Root Cause Analysis

### Case
- XZ Utils 5.6.1
- PURL: pkg:generic/xz@5.6.1

### Findings
- Generic PURL CVE enrichment support limitation identified.
- OSV lookup path excluded for the examined generic PURL.
- The origin of NOT_APPLICABLE could not be traced.
- Full pipeline artifact reproducibility was not established.

The case is a metadata-based root cause analysis.
It is not considered a confirmed malware detection result.

## 5. Contributions

- Prepared LLM inputs and inference workflow.
- Investigated local inference resource limitations.
- Audited Week7 GNN dataset structure and label distribution.
- Evaluated limitations of GNN performance validation.
- Investigated CVE enrichment limitations in the E6 XZ Utils case.
- Documented evidence and interpretation boundaries.

## 6. Pending Completion

- Obtain external Qwen 3.5 4B inference results.
- Validate all 15 LLM outputs.
- Review outputs for unsupported claims.
- Analyze results across experiments.
- Complete final integrated report.
- Prepare presentation-ready conclusions.

## 7. Overall Status

Dataset preparation and preliminary analysis are completed.

LLM inference evaluation and final cross-experiment
interpretation remain pending.
