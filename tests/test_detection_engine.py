from dataclasses import dataclass

from pii_redactor.detectors.engine import DetectionEngine
from pii_redactor.models import Detection, PIIType


@dataclass
class StubDetector:
    name: str
    detections: list[Detection]

    def detect(self, text: str) -> list[Detection]:
        return self.detections


def make_detection(
    text: str,
    entity_type: PIIType,
    start: int,
    end: int,
    score: float,
) -> Detection:
    return Detection(
        entity_type=entity_type,
        start=start,
        end=end,
        score=score,
        text=text[start:end],
        source="stub",
    )


def test_combines_detectors_and_resolves_overlaps() -> None:
    text = "john.smith@example.com"
    name = make_detection(text, PIIType.FULL_NAME, 0, 10, 0.90)
    email = make_detection(text, PIIType.EMAIL_ADDRESS, 0, len(text), 0.99)

    engine = DetectionEngine(
        detectors=[
            StubDetector(name="names", detections=[name]),
            StubDetector(name="email", detections=[email]),
        ]
    )

    assert engine.detect(text) == [email]


def test_preserves_non_overlapping_results() -> None:
    text = "John Smith at Example Limited"
    name = make_detection(text, PIIType.FULL_NAME, 0, 10, 0.95)
    company = make_detection(text, PIIType.COMPANY_NAME, 14, len(text), 0.98)

    engine = DetectionEngine(
        detectors=[
            StubDetector(name="names", detections=[name]),
            StubDetector(name="companies", detections=[company]),
        ]
    )

    assert engine.detect(text) == [name, company]


def test_empty_text_skips_detectors() -> None:
    detector = StubDetector(name="empty", detections=[])
    engine = DetectionEngine(detectors=[detector])

    assert engine.detect("") == []
    assert engine.detect("   ") == []