from pathlib import Path

from docx import Document

from pii_redactor.detectors.engine import DetectionEngine
from pii_redactor.documents.docx_processor import (
    DocxRedactor,
    apply_replacements,
    find_multiline_address_blocks,
    iter_unique_paragraphs,
    paragraph_text,
)
from pii_redactor.models import Detection, PIIType, Replacement
from pii_redactor.pseudonymization.generator import Pseudonymizer


def test_finds_multiline_address_block() -> None:
    document = Document()
    document.add_paragraph("Registered Office")
    document.add_paragraph(
        "11/3, 11/4 and 11/5, Village Birdewadi"
    )
    document.add_paragraph("Chakan, Taluka-Khed")
    document.add_paragraph("Pune - 410 501")
    document.add_paragraph("Maharashtra, India")
    document.add_paragraph("For further details see the report.")

    blocks = find_multiline_address_blocks(document.paragraphs)
    block = blocks[1]

    assert block.paragraph_indices == (1, 2, 3, 4)
    assert block.start_offset == 0


def test_rejects_non_address_paragraph_sequence() -> None:
    document = Document()
    document.add_paragraph("Unit 2 production capacity increased")
    document.add_paragraph("Pune - 411 001")

    blocks = find_multiline_address_blocks(document.paragraphs)

    assert blocks == {}


def test_finds_multiline_address_after_text_prefix() -> None:
    document = Document()
    first = (
        "Sarthak Malvadkar is our Company Secretary. "
        "His contact details are set forth below: "
        "Gat No. 11/3, 11/4, 11/5, Village Birdewadi"
    )
    document.add_paragraph(first)
    document.add_paragraph("Taluka Khed, District Pune - 410 501")
    document.add_paragraph("Maharashtra, India")

    blocks = find_multiline_address_blocks(document.paragraphs)
    block = blocks[0]

    assert block.paragraph_indices == (0, 1, 2)
    assert block.start_offset == first.index("Gat No.")


class KeywordDetector:
    name = "keywords"

    def __init__(self, values: dict[str, PIIType]) -> None:
        self.values = values

    def detect(self, text: str) -> list[Detection]:
        detections: list[Detection] = []

        for value, entity_type in self.values.items():
            start = 0

            while (index := text.find(value, start)) != -1:
                end = index + len(value)
                detections.append(
                    Detection(
                        entity_type=entity_type,
                        start=index,
                        end=end,
                        score=0.99,
                        text=value,
                        source=self.name,
                    )
                )
                start = end

        return detections


def test_replaces_text_spanning_multiple_runs() -> None:
    document = Document()
    paragraph = document.add_paragraph()
    first = paragraph.add_run("Contact: John ")
    first.bold = True
    paragraph.add_run("Smith today")

    start = paragraph_text(paragraph).index("John Smith")
    detection = Detection(
        entity_type=PIIType.FULL_NAME,
        start=start,
        end=start + len("John Smith"),
        score=0.99,
        text="John Smith",
        source="test",
    )

    changed = apply_replacements(
        paragraph,
        [Replacement(detection=detection, value="Arjun Mehta")],
    )

    assert changed
    assert paragraph_text(paragraph) == "Contact: Arjun Mehta today"
    assert paragraph.runs[0].bold


def test_applies_multiple_non_overlapping_replacements() -> None:
    document = Document()
    paragraph = document.add_paragraph(
        "John Smith: john@example.com"
    )
    text = paragraph_text(paragraph)

    name_start = text.index("John Smith")
    email_start = text.index("john@example.com")

    replacements = [
        Replacement(
            detection=Detection(
                entity_type=PIIType.FULL_NAME,
                start=name_start,
                end=name_start + len("John Smith"),
                score=0.99,
                text="John Smith",
                source="test",
            ),
            value="Arjun Mehta",
        ),
        Replacement(
            detection=Detection(
                entity_type=PIIType.EMAIL_ADDRESS,
                start=email_start,
                end=email_start + len("john@example.com"),
                score=0.99,
                text="john@example.com",
                source="test",
            ),
            value="arjun.mehta@example.com",
        ),
    ]

    apply_replacements(paragraph, replacements)

    assert paragraph_text(paragraph) == (
        "Arjun Mehta: arjun.mehta@example.com"
    )


def test_traverses_body_tables_headers_and_footers() -> None:
    document = Document()
    document.add_paragraph("Body Value")
    table = document.add_table(rows=1, cols=1)
    table.cell(0, 0).text = "Table Value"
    document.sections[0].header.paragraphs[0].text = "Header Value"
    document.sections[0].footer.paragraphs[0].text = "Footer Value"

    values = {
        paragraph_text(paragraph)
        for paragraph in iter_unique_paragraphs(document)
    }

    assert {
        "Body Value",
        "Table Value",
        "Header Value",
        "Footer Value",
    } <= values


def test_traverses_large_number_of_paragraphs() -> None:
    document = Document()
    expected = {f"Paragraph {index}" for index in range(500)}

    for value in expected:
        document.add_paragraph(value)

    actual = {
        paragraph_text(paragraph)
        for paragraph in iter_unique_paragraphs(document)
        if paragraph_text(paragraph)
    }

    assert expected <= actual


def test_redacts_complete_docx(tmp_path: Path) -> None:
    source = tmp_path / "input.docx"
    destination = tmp_path / "output.docx"

    document = Document()
    paragraph = document.add_paragraph()
    paragraph.add_run("John ")
    paragraph.add_run("Smith")

    table = document.add_table(rows=1, cols=1)
    table.cell(0, 0).text = "john.smith@example.com"

    document.sections[0].header.paragraphs[0].text = (
        "Example Technologies Limited"
    )
    document.save(source)

    detector = KeywordDetector(
        {
            "John Smith": PIIType.FULL_NAME,
            "john.smith@example.com": PIIType.EMAIL_ADDRESS,
            "Example Technologies Limited": PIIType.COMPANY_NAME,
        }
    )

    redactor = DocxRedactor(
        detection_engine=DetectionEngine(detectors=[detector]),
        pseudonymizer=Pseudonymizer(seed="test-seed"),
    )
    summary = redactor.redact_file(source, destination)

    redacted_document = Document(destination)
    redacted_text = "\n".join(
        paragraph_text(paragraph)
        for paragraph in iter_unique_paragraphs(redacted_document)
    )

    assert destination.is_file()
    assert "John Smith" not in redacted_text
    assert "john.smith@example.com" not in redacted_text
    assert "Example Technologies Limited" not in redacted_text
    assert summary.paragraphs_modified == 3
    assert summary.replacements_made == 3
    assert summary.replacements_by_type == {
        "COMPANY_NAME": 1,
        "EMAIL_ADDRESS": 1,
        "FULL_NAME": 1,
    }


def test_refuses_to_overwrite_input(tmp_path: Path) -> None:
    source = tmp_path / "input.docx"
    Document().save(source)

    redactor = DocxRedactor(
        detection_engine=DetectionEngine(detectors=[])
    )

    try:
        redactor.redact_file(source, source)
    except ValueError as error:
        assert "must differ" in str(error)
    else:
        raise AssertionError("expected input overwrite protection")