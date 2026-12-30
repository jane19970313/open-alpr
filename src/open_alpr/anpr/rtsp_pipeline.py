"""Live RTSP camera input with frame sampling and automatic reconnection."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime, timezone
import time
from typing import Any

import cv2

from open_alpr.anpr.models import ANPRObservation
from open_alpr.anpr.normalizer import normalize_results
from open_alpr.anpr.recognition.fast_alpr_engine import FastALPREngine


@dataclass(frozen=True)
class CameraFrame:
    """One sampled camera frame and its ANPR observations."""

    source: str
    frame_index: int
    timestamp_ms: float
    observations: list[ANPRObservation]
    frame: Any | None = None


class RTSPANPRPipeline:
    """Read an RTSP stream, sample frames, and reconnect after stream failures.

    The source is an RTSP URL, while observation.source is the stable camera ID.
    This keeps event identity independent of camera IP addresses and credentials.
    """

    def __init__(
        self,
        detector_model: str,
        ocr_model: str,
        sample_fps: float = 5.0,
        engine: Any | None = None,
        capture_factory: Callable[[str], Any] | None = None,
        open_timeout_ms: int = 5000,
        read_timeout_ms: int = 5000,
    ) -> None:
        if sample_fps <= 0:
            raise ValueError("sample_fps must be greater than zero")
        if open_timeout_ms <= 0 or read_timeout_ms <= 0:
            raise ValueError("RTSP timeouts must be greater than zero")

        self.sample_fps = float(sample_fps)
        self.engine = engine or FastALPREngine(detector_model, ocr_model)
        self.capture_factory = capture_factory
        self.open_timeout_ms = int(open_timeout_ms)
        self.read_timeout_ms = int(read_timeout_ms)

    def _open_capture(self, source: str):
        if self.capture_factory is not None:
            return self.capture_factory(source)

        params = [
            cv2.CAP_PROP_OPEN_TIMEOUT_MSEC,
            self.open_timeout_ms,
            cv2.CAP_PROP_READ_TIMEOUT_MSEC,
            self.read_timeout_ms,
        ]
        return cv2.VideoCapture(source, cv2.CAP_FFMPEG, params)

    def iter_frames(
        self,
        camera_id: str,
        source: str,
        reconnect_delay_s: float = 2.0,
        max_reconnect_attempts: int | None = None,
    ) -> Iterator[CameraFrame]:
        """Yield sampled frames forever, reconnecting after a camera failure.

        Set max_reconnect_attempts to a positive integer for bounded tests or
        diagnostics. None means keep retrying until the caller stops the iterator.
        """
        if not camera_id.strip():
            raise ValueError("camera_id must not be empty")
        if not source.strip():
            raise ValueError("RTSP source must not be empty")
        if reconnect_delay_s < 0:
            raise ValueError("reconnect_delay_s must not be negative")
        if max_reconnect_attempts is not None and max_reconnect_attempts < 1:
            raise ValueError("max_reconnect_attempts must be at least one or None")

        sample_interval_s = 1.0 / self.sample_fps
        next_sample_at = 0.0
        frame_index = 0
        reconnect_attempts = 0

        while True:
            capture = self._open_capture(source)
            if not capture.isOpened():
                capture.release()
                reconnect_attempts += 1
                if (
                    max_reconnect_attempts is not None
                    and reconnect_attempts > max_reconnect_attempts
                ):
                    raise ConnectionError(
                        f"Could not connect to camera {camera_id} after "
                        f"{reconnect_attempts} attempts"
                    )
                time.sleep(reconnect_delay_s)
                continue

            received_frame = False
            try:
                while True:
                    success, frame = capture.read()
                    if not success:
                        break

                    received_frame = True
                    now = time.monotonic()
                    if now + 1e-9 < next_sample_at:
                        frame_index += 1
                        continue

                    timestamp_ms = time.time() * 1000.0
                    observed_at = (
                        datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
                    )
                    raw_results = self.engine.predict(frame)
                    observations = normalize_results(
                        raw_results,
                        source=camera_id,
                        observed_at=observed_at,
                        frame_index=frame_index,
                        media_timestamp_ms=None,
                    )
                    yield CameraFrame(
                        source=camera_id,
                        frame_index=frame_index,
                        timestamp_ms=timestamp_ms,
                        observations=observations,
                        frame=frame,
                    )
                    next_sample_at = now + sample_interval_s
                    frame_index += 1
            finally:
                capture.release()

            if received_frame:
                reconnect_attempts = 0
            reconnect_attempts += 1
            if (
                max_reconnect_attempts is not None
                and reconnect_attempts > max_reconnect_attempts
            ):
                raise ConnectionError(
                    f"RTSP stream for camera {camera_id} ended after "
                    f"{reconnect_attempts} reconnect attempts"
                )
            time.sleep(reconnect_delay_s)
