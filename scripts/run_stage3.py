from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate the ROS 2 CycloneDX Extended SBOM.")
    parser.add_argument(
        "--input",
        type=Path,
        default=PROJECT_ROOT / "output" / "stage2_metadata.json",
        help="Stage 2 metadata JSON input path.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "output" / "ros2_sbom.cdx.json",
        help="CycloneDX JSON output path.",
    )
    args = parser.parse_args(argv)

    stage2_data = _read_json(args.input)

    from ros2_sbom.sbom.sbom_generator import SBOMGenerator

    bom = SBOMGenerator().generate(stage2_data)
    payload = bom.to_dict() if hasattr(bom, "to_dict") else bom
    if not isinstance(payload, dict):
        raise TypeError("SBOMGenerator.generate() must return a CycloneDXBOM or dictionary.")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    component_count = len(payload.get("components", []))
    print(f"Generated {component_count} components: {args.output}")
    return 0


def _read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as input_file:
        data = json.load(input_file)
    if not isinstance(data, dict):
        raise ValueError("Stage 2 metadata JSON root must be an object.")
    return data


if __name__ == "__main__":
    raise SystemExit(main())