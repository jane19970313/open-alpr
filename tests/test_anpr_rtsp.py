from types import SimpleNamespace

import numpy as np
import pytest

from open_alpr.anpr.rtsp_pipeline import RTSPANPRPipeline


class FakeCapture:
    def __init__(self, frames, opened=True):
        self.frames = frames
        self.opened = opened
        self.released = False

    def isOpened(self):
        return self.opened

    def read(self):
        if not self.frames:
            return False, None
        return True, self.frames.pop(0)

    def release(self):
        self.released = True


class EmptyEngine:
    def predict(self, frame):
        return []


def test_rtsp_pipeline_yields_sampled_frame_even_without_plate():
    capture = FakeCapture([np.zeros((8, 8, 3), dtype=np.uint8)])
    pipeline = RTSPANPRPipeline(
        "detector",
        "ocr",
        sample_fps=5.0,
        engine=EmptyEngine(),
        capture_factory=lambda _: capture,
    )

    frames = pipeline.iter_frames(
        camera_id="entrance_01",
        source="rtsp://127.0.0.1:8554/entrance_01",
        reconnect_delay_s=0,
    )
    sampled = next(frames)
    frames.close()

    assert sampled.source == "entrance_01"
    assert sampled.frame_index == 0
    assert sampled.timestamp_ms > 0
    assert sampled.observations == []
    assert capture.released is True


def test_rtsp_pipeline_validates_reconnect_settings():
    pipeline = RTSPANPRPipeline(
        "detector",
        "ocr",
        engine=EmptyEngine(),
        capture_factory=lambda _: FakeCapture([]),
    )
    with pytest.raises(ValueError, match="max_reconnect_attempts"):
        next(
            pipeline.iter_frames(
                "entrance_01",
                "rtsp://localhost/stream",
                reconnect_delay_s=0,
                max_reconnect_attempts=0,
            )
        )
