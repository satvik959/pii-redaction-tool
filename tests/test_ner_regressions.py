from pii_redactor.detectors.ner_detector import NERDetector
from pii_redactor.models import PIIType


def detector_state() -> NERDetector:
    detector = object.__new__(NERDetector)
    detector.known_company_aliases = set()
    detector.known_person_surnames = set()
    return detector


def test_rejects_non_company_organizations() -> None:
    values = (
        "Profit After Tax",
        "Individual Promoters",
        "capital reserve",
        "BID/OFFER CLOSES ON",
        "Pension Fund Regulatory and Development Authority",
        "Central Electricity Authority",
        "Chakan Unit",
        "Red Herring Prospectus",
        "Offer Price",
        "Price Band",
        "Sarthak Malvadkar Company",
        "ASBA Forms",
        "CARE Report",
        "Designated Stock Exchange",
        "Long Term Bank Facilities",
        "Private Limited",
        "Sponsor Banks",
        "UPI Circulars",
        "Life Insurance Companies",
        "Development Finance Institution",
        "United States Securities Act",
        "Public Offer Account Bank",
        "Refund Bank",
        "Corporation Finance Department",
        "State Insurance",
    )

    assert all(not NERDetector._is_company_name(value) for value in values)


def test_accepts_commercial_company_names() -> None:
    values = (
        "KSH International Limited",
        "HDFC Bank Limited",
        "Waterloo Industrial Park VI Private Limited",
        "ICICI Securities Limited",
        "Tata Motors",
        "KSH International",
        "CARE Analytics",
    )

    assert all(NERDetector._is_company_name(value) for value in values)


def test_detects_name_before_company_secretary_role() -> None:
    text = "Sarthak Malvadkar Company Secretary and Compliance Officer"

    detections = NERDetector._detect_context_names(text)

    assert any(
        detection.entity_type is PIIType.FULL_NAME
        and detection.text == "Sarthak Malvadkar"
        for detection in detections
    )


def test_detects_learned_standalone_person_name() -> None:
    detector = detector_state()
    detector._remember_person("Kushal Subbayya Hegde")
    detections = detector._detect_standalone_name("Rohit Kushal Hegde*")

    assert len(detections) == 1
    assert detections[0].entity_type is PIIType.FULL_NAME
    assert detections[0].text == "Rohit Kushal Hegde"


def test_detects_unlearned_standalone_person_name() -> None:
    detector = detector_state()
    detections = detector._detect_standalone_name("Katyayani Balasubramanian&")

    assert len(detections) == 1
    assert detections[0].text == "Katyayani Balasubramanian"


def test_detects_known_surname_in_name_list_sentence() -> None:
    detector = detector_state()
    detector._remember_person("Kushal Subbayya Hegde")
    text = "Kushal Subbayya Hegde, Pushpa Kushal Hegde and Broad Family Trust"

    detections = detector._detect_known_surname_names(text)

    assert [detection.text for detection in detections] == [
        "Kushal Subbayya Hegde",
        "Pushpa Kushal Hegde",
    ]


def test_does_not_treat_heading_as_person_name() -> None:
    detector = detector_state()
    headings = (
        "Contact Person",
        "Definitions and Abbreviations",
        "Net Proceeds",
        "Power Sector",
        "Red Herring Prospectus",
        "Syndicate Members",
        "Telephone and Email",
    )

    assert all(
        detector._detect_standalone_name(heading) == []
        for heading in headings
    )


def test_context_name_stops_before_sentence_word() -> None:
    text = (
        "The chairman and executive director of our Company, being "
        "Kushal Subbayya Hegde. For further details"
    )

    detections = NERDetector._detect_context_names(text)

    assert any(
        detection.text == "Kushal Subbayya Hegde"
        for detection in detections
    )


def test_company_alias_must_be_learned() -> None:
    detector = detector_state()
    assert not detector._is_known_or_formal_company("CARE Report")

    detector._remember_company("CARE Analytics and Advisory Private Limited")

    assert detector._is_known_or_formal_company(
        "CARE Analytics and Advisory"
    )


