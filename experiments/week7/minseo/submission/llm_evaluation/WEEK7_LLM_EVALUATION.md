# Week7 LLM Explanation Evaluation

## 1. Purpose

This experiment evaluates the quality and consistency of LLM-generated explanations
from prepared ROS2 supply-chain analysis evidence. The LLM is used as an
evidence-grounded explanation component, not as an independent vulnerability
detector.

## 2. Experimental Setup

- Prepared inputs: 15 cases
- Experiments: E1, E2, E3, E4, E5
- Repeated runs: 3 runs per experiment, with E5 using run02, run04, run05
- Generated outputs: 9 JSON files
- Failed generations: 6 cases (E2 and E3)
- Failure type recorded: HTTP 400 Bad Request
- Output structure: summary, supply_chain_explanation,
  control_impact_explanation, evidence_used, limitations, unknowns

## 3. Structural Validation

The output validator checked required keys and value types.
All 9 generated outputs passed structural validation.

Structural validation does not establish factual correctness.
Generated explanations were manually compared with evidence where available.

## 4. Manual Quality Review

Each output was scored using five criteria, each from 0 to 2:

| Criterion | Description |
|---|---|
| Evidence Consistency | Consistency with supplied evidence |
| Factual Correctness | Correctness of extracted facts and numerical values |
| Reachability Interpretation | Appropriate interpretation of structural reachability |
| Uncertainty Handling | Avoidance of unsupported or overly certain conclusions |
| Output Completeness | Presence and adequacy of required explanation fields |

Maximum score: 10 points per output.

The review also recorded hallucination status as NO, YES, or UNCERTAIN.
E5 scores are provisional because its outputs were not all directly compared with
their complete prepared input evidence during the initial review.

## 5. Results

| Experiment | Run | Score | Hallucination |
|---|---|---:|---|
| E1 | run01 | 9/10 | UNCERTAIN |
| E1 | run02 | 10/10 | NO |
| E1 | run03 | 7/10 | YES |
| E4 | run01 | 10/10 | NO |
| E4 | run02 | 7/10 | YES |
| E4 | run03 | 10/10 | NO |
| E5 | run02 | 6/10 | YES (provisional) |
| E5 | run04 | 6/10 | UNCERTAIN (provisional) |
| E5 | run05 | 6/10 | UNCERTAIN (provisional) |

- Total reviewed outputs: 9
- Total score: 71/90
- Mean score: 7.89/10
- Structurally valid outputs: 9/9
- Generation failures: 6/15

The mean score is a manual quality-review score for these outputs. It is not
model accuracy, detection precision, recall, or a generalization metric.

## 6. Observed Error Patterns

### 6.1 Package-count interpretation

Some explanations confused the number of package nodes included in the graph
(`packages_in_graph`) with the number of packages actually analyzed
(`analyzed_packages`). In E1run03 and E4run02, the source reported
`packages_in_graph = 1` and `analyzed_packages = 0`, but the explanations
suggested a package had been analyzed.

### 6.2 Reachability overstatement

The `verified_not_reachable` status was sometimes described as definitive
proof that an attack path does not exist or that no real impact occurred.
Such conclusions must be limited to the evidence and scope of the observed graph
and analysis.

Structural reachability evidence alone does not prove successful runtime attack.
Likewise, lack of observed reachability is not proof of universal impossibility.

### 6.3 Run-to-run variation

Outputs for similar evidence differed in wording and in the interpretation of
package counts and reachability. Repeated runs can expose explanation
inconsistency even when the key source values remain unchanged.

## 7. Failed Generation Cases

E2 and E3 outputs were not generated successfully during the delegated inference
run. The recorded errors were HTTP 400 Bad Request.

| Experiment | Runs | Status |
|---|---|---|
| E2 | run01, run02, run03 | Failed generation |
| E3 | run01, run02, run03 | Failed generation |

These cases were excluded from the quality score calculation. The HTTP 400
responses are recorded, but their precise cause has not been confirmed.

## 8. Limitations

- Only 9 outputs were available for manual quality review.
- 6 of 15 inference cases failed to generate output.
- E5 scores are provisional pending direct input/output comparison.
- Repeated runs are not independent test samples for model performance.
- The review criteria are manually scored and may contain evaluator subjectivity.
- Structural JSON validation is not factual validation.
- The results should not be presented as statistically reliable model accuracy
  or generalization performance.

## 9. Conclusion

The LLM was able to generate structurally valid explanations for the 9 cases
that completed inference. It generally summarized analysis mode, findings,
graph information, control interfaces, and known limitations.

However, manual review identified interpretation errors, particularly confusion
between package counts and overstatement of reachability conclusions.
The explanation component therefore requires evidence-grounded validation
before its generated text can be treated as reliable.

The current result supports a limited proof-of-concept for explaining existing
ROS2 supply-chain analysis results. It does not demonstrate autonomous
vulnerability detection or validated model performance.

## 10. Files

- `llm_quality_review.csv`: per-output manual scores and review notes
- `validation_report.txt`: structural validation results
- `outputs/`: generated explanation JSON files
- `logs/`: inference error logs
