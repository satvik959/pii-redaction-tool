from pii_redactor.detectors.ner_detector import NERDetector


def test_detects_multiple_embedded_office_addresses() -> None:
    registered = (
        "11/3, 11/4 and 11/5, Village Birdewadi, "
        "Chakan Taluka-Khed, Pune - 410 501, Maharashtra, India"
    )
    corporate = (
        "201, Tower 2, Montreal Business Centre, Baner, "
        "Pune - 411 045, Maharashtra, India"
    )
    text = (
        f"The company has its Registered Office at {registered} "
        f"and its Corporate Office at {corporate}."
    )

    detections = NERDetector._detect_addresses(text, [])

    assert [detection.text for detection in detections] == [
        registered,
        corporate,
    ]
