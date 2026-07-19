"""[Placeholder] Completeness metrics for generated SBOM data.

Reserved for future extension. Not called at runtime.
Planned to measure how completely the generated SBOM covers the
underlying workspace (e.g., percentage of packages with resolved
purl, dependency graph coverage). Complements ``baseline.py``.

Stage: 3.5 (structural marker)
Called by: (none — reserved for future use)
"""


def summarize_completeness() -> dict[str, str]:
    """Return a scaffolding status marker for the completeness module.

    Real completeness metric logic is not yet implemented.
    """
    return {"stage": "3.5", "metric": "completeness", "status": "scaffolded"}
