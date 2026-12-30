"""Background RTSP inference worker for the PySide6 HUD."""

from __future__ import annotations

from dataclasses import asdict, is_dataclass
from threading import Event
from typing import Any

import cv2
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from open_alpr.anpr.rtsp_pipeline import RTSPANPRPipeline
from open_alpr.anpr.recognition.registry import create_engine
from open_alpr.anpr.temporal import TemporalANPRAggregator


def _plain(value: Any) -> Any:
    if is_dataclass(value):
        return _plain(asdict(value))
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_plain(item) for item in value]
    return value


class CameraWorker(QThread):
    frame_ready = Signal(QImage)
    observation_ready = Signal(dict)
    event_ready = Signal(dict)
    status_changed = Signal(bool, str)
    metrics_changed = Signal(int, int)

    def __init__(self, camera: dict, engine: dict, temporal: dict):
        super().__init__()
        self.camera = dict(camera)
        self.engine_config = dict(engine)
        self.temporal_config = dict(temporal)
        self._stop_event = Event()

    def stop(self):
        self._stop_event.set()

    def _emit_frame(self, frame, observations):
        preview = frame.copy()
        for item in observations:
            box = item.bounding_box
            cv2.rectangle(
                preview, (box.x1, box.y1), (box.x2, box.y2), (60, 225, 190), 2
            )
            label = item.plate_text or "UNREADABLE"
            cv2.putText(
                preview, label, (box.x1, max(24, box.y1 - 8)),
                cv2.FONT_HERSHEY_SIMPLEX, 0.65, (60, 225, 190), 2, cv2.LINE_AA
            )
        rgb = cv2.cvtColor(preview, cv2.COLOR_BGR2RGB)
        height, width, channels = rgb.shape
        image = QImage(
            rgb.data, width, height, channels * width, QImage.Format_RGB888
        ).copy()
        self.frame_ready.emit(image)

    def run(self):
        camera_id = self.camera["id"]
        sample_fps = float(self.camera.get("sample_fps", 5.0))
        observation_count = 0
        event_count = 0
        try:
            engine = create_engine(self.engine_config)
            pipeline = RTSPANPRPipeline(
                self.engine_config.get("detector_model", ""),
                self.engine_config.get("ocr_model", ""),
                sample_fps=sample_fps,
                engine=engine,
            )
            aggregator = TemporalANPRAggregator(
                max_gap_ms=float(self.temporal_config.get("max_gap_ms", 1500)),
                min_observations=int(self.temporal_config.get("min_observations", 2)),
                min_mean_detection_confidence=float(
                    self.temporal_config.get("min_mean_detection_confidence", 0.60)
                ),
                min_mean_ocr_confidence=float(
                    self.temporal_config.get("min_mean_ocr_confidence", 0.85)
                ),
            )
            self.status_changed.emit(False, "CONNECTING")
            for sampled in pipeline.iter_frames(
                camera_id=camera_id,
                source=self.camera["source"],
                reconnect_delay_s=2.0,
            ):
                if self._stop_event.is_set():
                    break
                self._emit_frame(sampled.frame, sampled.observations)
                self.status_changed.emit(True, "LIVE")
                for event in aggregator.advance_time(camera_id, sampled.timestamp_ms):
                    self.event_ready.emit(_plain(event))
                    event_count += 1
                for observation in sampled.observations:
                    self.observation_ready.emit(_plain(observation))
                    observation_count += 1
                    for event in aggregator.update(observation):
                        self.event_ready.emit(_plain(event))
                        event_count += 1
                self.metrics_changed.emit(observation_count, event_count)
            for event in aggregator.flush():
                self.event_ready.emit(_plain(event))
                event_count += 1
            self.metrics_changed.emit(observation_count, event_count)
            self.status_changed.emit(False, "STOPPED")
        except Exception as exc:
            self.status_changed.emit(False, f"ERROR: {exc}")
