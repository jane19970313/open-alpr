from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from open_alpr.anpr.video_pipeline import VideoANPRPipeline


class FakeCapture:
    def __init__(self, frames, fps=10.0):
        self.frames = frames
        self.fps = fps
        self.index = 0
        self.released = False
        self.current_timestamp_ms = 0.0

    def isOpened(self):
        return True

    def get(self, property_id):
        import cv2

        if property_id == cv2.CAP_PROP_FPS:
            return self.fps
        if property_id == cv2.CAP_PROP_POS_MSEC:
            return self.current_timestamp_ms
        return 0.0

    def read(self):
        if self.index >= len(self.frames):
            return False, None
        frame, timestamp_ms = self.frames[self.index]
        self.current_timestamp_ms = timestamp_ms
        self.index += 1
        return True, frame

    def release(self):
        self.released = True


class FakeEngine:
    def __init__(self):
        self.frames = []

    def predict(self, frame):
        self.frames.append(frame)
        return [
            SimpleNamespace(
                detection=SimpleNamespace(
                    label="License Plate",
                    confidence=0.9,
                    bounding_box=SimpleNamespace(x1=1, y1=2, x2=20, y2=10),
                ),
                ocr=SimpleNamespace(
                    text="TEST123",
                    confidence=0.98,
                    region="Test Region",
                    region_confidence=0.95,
                ),
            )
        ]


def test_video_pipeline_samples_frames_and_preserves_timestamps(tmp_path: Path):
    video_path = tmp_path / "sample.mp4"
    video_path.touch()
    frames = [
        (np.zeros((4, 4, 3), dtype=np.uint8), timestamp)
        for timestamp in (0.0, 100.0, 500.0, 900.0, 1000.0)
    ]
    capture = FakeCapture(frames)
    engine = FakeEngine()
    pipeline = VideoANPRPipeline(
        "detector",
        "ocr",
        sample_fps=2.0,
        engine=engine,
        capture_factory=lambda _: capture,
    )

    observations = list(pipeline.iter_observations(video_path))

    assert [item.frame_index for item in observations] == [0, 2, 4]
    assert [item.media_timestamp_ms for item in observations] == [0.0, 500.0, 1000.0]
    assert all(item.plate_text == "TEST123" for item in observations)
    assert all(item.source == str(video_path) for item in observations)
    assert len(engine.frames) == 3
    assert capture.released is True


def test_video_pipeline_rejects_non_positive_sample_rate():
    with pytest.raises(ValueError, match="sample_fps"):
        VideoANPRPipeline("detector", "ocr", sample_fps=0)
