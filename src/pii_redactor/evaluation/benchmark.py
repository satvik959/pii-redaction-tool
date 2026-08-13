import argparse
import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from pii_redactor.detectors.engine import DetectionEngine
from pii_redactor.detectors.validators import calculate_verhoeff_digit
from pii_redactor.models import PIIType


@dataclass(frozen=True, slots=True)
class Annotation:
    entity_type: PIIType
    start: int
    end: int
    text: str


@dataclass(frozen=True, slots=True)
class BenchmarkCase:
    case_id: str
    text: str
    annotations: tuple[Annotation, ...]


@dataclass(frozen=True, slots=True)
class Metrics:
    true_positives: int
    false_positives: int
    false_negatives: int
    precision: float
    recall: float
    accuracy: float
    f1_score: float


@dataclass(frozen=True, slots=True)
class ErrorRecord:
    case_id: str
    entity_type: str
    text: str
    start: int
    end: int


def locate(
    text: str,
    entity_type: PIIType,
    value: str,
    occurrence: int = 0,
) -> Annotation:
    start = -1
    search_from = 0

    for _ in range(occurrence + 1):
        start = text.find(value, search_from)

        if start == -1:
            raise ValueError(
                f"could not locate {value!r} in benchmark text"
            )

        search_from = start + len(value)

    return Annotation(
        entity_type=entity_type,
        start=start,
        end=start + len(value),
        text=value,
    )


def make_case(
    case_id: str,
    text: str,
    labels: list[tuple[PIIType, str]],
) -> BenchmarkCase:
    occurrences: Counter[tuple[PIIType, str]] = Counter()
    annotations: list[Annotation] = []

    for entity_type, value in labels:
        key = (entity_type, value)
        occurrence = occurrences[key]
        annotations.append(
            locate(
                text,
                entity_type,
                value,
                occurrence,
            )
        )
        occurrences[key] += 1

    return BenchmarkCase(
        case_id=case_id,
        text=text,
        annotations=tuple(annotations),
    )


def build_aadhaar() -> str:
    prefix = "23456789012"
    number = prefix + calculate_verhoeff_digit(prefix)

    return f"{number[:4]} {number[4:8]} {number[8:]}"


