"""CLI for recognizing license plates in a video file."""

import argparse
import json
from pathlib import Path

import yaml

from open_alpr.anpr.cli import to_jsonable
from open_alpr.anpr.temporal import TemporalANPRAggregator
from open_alpr.anpr.video_pipeline import VideoANPRPipeline


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Recognize license plates in a video file."
    )
    parser.add_argument("video", type=Path, help="Input video path")
    parser.add_argument("--config", type=Path, default=Path("config/anpr.yaml"))
    parser.add_argument(
        "--sample-fps",
        type=float,
        help="Maximum analysis sampling rate (default: config video.sample_fps)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Observation JSONL path (default: runs/<video-name>_anpr.jsonl)",
    )
    parser.add_argument(
        "--events-output",
        type=Path,
        help="Event JSONL path (default: runs/<video-name>_events.jsonl)",
    )
    args = parser.parse_args()

    if not args.config.is_file():
        raise FileNotFoundError(f"ANPR config not found: {args.config}")
    with args.config.open("r", encoding="utf-8") as stream:
        config = yaml.safe_load(stream) or {}

    engine_config = config["engine"]
    video_config = config.get("video", {})
    temporal_config = config.get("temporal", {})
    sample_fps = (
        args.sample_fps
        if args.sample_fps is not None
        else float(video_config.get("sample_fps", 2.0))
    )
    output_path = args.output or Path("runs") / f"{args.video.stem}_anpr.jsonl"
    events_path = (
        args.events_output or Path("runs") / f"{args.video.stem}_events.jsonl"
    )

    pipeline = VideoANPRPipeline(
        engine_config["detector_model"],
        engine_config["ocr_model"],
        sample_fps=sample_fps,
    )
    aggregator = TemporalANPRAggregator(
        max_gap_ms=float(temporal_config.get("max_gap_ms", 1500.0)),
        min_observations=int(temporal_config.get("min_observations", 2)),
        min_mean_detection_confidence=float(
            temporal_config.get("min_mean_detection_confidence", 0.60)
        ),
        min_mean_ocr_confidence=float(
            temporal_config.get("min_mean_ocr_confidence", 0.85)
        ),
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    events_path.parent.mkdir(parents=True, exist_ok=True)
    observation_count = 0
    event_count = 0
    with (
        output_path.open("w", encoding="utf-8") as output,
        events_path.open("w", encoding="utf-8") as events_output,
    ):
        for observation in pipeline.iter_observations(args.video):
            output.write(
                json.dumps(to_jsonable(observation), ensure_ascii=False) + "\n"
            )
            observation_count += 1
            for event in aggregator.update(observation):
                events_output.write(
                    json.dumps(to_jsonable(event), ensure_ascii=False) + "\n"
                )
                event_count += 1

        for event in aggregator.flush():
            events_output.write(
                json.dumps(to_jsonable(event), ensure_ascii=False) + "\n"
            )
            event_count += 1

    print(f"Frame observations: {observation_count}")
    print(f"Vehicle observation events: {event_count}")
    print(f"Observation JSONL: {output_path}")
    print(f"Event JSONL: {events_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
