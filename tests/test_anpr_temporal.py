from open_alpr.anpr.models import ANPRObservation, BoundingBox
from open_alpr.anpr.temporal import TemporalANPRAggregator


def make_observation(
    plate: str,
    timestamp_ms: float,
    *,
    detection: float = 0.8,
    ocr: float = 0.98,
    source: str = "camera-1",
    frame: int = 0,
    region: str = "Belarus",
) -> ANPRObservation:
    return ANPRObservation(
        plate_text=plate,
        region=region,
        detection_confidence=detection,
        ocr_confidence=ocr,
        character_confidences=None,
        region_confidence=0.99,
        bounding_box=BoundingBox(1, 2, 30, 12),
        observed_at=f"2026-12-28T18:36:{25 + frame:02d}.000000Z",
        source=source,
        detector_label="License Plate",
        frame_index=frame,
        media_timestamp_ms=timestamp_ms,
    )


def test_repeated_plate_observations_become_one_confirmed_event():
    aggregator = TemporalANPRAggregator()
    assert aggregator.update(make_observation("5379MX4", 0, frame=0)) == []
    assert aggregator.update(make_observation("5379 MX4", 500, frame=15)) == []

    events = aggregator.flush()

    assert len(events) == 1
    event = events[0]
    assert event.normalized_plate == "5379MX4"
    assert event.observation_count == 2
    assert event.first_frame_index == 0
    assert event.last_frame_index == 15
    assert event.status == "confirmed"
    assert event.rejection_reasons == []
    assert event.plate_validation.status == "valid"


def test_single_observation_is_review_not_confirmed():
    aggregator = TemporalANPRAggregator()
    aggregator.update(make_observation("8884KA2", 0))

    event = aggregator.flush()[0]

    assert event.status == "review"
    assert event.rejection_reasons == ["insufficient_observations"]


def test_inactivity_gap_closes_event_and_starts_new_one():
    aggregator = TemporalANPRAggregator(max_gap_ms=1000)
    aggregator.update(make_observation("3066MP4", 0, frame=0))
    aggregator.update(make_observation("3066MP4", 500, frame=15))

    closed = aggregator.update(make_observation("3066MP4", 2001, frame=60))

    assert len(closed) == 1
    assert closed[0].observation_count == 2
    assert closed[0].status == "confirmed"
    remaining = aggregator.flush()
    assert len(remaining) == 1
    assert remaining[0].observation_count == 1
    assert remaining[0].status == "review"


def test_tracks_are_isolated_by_source():
    aggregator = TemporalANPRAggregator()
    aggregator.update(make_observation("ABC123", 0, source="camera-1"))
    aggregator.update(make_observation("ABC123", 0, source="camera-2"))

    events = aggregator.flush()

    assert len(events) == 2
    assert {event.source for event in events} == {"camera-1", "camera-2"}


def test_low_mean_confidence_requires_review():
    aggregator = TemporalANPRAggregator(min_mean_detection_confidence=0.7)
    aggregator.update(make_observation("TEST123", 0, detection=0.5))
    aggregator.update(make_observation("TEST123", 500, detection=0.6))

    event = aggregator.flush()[0]

    assert event.status == "review"
    assert "low_mean_detection_confidence" in event.rejection_reasons


def test_advance_time_closes_track_even_when_no_plate_is_detected():
    aggregator = TemporalANPRAggregator(max_gap_ms=1000)
    aggregator.update(make_observation("NOFRAME1", 0))
    aggregator.update(make_observation("NOFRAME1", 500))

    closed = aggregator.advance_time("camera-1", 2000)

    assert len(closed) == 1
    assert closed[0].observation_count == 2
    assert closed[0].status == "confirmed"
    assert aggregator.flush() == []


def test_country_syntax_does_not_change_temporal_confidence_status():
    aggregator = TemporalANPRAggregator()
    aggregator.update(make_observation("AP48955", 0))
    aggregator.update(make_observation("AP48955", 500))

    event = aggregator.flush()[0]

    assert event.status == "confirmed"
    assert event.plate_validation.status == "invalid"
    assert event.plate_validation.reason == "plate_format_mismatch"


def test_unsupported_country_syntax_is_unknown_not_invalid():
    aggregator = TemporalANPRAggregator()
    aggregator.update(make_observation("ABC123", 0, region="Iceland"))
    aggregator.update(make_observation("ABC123", 500, region="Iceland"))

    event = aggregator.flush()[0]

    assert event.status == "confirmed"
    assert event.plate_validation.status == "unknown"
