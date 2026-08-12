from dataclasses import dataclass
from enum import StrEnum


class PIIType(StrEnum):
    FULL_NAME = "FULL_NAME"
    EMAIL_ADDRESS = "EMAIL_ADDRESS"
    PHONE_NUMBER = "PHONE_NUMBER"
    COMPANY_NAME = "COMPANY_NAME"
    PHYSICAL_ADDRESS = "PHYSICAL_ADDRESS"
    US_SSN = "US_SSN"
    CREDIT_CARD = "CREDIT_CARD"
    DATE_OF_BIRTH = "DATE_OF_BIRTH"
    IP_ADDRESS = "IP_ADDRESS"
    URL = "URL"
    IN_PAN = "IN_PAN"
    IN_AADHAAR = "IN_AADHAAR"
    IN_CIN = "IN_CIN"


REQUIRED_PII_TYPES = frozenset(
    {
        PIIType.FULL_NAME,
        PIIType.EMAIL_ADDRESS,
        PIIType.PHONE_NUMBER,
        PIIType.COMPANY_NAME,
        PIIType.PHYSICAL_ADDRESS,
        PIIType.US_SSN,
        PIIType.CREDIT_CARD,
        PIIType.DATE_OF_BIRTH,
        PIIType.IP_ADDRESS,
    }
)

EXTENDED_PII_TYPES = frozenset(
    {
        PIIType.URL,
        PIIType.IN_PAN,
        PIIType.IN_AADHAAR,
        PIIType.IN_CIN,
    }
)


@dataclass(frozen=True, slots=True)
class Detection:
    entity_type: PIIType
    start: int
    end: int
    score: float
    text: str
    source: str

    def __post_init__(self) -> None:
        if self.start < 0:
            raise ValueError("start must be non-negative")
        if self.end <= self.start:
            raise ValueError("end must be greater than start")
        if len(self.text) != self.end - self.start:
            raise ValueError("text length must match the detected span")
        if not 0.0 <= self.score <= 1.0:
            raise ValueError("score must be between 0 and 1")
        if not self.source.strip():
            raise ValueError("source cannot be empty")

    @property
    def length(self) -> int:
        return self.end - self.start


@dataclass(frozen=True, slots=True)
class Replacement:
    detection: Detection
    value: str

    def __post_init__(self) -> None:
        if not self.value:
            raise ValueError("replacement value cannot be empty")
        if self.value == self.detection.text:
            raise ValueError("replacement value must differ from the original")