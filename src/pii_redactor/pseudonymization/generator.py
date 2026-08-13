import hashlib
import hmac
import ipaddress
import random
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date, timedelta
from string import ascii_uppercase

from faker import Faker

from pii_redactor.detectors.validators import (
    calculate_verhoeff_digit,
    digits_only,
    is_valid_credit_card,
    parse_date,
)
from pii_redactor.models import Detection, PIIType, Replacement

COMPANY_DESCRIPTORS = (
    "Analytics",
    "Consulting",
    "Industries",
    "Technologies",
    "Solutions",
    "Enterprises",
    "Ventures",
    "Systems",
)

MONTH_NAMES = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


class Pseudonymizer:
    def __init__(self, seed: str = "pii-redaction-tool-2026") -> None:
        if not seed:
            raise ValueError("seed cannot be empty")

        self._secret = seed.encode()
        self._mapping: dict[tuple[PIIType, str], str] = {}
        self._used: dict[PIIType, set[str]] = defaultdict(set)

    def pseudonymize(self, detection: Detection) -> Replacement:
        normalized = self._normalize(detection.text)
        key = (detection.entity_type, normalized)
        canonical = self._mapping.get(key)

        if canonical is None:
            canonical = self._create_unique_value(
                detection.entity_type,
                detection.text,
                normalized,
            )
            self._mapping[key] = canonical
            self._used[detection.entity_type].add(self._normalize(canonical))

        value = self._match_case(
            detection.text,
            canonical,
            detection.entity_type,
        )

        return Replacement(detection=detection, value=value)

    @property
    def mapping_size(self) -> int:
        return len(self._mapping)

    def mapping_counts(self) -> dict[str, int]:
        counts = Counter(entity_type.value for entity_type, _ in self._mapping)
        return dict(sorted(counts.items()))

    def _create_unique_value(
        self,
        entity_type: PIIType,
        original: str,
        normalized: str,
    ) -> str:
        for attempt in range(100):
            rng, fake = self._randomizers(entity_type, normalized, attempt)
            candidate = self._generate(entity_type, original, rng, fake)
            candidate_normalized = self._normalize(candidate)

            if (
                candidate_normalized != normalized
                and candidate_normalized not in self._used[entity_type]
            ):
                return candidate

        raise RuntimeError(f"unable to generate unique replacement for {entity_type.value}")

    def _randomizers(
        self,
        entity_type: PIIType,
        normalized: str,
        attempt: int,
    ) -> tuple[random.Random, Faker]:
        payload = f"{entity_type.value}:{normalized}:{attempt}".encode()
        digest = hmac.new(self._secret, payload, hashlib.sha256).digest()
        seed = int.from_bytes(digest[:8], "big")
        rng = random.Random(seed)
        fake = Faker("en_IN")
        fake.seed_instance(seed)
        return rng, fake

    def _generate(
        self,
        entity_type: PIIType,
        original: str,
        rng: random.Random,
        fake: Faker,
    ) -> str:
        if entity_type is PIIType.FULL_NAME:
            return self._fake_name(original, fake)
        if entity_type is PIIType.EMAIL_ADDRESS:
            return self._fake_email(rng, fake)
        if entity_type is PIIType.PHONE_NUMBER:
            return self._fake_phone(original, rng)
        if entity_type is PIIType.COMPANY_NAME:
            return self._fake_company(original, rng, fake)
        if entity_type is PIIType.PHYSICAL_ADDRESS:
            return self._fake_address(rng, fake)
        if entity_type is PIIType.US_SSN:
            return self._fake_ssn(original, rng)
        if entity_type is PIIType.CREDIT_CARD:
            return self._fake_credit_card(original, rng)
        if entity_type is PIIType.DATE_OF_BIRTH:
            return self._fake_date_of_birth(original, rng, fake)
        if entity_type is PIIType.IP_ADDRESS:
            return self._fake_ip_address(original, rng)
        if entity_type is PIIType.URL:
            return self._fake_url(rng)
        if entity_type is PIIType.IN_PAN:
            return self._fake_pan(original, rng)
        if entity_type is PIIType.IN_AADHAAR:
            return self._fake_aadhaar(original, rng)
        if entity_type is PIIType.IN_CIN:
            return self._fake_cin(original, rng)

        raise ValueError(f"unsupported PII type: {entity_type.value}")

    @staticmethod
    def _fake_name(original: str, fake: Faker) -> str:
        token_count = len(re.findall(r"[A-Za-z]+", original))
        parts = [fake.first_name()]

        if token_count >= 3:
            parts.append(fake.first_name())

        parts.append(fake.last_name())
        return " ".join(parts)

    @staticmethod
    def _fake_email(rng: random.Random, fake: Faker) -> str:
        first = Pseudonymizer._slug(fake.first_name())
        last = Pseudonymizer._slug(fake.last_name())
        suffix = rng.randint(100, 999)
        return f"{first}.{last}{suffix}@example.com"

    @staticmethod
    def _fake_phone(original: str, rng: random.Random) -> str:
        original_digits = digits_only(original)
        count = len(original_digits)

        if original_digits.startswith("91") and count >= 12:
            replacement_digits = "91" + "1" + Pseudonymizer._random_digits(
                rng,
                count - 3,
            )
        elif original_digits.startswith("1") and count == 11:
            replacement_digits = "120255501" + Pseudonymizer._random_digits(rng, 2)
        else:
            replacement_digits = "1" + Pseudonymizer._random_digits(
                rng,
                max(0, count - 1),
            )

        return Pseudonymizer._apply_digit_format(original, replacement_digits)

    @staticmethod
    def _fake_company(original: str, rng: random.Random, fake: Faker) -> str:
        root = fake.last_name()
        descriptor = rng.choice(COMPANY_DESCRIPTORS)
        lowered = original.casefold()

        if "private limited" in lowered:
            suffix = "Private Limited"
        elif "public limited" in lowered:
            suffix = "Public Limited"
        elif "llp" in lowered:
            suffix = "LLP"
        elif re.search(r"\binc\.?\b", lowered):
            suffix = "Inc."
        elif "corporation" in lowered or re.search(r"\bcorp\.?\b", lowered):
            suffix = "Corporation"
        elif lowered.rstrip(" .").endswith("bank"):
            suffix = "Commercial Bank"
        elif lowered.rstrip(" .").endswith("industries"):
            suffix = "Industries"
        elif lowered.rstrip(" .").endswith("holdings"):
            suffix = "Holdings"
        else:
            suffix = "Limited"

        return f"{root} {descriptor} {suffix}"

    @staticmethod
    def _fake_address(rng: random.Random, fake: Faker) -> str:
        street = re.sub(r"\s+", " ", fake.street_address()).strip()
        city = fake.city()
        state = fake.state()
        postal_code = rng.randint(100000, 899999)
        return f"{street}, {city} - {postal_code:06d}, {state}, India"

    @staticmethod
    def _fake_ssn(original: str, rng: random.Random) -> str:
        digits = "000" + Pseudonymizer._random_digits(rng, 6)
        return Pseudonymizer._apply_digit_format(original, digits)

    @staticmethod
    def _fake_credit_card(original: str, rng: random.Random) -> str:
        length = len(digits_only(original))
        prefix = "9" + Pseudonymizer._random_digits(rng, length - 2)

        for check_digit in range(10):
            candidate = f"{prefix}{check_digit}"
            if is_valid_credit_card(candidate):
                return Pseudonymizer._apply_digit_format(original, candidate)

        raise RuntimeError("unable to generate credit card replacement")

    @staticmethod
    def _fake_date_of_birth(
        original: str,
        rng: random.Random,
        fake: Faker,
    ) -> str:
        parsed = parse_date(original)

        if parsed is None:
            replacement = fake.date_of_birth(minimum_age=18, maximum_age=80)
        else:
            offset = rng.randint(366, 1825) * rng.choice((-1, 1))
            replacement = parsed + timedelta(days=offset)
            lower_bound = date(1900, 1, 1)
            upper_bound = date.today()

            if replacement < lower_bound or replacement > upper_bound:
                replacement = parsed - timedelta(days=offset)

        return Pseudonymizer._format_date(original, replacement)

    @staticmethod
    def _fake_ip_address(original: str, rng: random.Random) -> str:
        parsed = ipaddress.ip_address(original.strip())

        if parsed.version == 4:
            prefix = rng.choice(("192.0.2", "198.51.100", "203.0.113"))
            return f"{prefix}.{rng.randint(1, 254)}"

        return f"2001:db8::{rng.randint(1, 65535):x}"

    @staticmethod
    def _fake_url(rng: random.Random) -> str:
        token = f"{rng.getrandbits(48):012x}"
        return f"https://example.com/{token}"

    @staticmethod
    def _fake_pan(original: str, rng: random.Random) -> str:
        candidate = original.strip().upper()
        category = candidate[3] if len(candidate) == 10 else "P"
        prefix = "".join(rng.choice(ascii_uppercase) for _ in range(3))
        fifth = rng.choice(ascii_uppercase)
        digits = Pseudonymizer._random_digits(rng, 4)
        suffix = rng.choice(ascii_uppercase)
        return f"{prefix}{category}{fifth}{digits}{suffix}"

    @staticmethod
    def _fake_aadhaar(original: str, rng: random.Random) -> str:
        core = str(rng.randint(2, 9)) + Pseudonymizer._random_digits(rng, 10)
        number = core + calculate_verhoeff_digit(core)
        return Pseudonymizer._apply_digit_format(original, number)

    @staticmethod
    def _fake_cin(original: str, rng: random.Random) -> str:
        candidate = original.strip().upper()
        listing = candidate[0] if candidate[:1] in {"L", "U"} else "U"
        state = candidate[6:8] if len(candidate) == 21 else "MH"
        ownership = candidate[12:15] if len(candidate) == 21 else "PTC"
        industry = Pseudonymizer._random_digits(rng, 5)
        year = rng.randint(1990, date.today().year)
        registration = Pseudonymizer._random_digits(rng, 6)
        return f"{listing}{industry}{state}{year}{ownership}{registration}"

    @staticmethod
    def _format_date(template: str, replacement: date) -> str:
        numeric = re.fullmatch(
            r"([0-9]{1,4})([/.-])([0-9]{1,2})\2([0-9]{1,4})",
            template.strip(),
        )

        if numeric is not None:
            first, separator, second, third = numeric.groups()

            if len(first) == 4:
                return (
                    f"{replacement.year:04d}{separator}"
                    f"{replacement.month:0{len(second)}d}{separator}"
                    f"{replacement.day:0{len(third)}d}"
                )

            return (
                f"{replacement.day:0{len(first)}d}{separator}"
                f"{replacement.month:0{len(second)}d}{separator}"
                f"{replacement.year:04d}"
            )

        month_name = MONTH_NAMES[replacement.month - 1]
        first_token = template.strip().split()[0]
        if len(first_token.rstrip(".")) <= 4:
            month_name = month_name[:3]

        if "," in template:
            return f"{month_name} {replacement.day}, {replacement.year}"

        return f"{replacement.day} {month_name} {replacement.year}"

    @staticmethod
    def _apply_digit_format(template: str, replacement_digits: str) -> str:
        iterator = iter(replacement_digits)
        output: list[str] = []

        for character in template:
            if character.isdigit():
                output.append(next(iterator))
            else:
                output.append(character)

        return "".join(output)

    @staticmethod
    def _random_digits(rng: random.Random, count: int) -> str:
        return "".join(rng.choice("0123456789") for _ in range(count))

    @staticmethod
    def _slug(value: str) -> str:
        normalized = unicodedata.normalize("NFKD", value)
        ascii_value = normalized.encode("ascii", "ignore").decode()
        slug = re.sub(r"[^a-z0-9]+", ".", ascii_value.casefold()).strip(".")
        return slug or hashlib.sha256(value.encode()).hexdigest()[:8]

    @staticmethod
    def _normalize(value: str) -> str:
        normalized = unicodedata.normalize("NFKC", value)
        return re.sub(r"\s+", " ", normalized).strip().casefold()

    @staticmethod
    def _match_case(
        original: str,
        replacement: str,
        entity_type: PIIType,
    ) -> str:
        if entity_type not in {PIIType.FULL_NAME, PIIType.COMPANY_NAME}:
            return replacement
        if original.isupper():
            return replacement.upper()
        if original.islower():
            return replacement.lower()
        return replacement