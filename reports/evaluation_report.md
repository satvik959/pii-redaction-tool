# PII Redaction Tool Evaluation Report

## Evaluation Method

The detector was evaluated on a manually annotated benchmark containing representative structured, unstructured, Indian, and US PII examples together with negative controls.

The benchmark contains 16 text samples, 24 annotated PII entities, and 5 samples containing no expected PII.

A prediction is counted as a true positive only when its PII type, start offset, and end offset exactly match the manual annotation.

- True positive: exact entity type and span match
- False positive: predicted entity without an exact annotation
- False negative: annotation without an exact prediction

The reported entity-level formulas are:

- Precision = TP / (TP + FP)
- Recall = TP / (TP + FN)
- Accuracy = TP / (TP + FP + FN)
- F1 score = 2 × Precision × Recall / (Precision + Recall)

Entity-level accuracy is reported as an exact-match Jaccard score because true negatives are not naturally defined for arbitrary text spans.

## Overall Results

| Metric | Result |
|---|---:|
| True positives | 17 |
| False positives | 2 |
| False negatives | 7 |
| Precision | 89.47% |
| Recall | 70.83% |
| Accuracy | 65.38% |
| F1 score | 79.07% |

## Results by PII Type

| PII type | TP | FP | FN | Precision | Recall | Accuracy | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| COMPANY_NAME | 1 | 0 | 0 | 100.00% | 100.00% | 100.00% | 100.00% |
| CREDIT_CARD | 1 | 0 | 0 | 100.00% | 100.00% | 100.00% | 100.00% |
| DATE_OF_BIRTH | 2 | 0 | 0 | 100.00% | 100.00% | 100.00% | 100.00% |
| EMAIL_ADDRESS | 4 | 0 | 0 | 100.00% | 100.00% | 100.00% | 100.00% |
| FULL_NAME | 1 | 0 | 5 | 100.00% | 16.67% | 16.67% | 28.57% |
| IN_AADHAAR | 1 | 0 | 0 | 100.00% | 100.00% | 100.00% | 100.00% |
| IN_CIN | 1 | 0 | 0 | 100.00% | 100.00% | 100.00% | 100.00% |
| IN_PAN | 1 | 0 | 0 | 100.00% | 100.00% | 100.00% | 100.00% |
| IP_ADDRESS | 1 | 0 | 0 | 100.00% | 100.00% | 100.00% | 100.00% |
| PHONE_NUMBER | 2 | 0 | 0 | 100.00% | 100.00% | 100.00% | 100.00% |
| PHYSICAL_ADDRESS | 0 | 2 | 2 | 0.00% | 0.00% | 0.00% | 0.00% |
| URL | 1 | 0 | 0 | 100.00% | 100.00% | 100.00% | 100.00% |
| US_SSN | 1 | 0 | 0 | 100.00% | 100.00% | 100.00% | 100.00% |

## Final Prospectus Run

- Paragraphs scanned: 4254
- Paragraphs modified: 358
- Replacements made: 554
- Images removed: 10
- Field links neutralized: 105
- Metadata fields scrubbed: 5

| PII type | Replacements |
|---|---:|
| COMPANY_NAME | 143 |
| EMAIL_ADDRESS | 50 |
| FULL_NAME | 221 |
| IN_CIN | 9 |
| PHONE_NUMBER | 34 |
| PHYSICAL_ADDRESS | 45 |
| URL | 52 |

## False Positives

| Case | PII type | Text | Span |
|---|---|---|---:|
| corporate_address | PHYSICAL_ADDRESS | `The Corporate Office is located at 201, Tower 2, Montreal Business Centre, Baner, Pune - 411 045, Maharashtra, India.` | 0:117 |
| registered_address | PHYSICAL_ADDRESS | `The Registered Office is at 11/3, 11/4 and 11/5, Village Birdewadi, Chakan Taluka-Khed, Pune - 410 501, Maharashtra, India.` | 0:123 |

## False Negatives

| Case | PII type | Text | Span |
|---|---|---|---:|
| identity_and_contact | FULL_NAME | `John Smith` | 10:20 |
| corporate_address | PHYSICAL_ADDRESS | `201, Tower 2, Montreal Business Centre, Baner, Pune - 411 045, Maharashtra, India` | 35:116 |
| registered_address | PHYSICAL_ADDRESS | `11/3, 11/4 and 11/5, Village Birdewadi, Chakan Taluka-Khed, Pune - 410 501, Maharashtra, India` | 28:122 |
| numeric_birth_date | FULL_NAME | `Neha Reddy` | 10:20 |
| multiple_people | FULL_NAME | `Rahul Mehta` | 0:11 |
| multiple_people | FULL_NAME | `Ananya Rao` | 16:26 |
| multiple_contacts | FULL_NAME | `Kavya Iyer` | 8:18 |

## Interpretation and Limitations

The benchmark measures text detection using strict exact-span matching. Partial overlaps are treated as errors even when the prediction contains most of the correct entity.

The benchmark is curated and intentionally small, so its results should not be interpreted as performance on every document format or domain.

spaCy NER remains context-dependent and may miss uncommon names or classify public organization names as sensitive. Regex rules provide stronger precision for structured identifiers but may miss malformed or unusual formats.

Images are removed rather than evaluated through OCR. The supplied prospectus was additionally checked by rendering all pages and manually reviewing relevant pages and previously identified address cases.

## Reproduction

```bash
python -m pii_redactor.evaluation.benchmark
python -m ruff check src tests
python -m pytest
```
