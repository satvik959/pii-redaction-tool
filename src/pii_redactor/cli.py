import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from pii_redactor.detectors.engine import DetectionEngine
from pii_redactor.detectors.ner_detector import NERDetector
from pii_redactor.detectors.structured_detector import StructuredDetector
from pii_redactor.documents.docx_processor import DocxRedactor
from pii_redactor.pseudonymization.generator import Pseudonymizer


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pii-redact",
        description="Detect and pseudonymize PII in DOCX documents.",
    )
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--seed",
        default="pii-redaction-tool-2026",
    )
    parser.add_argument(
        "--region",
        default="IN",
    )
    parser.add_argument(
        "--ner-threshold",
        type=float,
        default=0.55,
    )
    parser.add_argument(
        "--keep-images",
        action="store_true",
    )
    parser.add_argument(
        "--summary",
        type=Path,
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    arguments = parser.parse_args(argv)

    if not 0.0 <= arguments.ner_threshold <= 1.0:
        parser.error("--ner-threshold must be between 0 and 1")

    print("Loading PII detection models...")

    engine = DetectionEngine(
        detectors=[
            StructuredDetector(default_region=arguments.region),
            NERDetector(score_threshold=arguments.ner_threshold),
        ]
    )
    redactor = DocxRedactor(
        detection_engine=engine,
        pseudonymizer=Pseudonymizer(seed=arguments.seed),
        remove_images=not arguments.keep_images,
    )

    print("Processing document...")

    try:
        result = redactor.redact_file(arguments.input, arguments.output)
    except (FileNotFoundError, ValueError, OSError) as error:
        parser.error(str(error))

    payload = result.as_dict()
    rendered = json.dumps(payload, indent=2, sort_keys=True)
    print(rendered)

    if arguments.summary is not None:
        arguments.summary.parent.mkdir(parents=True, exist_ok=True)
        arguments.summary.write_text(
            rendered + "\n",
            encoding="utf-8",
        )

    print(f"Redacted document created at: {arguments.output}")
    return 0