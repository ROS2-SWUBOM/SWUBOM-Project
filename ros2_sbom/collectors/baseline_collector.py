from dataclasses import dataclass


@dataclass
class BaselineInfo:
    baseline_source: str
    baseline_trust: str
    baseline_available: bool
    provenance_status: str


class BaselineCollector:

    def determine_provenance(self, pkg):
        """
        official / local / unknown 판단
        """
        eco = pkg.get("ecosystem", "unknown")

        if eco in ["ros", "apt", "pip"]:
            return "official"
        elif eco == "unknown":
            return "unknown"
        return "local"

    def determine_baseline_source(self, pkg):
        """
        baseline이 어디서 왔는지
        """
        eco = pkg.get("ecosystem", "unknown")

        if eco == "ros":
            return "rosdistro"
        elif eco == "apt":
            return "package_manager"
        elif eco == "pip":
            return "pypi"
        return "none"

    def determine_baseline_trust(self, pkg):
        """
        신뢰도 평가
        """
        prov = self.determine_provenance(pkg)

        if prov == "official":
            return "high"
        elif prov == "local":
            return "medium"
        return "low"

    def load_baseline(self, pkg_name: str):
        """
        임시 baseline DB (Stage2용 mock)
        → 나중에 rosdep / apt DB 연결됨
        """
        known_packages = {
            "rclcpp",
            "nav2_amcl",
            "nav2_planner",
            "python3-numpy",
            "libyaml-cpp-dev",
        }

        return pkg_name in known_packages

    def collect(self, pkg: dict) -> BaselineInfo:
        return BaselineInfo(
            baseline_source=self.determine_baseline_source(pkg),
            baseline_trust=self.determine_baseline_trust(pkg),
            baseline_available=self.load_baseline(pkg.get("name", "")),
            provenance_status=self.determine_provenance(pkg),
        )