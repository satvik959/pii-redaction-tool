from pii_redactor.detectors.structured_detector import StructuredDetector
from pii_redactor.detectors.validators import calculate_verhoeff_digit
from pii_redactor.models import PIIType


def build_aadhaar() -> str:
    core = "23456789012"
    number = f"{core}{calculate_verhoeff_digit(core)}"
    return f"{number[:4]} {number[4:8]} {number[8:]}"


def test_detects_structured_pii() -> None:
    aadhaar = build_aadhaar()
    text = (
        "Email: jane.doe@example.com. "
        "Phone: +1 202-555-0147. "
        "SSN: 123-45-6789. "
        "Credit card: 4111 1111 1111 1111. "
        "Date of birth: 14/08/1995. "
        "IP address: 192.0.2.10. "
        "Website: https://example.com/profile. "
        "PAN: ABCPK1234F. "
        f"Aadhaar: {aadhaar}. "
        "CIN: L12345MH2020PLC123456."
    )

    detections = StructuredDetector().detect(text)
    detected_types = {detection.entity_type for detection in detections}

    assert {
        PIIType.EMAIL_ADDRESS,
        PIIType.PHONE_NUMBER,
        PIIType.US_SSN,
        PIIType.CREDIT_CARD,
        PIIType.DATE_OF_BIRTH,
        PIIType.IP_ADDRESS,
        PIIType.URL,
        PIIType.IN_PAN,
        PIIType.IN_AADHAAR,
        PIIType.IN_CIN,
    } <= detected_types

    for detection in detections:
        assert text[detection.start : detection.end] == detection.text


def test_rejects_structured_false_positives() -> None:
    text = (
        "Offer dated December 10, 2025. "
        "Order 1111111111111. "
        "Invalid IP 999.999.999.999. "
        "Invalid SSN 000-12-3456. "
        "Invalid card 4111 1111 1111 1112."
    )

    assert StructuredDetector().detect(text) == []


def test_date_requires_birth_context() -> None:
    text = (
        "Offer dated December 10, 2025. "
        "The applicant's date of birth is January 2, 1990."
    )

    detections = StructuredDetector().detect(text)
    birth_dates = [
        detection
        for detection in detections
        if detection.entity_type is PIIType.DATE_OF_BIRTH
    ]

    assert len(birth_dates) == 1
    assert birth_dates[0].text == "January 2, 1990"


def test_empty_text_returns_no_detections() -> None:
    assert StructuredDetector().detect("") == []