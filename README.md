# PII Redaction Tool

A Python tool that detects personally identifiable information in DOCX documents and replaces it with deterministic, realistic pseudonyms while preserving the document's structure and formatting.

## Features

The tool detects and pseudonymizes:

- Full names
- Email addresses
- Phone numbers
- Company names
- Physical and mailing addresses
- Social Security Numbers
- Credit card numbers
- Dates of birth
- IP addresses
- URLs
- Indian PAN numbers
- Indian Aadhaar numbers
- Indian Corporate Identity Numbers

It processes regular paragraphs, tables, nested tables, headers, footers, text split across multiple Word runs, and multiline addresses. It also removes embedded images and neutralizes hyperlinks, external relationships, and identifying document metadata.

## Approach

The solution uses a hybrid detection pipeline:

- spaCy's `en_core_web_lg` named-entity recognition model detects names, organizations, and locations.
- Regular expressions detect structured identifiers such as email addresses, phone numbers, SSNs, credit cards, dates, IP addresses, URLs, PAN, Aadhaar, and CIN.
- Context rules and validators reduce false positives using Luhn validation for credit cards, Verhoeff validation for Aadhaar, phone-number validation, date validation, and contextual checks for dates of birth and addresses.
- An overlap resolver removes duplicate or conflicting detections.
- A deterministic pseudonymizer creates consistent fake replacements while preserving the format of structured identifiers.
- The DOCX processor applies replacements across Word runs while retaining the surrounding document structure and formatting.

## Installation

Python 3.11 is recommended.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
python -m spacy download en_core_web_lg
```

## Usage

```bash
python -m pii_redactor \
  "path/to/input.docx" \
  "path/to/redacted_output.docx" \
  --summary "path/to/run_summary.json"
```

Optional arguments:

```text
--seed SEED
--region REGION
--ner-threshold NER_THRESHOLD
--keep-images
--summary SUMMARY_PATH
```

The default behavior removes images because they may contain signatures, photographs, QR codes, or other PII that cannot be reliably pseudonymized through text processing.

## Example

```bash
python -m pii_redactor \
  "data/input/Red Herring Prospectus.docx" \
  "submission/redacted_prospectus.docx" \
  --summary "submission/run_summary.json"
```

## Evaluation

The implementation is evaluated using automated unit and regression tests together with a manually reviewed sample from the supplied document. Evaluation uses exact entity spans and PII types to calculate true positives, false positives, and false negatives.

The following metrics are reported:

- Precision: `TP / (TP + FP)`
- Recall: `TP / (TP + FN)`
- Accuracy: `TP / (TP + FP + FN)`
- F1 score: `2 × Precision × Recall / (Precision + Recall)`

The complete methodology and results are available in [`reports/evaluation_report.md`](reports/evaluation_report.md).

## Final Document Run

The final run scanned 4,254 non-empty paragraphs and made 554 replacements across 358 paragraphs:

| PII type | Replacements |
|---|---:|
| Company name | 143 |
| Email address | 50 |
| Full name | 221 |
| Indian CIN | 9 |
| Phone number | 34 |
| Physical address | 45 |
| URL | 52 |
| **Total** | **554** |

The sanitizer also neutralized 105 field links, removed 10 images and 8 image relationships, and scrubbed 5 metadata fields.

## Testing

```bash
python -m ruff check src tests
python -m pytest
```

The final test run completed successfully with 93 passing tests.

## Tradeoffs and Limitations

NER-based detection is context-dependent and can occasionally classify public organization names as sensitive or miss uncommon names and fragmented addresses. Regex detection provides strong precision for structured PII but cannot identify every malformed or unusual representation. Company names are pseudonymized because they are explicitly required by the assignment, although public company names are not normally considered personal data.

Images are removed by default instead of applying OCR-based redaction. The evaluation therefore measures text-based entity detection and does not claim perfect recall for text embedded inside unsupported graphical objects. Manual inspection is still recommended before using the output in a production or compliance-sensitive environment.

## Project Structure

```text
src/pii_redactor/
├── detectors/
├── documents/
├── evaluation/
├── pseudonymization/
├── __init__.py
└── __main__.py

tests/
reports/
submission/
```