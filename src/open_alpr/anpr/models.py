"""Application-owned ANPR result models."""

from dataclasses import dataclass


@dataclass(frozen=True)
class BoundingBox:
    """Plate bounding box in source-image pixel coordinates."""

    x1: int
    y1: int
    x2: int
    y2: int


@dataclass(frozen=True)
class ANPRObservation:
    """Engine-independent observation for one detected license plate."""

    plate_text: str | None
    region: str | None
    detection_confidence: float
    ocr_confidence: float | None
    character_confidences: list[float] | None
    region_confidence: float | None
    bounding_box: BoundingBox
    observed_at: str
    source: str
    detector_label: str | None = None
    frame_index: int | None = None
    media_timestamp_ms: float | None = None
