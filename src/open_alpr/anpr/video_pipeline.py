"""Video-file ANPR pipeline with timestamp-based frame sampling."""

from collections.abc import Callable, Iterator
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import cv2

from open_alpr.anpr.models import ANPRObservation
from open_alpr.anpr.normalizer import normalize_results
from open_alpr.anpr.recognition.fast_alpr_engine import FastALPREngine


class VideoANPRPipeline:
    """Run the recognition engine on sampled frames from a video file."""

    def __init__(
        self,
        detector_model: str,
        ocr_model: str,
        sample_fps: float = 2.0,
        engine: Any | None = None,
        capture_factory: Callable[[str], Any] = cv2.VideoCapture,
    ) -> None:
        if sample_fps <= 0:
            raise ValueError("sample_fps must be greater than zero")

        self.sample_fps = sample_fps
        self.engine = engine or FastALPREngine(detector_model, ocr_model)
        self.capture_factory = capture_factory

    def iter_observations(self, video_path: Path) -> Iterator[ANPRObservation]:
        """Yield observations from sampled frames without retaining the whole video."""
        if not video_path.is_file():
            raise FileNotFoundError(f"Input video not found: {video_path}")

        capture = self.capture_factory(str(video_path))
        if not capture.isOpened():
            capture.release()
            raise ValueError(f"OpenCV could not open video: {video_path}")

        source_fps = float(capture.get(cv2.CAP_PROP_FPS))
        if source_fps <= 0:
            capture.release()
            raise ValueError(f"Could not determine source FPS: {video_path}")

        sample_interval_ms = 1000.0 / self.sample_fps
        next_sample_ms = 0.0
        frame_index = 0
        previous_media_timestamp_ms = -1.0
        source = str(video_path)

        try:
            while True:
                success, frame = capture.read()
                if not success:
                    break

                media_timestamp_ms = float(capture.get(cv2.CAP_PROP_POS_MSEC))
                if media_timestamp_ms < 0 or media_timestamp_ms <= previous_media_timestamp_ms:
                    media_timestamp_ms = frame_index * 1000.0 / source_fps
                previous_media_timestamp_ms = media_timestamp_ms

                if media_timestamp_ms + 1e-6 >= next_sample_ms:
                    raw_results = self.engine.predict(frame)
                    observed_at = (
                        datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
                    )
                    observations = normalize_results(
                        raw_results,
                        source=source,
                        observed_at=observed_at,
                        frame_index=frame_index,
                        media_timestamp_ms=round(media_timestamp_ms, 3),
                    )
                    yield from observations
                    next_sample_ms = media_timestamp_ms + sample_interval_ms

                frame_index += 1
        finally:
            capture.release()
