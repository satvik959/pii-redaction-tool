import re

from presidio_analyzer import AnalyzerEngine
from presidio_analyzer.nlp_engine import NlpEngineProvider

from pii_redactor.models import Detection, PIIType

PERSON_CONTEXT_PATTERN = re.compile(
    r"\b(?:contact\s+person|company\s+secretary)\s*:\s*"
    r"([A-Z][A-Za-z.'-]+(?:\s+[A-Z][A-Za-z.'-]+){1,4})",
    re.IGNORECASE,
)

TITLED_PERSON_PATTERN = re.compile(
    r"\b(?:Mr|Mrs|Ms|Dr)\.?\s+"
    r"([A-Z][A-Za-z.'-]+(?:\s+[A-Z][A-Za-z.'-]+){1,4})"
)

COMPANY_PATTERN = re.compile(
    r"\b[A-Z][A-Za-z0-9.'-]*"
    r"(?:\s+(?:[A-Z][A-Za-z0-9.'-]*|&)){0,7}\s+"
    r"(?:Private\s+Limited|Public\s+Limited|Limited|Ltd\.?|"
    r"LLP|Inc\.?|Corporation|Corp\.?|Bank|Industries|Holdings)\b"
)

COMPANY_SUFFIX_PATTERN = re.compile(
    r"\b(?:Private\s+Limited|Public\s+Limited|Limited|Ltd\.?|"
    r"LLP|Inc\.?|Corporation|Corp\.?|Bank|Industries|Holdings)\b",
    re.IGNORECASE,
)

POSTAL_CODE_PATTERN = re.compile(r"\b[1-9][0-9]{2}[ -]?[0-9]{3}\b")

ADDRESS_TERM_PATTERN = re.compile(
    r"\b(?:flat|house|plot|unit|office|shop|floor|building|tower|"
    r"block|wing|road|street|lane|avenue|highway|complex|centre|"
    r"center|park|chambers|farms|village|taluka|district|gat|"
    r"survey|opp|opposite|near)\b",
    re.IGNORECASE,
)

ADDRESS_CUE_PATTERN = re.compile(
    r"\b(?:registered|corporate|head|branch|mailing|residential)\s+"
    r"(?:office|address)\b|\baddress\s*:",
    re.IGNORECASE,
)

ADDRESS_PREFIX_PATTERN = re.compile(
    r"^\s*(?:(?:registered|corporate|head|branch|mailing|residential)\s+"
    r"(?:office|address)|address)\s*(?::|at|is|is\s+at|-)?\s*",
    re.IGNORECASE,
)

NAME_TOKEN_PATTERN = re.compile(r"[A-Za-z]+(?:['.-][A-Za-z]+)*")

PERSON_DENY_TERMS = frozenset(
    {
        "company",
        "limited",
        "bank",
        "board",
        "registrar",
        "government",
        "corporation",
        "securities",
        "exchange",
        "trust",
        "international",
        "private",
        "public",
    }
)

ORGANIZATION_DENY_VALUES = frozenset(
    {
        "COMPANY",
        "OUR COMPANY",
        "BOARD",
        "BOARD OF DIRECTORS",
        "GOVERNMENT",
        "SEBI",
        "RBI",
        "BSE",
        "NSE",
        "ROC",
        "OFFER",
        "REGISTRAR",
    }
)

NON_COMPANY_PHRASES = (
    "government of",
    "ministry of",
    "department of",
    "securities and exchange board",
    "reserve bank of india",
    "court of",
    "tribunal",
)


