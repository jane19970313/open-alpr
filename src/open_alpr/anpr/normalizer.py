"""Convert engine-specific results into application-owned ANPR observations."""

from datetime import datetime, timezone
from statistics import mean
from typing import Any

from open_alpr.anpr.models import ANPRObservation, BoundingBox


def _value(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def normalize_results(
    results: list[Any],
    source: str,
    observed_at: str | None = None,
    frame_index: int | None = None,
    media_timestamp_ms: float | None = None,
) -> list[ANPRObservation]:
    """Normalize raw detector/OCR results without leaking engine-specific types."""
    timestamp = observed_at or datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    observations = []

    for result in results:
        detection = _value(result, "detection")
        ocr = _value(result, "ocr")
        bbox = _value(detection, "bounding_box")

        raw_text = _value(ocr, "text") if ocr is not None else None
        plate_text = raw_text.strip() if isinstance(raw_text, str) and raw_text.strip() else None

        raw_confidence = _value(ocr, "confidence") if ocr is not None else None
        if isinstance(raw_confidence, (list, tuple)):
            character_confidences = [float(value) for value in raw_confidence]
            ocr_confidence = mean(character_confidences) if character_confidences else None
        elif raw_confidence is not None:
            ocr_confidence = float(raw_confidence)
            character_confidences = None
        else:
            ocr_confidence = None
            character_confidences = None

        observations.append(
            ANPRObservation(
                plate_text=plate_text,
                region=_value(ocr, "region") if ocr is not None else None,
                detection_confidence=float(_value(detection, "confidence", 0.0)),
                ocr_confidence=ocr_confidence,
                character_confidences=character_confidences,
                region_confidence=(
                    _value(ocr, "region_confidence") if ocr is not None else None
                ),
                bounding_box=BoundingBox(
                    x1=int(_value(bbox, "x1", 0)),
                    y1=int(_value(bbox, "y1", 0)),
                    x2=int(_value(bbox, "x2", 0)),
                    y2=int(_value(bbox, "y2", 0)),
                ),
                observed_at=timestamp,
                source=source,
                detector_label=_value(detection, "label"),
                frame_index=frame_index,
                media_timestamp_ms=media_timestamp_ms,
            )
        )

    return observations
