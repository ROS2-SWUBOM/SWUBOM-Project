"""Helpers for generating normalized package URLs."""


def build_purl(package_type: str, name: str) -> str:
    return f"pkg:{package_type}/{name}"
