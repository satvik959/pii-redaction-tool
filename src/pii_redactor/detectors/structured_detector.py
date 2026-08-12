import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import phonenumbers

from pii_redactor.models import Detection, PIIType

from .validators import (
    has_date_of_birth_context,
    is_valid_aadhaar,
    is_valid_cin,
    is_valid_credit_card,
    is_valid_date_of_birth,
    is_valid_ip_address,
    is_valid_pan,
    is_valid_phone_number,
    is_valid_url,
    is_valid_us_ssn,
)

ValueValidator = Callable[[str], bool]
ContextValidator = Callable[[str, int, int], bool]


@dataclass(frozen=True, slots=True)
class RegexRule:
    entity_type: PIIType
    pattern: re.Pattern[str]
    score: float
    source: str
    validator: ValueValidator | None = None
    context_validator: ContextValidator | None = None


DEFAULT_RULES: tuple[RegexRule, ...] = (
    RegexRule(
        entity_type=PIIType.EMAIL_ADDRESS,
        pattern=re.compile(
            r"(?<![A-Z0-9.!#$%&'*+/=?^_`{|}~-])"
            r"[A-Z0-9!#$%&'*+/=?^_`{|}~-]+"
            r"(?:\.[A-Z0-9!#$%&'*+/=?^_`{|}~-]+)*@"
            r"[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?"
            r"(?:\.[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?)+"
            r"(?![A-Z0-9-])",
            re.IGNORECASE,
        ),
        score=0.99,
        source="regex:email",
    ),
    RegexRule(
        entity_type=PIIType.URL,
        pattern=re.compile(
            r"\b(?:https?://|www\.)"
            r"[A-Z0-9](?:[A-Z0-9./?=_~:%+#@&-]*[A-Z0-9/#])?",
            re.IGNORECASE,
        ),
        score=0.96,
        source="regex:url",
        validator=is_valid_url,
    ),
    RegexRule(
        entity_type=PIIType.IP_ADDRESS,
        pattern=re.compile(
            r"(?<![0-9.])(?:[0-9]{1,3}\.){3}[0-9]{1,3}(?![0-9]|\.[0-9])"
        ),
        score=0.99,
        source="regex:ip",
        validator=is_valid_ip_address,
    ),
    RegexRule(
        entity_type=PIIType.US_SSN,
        pattern=re.compile(
            r"(?<![0-9])[0-9]{3}[- ]?[0-9]{2}[- ]?[0-9]{4}(?![0-9])"
        ),
        score=0.99,
        source="regex:ssn",
        validator=is_valid_us_ssn,
    ),
    RegexRule(
        entity_type=PIIType.CREDIT_CARD,
        pattern=re.compile(r"(?<![0-9])[0-9](?:[ -]?[0-9]){12,18}(?![0-9])"),
        score=0.99,
        source="regex:credit_card",
        validator=is_valid_credit_card,
    ),
    RegexRule(
        entity_type=PIIType.DATE_OF_BIRTH,
        pattern=re.compile(
            r"(?<![0-9])"
            r"(?:0?[1-9]|[12][0-9]|3[01])[/.-]"
            r"(?:0?[1-9]|1[0-2])[/.-]"
            r"(?:19|20)[0-9]{2}"
            r"(?![0-9])"
        ),
        score=0.94,
        source="regex:dob_numeric",
        validator=is_valid_date_of_birth,
        context_validator=has_date_of_birth_context,
    ),
    RegexRule(
        entity_type=PIIType.DATE_OF_BIRTH,
        pattern=re.compile(
            r"(?<![0-9])"
            r"(?:19|20)[0-9]{2}-"
            r"(?:0[1-9]|1[0-2])-"
            r"(?:0[1-9]|[12][0-9]|3[01])"
            r"(?![0-9])"
        ),
        score=0.94,
        source="regex:dob_iso",
        validator=is_valid_date_of_birth,
        context_validator=has_date_of_birth_context,
    ),
    RegexRule(
        entity_type=PIIType.DATE_OF_BIRTH,
        pattern=re.compile(
            r"\b(?:January|February|March|April|May|June|July|August|"
            r"September|October|November|December|Jan|Feb|Mar|Apr|Jun|"
            r"Jul|Aug|Sep|Sept|Oct|Nov|Dec)\s+"
            r"(?:0?[1-9]|[12][0-9]|3[01]),\s+"
            r"(?:19|20)[0-9]{2}\b",
            re.IGNORECASE,
        ),
        score=0.94,
        source="regex:dob_text",
        validator=is_valid_date_of_birth,
        context_validator=has_date_of_birth_context,
    ),
    RegexRule(
        entity_type=PIIType.DATE_OF_BIRTH,
        pattern=re.compile(
            r"\b(?:0?[1-9]|[12][0-9]|3[01])\s+"
            r"(?:January|February|March|April|May|June|July|August|"
            r"September|October|November|December|Jan|Feb|Mar|Apr|Jun|"
            r"Jul|Aug|Sep|Sept|Oct|Nov|Dec)\s+"
            r"(?:19|20)[0-9]{2}\b",
            re.IGNORECASE,
        ),
        score=0.94,
        source="regex:dob_text",
        validator=is_valid_date_of_birth,
        context_validator=has_date_of_birth_context,
    ),
    RegexRule(
        entity_type=PIIType.IN_PAN,
        pattern=re.compile(
            r"(?<![A-Z0-9])[A-Z]{3}[ABCFGHLJPT][A-Z][0-9]{4}[A-Z](?![A-Z0-9])",
            re.IGNORECASE,
        ),
        score=0.98,
        source="regex:pan",
        validator=is_valid_pan,
    ),
    RegexRule(
        entity_type=PIIType.IN_AADHAAR,
        pattern=re.compile(
            r"(?<![0-9])[2-9][0-9]{3}[ -]?[0-9]{4}[ -]?[0-9]{4}(?![0-9])"
        ),
        score=0.99,
        source="regex:aadhaar",
        validator=is_valid_aadhaar,
    ),
    RegexRule(
        entity_type=PIIType.IN_CIN,
        pattern=re.compile(
            r"(?<![A-Z0-9])"
            r"[LU][0-9]{5}[A-Z]{2}[0-9]{4}[A-Z]{3}[0-9]{6}"
            r"(?![A-Z0-9])",
            re.IGNORECASE,
        ),
        score=0.99,
        source="regex:cin",
        validator=is_valid_cin,
    ),
)


