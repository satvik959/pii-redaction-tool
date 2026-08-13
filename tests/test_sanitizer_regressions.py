from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from lxml import etree

from pii_redactor.documents.sanitizer import DocxSanitizer


def test_preserves_modern_and_legacy_text_boxes() -> None:
    document = Document()
    run = document.add_paragraph().add_run()

    drawing = OxmlElement("w:drawing")
    drawing.append(OxmlElement("w:txbxContent"))
    pict = OxmlElement("w:pict")
    pict.append(OxmlElement("w:txbxContent"))
    run._r.append(drawing)
    run._r.append(pict)

    summary = DocxSanitizer().sanitize(document)

    assert summary.images_removed == 0
    assert drawing.getparent() is run._r
    assert pict.getparent() is run._r


def test_removes_only_elements_that_contain_images() -> None:
    document = Document()
    run = document.add_paragraph().add_run()

    text_box = OxmlElement("w:drawing")
    text_box.append(OxmlElement("w:txbxContent"))

    drawing_image = OxmlElement("w:drawing")
    drawing_image.append(OxmlElement("a:blip"))

    legacy_image = OxmlElement("w:pict")
    legacy_image.append(
        etree.Element("{urn:schemas-microsoft-com:vml}imagedata")
    )

    run._r.append(text_box)
    run._r.append(drawing_image)
    run._r.append(legacy_image)

    parts = list(document.part.package.iter_parts())
    removed = DocxSanitizer._remove_image_elements(parts)

    assert removed == 2
    assert text_box.getparent() is run._r
    assert drawing_image.getparent() is None
    assert legacy_image.getparent() is None
    assert len(list(run._r.iter(qn("w:drawing")))) == 1