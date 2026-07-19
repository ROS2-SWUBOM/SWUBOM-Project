"""[Placeholder] High-level pipeline entrypoints for CLI, API, and GUI layers.

Reserved for future extension. Not called at runtime.
Current pipeline orchestration is distributed across ``scripts/run_stage*.py``
per-stage CLIs. This module is a placeholder for a future unified
entrypoint that could be shared by the API layer or a top-level CLI.

Stage: Common (structural marker)
Called by: (none — reserved for future use)
"""


def get_pipeline_status() -> dict[str, str]:
    """Return a scaffolding status marker for the pipeline service module.

    Real pipeline orchestration currently lives in scripts/run_stage*.py.
    """
    return {"status": "scaffolded"}