class NERDetector:
    name = "presidio_spacy"

    def __init__(
        self,
        model_name: str = "en_core_web_lg",
        language: str = "en",
        score_threshold: float = 0.55,
    ) -> None:
        self.language = language
        self.score_threshold = score_threshold
        self.analyzer = self._create_analyzer(model_name)

    def detect(self, text: str) -> list[Detection]:
        if not text.strip():
            return []

        results = self.analyzer.analyze(
            text=text,
            language=self.language,
            entities=["PERSON", "ORGANIZATION", "LOCATION"],
            score_threshold=self.score_threshold,
        )

        detections: list[Detection] = []
        location_results = []

        for result in results:
            value = text[result.start : result.end]

            if result.entity_type == "LOCATION":
                location_results.append(result)
                continue

            if result.entity_type == "PERSON" and self._is_full_name(value):
                detections.append(
                    Detection(
                        entity_type=PIIType.FULL_NAME,
                        start=result.start,
                        end=result.end,
                        score=result.score,
                        text=value,
                        source="presidio:person",
                    )
                )

            if result.entity_type == "ORGANIZATION" and self._is_company_name(value):
                detections.append(
                    Detection(
                        entity_type=PIIType.COMPANY_NAME,
                        start=result.start,
                        end=result.end,
                        score=result.score,
                        text=value,
                        source="presidio:organization",
                    )
                )

        detections.extend(self._detect_context_names(text))
        detections.extend(self._detect_legal_company_names(text))
        detections.extend(self._detect_addresses(text, location_results))

        return self._deduplicate(detections)

    @staticmethod
    def _create_analyzer(model_name: str) -> AnalyzerEngine:
        configuration = {
            "nlp_engine_name": "spacy",
            "models": [{"lang_code": "en", "model_name": model_name}],
        }
        provider = NlpEngineProvider(nlp_configuration=configuration)
        engine = provider.create_engine()

        return AnalyzerEngine(
            nlp_engine=engine,
            supported_languages=["en"],
        )

    @staticmethod
    def _is_full_name(value: str) -> bool:
        tokens = NAME_TOKEN_PATTERN.findall(value)
        if not 2 <= len(tokens) <= 6:
            return False

        lowered_tokens = {token.casefold().strip(".") for token in tokens}
        return lowered_tokens.isdisjoint(PERSON_DENY_TERMS)

    @staticmethod
    def _is_company_name(value: str) -> bool:
        normalized = re.sub(r"\s+", " ", value).strip(" ,.;:-")
        if len(normalized) < 3:
            return False

        if normalized.upper() in ORGANIZATION_DENY_VALUES:
            return False

        if COMPANY_SUFFIX_PATTERN.search(normalized):
            return True

        lowered = normalized.casefold()
        return not any(phrase in lowered for phrase in NON_COMPANY_PHRASES)

    @staticmethod
    def _detect_context_names(text: str) -> list[Detection]:
        detections: list[Detection] = []

        for pattern in (PERSON_CONTEXT_PATTERN, TITLED_PERSON_PATTERN):
            for match in pattern.finditer(text):
                start, end = match.span(1)
                value = text[start:end]

                detections.append(
                    Detection(
                        entity_type=PIIType.FULL_NAME,
                        start=start,
                        end=end,
                        score=0.97,
                        text=value,
                        source="context:person",
                    )
                )

        return detections

    @staticmethod
    def _detect_legal_company_names(text: str) -> list[Detection]:
        return [
            Detection(
                entity_type=PIIType.COMPANY_NAME,
                start=match.start(),
                end=match.end(),
                score=0.98,
                text=match.group(0),
                source="pattern:company",
            )
            for match in COMPANY_PATTERN.finditer(text)
        ]

    @staticmethod
    def _detect_addresses(text: str, location_results: list) -> list[Detection]:
        detections: list[Detection] = []

        for segment_match in re.finditer(r"[^;]+(?:;|$)", text):
            start = segment_match.start()
            end = segment_match.end()
            segment = text[start:end]

            leading = len(segment) - len(segment.lstrip())
            trailing_text = segment.rstrip(" ;\n\t")
            start += leading
            end = segment_match.start() + len(trailing_text)
            candidate = text[start:end]

            if not candidate or len(candidate) > 350:
                continue

            has_location = any(
                location.start < end and location.end > start
                for location in location_results
            )
            has_postal_code = POSTAL_CODE_PATTERN.search(candidate) is not None
            has_address_term = ADDRESS_TERM_PATTERN.search(candidate) is not None
            has_address_cue = ADDRESS_CUE_PATTERN.search(candidate) is not None
            has_number = any(character.isdigit() for character in candidate)

            high_confidence = has_postal_code and (has_address_term or has_location)
            contextual = has_address_cue and has_address_term and has_number

            if not high_confidence and not contextual:
                continue

            prefix = ADDRESS_PREFIX_PATTERN.match(candidate)
            if prefix is not None and prefix.end() < len(candidate):
                start += prefix.end()
                candidate = text[start:end]

            detections.append(
                Detection(
                    entity_type=PIIType.PHYSICAL_ADDRESS,
                    start=start,
                    end=end,
                    score=0.97 if high_confidence else 0.88,
                    text=candidate,
                    source="context:address",
                )
            )

        return detections

    @staticmethod
    def _deduplicate(detections: list[Detection]) -> list[Detection]:
        selected: dict[tuple[PIIType, int, int], Detection] = {}

        for detection in detections:
            key = (detection.entity_type, detection.start, detection.end)
            existing = selected.get(key)
            if existing is None or detection.score > existing.score:
                selected[key] = detection

        return sorted(
            selected.values(),
            key=lambda item: (item.start, -item.length, item.entity_type.value),
        )