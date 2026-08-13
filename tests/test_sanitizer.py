import base64
from pathlib import Path
from zipfile import ZipFile

from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT

from pii_redactor.documents.sanitizer import DocxSanitizer

PNG_DATA = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQ"
    "VR42mP8/x8AAusB9Wl6nYQAAAAASUVORK5CYII="
)


def test_neutralizes_external_hyperlinks() -> None:
    document = Document()
    document.part.relate_to(
        "mailto:private@example.com",
        RT.HYPERLINK,
        is_external=True,
    )

    summary = DocxSanitizer().sanitize(document, remove_images=False)
    hyperlink_targets = {
        relationship.target_ref
        for relationship in document.part.rels.values()
        if relationship.reltype == RT.HYPERLINK
    }

    assert hyperlink_targets == {"mailto:redacted@example.com"}
    assert summary.hyperlinks_neutralized == 1


def test_removes_images_from_saved_package(tmp_path: Path) -> None:
    image_path = tmp_path / "pixel.png"
    output_path = tmp_path / "sanitized.docx"
    image_path.write_bytes(PNG_DATA)

    document = Document()
    document.add_picture(str(image_path))

    summary = DocxSanitizer().sanitize(document)
    document.save(output_path)

    with ZipFile(output_path) as archive:
        media_files = [
            name for name in archive.namelist() if name.startswith("word/media/")
        ]

    assert media_files == []
    assert summary.images_removed == 1
    assert summary.image_relationships_removed == 1


def test_scrubs_document_metadata() -> None:
    document = Document()
    document.core_properties.author = "Private Author"
    document.core_properties.last_modified_by = "Private Editor"

    summary = DocxSanitizer().sanitize(document, remove_images=False)

    assert document.core_properties.author == "PII Redaction Tool"
    assert document.core_properties.last_modified_by == "PII Redaction Tool"
    assert summary.metadata_fields_scrubbed >= 2