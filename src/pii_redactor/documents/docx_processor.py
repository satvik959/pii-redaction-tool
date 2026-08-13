import re
from bisect import bisect_right
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from docx import Document
from docx.document import Document as DocumentObject
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from docx.text.run import Run

from pii_redactor.detectors.engine import DetectionEngine
from pii_redactor.documents.sanitizer import DocxSanitizer
from pii_redactor.models import Detection, PIIType, Replacement
from pii_redactor.pseudonymization.generator import Pseudonymizer

MULTILINE_POSTAL_PATTERN = re.compile(r"\b[1-9][0-9]{2}[ -]?[0-9]{3}\b")
MULTILINE_ADDRESS_TERM_PATTERN = re.compile(
    r"\b(?:flat|house|h\.?\s*no|s\.?\s*no|plot|unit|office|shop|floor|"
    r"building|tower|block|wing|road|street|lane|avenue|highway|complex|"
    r"centre|center|park|chambers|farms|village|taluka|district|gat|"
    r"survey|opp|opposite|near|marg|nagar|colony|layout|estate|phase|"
    r"sector|plaza|apartment|apartments|society|premises)\b",
    re.IGNORECASE,
)
MULTILINE_ADDRESS_STOP_PATTERN = re.compile(
    r"\b(?:e-?mail|email|telephone|website|contact\s+person|"
    r"firm\s+registration|peer\s+review|board\s+of\s+directors|"
    r"changes?\s+in|for\s+further\s+details)\b",
    re.IGNORECASE,
)
MULTILINE_LOCATION_TAIL_PATTERN = re.compile(
    r"^[A-Za-z][A-Za-z .'-]{0,70}(?:,\s*)?"
    r"(?:India|United States(?: of America)?|USA|United Kingdom|UK)$",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class MultilineAddressBlock:
    paragraph_indices: tuple[int, ...]
    start_offset: int


@dataclass(frozen=True, slots=True)
class RedactionSummary:
    input_path: str
    output_path: str
    paragraphs_scanned: int
    paragraphs_modified: int
    replacements_made: int
    replacements_by_type: dict[str, int]
    hyperlinks_neutralized: int
    field_links_neutralized: int
    images_removed: int
    image_relationships_removed: int
    metadata_fields_scrubbed: int

    def as_dict(self) -> dict[str, object]:
        return {
            "input_path": self.input_path,
            "output_path": self.output_path,
            "paragraphs_scanned": self.paragraphs_scanned,
            "paragraphs_modified": self.paragraphs_modified,
            "replacements_made": self.replacements_made,
            "replacements_by_type": self.replacements_by_type,
            "hyperlinks_neutralized": self.hyperlinks_neutralized,
            "field_links_neutralized": self.field_links_neutralized,
            "images_removed": self.images_removed,
            "image_relationships_removed": self.image_relationships_removed,
            "metadata_fields_scrubbed": self.metadata_fields_scrubbed,
        }


def paragraph_runs(paragraph: Paragraph) -> list[Run]:
    return [
        run
        for element in paragraph._p.xpath(".//w:r")
        if (run := Run(element, paragraph)).text
    ]


def paragraph_text(paragraph: Paragraph) -> str:
    return "".join(run.text for run in paragraph_runs(paragraph))


def iter_unique_paragraphs(document: DocumentObject) -> Iterator[Paragraph]:
    seen_elements: set[Any] = set()
    stories: list[tuple[Any, Any]] = [(document.element.body, document)]

    for section in document.sections:
        stories.extend(
            [
                (section.header._element, section.header),
                (section.first_page_header._element, section.first_page_header),
                (section.even_page_header._element, section.even_page_header),
                (section.footer._element, section.footer),
                (section.first_page_footer._element, section.first_page_footer),
                (section.even_page_footer._element, section.even_page_footer),
            ]
        )

    for root, parent in stories:
        for element in root.iter(qn("w:p")):
            if element in seen_elements:
                continue

            seen_elements.add(element)
            yield Paragraph(element, parent)


def paragraph_container(paragraph: Paragraph) -> Any:
    element = paragraph._p.getparent()

    while element is not None:
        if element.tag == qn("w:tc"):
            return element
        element = element.getparent()

    return paragraph._parent


def find_multiline_address_blocks(
    paragraphs: list[Paragraph],
    max_lines: int = 7,
) -> dict[int, MultilineAddressBlock]:
    blocks: dict[int, MultilineAddressBlock] = {}
    claimed: set[int] = set()
    texts = [paragraph_text(paragraph).strip() for paragraph in paragraphs]
    containers = [paragraph_container(paragraph) for paragraph in paragraphs]

    for start, first in enumerate(texts):
        if start in claimed or not first:
            continue
        if MULTILINE_ADDRESS_STOP_PATTERN.search(first) is not None:
            continue

        term_match = MULTILINE_ADDRESS_TERM_PATTERN.search(first)
        if term_match is None:
            continue

        nearby_start = max(0, term_match.start() - 50)
        leading_number = re.search(
            r"\d",
            first[nearby_start : term_match.end()],
        )
        start_offset = (
            nearby_start + leading_number.start()
            if leading_number is not None
            else term_match.start()
        )
        first_address_line = first[start_offset:]

        if len(first_address_line) > 180 or len(first_address_line.split()) > 22:
            continue
        if "," not in first_address_line and "/" not in first_address_line:
            continue
        if MULTILINE_POSTAL_PATTERN.search(first_address_line) is not None:
            continue
        if not any(character.isdigit() for character in first_address_line):
            continue

        indices = [start]
        postal_index = None
        limit = min(len(paragraphs), start + max_lines)

        for index in range(start + 1, limit):
            value = texts[index]

            if containers[index] != containers[start]:
                break
            if not value or len(value) > 180 or len(value.split()) > 22:
                break
            if MULTILINE_ADDRESS_STOP_PATTERN.search(value) is not None:
                break

            indices.append(index)

            if MULTILINE_POSTAL_PATTERN.search(value) is not None:
                postal_index = index
                break

        if postal_index is None:
            continue

        tail_index = postal_index + 1
        if (
            tail_index < len(paragraphs)
            and containers[tail_index] == containers[start]
            and MULTILINE_LOCATION_TAIL_PATTERN.fullmatch(texts[tail_index])
            is not None
        ):
            indices.append(tail_index)

        blocks[start] = MultilineAddressBlock(
            paragraph_indices=tuple(indices),
            start_offset=start_offset,
        )
        claimed.update(indices)

    return blocks


def set_paragraph_text(paragraph: Paragraph, value: str) -> None:
    runs = paragraph_runs(paragraph)

    if not runs:
        if value:
            paragraph.add_run(value)
        return

    runs[0].text = value

    for run in runs[1:]:
        run.text = ""


def apply_replacements_to_text(
    text: str,
    replacements: list[Replacement],
) -> str:
    updated = text

    for replacement in sorted(
        replacements,
        key=lambda item: (item.detection.start, item.detection.end),
        reverse=True,
    ):
        detection = replacement.detection

        if detection.end > len(text):
            raise ValueError("replacement span exceeds text length")
        if text[detection.start : detection.end] != detection.text:
            raise ValueError("replacement span does not match text")

        updated = (
            updated[: detection.start]
            + replacement.value
            + updated[detection.end :]
        )

    return updated


def apply_replacements(
    paragraph: Paragraph,
    replacements: list[Replacement],
) -> bool:
    if not replacements:
        return False

    runs = paragraph_runs(paragraph)

    if not runs:
        return False

    original_texts = [run.text for run in runs]
    original_text = "".join(original_texts)
    ordered = sorted(
        replacements,
        key=lambda item: (item.detection.start, item.detection.end),
    )
    previous_end = 0

    for replacement in ordered:
        detection = replacement.detection

        if detection.start < previous_end:
            raise ValueError("replacement spans cannot overlap")
        if detection.end > len(original_text):
            raise ValueError("replacement span exceeds paragraph length")
        if original_text[detection.start : detection.end] != detection.text:
            raise ValueError("replacement span does not match paragraph text")

        previous_end = detection.end

    run_starts: list[int] = []
    position = 0

    for text in original_texts:
        run_starts.append(position)
        position += len(text)

    updated_texts = original_texts.copy()

    for replacement in reversed(ordered):
        detection = replacement.detection
        start_run = bisect_right(run_starts, detection.start) - 1
        end_run = bisect_right(run_starts, detection.end - 1) - 1
        start_offset = detection.start - run_starts[start_run]
        end_offset = detection.end - run_starts[end_run]

        if start_run == end_run:
            current = updated_texts[start_run]
            updated_texts[start_run] = (
                current[:start_offset]
                + replacement.value
                + current[end_offset:]
            )
            continue

        updated_texts[start_run] = (
            updated_texts[start_run][:start_offset] + replacement.value
        )

        for index in range(start_run + 1, end_run):
            updated_texts[index] = ""

        updated_texts[end_run] = updated_texts[end_run][end_offset:]

    for run, updated_text in zip(runs, updated_texts, strict=True):
        if run.text != updated_text:
            run.text = updated_text

    return True


class DocxRedactor:
    def __init__(
        self,
        detection_engine: DetectionEngine | None = None,
        pseudonymizer: Pseudonymizer | None = None,
        sanitizer: DocxSanitizer | None = None,
        remove_images: bool = True,
    ) -> None:
        self.detection_engine = detection_engine or DetectionEngine()
        self.pseudonymizer = pseudonymizer or Pseudonymizer()
        self.sanitizer = sanitizer or DocxSanitizer()
        self.remove_images = remove_images

    def redact_file(
        self,
        input_path: str | Path,
        output_path: str | Path,
    ) -> RedactionSummary:
        source = Path(input_path).expanduser().resolve()
        destination = Path(output_path).expanduser().resolve()

        if not source.is_file():
            raise FileNotFoundError(f"input file does not exist: {source}")
        if source.suffix.casefold() != ".docx":
            raise ValueError("input file must be a DOCX document")
        if destination.suffix.casefold() != ".docx":
            raise ValueError("output file must use the .docx extension")
        if source == destination:
            raise ValueError("output path must differ from input path")

        document = Document(source)
        paragraphs = list(iter_unique_paragraphs(document))
        address_blocks = find_multiline_address_blocks(paragraphs)
        paragraphs_scanned = 0
        paragraphs_modified = 0
        replacements_made = 0
        replacements_by_type: Counter[str] = Counter()
        index = 0

        while index < len(paragraphs):
            block = address_blocks.get(index)

            if block is not None:
                block_indices = block.paragraph_indices
                first_text = paragraph_text(paragraphs[block_indices[0]])
                prefix = first_text[: block.start_offset]
                if re.search(r"[A-Za-z0-9]", prefix) is None:
                    prefix = ""
                prefix_detections = self.detection_engine.detect(prefix)
                prefix_replacements = [
                    self.pseudonymizer.pseudonymize(detection)
                    for detection in prefix_detections
                ]
                redacted_prefix = apply_replacements_to_text(
                    prefix,
                    prefix_replacements,
                )
                block_text = "\n".join(
                    [
                        first_text[block.start_offset :],
                        *(
                            paragraph_text(paragraphs[item])
                            for item in block_indices[1:]
                        ),
                    ]
                )
                detection = Detection(
                    entity_type=PIIType.PHYSICAL_ADDRESS,
                    start=0,
                    end=len(block_text),
                    score=0.99,
                    text=block_text,
                    source="context:multiline_address",
                )
                replacement = self.pseudonymizer.pseudonymize(detection)

                set_paragraph_text(
                    paragraphs[block_indices[0]],
                    redacted_prefix + replacement.value,
                )
                for item in block_indices[1:]:
                    set_paragraph_text(paragraphs[item], "")

                paragraphs_scanned += len(block_indices)
                paragraphs_modified += len(block_indices)
                replacements_made += 1 + len(prefix_replacements)
                replacements_by_type.update([PIIType.PHYSICAL_ADDRESS.value])
                replacements_by_type.update(
                    item.detection.entity_type.value
                    for item in prefix_replacements
                )
                index = block_indices[-1] + 1
                continue

            paragraph = paragraphs[index]
            text = paragraph_text(paragraph)
            index += 1

            if not text.strip():
                continue

            paragraphs_scanned += 1
            detections = self.detection_engine.detect(text)

            if not detections:
                continue

            replacements = [
                self.pseudonymizer.pseudonymize(detection)
                for detection in detections
            ]

            if not apply_replacements(paragraph, replacements):
                continue

            paragraphs_modified += 1
            replacements_made += len(replacements)
            replacements_by_type.update(
                replacement.detection.entity_type.value
                for replacement in replacements
            )

        sanitization = self.sanitizer.sanitize(
            document,
            remove_images=self.remove_images,
        )

        destination.parent.mkdir(parents=True, exist_ok=True)
        document.save(destination)

        return RedactionSummary(
            input_path=str(source),
            output_path=str(destination),
            paragraphs_scanned=paragraphs_scanned,
            paragraphs_modified=paragraphs_modified,
            replacements_made=replacements_made,
            replacements_by_type=dict(sorted(replacements_by_type.items())),
            hyperlinks_neutralized=sanitization.hyperlinks_neutralized,
            field_links_neutralized=sanitization.field_links_neutralized,
            images_removed=sanitization.images_removed,
            image_relationships_removed=(
                sanitization.image_relationships_removed
            ),
            metadata_fields_scrubbed=sanitization.metadata_fields_scrubbed,
        )