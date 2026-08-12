import pytest

from pii_redactor.models import Detection, PIIType, Replacement


@pytest.fixture
def detection() -> Detection:
    return Detection(
        entity_type=PIIType.FULL_NAME,
        start=0,
        end=10,
        score=0.95,
        text="John Smith",
        source="test",
    )


def test_detection_stores_valid_entity(detection: Detection) -> None:
    assert detection.entity_type is PIIType.FULL_NAME
    assert detection.length == 10
    assert detection.score == 0.95


@pytest.mark.parametrize(
    ("start", "end", "score", "text", "source"),
    [
        (-1, 9, 0.9, "John Smith", "test"),
        (4, 4, 0.9, "", "test"),
        (0, 10, -0.1, "John Smith", "test"),
        (0, 10, 1.1, "John Smith", "test"),
        (0, 10, 0.9, "John", "test"),
        (0, 10, 0.9, "John Smith", ""),
    ],
)
def test_detection_rejects_invalid_values(
    start: int,
    end: int,
    score: float,
    text: str,
    source: str,
) -> None:
    with pytest.raises(ValueError):
        Detection(
            entity_type=PIIType.FULL_NAME,
            start=start,
            end=end,
            score=score,
            text=text,
            source=source,
        )


def test_replacement_accepts_fake_value(detection: Detection) -> None:
    replacement = Replacement(detection=detection, value="Arjun Mehta")
    assert replacement.value == "Arjun Mehta"


def test_replacement_rejects_empty_value(detection: Detection) -> None:
    with pytest.raises(ValueError):
        Replacement(detection=detection, value="")


def test_replacement_rejects_original_value(detection: Detection) -> None:
    with pytest.raises(ValueError):
        Replacement(detection=detection, value="John Smith")