class StructuredDetector:
    name = "structured"

    def __init__(
        self,
        rules: Sequence[RegexRule] | None = None,
        default_region: str = "IN",
    ) -> None:
        self.rules = tuple(rules) if rules is not None else DEFAULT_RULES
        self.default_region = default_region

    def detect(self, text: str) -> list[Detection]:
        if not text:
            return []

        detections: list[Detection] = []

        for rule in self.rules:
            for match in rule.pattern.finditer(text):
                value = match.group(0)
                start, end = match.span()

                if rule.validator is not None and not rule.validator(value):
                    continue

                if (
                    rule.context_validator is not None
                    and not rule.context_validator(text, start, end)
                ):
                    continue

                detections.append(
                    Detection(
                        entity_type=rule.entity_type,
                        start=start,
                        end=end,
                        score=rule.score,
                        text=value,
                        source=rule.source,
                    )
                )

        detections.extend(self._detect_phone_numbers(text))
        return self._deduplicate(detections)

    def _detect_phone_numbers(self, text: str) -> list[Detection]:
        detections: list[Detection] = []
        matcher = phonenumbers.PhoneNumberMatcher(
            text,
            self.default_region,
            leniency=phonenumbers.Leniency.VALID,
        )

        for match in matcher:
            start = match.start
            end = match.end
            value = text[start:end]

            if not is_valid_phone_number(value, self.default_region):
                continue

            detections.append(
                Detection(
                    entity_type=PIIType.PHONE_NUMBER,
                    start=start,
                    end=end,
                    score=0.98,
                    text=value,
                    source="phonenumbers",
                )
            )

        return detections

    @staticmethod
    def _deduplicate(detections: list[Detection]) -> list[Detection]:
        selected: dict[tuple[PIIType, int, int], Detection] = {}

        for detection in detections:
            key = (detection.entity_type, detection.start, detection.end)
            existing = selected.get(key)
            if existing is None or detection.score > existing.score:
                selected[key] = detection

        return sorted(
            selected.values(),
            key=lambda item: (item.start, -item.length, item.entity_type.value),
        )