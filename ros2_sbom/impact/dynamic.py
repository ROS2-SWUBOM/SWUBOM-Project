"""[Placeholder] Dynamic NTR analysis using ROS 2 runtime introspection.

Reserved for future extension. Not called at runtime.
Stage 5 currently runs static analysis via ``impact.static``; the
``--mode`` flag accepts ``runtime``/``hybrid`` by passing a runtime
graph into the same static analyzer.

Stage: 5 (dynamic mode, planned)
Depends on: (planned) ROS 2 runtime graph capture
Called by: tests/unit/test_pipeline_structure.py (module presence check)
"""


def analyze_dynamic_impact() -> dict[str, str]:
    """Return a scaffolding status marker for the dynamic-mode module.

    Kept so ``test_pipeline_structure`` can verify the Stage 5 dynamic
    module is exposed. Real dynamic-mode logic is not yet implemented.
    """
    return {"stage": "5", "mode": "dynamic", "status": "scaffolded"}
