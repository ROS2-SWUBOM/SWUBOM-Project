"""Algorithm 1: classify rosdep keys into ROS, apt, and pip dependencies."""


def classify_dependency(source: str) -> dict[str, str]:
    return {"stage": "2", "source": source, "status": "scaffolded"}
