"""Baseline comparison logic against Syft and Trivy outputs."""


def compare_baselines() -> dict[str, str]:
    return {"stage": "3.5", "metric": "baseline", "status": "scaffolded"}
