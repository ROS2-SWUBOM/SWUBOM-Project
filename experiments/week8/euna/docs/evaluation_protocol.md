# CRG v3 Independent Evaluation Protocol

Status: DRAFT
Evaluator: Euna
Evaluation week: Week 8

## 1. Objectives

- Verify preservation of existing structural reachability.
- Verify preservation of impact scores and path ranking.
- Evaluate evidence completeness and traceability.
- Independently audit evidence validity.
- Evaluate uncertainty handling under partial graph coverage.

## 2. Evaluation datasets

- Week 5: E1, E2, E3, E4, E5.
- Week 7: E1, E7, E13A, E13B0, E13B1, E14.
- Candidate runs: 33.
- Final inclusion requires input and provenance validation.
- Invalid and preflight runs are excluded.

## 3. Ground truth policy

- Preserve existing independent ground truth.
- Separate structural reachability from runtime behavior.
- Evaluate evidence validity independently of CRG predictions.
- Do not derive ground truth from CRG output.
- Freeze labels before CRG v3 evaluation.

## 4. Evaluation labels

Structural reachability:
- REACHABLE
- NOT_REACHABLE
- UNKNOWN
- NOT_APPLICABLE

Evidence validity:
- VERIFIED
- INVALID
- UNKNOWN

Runtime behavior:
- CHANGED
- UNCHANGED
- UNKNOWN
- NOT_APPLICABLE

## 5. Scope restrictions

- Partial runtime capture cannot prove global nonreachability.
- E13B1 remains UNKNOWN for global reachability.
- Preserve observed-launch labels separately.
- No-finding runs are not reachability true negatives.
- Structural reachability does not establish exploitability.
- Supplied consumer mappings are not automatic discoveries.
- Evidence presence does not establish evidence correctness.

## 6. Evaluation units

- Scenario-level results.
- Run-level results.
- Finding-level results.
- Edge-level evidence audit.

Finding key:
dataset + scenario + run + report_id

Repeated runs and findings from the same intervention
are not independent attack scenarios.

## 7. Comparison methods

B1: Package dependency association baseline.
B2: Pinned pre-v3 CRG implementation.
B3: CRG v3 with evidence metadata.

A1: Remove binding evidence.
A2: Remove remapping relations.
A3: Remove plugin-host relations.

Ablation applicability must be checked per scenario.

## 8. Evaluation metrics

- Precision, recall and F1 for eligible structural labels.
- Confirmed precision and confirmed coverage.
- Unknown prediction rate.
- Evidence completeness.
- Evidence locator resolvability.
- Independently audited evidence validity.
- Unsupported confirmation rate.
- Impact score preservation.
- Top-K path and ranking preservation.
- Graph construction time.

Undefined metrics are reported as N/A.
Unknown labels are not treated as negative labels.
Dependency association is not causal reachability.

## 9. Reproducibility

- Record exact source commit.
- Record SHA-256 of input files.
- Preserve original Stage 2 and Stage 4.
- Preserve runtime capture coverage.
- Use identical inputs for B2 and B3.
- Store evaluation outputs separately.
- Record supplied binding maps and their provenance.

