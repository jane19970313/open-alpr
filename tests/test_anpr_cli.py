import json
from dataclasses import dataclass
from types import SimpleNamespace

from open_alpr.anpr.cli import to_jsonable
from open_alpr.anpr.normalizer import normalize_results


@dataclass
class ExampleResult:
    text: str
    confidence: float


def test_to_jsonable_handles_dataclasses():
    assert to_jsonable(ExampleResult("ABC123", 0.98)) == {
        "text": "ABC123",
        "confidence": 0.98,
    }


def test_normalize_fast_alpr_result():
    raw_result = SimpleNamespace(
        detection=SimpleNamespace(
            label="License Plate",
            confidence=0.84,
            bounding_box=SimpleNamespace(x1=10, y1=20, x2=110, y2=50),
        ),
        ocr=SimpleNamespace(
            text=" 5AU5341 ",
            confidence=[0.9, 1.0],
            region="Czech Republic",
            region_confidence=0.99,
        ),
    )

    result = normalize_results(
        [raw_result],
        source="data/samples/car.png",
        observed_at="2026-12-28T12:00:00Z",
    )[0]

    assert result.plate_text == "5AU5341"
    assert result.region == "Czech Republic"
    assert result.detection_confidence == 0.84
    assert result.ocr_confidence == 0.95
    assert result.character_confidences == [0.9, 1.0]
    assert result.bounding_box.x1 == 10
    assert result.bounding_box.y2 == 50
    assert result.observed_at == "2026-12-28T12:00:00Z"
    assert result.source == "data/samples/car.png"
    assert result.detector_label == "License Plate"
    payload = to_jsonable(result)
    assert payload["plate_text"] == "5AU5341"
    assert payload["bounding_box"] == {"x1": 10, "y1": 20, "x2": 110, "y2": 50}
    assert json.loads(json.dumps(payload))["observed_at"] == "2026-12-28T12:00:00Z"


def test_normalize_result_without_ocr():
    raw_result = SimpleNamespace(
        detection=SimpleNamespace(
            label="License Plate",
            confidence=0.75,
            bounding_box=SimpleNamespace(x1=1, y1=2, x2=30, y2=12),
        ),
        ocr=None,
    )

    result = normalize_results([raw_result], source="camera-entry")[0]

    assert result.plate_text is None
    assert result.ocr_confidence is None
    assert result.character_confidences is None
    assert result.region is None
