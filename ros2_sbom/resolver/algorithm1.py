"""[Placeholder] Algorithm 1: classify rosdep keys into ROS/apt/pip/unknown.

Reserved for future extension. Not called at runtime.
The actual Algorithm 1 orchestration lives in
``ros2_sbom.collectors.collector_service.CollectorService`` which calls
``resolver.purl.enrich_stage2_purls`` and
``resolver.unknown_classifier.classify_unknown_package`` in sequence.
See docs/ARCHITECTURE.md §10 for details.

Stage: 2 (structural marker)
Called by: tests/unit/test_pipeline_structure.py (module presence check)
"""


def classify_dependency(source: str) -> dict[str, str]:
    """Return a scaffolding status marker for the Stage 2 module.

    Kept so ``test_pipeline_structure`` can verify the Stage 2 module is
    exposed. Real dependency classification runs inside CollectorService.
    """
    return {"stage": "2", "source": source, "status": "scaffolded"}
