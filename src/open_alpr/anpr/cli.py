"""CLI for recognizing plates in one still image."""

import argparse
import json
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any

import yaml

from open_alpr.anpr.pipeline import ImageANPRPipeline


def to_jsonable(value: Any) -> Any:
    if is_dataclass(value):
        return to_jsonable(asdict(value))
    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(v) for v in value]
    if hasattr(value, "model_dump"):
        return to_jsonable(value.model_dump())
    if hasattr(value, "__dict__"):
        return to_jsonable(vars(value))
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def main() -> int:
    parser = argparse.ArgumentParser(description="Recognize license plates in a still image.")
    parser.add_argument("image", type=Path, help="Input image path")
    parser.add_argument("--config", type=Path, default=Path("config/anpr.yaml"))
    parser.add_argument("--output", type=Path, help="Optional annotated image output")
    args = parser.parse_args()

    if not args.config.is_file():
        raise FileNotFoundError(f"ANPR config not found: {args.config}")
    with args.config.open("r", encoding="utf-8") as stream:
        config = yaml.safe_load(stream) or {}

    engine = config["engine"]
    pipeline = ImageANPRPipeline(engine["detector_model"], engine["ocr_model"])
    results = pipeline.run(args.image, args.output)
    print(json.dumps(to_jsonable(results), ensure_ascii=False, indent=2))
    if args.output:
        print(f"Annotated image: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
