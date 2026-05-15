from pathlib import Path
import yaml
import json
import re


class PackageClassifier:

    def __init__(
        self,
        base_yaml: Path,
        python_yaml: Path,
        rosdistro_path: Path
    ):

        with open(base_yaml) as f:
            self.apt_db = yaml.safe_load(f) or {}

        with open(python_yaml) as f:
            self.pip_db = yaml.safe_load(f) or {}

        with open(rosdistro_path) as f:
            self.ros_db = json.load(f)

    def classify(self, pkg_name: str):

        # apt lookup
        if pkg_name in self.apt_db:
            return self._result(
                pkg_name,
                "apt",
                "db_lookup",
                "high"
            )

        # pip lookup
        if pkg_name in self.pip_db:
            return self._result(
                pkg_name,
                "pip",
                "db_lookup",
                "high"
            )

        # ros lookup
        if pkg_name in self.ros_db:
            return self._result(
                pkg_name,
                "ros",
                "db_lookup",
                "high"
            )

        # pip pattern
        if re.match(r'^python3?-', pkg_name):
            return self._result(
                pkg_name,
                "pip",
                "pattern_match",
                "medium"
            )

        # apt pattern
        if re.match(r'^lib.*-dev$|^.*-dev$', pkg_name):
            return self._result(
                pkg_name,
                "apt",
                "pattern_match",
                "medium"
            )

        # ros pattern
        if re.match(r'^ros-', pkg_name):
            return self._result(
                pkg_name,
                "ros",
                "pattern_match",
                "medium"
            )

        # unknown
        return self._result(
            pkg_name,
            "unknown",
            "unclassified",
            "low"
        )

    def _result(
        self,
        name,
        ecosystem,
        method,
        confidence
    ):

        return {
            "name": name,
            "ecosystem": ecosystem,
            "classification_method": method,
            "classification_confidence": confidence,
            "was_unknown_in_baseline":
                method != "db_lookup"
        }