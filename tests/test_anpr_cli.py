from dataclasses import dataclass

from open_alpr.anpr.cli import to_jsonable


@dataclass
class ExampleResult:
    text: str
    confidence: float


def test_to_jsonable_handles_dataclasses():
    assert to_jsonable(ExampleResult("ABC123", 0.98)) == {
        "text": "ABC123",
        "confidence": 0.98,
    }