def build_benchmark() -> list[BenchmarkCase]:
    aadhaar = build_aadhaar()

    cases = [
        make_case(
            "identity_and_contact",
            (
                "Applicant John Smith can be reached at "
                "john.smith@example.com or +91 98765 43210."
            ),
            [
                (PIIType.FULL_NAME, "John Smith"),
                (PIIType.EMAIL_ADDRESS, "john.smith@example.com"),
                (PIIType.PHONE_NUMBER, "+91 98765 43210"),
            ],
        ),
        make_case(
            "person_and_company",
            (
                "Priya Sharma is a director of "
                "Example Technologies Limited."
            ),
            [
                (PIIType.FULL_NAME, "Priya Sharma"),
                (
                    PIIType.COMPANY_NAME,
                    "Example Technologies Limited",
                ),
            ],
        ),
        make_case(
            "corporate_address",
            (
                "The Corporate Office is located at "
                "201, Tower 2, Montreal Business Centre, Baner, "
                "Pune - 411 045, Maharashtra, India."
            ),
            [
                (
                    PIIType.PHYSICAL_ADDRESS,
                    (
                        "201, Tower 2, Montreal Business Centre, "
                        "Baner, Pune - 411 045, Maharashtra, India"
                    ),
                ),
            ],
        ),
        make_case(
            "registered_address",
            (
                "The Registered Office is at "
                "11/3, 11/4 and 11/5, Village Birdewadi, "
                "Chakan Taluka-Khed, Pune - 410 501, "
                "Maharashtra, India."
            ),
            [
                (
                    PIIType.PHYSICAL_ADDRESS,
                    (
                        "11/3, 11/4 and 11/5, Village Birdewadi, "
                        "Chakan Taluka-Khed, Pune - 410 501, "
                        "Maharashtra, India"
                    ),
                ),
            ],
        ),
        make_case(
            "us_identifiers",
            (
                "The employee's SSN is 123-45-6789 and the "
                "payment card number is 4111 1111 1111 1111."
            ),
            [
                (PIIType.US_SSN, "123-45-6789"),
                (PIIType.CREDIT_CARD, "4111 1111 1111 1111"),
            ],
        ),
        make_case(
            "birth_date_and_ip",
            (
                "The applicant's date of birth is January 2, 1990 "
                "and the login IP address is 192.0.2.10."
            ),
            [
                (PIIType.DATE_OF_BIRTH, "January 2, 1990"),
                (PIIType.IP_ADDRESS, "192.0.2.10"),
            ],
        ),
        make_case(
            "numeric_birth_date",
            (
                "Candidate Neha Reddy provided a date of birth "
                "of 14/08/1995."
            ),
            [
                (PIIType.FULL_NAME, "Neha Reddy"),
                (PIIType.DATE_OF_BIRTH, "14/08/1995"),
            ],
        ),
        make_case(
            "website_and_email",
            (
                "For assistance, visit "
                "https://example.com/profile or email "
                "support@example.com."
            ),
            [
                (PIIType.URL, "https://example.com/profile"),
                (PIIType.EMAIL_ADDRESS, "support@example.com"),
            ],
        ),
        make_case(
            "indian_identifiers",
            (
                f"PAN: ABCPK1234F. Aadhaar: {aadhaar}. "
                "CIN: L12345MH2020PLC123456."
            ),
            [
                (PIIType.IN_PAN, "ABCPK1234F"),
                (PIIType.IN_AADHAAR, aadhaar),
                (PIIType.IN_CIN, "L12345MH2020PLC123456"),
            ],
        ),
        make_case(
            "multiple_people",
            (
                "Rahul Mehta met Ananya Rao before contacting "
                "rahul.mehta@example.org."
            ),
            [
                (PIIType.FULL_NAME, "Rahul Mehta"),
                (PIIType.FULL_NAME, "Ananya Rao"),
                (
                    PIIType.EMAIL_ADDRESS,
                    "rahul.mehta@example.org",
                ),
            ],
        ),
        make_case(
            "multiple_contacts",
            (
                "Contact Kavya Iyer at +91 91234 56789 or "
                "kavya.iyer@example.in."
            ),
            [
                (PIIType.FULL_NAME, "Kavya Iyer"),
                (PIIType.PHONE_NUMBER, "+91 91234 56789"),
                (
                    PIIType.EMAIL_ADDRESS,
                    "kavya.iyer@example.in",
                ),
            ],
        ),
        make_case(
            "negative_order_number",
            "Order 123456 was processed successfully.",
            [],
        ),
        make_case(
            "negative_report_date",
            "The report was dated December 10, 2025.",
            [],
        ),
        make_case(
            "negative_financial_value",
            "Revenue increased from INR 4111 million this year.",
            [],
        ),
        make_case(
            "negative_public_terms",
            (
                "The Ticket Committee reviewed the Order "
                "Management process."
            ),
            [],
        ),
        make_case(
            "negative_ip_like_version",
            "The application was upgraded to version 3.8.15.",
            [],
        ),
    ]

    return cases


def calculate_metrics(
    true_positives: int,
    false_positives: int,
    false_negatives: int,
) -> Metrics:
    precision_denominator = true_positives + false_positives
    recall_denominator = true_positives + false_negatives
    accuracy_denominator = (
        true_positives + false_positives + false_negatives
    )

    precision = (
        true_positives / precision_denominator
        if precision_denominator
        else 0.0
    )
    recall = (
        true_positives / recall_denominator
        if recall_denominator
        else 0.0
    )
    accuracy = (
        true_positives / accuracy_denominator
        if accuracy_denominator
        else 0.0
    )
    f1_score = (
        2 * precision * recall / (precision + recall)
        if precision + recall
        else 0.0
    )

    return Metrics(
        true_positives=true_positives,
        false_positives=false_positives,
        false_negatives=false_negatives,
        precision=precision,
        recall=recall,
        accuracy=accuracy,
        f1_score=f1_score,
    )


def annotation_key(
    entity_type: PIIType,
    start: int,
    end: int,
) -> tuple[PIIType, int, int]:
    return entity_type, start, end


