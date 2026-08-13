import pytest

from pii_redactor.detectors.validators import (
    calculate_verhoeff_digit,
    is_valid_aadhaar,
    is_valid_cin,
    is_valid_credit_card,
    is_valid_pan,
)
from pii_redactor.models import Detection, PIIType
from pii_redactor.pseudonymization.generator import Pseudonymizer


def make_detection(entity_type: PIIType, value: str) -> Detection:
    return Detection(
        entity_type=entity_type,
        start=0,
        end=len(value),
        score=0.99,
        text=value,
        source="test",
    )


def build_aadhaar() -> str:
    core = "23456789012"
    return core + calculate_verhoeff_digit(core)


@pytest.mark.parametrize(
    ("entity_type", "value"),
    [
        (PIIType.FULL_NAME, "John Smith"),
        (PIIType.EMAIL_ADDRESS, "john.smith@example.org"),
        (PIIType.PHONE_NUMBER, "+1 202-555-0147"),
        (PIIType.COMPANY_NAME, "Example Technologies Limited"),
        (PIIType.PHYSICAL_ADDRESS, "201 Tower 2, Pune - 411045"),
        (PIIType.US_SSN, "123-45-6789"),
        (PIIType.CREDIT_CARD, "4111 1111 1111 1111"),
        (PIIType.DATE_OF_BIRTH, "14/08/1995"),
        (PIIType.IP_ADDRESS, "192.168.1.10"),
        (PIIType.URL, "https://company.example/profile"),
        (PIIType.IN_PAN, "ABCPK1234F"),
        (PIIType.IN_AADHAAR, build_aadhaar()),
        (PIIType.IN_CIN, "L12345MH2020PLC123456"),
    ],
)
def test_generates_non_original_replacement(
    entity_type: PIIType,
    value: str,
) -> None:
    replacement = Pseudonymizer().pseudonymize(make_detection(entity_type, value))

    assert replacement.value
    assert replacement.value != value


def test_same_value_receives_same_replacement() -> None:
    pseudonymizer = Pseudonymizer()
    detection = make_detection(PIIType.FULL_NAME, "John Smith")

    first = pseudonymizer.pseudonymize(detection)
    second = pseudonymizer.pseudonymize(detection)

    assert first.value == second.value
    assert pseudonymizer.mapping_size == 1


def test_generation_is_order_independent() -> None:
    name = make_detection(PIIType.FULL_NAME, "John Smith")
    email = make_detection(PIIType.EMAIL_ADDRESS, "john@example.org")

    first = Pseudonymizer(seed="fixed")
    first_name = first.pseudonymize(name).value
    first_email = first.pseudonymize(email).value

    second = Pseudonymizer(seed="fixed")
    second_email = second.pseudonymize(email).value
    second_name = second.pseudonymize(name).value

    assert first_name == second_name
    assert first_email == second_email


def test_credit_card_replacement_passes_luhn_validation() -> None:
    detection = make_detection(PIIType.CREDIT_CARD, "4111 1111 1111 1111")
    value = Pseudonymizer().pseudonymize(detection).value

    assert is_valid_credit_card(value)


def test_indian_identifiers_remain_structurally_valid() -> None:
    pseudonymizer = Pseudonymizer()

    pan = pseudonymizer.pseudonymize(
        make_detection(PIIType.IN_PAN, "ABCPK1234F")
    ).value
    aadhaar = pseudonymizer.pseudonymize(
        make_detection(PIIType.IN_AADHAAR, build_aadhaar())
    ).value
    cin = pseudonymizer.pseudonymize(
        make_detection(PIIType.IN_CIN, "L12345MH2020PLC123456")
    ).value

    assert is_valid_pan(pan)
    assert is_valid_aadhaar(aadhaar)
    assert is_valid_cin(cin)


def test_uppercase_name_preserves_case() -> None:
    detection = make_detection(PIIType.FULL_NAME, "JOHN SMITH")
    value = Pseudonymizer().pseudonymize(detection).value

    assert value.isupper()


def test_mapping_counts_do_not_expose_original_values() -> None:
    pseudonymizer = Pseudonymizer()
    pseudonymizer.pseudonymize(make_detection(PIIType.FULL_NAME, "John Smith"))
    pseudonymizer.pseudonymize(
        make_detection(PIIType.EMAIL_ADDRESS, "john@example.org")
    )

    assert pseudonymizer.mapping_counts() == {
        "EMAIL_ADDRESS": 1,
        "FULL_NAME": 1,
    }