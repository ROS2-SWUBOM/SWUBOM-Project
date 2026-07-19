"""[Placeholder] Baseline comparison against Syft and Trivy outputs.

Reserved for future extension. Not called at runtime.
Actual Syft/Trivy result files (``syft_result.json``,
``trivy_result.json``) live in the workspace root as baseline
references; comparing them against our SBOM is planned as part of
the Stage 3.5 completeness evaluation.

Stage: 3.5 (structural marker)
Called by: (none — reserved for future use)
"""


def compare_baselines() -> dict[str, str]:
    """Return a scaffolding status marker for the baseline comparison module.

    Real baseline comparison logic is not yet implemented.
    """
    return {"stage": "3.5", "metric": "baseline", "status": "scaffolded"}
