from pathlib import Path

from ros2_sbom.resolver.classifier import (
    PackageClassifier
)

classifier = PackageClassifier(
    Path("data/base.yaml"),
    Path("data/python.yaml"),
    Path("data/rosdistro_humble.json")
)

test_packages = [
    "rclcpp",
    "numpy",
    "python3-numpy",
    "libyaml-cpp-dev",
    "abc_fake_pkg"
]

for pkg in test_packages:
    result = classifier.classify(pkg)
    print(result)