from ros2_sbom.models.baseline import BaselineInfo


class BaselineCollector:

    def load_apt_baseline(self, pkg_name: str) -> BaselineInfo | None:
        """
        apt 기반 baseline 조회 (stub 구현)
        실제로는 rosdep / apt DB 연결 가능
        """

        # TODO: 실제 apt/db 연동
        return None


    def determine_provenance(self, pkg) -> str:
        name = pkg.get("name", "")

        if name.startswith("ros") or "nav2" in name:
            return "official"

        return "unknown"


    def determine_baseline_source(self, pkg) -> str:
        if pkg.get("ecosystem") == "apt":
            return "package_manager"
        return "unknown"


    def determine_baseline_trust(self, pkg) -> str:
        if pkg.get("ecosystem") in ["apt", "ros"]:
            return "high"
        return "low"