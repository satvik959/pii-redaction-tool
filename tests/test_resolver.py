from pii_redactor.detectors.resolver import OverlapResolver
from pii_redactor.models import Detection, PIIType


def detection(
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
        source="test",
    )


def test_address_wins_over_contained_detection() -> None:
    text = "201 Tower 2, Baner, Pune - 411045"
    address = detection(text, PIIType.PHYSICAL_ADDRESS, 0, len(text), 0.90)
    contained_start = text.index("411045")
    contained_end = contained_start + len("411045")
    contained = detection(
        text,
        PIIType.PHONE_NUMBER,
        contained_start,
        contained_end,
        0.99,
    )

    assert OverlapResolver().resolve([contained, address]) == [address]


def test_email_wins_over_name_inside_email() -> None:
    text = "john.smith@example.com"
    email = detection(text, PIIType.EMAIL_ADDRESS, 0, len(text), 0.99)
    name = detection(text, PIIType.FULL_NAME, 0, 10, 0.95)

    assert OverlapResolver().resolve([name, email]) == [email]


def test_higher_score_wins_for_equal_priority() -> None:
    text = "KSH International Limited"
    person = detection(text, PIIType.FULL_NAME, 0, len(text), 0.70)
    company = detection(text, PIIType.COMPANY_NAME, 0, len(text), 0.98)

    assert OverlapResolver().resolve([person, company]) == [company]


def test_non_overlapping_detections_are_preserved() -> None:
    text = "John Smith at Example Limited"
    person = detection(text, PIIType.FULL_NAME, 0, 10, 0.95)
    company = detection(text, PIIType.COMPANY_NAME, 14, len(text), 0.95)

    assert OverlapResolver().resolve([company, person]) == [person, company]


def test_duplicate_span_is_returned_once() -> None:
    text = "john@example.com"
    lower_score = detection(text, PIIType.EMAIL_ADDRESS, 0, len(text), 0.80)
    higher_score = detection(text, PIIType.EMAIL_ADDRESS, 0, len(text), 0.99)

    assert OverlapResolver().resolve([lower_score, higher_score]) == [higher_score]