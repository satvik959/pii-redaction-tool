import re
from dataclasses import dataclass
from typing import Any

from docx.document import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml.ns import qn

EXTERNAL_FIELD_PATTERN = re.compile(
    r"\bHYPERLINK\b.*?(?:https?://|mailto:|tel:|www\.)",
    re.IGNORECASE,
)

DRAWING_TAG = qn("w:drawing")
PICT_TAG = qn("w:pict")
BLIP_TAG = "{http://schemas.openxmlformats.org/drawingml/2006/main}blip"
VML_IMAGE_DATA_TAG = "{urn:schemas-microsoft-com:vml}imagedata"


@dataclass(frozen=True, slots=True)
class SanitizationSummary:
    hyperlinks_neutralized: int
    field_links_neutralized: int
    images_removed: int
    image_relationships_removed: int
    metadata_fields_scrubbed: int


class DocxSanitizer:
    def sanitize(
        self,
        document: Document,
        remove_images: bool = True,
    ) -> SanitizationSummary:
        parts = list(document.part.package.iter_parts())
        hyperlinks_neutralized = self._neutralize_hyperlinks(parts)
        field_links_neutralized = self._neutralize_field_links(parts)

        images_removed = 0
        image_relationships_removed = 0

        if remove_images:
            images_removed = self._remove_image_elements(parts)
            image_relationships_removed = self._remove_image_relationships(parts)

        metadata_fields_scrubbed = self._scrub_metadata(document)

        return SanitizationSummary(
            hyperlinks_neutralized=hyperlinks_neutralized,
            field_links_neutralized=field_links_neutralized,
            images_removed=images_removed,
            image_relationships_removed=image_relationships_removed,
            metadata_fields_scrubbed=metadata_fields_scrubbed,
        )

    @staticmethod
    def _neutralize_hyperlinks(parts: list[Any]) -> int:
        changed = 0

        for part in parts:
            for relationship in part.rels.values():
                if (
                    relationship.reltype != RT.HYPERLINK
                    or not relationship.is_external
                ):
                    continue

                target = relationship.target_ref
                replacement = DocxSanitizer._replacement_target(target)

                if target == replacement:
                    continue

                relationship._target = replacement
                changed += 1

        return changed

    @staticmethod
    def _neutralize_field_links(parts: list[Any]) -> int:
        changed = 0

        for part in parts:
            root = getattr(part, "_element", None)
            if root is None:
                continue

            for element in root.iter(qn("w:instrText")):
                value = element.text or ""
                if EXTERNAL_FIELD_PATTERN.search(value) is None:
                    continue

                element.text = ' HYPERLINK "https://example.com" '
                changed += 1

            for element in root.iter(qn("w:fldSimple")):
                attribute = qn("w:instr")
                value = element.get(attribute, "")

                if EXTERNAL_FIELD_PATTERN.search(value) is None:
                    continue

                element.set(attribute, 'HYPERLINK "https://example.com"')
                changed += 1

        return changed

    @staticmethod
    def _remove_image_elements(parts: list[Any]) -> int:
        removed = 0

        for part in parts:
            root = getattr(part, "_element", None)
            if root is None:
                continue

            for drawing in list(root.iter(DRAWING_TAG)):
                if not any(True for _ in drawing.iter(BLIP_TAG)):
                    continue

                parent = drawing.getparent()
                if parent is None:
                    continue

                parent.remove(drawing)
                removed += 1

            for pict in list(root.iter(PICT_TAG)):
                if not any(True for _ in pict.iter(VML_IMAGE_DATA_TAG)):
                    continue

                parent = pict.getparent()
                if parent is None:
                    continue

                parent.remove(pict)
                removed += 1

        return removed

    @staticmethod
    def _remove_image_relationships(parts: list[Any]) -> int:
        removed = 0

        for part in parts:
            relationship_ids = [
                relationship_id
                for relationship_id, relationship in part.rels.items()
                if relationship.reltype == RT.IMAGE
            ]

            for relationship_id in relationship_ids:
                del part.rels[relationship_id]
                removed += 1

        return removed

    @staticmethod
    def _scrub_metadata(document: Document) -> int:
        properties = document.core_properties
        replacements = {
            "author": "PII Redaction Tool",
            "last_modified_by": "PII Redaction Tool",
            "title": "Redacted Prospectus",
            "subject": "PII-redacted document",
            "keywords": "",
            "category": "",
            "comments": "",
            "content_status": "Redacted",
        }

        changed = 0

        for name, value in replacements.items():
            if getattr(properties, name) == value:
                continue

            setattr(properties, name, value)
            changed += 1

        return changed

    @staticmethod
    def _replacement_target(target: str) -> str:
        lowered = target.casefold()

        if lowered.startswith("mailto:"):
            return "mailto:redacted@example.com"
        if lowered.startswith("tel:"):
            return "tel:+10000000000"
        return "https://example.com"