"""Temporal aggregation of frame-level ANPR observations into vehicle events."""

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from statistics import mean

from open_alpr.anpr.models import ANPRObservation
from open_alpr.anpr.validation import PlateValidationResult, validate_plate


@dataclass(frozen=True)
class VehicleObservationEvent:
    """Consolidated observations of one plate during one continuous sighting."""

    source: str
    plate_text: str
    normalized_plate: str
    region: str | None
    observation_count: int
    first_seen_at: str
    last_seen_at: str
    first_frame_index: int | None
    last_frame_index: int | None
    first_media_timestamp_ms: float | None
    last_media_timestamp_ms: float | None
    mean_detection_confidence: float
    mean_ocr_confidence: float | None
    best_observation: ANPRObservation
    status: str
    rejection_reasons: list[str] = field(default_factory=list)
    plate_validation: PlateValidationResult | None = None


@dataclass
class _PlateTrack:
    source: str
    normalized_plate: str
    observations: list[ANPRObservation] = field(default_factory=list)
    last_event_time_ms: float = 0.0


def normalize_plate_text(value: str) -> str:
    """Normalize plate text for matching while preserving letters and digits."""
    return re.sub(r"[^A-Z0-9]", "", value.upper())


def _event_time_ms(observation: ANPRObservation) -> float:
    if observation.media_timestamp_ms is not None:
        return float(observation.media_timestamp_ms)
    timestamp = datetime.fromisoformat(observation.observed_at.replace("Z", "+00:00"))
    return timestamp.timestamp() * 1000.0


class TemporalANPRAggregator:
    """Group repeated exact plate readings into events separated by an inactivity gap.

    Matching is scoped to a source and normalized plate string. This component does
    not perform vehicle tracking or fuzzy correction of differing OCR strings.
    """

    def __init__(
        self,
        max_gap_ms: float = 1500.0,
        min_observations: int = 2,
        min_mean_detection_confidence: float = 0.60,
        min_mean_ocr_confidence: float = 0.85,
    ) -> None:
        if max_gap_ms <= 0:
            raise ValueError("max_gap_ms must be greater than zero")
        if min_observations < 1:
            raise ValueError("min_observations must be at least one")
        for name, value in (
            ("min_mean_detection_confidence", min_mean_detection_confidence),
            ("min_mean_ocr_confidence", min_mean_ocr_confidence),
        ):
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"{name} must be between zero and one")

        self.max_gap_ms = float(max_gap_ms)
        self.min_observations = min_observations
        self.min_mean_detection_confidence = min_mean_detection_confidence
        self.min_mean_ocr_confidence = min_mean_ocr_confidence
        self._active: dict[tuple[str, str], _PlateTrack] = {}

    def update(self, observation: ANPRObservation) -> list[VehicleObservationEvent]:
        """Add one frame observation and return events closed by this observation."""
        if not observation.plate_text:
            return []

        normalized = normalize_plate_text(observation.plate_text)
        if not normalized:
            return []

        event_time_ms = _event_time_ms(observation)
        closed_events = self.advance_time(observation.source, event_time_ms)

        key = (observation.source, normalized)
        track = self._active.get(key)
        if track is None:
            track = _PlateTrack(
                source=observation.source,
                normalized_plate=normalized,
            )
            self._active[key] = track

        track.observations.append(observation)
        track.last_event_time_ms = event_time_ms
        return closed_events

    def advance_time(
        self, source: str, timestamp_ms: float
    ) -> list[VehicleObservationEvent]:
        """Close inactive tracks when a sampled frame has no plate detection."""
        closed_events = []
        for key, track in list(self._active.items()):
            if track.source != source:
                continue
            elapsed_ms = timestamp_ms - track.last_event_time_ms
            if elapsed_ms > self.max_gap_ms or elapsed_ms < 0:
                closed_events.append(self._build_event(track))
                del self._active[key]
        return closed_events

    def flush(self) -> list[VehicleObservationEvent]:
        """Finalize and return all active events, normally at end of a video."""
        events = [self._build_event(track) for track in self._active.values()]
        self._active.clear()
        return events

    def _build_event(self, track: _PlateTrack) -> VehicleObservationEvent:
        observations = track.observations
        mean_detection = mean(item.detection_confidence for item in observations)
        ocr_values = [
            item.ocr_confidence
            for item in observations
            if item.ocr_confidence is not None
        ]
        mean_ocr = mean(ocr_values) if ocr_values else None

        reasons = []
        if len(observations) < self.min_observations:
            reasons.append("insufficient_observations")
        if mean_detection < self.min_mean_detection_confidence:
            reasons.append("low_mean_detection_confidence")
        if mean_ocr is None or mean_ocr < self.min_mean_ocr_confidence:
            reasons.append("low_or_missing_mean_ocr_confidence")

        def quality(item: ANPRObservation) -> float:
            if item.ocr_confidence is None:
                return item.detection_confidence
            return (item.detection_confidence + item.ocr_confidence) / 2.0

        best = max(observations, key=quality)
        regions = [item.region for item in observations if item.region]
        region = Counter(regions).most_common(1)[0][0] if regions else None
        first = observations[0]
        last = observations[-1]
        plate_validation = validate_plate(best.plate_text, region)

        return VehicleObservationEvent(
            source=track.source,
            plate_text=best.plate_text or first.plate_text or "",
            normalized_plate=track.normalized_plate,
            region=region,
            observation_count=len(observations),
            first_seen_at=first.observed_at,
            last_seen_at=last.observed_at,
            first_frame_index=first.frame_index,
            last_frame_index=last.frame_index,
            first_media_timestamp_ms=first.media_timestamp_ms,
            last_media_timestamp_ms=last.media_timestamp_ms,
            mean_detection_confidence=mean_detection,
            mean_ocr_confidence=mean_ocr,
            best_observation=best,
            status="confirmed" if not reasons else "review",
            rejection_reasons=reasons,
            plate_validation=plate_validation,
        )
