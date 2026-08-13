import pytest

from pii_redactor.detectors.ner_detector import NERDetector
from pii_redactor.models import PIIType


@pytest.fixture(scope="module")
def detector() -> NERDetector:
    return NERDetector()


def test_detects_person_company_and_address(
    detector: NERDetector,
) -> None:
    text = (
        "Contact Person: Sarthak Malvadkar. "
        "He works at KSH International Limited. "
        "Registered Office: 201, Tower 2, Montreal Business Centre, "
        "Baner, Pune - 411 045, Maharashtra, India."
    )

    detections = detector.detect(text)
    detected_types = {
        detection.entity_type for detection in detections
    }

    assert PIIType.FULL_NAME in detected_types
    assert PIIType.COMPANY_NAME in detected_types
    assert PIIType.PHYSICAL_ADDRESS in detected_types

    for detection in detections:
        assert text[detection.start : detection.end] == detection.text


def test_does_not_treat_location_as_address(
    detector: NERDetector,
) -> None:
    detections = detector.detect(
        "The conference was held in Pune."
    )

    assert all(
        detection.entity_type is not PIIType.PHYSICAL_ADDRESS
        for detection in detections
    )


def test_filters_regulatory_organization(
    detector: NERDetector,
) -> None:
    detections = detector.detect(
        "The Securities and Exchange Board of India "
        "issued the regulations."
    )

    assert all(
        detection.entity_type is not PIIType.COMPANY_NAME
        for detection in detections
    )


def test_empty_text_returns_no_ner_detections(
    detector: NERDetector,
) -> None:
    assert detector.detect("") == []