from collections.abc import Iterable

from pii_redactor.models import Detection, PIIType

PII_PRIORITY: dict[PIIType, int] = {
    PIIType.PHYSICAL_ADDRESS: 130,
    PIIType.EMAIL_ADDRESS: 120,
    PIIType.URL: 115,
    PIIType.IN_AADHAAR: 110,
    PIIType.US_SSN: 110,
    PIIType.CREDIT_CARD: 110,
    PIIType.IN_PAN: 105,
    PIIType.IN_CIN: 105,
    PIIType.PHONE_NUMBER: 100,
    PIIType.IP_ADDRESS: 100,
    PIIType.DATE_OF_BIRTH: 90,
    PIIType.FULL_NAME: 80,
    PIIType.COMPANY_NAME: 80,
}


def spans_overlap(first: Detection, second: Detection) -> bool:
    return first.start < second.end and second.start < first.end


class OverlapResolver:
    def resolve(self, detections: Iterable[Detection]) -> list[Detection]:
        ordered = sorted(
            detections,
            key=lambda item: (
                -PII_PRIORITY[item.entity_type],
                -item.score,
                -item.length,
                item.start,
                item.entity_type.value,
            ),
        )

        selected: list[Detection] = []

        for candidate in ordered:
            if any(spans_overlap(candidate, existing) for existing in selected):
                continue
            selected.append(candidate)

        return sorted(
            selected,
            key=lambda item: (item.start, item.end, item.entity_type.value),
        )