from ros2_sbom.collectors.baseline_collector import BaselineCollector

bc = BaselineCollector()

test_pkgs = [
    {"name": "rclcpp", "ecosystem": "ros"},
    {"name": "numpy", "ecosystem": "pip"},
    {"name": "fake_pkg", "ecosystem": "unknown"},
]

for pkg in test_pkgs:
    print(bc.collect(pkg))
