from ros2_sbom.utils.config import load_pipeline_config


def test_load_pipeline_config_reads_yaml() -> None:
    config = load_pipeline_config("config/pipeline.yaml")
    assert config["workspace"]["ros_ws"] == "/ros2_ws"
