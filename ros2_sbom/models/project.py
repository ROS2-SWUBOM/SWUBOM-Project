"""Core project-level data structures."""

from dataclasses import dataclass


@dataclass(slots=True)
class ProjectContext:
    project_root: str
    ros_workspace: str
