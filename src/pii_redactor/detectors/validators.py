import ipaddress
import re
from datetime import date, datetime
from urllib.parse import urlparse

import phonenumbers

PAN_PATTERN = re.compile(r"^[A-Z]{3}[ABCFGHLJPT][A-Z]\d{4}[A-Z]$")
CIN_PATTERN = re.compile(r"^[LU]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6}$")
SSN_PATTERN = re.compile(r"^\d{3}[- ]?\d{2}[- ]?\d{4}$")
CARD_PATTERN = re.compile(r"^\d(?:[ -]?\d){12,18}$")
AADHAAR_PATTERN = re.compile(r"^[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}$")
DOB_CONTEXT_PATTERN = re.compile(
    r"\b(?:date\s+of\s+birth|birth\s+date|dob|born\s+on|born)\b",
    re.IGNORECASE,
)

DATE_FORMATS = (
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%d.%m.%Y",
    "%Y-%m-%d",
    "%B %d, %Y",
    "%b %d, %Y",
    "%d %B %Y",
    "%d %b %Y",
)

VERHOEFF_D = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 2, 3, 4, 0, 6, 7, 8, 9, 5),
    (2, 3, 4, 0, 1, 7, 8, 9, 5, 6),
    (3, 4, 0, 1, 2, 8, 9, 5, 6, 7),
    (4, 0, 1, 2, 3, 9, 5, 6, 7, 8),
    (5, 9, 8, 7, 6, 0, 4, 3, 2, 1),
    (6, 5, 9, 8, 7, 1, 0, 4, 3, 2),
    (7, 6, 5, 9, 8, 2, 1, 0, 4, 3),
    (8, 7, 6, 5, 9, 3, 2, 1, 0, 4),
    (9, 8, 7, 6, 5, 4, 3, 2, 1, 0),
)

VERHOEFF_P = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 5, 7, 6, 2, 8, 3, 0, 9, 4),
    (5, 8, 0, 3, 7, 9, 6, 1, 4, 2),
    (8, 9, 1, 6, 0, 4, 3, 5, 2, 7),
    (9, 4, 5, 3, 1, 2, 6, 8, 7, 0),
    (4, 2, 8, 6, 5, 7, 3, 9, 0, 1),
    (2, 7, 9, 3, 8, 0, 6, 4, 1, 5),
    (7, 0, 4, 6, 9, 1, 3, 2, 5, 8),
)

VERHOEFF_INV = (0, 4, 3, 2, 1, 5, 6, 7, 8, 9)


def digits_only(value: str) -> str:
    return "".join(character for character in value if character.isdigit())


def is_valid_ip_address(value: str) -> bool:
    try:
        ipaddress.ip_address(value.strip())
    except ValueError:
        return False
    return True


def is_valid_phone_number(value: str, default_region: str = "IN") -> bool:
    candidate = value.strip()
    region = None if candidate.startswith("+") else default_region
    try:
        parsed = phonenumbers.parse(candidate, region)
    except phonenumbers.NumberParseException:
        return False
    return phonenumbers.is_possible_number(parsed) and phonenumbers.is_valid_number(parsed)


def is_valid_credit_card(value: str) -> bool:
    candidate = value.strip()
    if CARD_PATTERN.fullmatch(candidate) is None:
        return False

    number = digits_only(candidate)
    if not 13 <= len(number) <= 19:
        return False
    if len(set(number)) == 1:
        return False

    total = 0
    parity = len(number) % 2

    for index, character in enumerate(number):
        digit = int(character)
        if index % 2 == parity:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit

    return total % 10 == 0


def is_valid_us_ssn(value: str) -> bool:
    candidate = value.strip()
    if SSN_PATTERN.fullmatch(candidate) is None:
        return False

    number = digits_only(candidate)
    area = int(number[:3])
    group = int(number[3:5])
    serial = int(number[5:])

    return area not in {0, 666} and area < 900 and group != 0 and serial != 0


def is_valid_pan(value: str) -> bool:
    return PAN_PATTERN.fullmatch(value.strip().upper()) is not None


def is_valid_cin(value: str) -> bool:
    return CIN_PATTERN.fullmatch(value.strip().upper()) is not None


def verhoeff_checksum(number: str) -> int:
    checksum = 0
    for index, character in enumerate(reversed(number)):
        checksum = VERHOEFF_D[checksum][VERHOEFF_P[index % 8][int(character)]]
    return checksum


def calculate_verhoeff_digit(number: str) -> str:
    checksum = 0
    for index, character in enumerate(reversed(number)):
        checksum = VERHOEFF_D[checksum][VERHOEFF_P[(index + 1) % 8][int(character)]]
    return str(VERHOEFF_INV[checksum])


def is_valid_aadhaar(value: str) -> bool:
    candidate = value.strip()
    if AADHAAR_PATTERN.fullmatch(candidate) is None:
        return False

    number = digits_only(candidate)
    return verhoeff_checksum(number) == 0


def parse_date(value: str) -> date | None:
    candidate = re.sub(r"\s+", " ", value.strip())
    for date_format in DATE_FORMATS:
        try:
            return datetime.strptime(candidate, date_format).date()
        except ValueError:
            continue
    return None


def is_valid_date_of_birth(value: str, reference_date: date | None = None) -> bool:
    parsed = parse_date(value)
    if parsed is None:
        return False

    current_date = reference_date or date.today()
    earliest_year = current_date.year - 120

    return date(earliest_year, 1, 1) <= parsed <= current_date


def has_date_of_birth_context(
    text: str,
    start: int,
    end: int,
    window: int = 40,
) -> bool:
    preceding_text = text[max(0, start - window) : start]
    following_text = text[end : min(len(text), end + 12)]

    return (
        DOB_CONTEXT_PATTERN.search(preceding_text) is not None
        or DOB_CONTEXT_PATTERN.search(following_text) is not None
    )
def is_valid_url(value: str) -> bool:
    candidate = value.strip()
    parsed = urlparse(candidate if "://" in candidate else f"https://{candidate}")
    return bool(parsed.netloc and "." in parsed.netloc)