def evaluate(
    engine: DetectionEngine,
    cases: list[BenchmarkCase],
) -> tuple[
    Metrics,
    dict[PIIType, Metrics],
    list[ErrorRecord],
    list[ErrorRecord],
]:
    totals = Counter[str]()
    per_type: dict[PIIType, Counter[str]] = {}
    false_positives: list[ErrorRecord] = []
    false_negatives: list[ErrorRecord] = []

    for case in cases:
        detections = engine.detect(case.text)

        expected = {
            annotation_key(
                annotation.entity_type,
                annotation.start,
                annotation.end,
            ): annotation
            for annotation in case.annotations
        }
        predicted = {
            annotation_key(
                detection.entity_type,
                detection.start,
                detection.end,
            ): detection
            for detection in detections
        }

        true_positive_keys = expected.keys() & predicted.keys()
        false_positive_keys = predicted.keys() - expected.keys()
        false_negative_keys = expected.keys() - predicted.keys()

        totals["tp"] += len(true_positive_keys)
        totals["fp"] += len(false_positive_keys)
        totals["fn"] += len(false_negative_keys)

        entity_types = {
            key[0]
            for key in expected.keys() | predicted.keys()
        }

        for entity_type in entity_types:
            counts = per_type.setdefault(entity_type, Counter())
            counts["tp"] += sum(
                key[0] is entity_type
                for key in true_positive_keys
            )
            counts["fp"] += sum(
                key[0] is entity_type
                for key in false_positive_keys
            )
            counts["fn"] += sum(
                key[0] is entity_type
                for key in false_negative_keys
            )

        for key in sorted(
            false_positive_keys,
            key=lambda item: (item[1], item[2], item[0].value),
        ):
            detection = predicted[key]
            false_positives.append(
                ErrorRecord(
                    case_id=case.case_id,
                    entity_type=detection.entity_type.value,
                    text=detection.text,
                    start=detection.start,
                    end=detection.end,
                )
            )

        for key in sorted(
            false_negative_keys,
            key=lambda item: (item[1], item[2], item[0].value),
        ):
            annotation = expected[key]
            false_negatives.append(
                ErrorRecord(
                    case_id=case.case_id,
                    entity_type=annotation.entity_type.value,
                    text=annotation.text,
                    start=annotation.start,
                    end=annotation.end,
                )
            )

    overall = calculate_metrics(
        totals["tp"],
        totals["fp"],
        totals["fn"],
    )
    type_metrics = {
        entity_type: calculate_metrics(
            counts["tp"],
            counts["fp"],
            counts["fn"],
        )
        for entity_type, counts in per_type.items()
    }

    return (
        overall,
        type_metrics,
        false_positives,
        false_negatives,
    )


def percentage(value: float) -> str:
    return f"{value * 100:.2f}%"


def escape_table_text(value: str) -> str:
    return (
        value.replace("|", "\\|")
        .replace("\n", " ")
        .replace("\r", " ")
    )


def load_run_summary(path: Path) -> dict[str, object] | None:
    if not path.is_file():
        return None

    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def error_table(
    title: str,
    records: list[ErrorRecord],
) -> list[str]:
    lines = [f"## {title}", ""]

    if not records:
        lines.extend(["None.", ""])
        return lines

    lines.extend(
        [
            "| Case | PII type | Text | Span |",
            "|---|---|---|---:|",
        ]
    )

    for record in records:
        lines.append(
            "| "
            f"{escape_table_text(record.case_id)} | "
            f"{escape_table_text(record.entity_type)} | "
            f"`{escape_table_text(record.text)}` | "
            f"{record.start}:{record.end} |"
        )

    lines.append("")
    return lines