def test_person_requires_context_or_learned_surname() -> None:
    detector = detector_state()
    text = "Definitions and Abbreviations"

    assert not detector._is_known_or_contextual_person(
        text,
        0,
        len(text),
        text,
    )

    contextual = "Director: Rakhi Girija Shetty"
    start = contextual.index("Rakhi")

    assert detector._is_known_or_contextual_person(
        contextual,
        start,
        len(contextual),
        "Rakhi Girija Shetty",
    )


def test_detects_bank_company_without_limited_suffix() -> None:
    values = (
        "State Bank of India",
        "Export-Import Bank of India",
        "Citibank N.A.",
    )

    for value in values:
        detections = NERDetector._detect_bank_company_names(value)

        assert len(detections) == 1
        assert detections[0].text == value


def test_detects_all_contact_people_in_list() -> None:
    text = "Contact Person: Eric Bacha/ Sachin Gawade/ Pravin Teli"

    detections = NERDetector._detect_listed_names(text)

    assert [detection.text for detection in detections] == [
        "Eric Bacha",
        "Sachin Gawade",
        "Pravin Teli",
    ]


def test_detects_standalone_slash_separated_people() -> None:
    text = "Lokesh Shah/ Soumavo Sarkar"

    detections = NERDetector._detect_listed_names(text)

    assert [detection.text for detection in detections] == [
        "Lokesh Shah",
        "Soumavo Sarkar",
    ]


def test_detects_person_before_kinship_description() -> None:
    text = "Sangeeta Ramprasad Rai, her spouse, her children"

    detections = NERDetector._detect_context_names(text)

    assert len(detections) == 1
    assert detections[0].text == "Sangeeta Ramprasad Rai"


def test_detects_promoter_names_without_trusts() -> None:
    text = (
        "OUR PROMOTERS: KUSHAL SUBBAYYA HEGDE, PUSHPA KUSHAL HEGDE, "
        "RAJESH KUSHAL HEGDE, DHAULAGIRI FAMILY TRUST"
    )

    detections = NERDetector._detect_listed_names(text)

    assert [detection.text for detection in detections] == [
        "KUSHAL SUBBAYYA HEGDE",
        "PUSHPA KUSHAL HEGDE",
        "RAJESH KUSHAL HEGDE",
    ]


def test_detects_offer_seller_names() -> None:
    text = (
        "an offer for sale by Kushal Subbayya Hegde aggregating up to "
        "Rs. 1,528 million"
    )

    detections = NERDetector._detect_listed_names(text)

    assert [detection.text for detection in detections] == [
        "Kushal Subbayya Hegde"
    ]


def test_detects_inline_promoter_list() -> None:
    text = (
        "We are led by our Individual Promoters Kushal Subbayya Hegde, "
        "Pushpa Kushal Hegde and Rajesh Kushal Hegde. For further details"
    )

    detections = NERDetector._detect_listed_names(text)

    assert [detection.text for detection in detections] == [
        "Kushal Subbayya Hegde",
        "Pushpa Kushal Hegde",
        "Rajesh Kushal Hegde",
    ]


def test_detects_person_after_company_role_wording() -> None:
    text = (
        "The chairman and executive director of our Company, being "
        "Kushal Subbayya Hegde."
    )

    detections = NERDetector._detect_context_names(text)

    assert any(detection.text == "Kushal Subbayya Hegde" for detection in detections)


def test_detects_chartered_engineer_name() -> None:
    text = (
        "The independent chartered engineer appointed by our Company, "
        "namely, Lalit Muljibhai Sarvaiya bearing registration number"
    )
    start = text.index("Lalit")
    end = start + len("Lalit Muljibhai Sarvaiya")
    detector = detector_state()

    assert detector._is_known_or_contextual_person(
        text,
        start,
        end,
        "Lalit Muljibhai Sarvaiya",
    )


