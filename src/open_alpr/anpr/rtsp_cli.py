"""CLI for live ANPR processing from a configured RTSP camera."""

import argparse
import json
from pathlib import Path

import yaml

from open_alpr.anpr.cli import to_jsonable
from open_alpr.anpr.rtsp_pipeline import RTSPANPRPipeline
from open_alpr.anpr.temporal import TemporalANPRAggregator


def _load_camera(config_path: Path, camera_id: str) -> dict:
    if not config_path.is_file():
        raise FileNotFoundError(f"Camera config not found: {config_path}")
    with config_path.open("r", encoding="utf-8") as stream:
        config = yaml.safe_load(stream) or {}

    for camera in config.get("cameras", []):
        if camera.get("id") == camera_id:
            if not camera.get("enabled", False):
                raise ValueError(f"Camera is disabled: {camera_id}")
            if not camera.get("source"):
                raise ValueError(f"Camera has no RTSP source: {camera_id}")
            return camera
    raise KeyError(f"Camera ID not found in {config_path}: {camera_id}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run live ANPR on a configured RTSP camera."
    )
    parser.add_argument("--camera-id", required=True, help="Camera ID from cameras.yaml")
    parser.add_argument("--cameras-config", type=Path, default=Path("config/cameras.yaml"))
    parser.add_argument("--anpr-config", type=Path, default=Path("config/anpr.yaml"))
    parser.add_argument("--sample-fps", type=float)
    parser.add_argument("--reconnect-delay", type=float, default=2.0)
    parser.add_argument("--max-reconnect-attempts", type=int)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--events-output", type=Path)
    args = parser.parse_args()

    camera = _load_camera(args.cameras_config, args.camera_id)
    if not args.anpr_config.is_file():
        raise FileNotFoundError(f"ANPR config not found: {args.anpr_config}")
    with args.anpr_config.open("r", encoding="utf-8") as stream:
        config = yaml.safe_load(stream) or {}

    engine_config = config["engine"]
    video_config = config.get("video", {})
    temporal_config = config.get("temporal", {})
    sample_fps = (
        args.sample_fps
        if args.sample_fps is not None
        else float(camera.get("sample_fps", video_config.get("sample_fps", 5.0)))
    )
    output_path = args.output or Path("runs") / f"{args.camera_id}_anpr.jsonl"
    events_path = args.events_output or Path("runs") / f"{args.camera_id}_events.jsonl"

    pipeline = RTSPANPRPipeline(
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

    print(f"Camera: {args.camera_id}")
    print(f"RTSP source: {camera['source'].split('@')[-1]}")
    print(f"Sampling: {sample_fps:g} FPS")
    print("Press Ctrl+C to stop.")

    try:
        with (
            output_path.open("a", encoding="utf-8") as output,
            events_path.open("a", encoding="utf-8") as events_output,
        ):
            for sampled_frame in pipeline.iter_frames(
                camera_id=args.camera_id,
                source=camera["source"],
                reconnect_delay_s=args.reconnect_delay,
                max_reconnect_attempts=args.max_reconnect_attempts,
            ):
                for event in aggregator.advance_time(
                    args.camera_id, sampled_frame.timestamp_ms
                ):
                    events_output.write(
                        json.dumps(to_jsonable(event), ensure_ascii=False) + "\n"
                    )
                    events_output.flush()
                    event_count += 1

                for observation in sampled_frame.observations:
                    output.write(
                        json.dumps(to_jsonable(observation), ensure_ascii=False) + "\n"
                    )
                    output.flush()
                    observation_count += 1
                    for event in aggregator.update(observation):
                        events_output.write(
                            json.dumps(to_jsonable(event), ensure_ascii=False) + "\n"
                        )
                        events_output.flush()
                        event_count += 1
    except KeyboardInterrupt:
        print("\nStopping camera processing...")
    finally:
        for event in aggregator.flush():
            with events_path.open("a", encoding="utf-8") as events_output:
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
