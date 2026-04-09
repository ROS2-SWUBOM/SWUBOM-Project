"""High-level pipeline entrypoints shared by CLI, API, and GUI layers."""


def get_pipeline_status() -> dict[str, str]:
    return {"status": "scaffolded"}