def test_legal_company_does_not_consume_role_prefix() -> None:
    text = "Limited, and KSH Infra Park IV Private Limited"

    detections = NERDetector._detect_legal_company_names(text)

    assert len(detections) == 1
    assert detections[0].text == "KSH Infra Park IV Private Limited"


def test_legal_company_trims_office_label() -> None:
    text = "Registered Office of our Company KSH International Limited"

    detections = NERDetector._detect_legal_company_names(text)

    assert len(detections) == 1
    assert detections[0].text == "KSH International Limited"


def test_detects_legal_company_inside_sentence() -> None:
    text = (
        "The name changed from Bhandary Metal Extrusion Private Limited "
        "to KSH International Private Limited in 1996."
    )

    detections = NERDetector._detect_legal_company_names(text)

    assert [detection.text for detection in detections] == [
        "Bhandary Metal Extrusion Private Limited",
        "KSH International Private Limited",
    ]


def test_company_suffix_does_not_match_beginning_of_word() -> None:
    false_values = (
        "Details of the Bidders including the Bidder address",
        "Corporate Social Responsibility Committee",
        "Government Incentive schemes",
    )

    assert all(
        NERDetector._detect_legal_company_names(value) == []
        for value in false_values
    )


def test_company_name_does_not_consume_following_word() -> None:
    text = "KSH International Limited CORPORATE IDENTITY NUMBER"

    detections = NERDetector._detect_legal_company_names(text)

    assert len(detections) == 1
    assert detections[0].text == "KSH International Limited"


def test_quoted_company_names_are_bounded() -> None:
    text = (
        "The name changed from “Bhandary Metal Extrusion Private Limited” "
        "to “KSH International Private Limited” in 1996."
    )

    detections = NERDetector._detect_legal_company_names(text)

    assert [detection.text for detection in detections] == [
        "Bhandary Metal Extrusion Private Limited",
        "KSH International Private Limited",
    ]


def test_role_bank_name_is_not_a_company() -> None:
    detections = NERDetector._detect_bank_company_names("Refund Bank")

    assert detections == []


def test_generic_commercial_phrase_is_not_formal_company() -> None:
    detector = detector_state()

    assert not detector._is_known_or_formal_company("Bank Balances")
    assert not detector._is_known_or_formal_company("Transit Insurance")


def test_hyphenated_director_heading_is_not_person() -> None:
    detector = detector_state()

    assert detector._detect_standalone_name(
        "Non-ExecutiveNon-Independent"
    ) == []
    assert detector._detect_standalone_name("Sitting Fees") == []


def test_bare_city_and_postal_code_is_not_complete_address() -> None:
    detections = NERDetector._detect_addresses("Pune - 411 001", [])

    assert detections == []


def test_full_street_address_is_detected() -> None:
    text = "201, Tower 2, Baner, Pune - 411 045"

    detections = NERDetector._detect_addresses(text, [])

    assert len(detections) == 1
    assert detections[0].entity_type is PIIType.PHYSICAL_ADDRESS
    assert detections[0].text == text


def test_legal_filing_sentence_is_not_address() -> None:
    text = (
        "Form 1 and Form 18 for incorporation of the Company dated "
        "July 30, 1979 and intimation of registered office respectively;"
    )

    detections = NERDetector._detect_addresses(text, [])

    assert detections == []


def test_registered_office_cross_reference_is_not_address() -> None:
    text = (
        "For details of change in our registered office, see History and "
        "Certain Corporate Matters on page 243."
    )

    detections = NERDetector._detect_addresses(text, [])

    assert detections == []
def test_detects_person_before_huf() -> None:
    text = (
        "Form 7B for transfer of shares to Karunakar Hegde HUF "
        "from Mugdha Krishnamurthy."
    )

    detections = NERDetector._detect_context_names(text)

    assert [detection.text for detection in detections] == [
        "Karunakar Hegde"
    ]