def generate_report(
    report_path: Path,
    cases: list[BenchmarkCase],
    overall: Metrics,
    per_type: dict[PIIType, Metrics],
    false_positives: list[ErrorRecord],
    false_negatives: list[ErrorRecord],
    run_summary: dict[str, object] | None,
) -> None:
    expected_entities = sum(
        len(case.annotations)
        for case in cases
    )
    negative_cases = sum(
        not case.annotations
        for case in cases
    )

    lines = [
        "# PII Redaction Tool Evaluation Report",
        "",
        "## Evaluation Method",
        "",
        (
            "The detector was evaluated on a manually annotated "
            "benchmark containing representative structured, "
            "unstructured, Indian, and US PII examples together "
            "with negative controls."
        ),
        "",
        (
            f"The benchmark contains {len(cases)} text samples, "
            f"{expected_entities} annotated PII entities, and "
            f"{negative_cases} samples containing no expected PII."
        ),
        "",
        (
            "A prediction is counted as a true positive only when "
            "its PII type, start offset, and end offset exactly "
            "match the manual annotation."
        ),
        "",
        "- True positive: exact entity type and span match",
        "- False positive: predicted entity without an exact annotation",
        "- False negative: annotation without an exact prediction",
        "",
        "The reported entity-level formulas are:",
        "",
        "- Precision = TP / (TP + FP)",
        "- Recall = TP / (TP + FN)",
        "- Accuracy = TP / (TP + FP + FN)",
        "- F1 score = 2 × Precision × Recall / (Precision + Recall)",
        "",
        (
            "Entity-level accuracy is reported as an exact-match "
            "Jaccard score because true negatives are not naturally "
            "defined for arbitrary text spans."
        ),
        "",
        "## Overall Results",
        "",
        "| Metric | Result |",
        "|---|---:|",
        f"| True positives | {overall.true_positives} |",
        f"| False positives | {overall.false_positives} |",
        f"| False negatives | {overall.false_negatives} |",
        f"| Precision | {percentage(overall.precision)} |",
        f"| Recall | {percentage(overall.recall)} |",
        f"| Accuracy | {percentage(overall.accuracy)} |",
        f"| F1 score | {percentage(overall.f1_score)} |",
        "",
        "## Results by PII Type",
        "",
        (
            "| PII type | TP | FP | FN | Precision | Recall | "
            "Accuracy | F1 |"
        ),
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]

    for entity_type in sorted(
        per_type,
        key=lambda item: item.value,
    ):
        metrics = per_type[entity_type]
        lines.append(
            f"| {entity_type.value} "
            f"| {metrics.true_positives} "
            f"| {metrics.false_positives} "
            f"| {metrics.false_negatives} "
            f"| {percentage(metrics.precision)} "
            f"| {percentage(metrics.recall)} "
            f"| {percentage(metrics.accuracy)} "
            f"| {percentage(metrics.f1_score)} |"
        )

    lines.extend(
        [
            "",
            "## Final Prospectus Run",
            "",
        ]
    )

    if run_summary is None:
        lines.extend(
            [
                (
                    "The final run summary was not available when "
                    "this report was generated."
                ),
                "",
            ]
        )
    else:
        replacements = run_summary.get(
            "replacements_by_type",
            {},
        )

        lines.extend(
            [
                (
                    f"- Paragraphs scanned: "
                    f"{run_summary.get('paragraphs_scanned', 0)}"
                ),
                (
                    f"- Paragraphs modified: "
                    f"{run_summary.get('paragraphs_modified', 0)}"
                ),
                (
                    f"- Replacements made: "
                    f"{run_summary.get('replacements_made', 0)}"
                ),
                (
                    f"- Images removed: "
                    f"{run_summary.get('images_removed', 0)}"
                ),
                (
                    f"- Field links neutralized: "
                    f"{run_summary.get('field_links_neutralized', 0)}"
                ),
                (
                    f"- Metadata fields scrubbed: "
                    f"{run_summary.get('metadata_fields_scrubbed', 0)}"
                ),
                "",
                "| PII type | Replacements |",
                "|---|---:|",
            ]
        )

        if isinstance(replacements, dict):
            for entity_type, count in sorted(replacements.items()):
                lines.append(f"| {entity_type} | {count} |")

        lines.append("")

    lines.extend(error_table("False Positives", false_positives))
    lines.extend(error_table("False Negatives", false_negatives))

    lines.extend(
        [
            "## Interpretation and Limitations",
            "",
            (
                "The benchmark measures text detection using strict "
                "exact-span matching. Partial overlaps are treated as "
                "errors even when the prediction contains most of the "
                "correct entity."
            ),
            "",
            (
                "The benchmark is curated and intentionally small, so "
                "its results should not be interpreted as performance "
                "on every document format or domain."
            ),
            "",
            (
                "spaCy NER remains context-dependent and may miss "
                "uncommon names or classify public organization names "
                "as sensitive. Regex rules provide stronger precision "
                "for structured identifiers but may miss malformed or "
                "unusual formats."
            ),
            "",
            (
                "Images are removed rather than evaluated through OCR. "
                "The supplied prospectus was additionally checked by "
                "rendering all pages and manually reviewing relevant "
                "pages and previously identified address cases."
            ),
            "",
            "## Reproduction",
            "",
            "```bash",
            "python -m pii_redactor.evaluation.benchmark",
            "python -m ruff check src tests",
            "python -m pytest",
            "```",
            "",
        ]
    )

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        "\n".join(lines),
        encoding="utf-8",
    )


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Evaluate the PII detector and generate a report."
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=Path("reports/evaluation_report.md"),
    )
    parser.add_argument(
        "--run-summary",
        type=Path,
        default=Path("submission/run_summary.json"),
    )

    return parser.parse_args()


def main() -> None:
    arguments = parse_arguments()
    cases = build_benchmark()

    print("Loading PII detection models...")
    engine = DetectionEngine()

    print("Running annotated benchmark...")
    (
        overall,
        per_type,
        false_positives,
        false_negatives,
    ) = evaluate(engine, cases)

    run_summary = load_run_summary(arguments.run_summary)

    generate_report(
        report_path=arguments.report,
        cases=cases,
        overall=overall,
        per_type=per_type,
        false_positives=false_positives,
        false_negatives=false_negatives,
        run_summary=run_summary,
    )

    result = {
        "accuracy": round(overall.accuracy, 4),
        "f1_score": round(overall.f1_score, 4),
        "false_negatives": overall.false_negatives,
        "false_positives": overall.false_positives,
        "precision": round(overall.precision, 4),
        "recall": round(overall.recall, 4),
        "report": str(arguments.report),
        "true_positives": overall.true_positives,
    }

    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()