import re

from presidio_analyzer import AnalyzerEngine
from presidio_analyzer.nlp_engine import NlpEngineProvider

from pii_redactor.models import Detection, PIIType

PERSON_TOKEN = r"(?:[A-Z]\.|[A-Z][A-Za-z'-]+(?:\.[A-Za-z'-]+)*)"
PERSON_NAME = rf"{PERSON_TOKEN}(?:\s+{PERSON_TOKEN}){{1,4}}"

PERSON_ROLE = (
    r"contact\s+person|company\s+secretary|compliance\s+officer|"
    r"chief\s+executive\s+officer|chief\s+financial\s+officer|"
    r"chairman(?:\s+and\s+executive\s+director)?|executive\s+director|"
    r"chartered\s+engineer|"
    r"independent\s+director|joint\s+managing\s+director|"
    r"managing\s+director|whole-time\s+director"
)

PERSON_ROLE_PREFIX = rf"(?:the\s+)?(?:independent\s+)?{PERSON_ROLE}"

PERSON_CONTEXT_PATTERN = re.compile(
    rf"\b(?i:{PERSON_ROLE_PREFIX})"
    rf"(?i:(?:\s+of\s+our\s+company)?\s*,?\s*"
    rf"(?:(?:being|namely|is)\s*)?(?::|-)?\s*)"
    rf"({PERSON_NAME})\b"
)

PERSON_ROLE_AFTER_PATTERN = re.compile(
    rf"\b({PERSON_NAME})\s*,?\s+"
    rf"(?i:{PERSON_ROLE_PREFIX})\b"
)

TITLED_PERSON_PATTERN = re.compile(
    rf"\b(?i:Mr|Mrs|Ms|Dr)\.?\s+({PERSON_NAME})"
    rf"(?=$|\s*[,.;:/])"
)

KINSHIP_PERSON_PATTERN = re.compile(
    rf"\b({PERSON_NAME})\s*,\s*(?i:his|her|their)\s+spouse\b"
)

HUF_PERSON_PATTERN = re.compile(
    rf"\b({PERSON_TOKEN}(?:\s+{PERSON_TOKEN}){{1,3}}?)\s+(?i:HUF)\b"
)

CONTACT_PERSON_LIST_PATTERN = re.compile(
    r"\bcontact\s+persons?\s*:\s*(?P<names>.+?)"
    r"(?=(?:\b(?:telephone|tel|e-?mail|email|website|sebi\s+registration)\b)|$)",
    re.IGNORECASE,
)

CONTACT_PERSON_PATTERN = re.compile(
    rf"\bcontact\s+person\s*:\s*({PERSON_NAME})"
    rf"(?=$|\s*[,;/]|\s+SEBI\b|\s+(?:telephone|tel|e-?mail|email|website)\b)",
    re.IGNORECASE,
)

PROMOTER_LIST_PATTERN = re.compile(
    r"\b(?:our\s+)?promoters?\s*:\s*(?P<names>.+?)"
    r"(?=(?:\b(?:family\s+trust|trust|private\s+limited|limited)\b)|$)",
    re.IGNORECASE,
)

INLINE_PROMOTER_LIST_PATTERN = re.compile(
    r"\b(?:individual\s+)?promoters?\s+(?P<names>.+?)"
    r"(?=(?:\b(?:family\s+trust|trust|private\s+limited|limited)\b)|"
    r"\.|\bfor\s+further\b|$)",
    re.IGNORECASE,
)

OFFERING_SELLER_LIST_PATTERN = re.compile(
    r"\bby\s+(?P<names>[A-Z][A-Za-z.'-]+(?:\s+[A-Z][A-Za-z.'-]+){1,4}"
    r"(?:\s*,\s*[A-Z][A-Za-z.'-]+(?:\s+[A-Z][A-Za-z.'-]+){1,4})*)"
    r"\s+aggregating\b"
)

PERSON_CUE_PATTERN = re.compile(
    r"\b(?:authori[sz]ed\s+representative|"
    r"allotted\s+to|appointed\s+by|chartered\s+engineer|consent|"
    r"chief\s+financial\s+officer|company\s+secretary|"
    r"compliance\s+officer|contact\s+person|director|directors|"
    r"individual\s+promoter|key\s+managerial\s+personnel|"
    r"managing\s+director|officer|promoter|promoters|"
    r"selling\s+shareholder|selling\s+shareholders|shareholder|"
    r"shareholders|transfer\s+of\s+shares|trustee|whole-time\s+director)\b",
    re.IGNORECASE,
)

LEGAL_SUFFIX = (
    r"(?:Private\s+Limited|Public\s+Limited|Pvt\.?\s+Ltd\.?|"
    r"Limited|Ltd\.?|LLP|L\.L\.P\.?|PLC|Inc\.?|Incorporated|"
    r"Corporation|Corp\.?)"
)

COMPANY_WORD = r"(?:[A-Z0-9][A-Za-z0-9&.'()/-]*|\([A-Z0-9][A-Za-z0-9&.'/-]*\))"

COMPANY_PATTERN = re.compile(
    rf"\s*(?P<name>{COMPANY_WORD}"
    rf"(?:\s+(?:{COMPANY_WORD}|and|of|the|&)){{0,10}}"
    rf"\s*,?\s+(?i:{LEGAL_SUFFIX})(?![A-Za-z]))\s*"
)

QUOTED_COMPANY_PATTERN = re.compile(
    rf"[\"“](?P<name>{COMPANY_WORD}"
    rf"(?:\s+(?:{COMPANY_WORD}|and|of|the|&)){{0,10}}"
    rf"\s*,?\s+(?i:{LEGAL_SUFFIX})(?![A-Za-z]))[\"”]"
)

LEGAL_SUFFIX_PATTERN = re.compile(
    rf"\b(?i:{LEGAL_SUFFIX})(?![A-Za-z])\s*$"
)

COMMERCIAL_KEYWORD_PATTERN = re.compile(
    r"\b(?:bank|industries|holdings|technologies|technology|systems|"
    r"solutions|enterprises|securities|finance|insurance|motors|"
    r"pharmaceuticals|telecom|consulting|analytics|ventures|logistics|"
    r"laboratories|labs|corporation)\b",
    re.IGNORECASE,
)

BANK_COMPANY_PATTERN = re.compile(
    r"(?:\b[A-Z][A-Za-z&.'-]*(?:\s+[A-Z][A-Za-z&.'-]*){0,4}\s+Bank\b"
    r"(?:\s+of\s+[A-Z][A-Za-z.'-]+)?|"
    r"\b[A-Z][A-Za-z]*bank\b(?:\s+N\.A\.)?)"
)

POSTAL_CODE_PATTERN = re.compile(r"\b[1-9][0-9]{2}[ -]?[0-9]{3}\b")

ADDRESS_TERM_PATTERN = re.compile(
    r"\b(?:flat|house|h\.?\s*no|plot|unit|office|shop|floor|building|"
    r"tower|block|wing|road|street|lane|avenue|highway|complex|centre|"
    r"center|park|chambers|farms|village|taluka|district|gat|survey|"
    r"opp|opposite|near|marg|nagar|colony|layout|estate|phase|sector|"
    r"plaza|apartment|apartments|society|premises)\b",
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

ADDRESS_EXCLUSION_PATTERN = re.compile(
    r"^\s*(?:for\s+details\s+of|form\s+\d|intimation\s+of)\b",
    re.IGNORECASE,
)

EMBEDDED_OFFICE_ADDRESS_PATTERN = re.compile(
    r"\b(?:registered|corporate|head|branch)\s+office\s+at\s+"
    r"(?P<address>.{5,240}?\b[1-9][0-9]{2}[ -]?[0-9]{3}\b"
    r"(?:,\s*[A-Za-z][A-Za-z .'-]*){0,2},?\s*India)\b",
    re.IGNORECASE,
)

NAME_TOKEN_PATTERN = re.compile(r"[A-Za-z]+(?:['.-][A-Za-z]+)*")

PERSON_DENY_TERMS = frozenset(
    {
        "act",
        "address",
        "agreement",
        "allotment",
        "analytics",
        "anchor",
        "application",
        "authority",
        "bank",
        "bankers",
        "basis",
        "battery",
        "bid",
        "bidder",
        "bidders",
        "bidding",
        "board",
        "branch",
        "branches",
        "broker",
        "brokers",
        "business",
        "capital",
        "centre",
        "centres",
        "chambers",
        "chapter",
        "circular",
        "circulars",
        "collection",
        "committee",
        "company",
        "complaints",
        "conventions",
        "contact",
        "corporation",
        "country",
        "credit",
        "custom",
        "date",
        "day",
        "definitions",
        "debenture",
        "department",
        "depository",
        "designated",
        "details",
        "director",
        "directors",
        "duty",
        "dollars",
        "economic",
        "electric",
        "electricity",
        "eligible",
        "eligibility",
        "email",
        "energy",
        "document",
        "enterprise",
        "enterprises",
        "entity",
        "escrow",
        "executive",
        "estimates",
        "exchange",
        "facilities",
        "facility",
        "factors",
        "finance",
        "financial",
        "form",
        "forms",
        "forward",
        "fuel",
        "fund",
        "funds",
        "general",
        "growth",
        "government",
        "gross",
        "group",
        "herring",
        "holdings",
        "huf",
        "income",
        "independent",
        "industries",
        "industrial",
        "information",
        "infrastructure",
        "institutional",
        "insurance",
        "intermediaries",
        "intermediary",
        "investment",
        "internal",
        "international",
        "investor",
        "issue",
        "labour",
        "life",
        "limited",
        "locations",
        "managers",
        "management",
        "market",
        "materiality",
        "measures",
        "mechanism",
        "members",
        "monitoring",
        "national",
        "non",
        "non-executive",
        "non-independent",
        "offer",
        "office",
        "option",
        "payment",
        "participant",
        "participants",
        "payments",
        "period",
        "policy",
        "portion",
        "power",
        "price",
        "private",
        "proceeds",
        "process",
        "production",
        "profit",
        "prospectus",
        "promoter",
        "promoters",
        "public",
        "rating",
        "refund",
        "registrar",
        "registered",
        "regulations",
        "renewable",
        "report",
        "request",
        "reserve",
        "retail",
        "revision",
        "risk",
        "risks",
        "schedule",
        "scheme",
        "secretary",
        "securities",
        "sector",
        "share",
        "shareholder",
        "shareholders",
        "sitting",
        "fees",
        "section",
        "shares",
        "slip",
        "solutions",
        "sponsor",
        "stock",
        "structure",
        "surveillance",
        "syndicate",
        "systems",
        "tax",
        "telephone",
        "term",
        "terms",
        "technologies",
        "technology",
        "total",
        "transit",
        "trust",
        "unit",
        "value",
        "vehicle",
        "vehicles",
        "ventures",
        "welfare",
        "wheelers",
        "winding",
        "wires",
        "working",
        "account",
        "aif",
        "authorisation",
        "automated",
        "borrower",
        "capacity",
        "category",
        "cell",
        "chartered",
        "chemistry",
        "circuit",
        "clearing",
        "conductors",
        "continuous",
        "contents",
        "current",
        "defaulter",
        "diesel",
        "direct",
        "dp",
        "duty-free",
        "ebitda",
        "electricals",
        "engineer",
        "estimated",
        "expense",
        "factor",
        "fema",
        "fixed",
        "foreign",
        "fractional",
        "free",
        "foundation",
        "fpis",
        "gas",
        "generators",
        "gaap",
        "horsepower",
        "id",
        "ind",
        "indian",
        "inter-state",
        "kilometers",
        "kingdom",
        "liquid",
        "margin",
        "mega",
        "no",
        "pradhan",
        "propane",
        "photo",
        "ratio",
        "restaurants",
        "rules",
        "statements",
        "standard",
        "tension",
        "trade",
        "transmission",
        "transposed",
        "turnover",
        "upi",
        "utilization",
        "voltaic",
        "volt-amperes",
        "wilful",
        "yojana",
        "laboratories",
        "jyoti",
    }
)

ORGANIZATION_DENY_VALUES = frozenset(
    {
        "BOARD",
        "BOARD OF DIRECTORS",
        "BSE",
        "COMPANY",
        "GOVERNMENT",
        "NSE",
        "OFFER",
        "OUR COMPANY",
        "RBI",
        "REGISTRAR",
        "ROC",
        "SEBI",
    }
)

ORGANIZATION_DENY_TOKENS = frozenset(
    {
        "BSE",
        "GAAP",
        "ICDR",
        "IFRS",
        "NSE",
        "RBI",
        "RHP",
        "ROC",
        "SCRA",
        "SCRR",
        "SEBI",
    }
)

GENERIC_COMPANY_BASES = frozenset(
    {
        "bank",
        "company",
        "corporation",
        "industries",
        "limited",
        "llp",
        "private",
        "public",
    }
)

NON_COMPANY_PHRASES = (
    "asba form",
    "bank facilities",
    "bankers to",
    "bid/offer",
    "board of directors",
    "book running lead manager",
    "capital reserve",
    "care report",
    "central electricity authority",
    "court of",
    "department of",
    "designated stock exchange",
    "escrow collection bank",
    "corporation finance department",
    "development finance institution",
    "government of",
    "individual promoter",
    "industrial finance branch",
    "insurance regulatory and development authority",
    "life insurance companies",
    "marine insurance",
    "ministry of",
    "national daily newspaper",
    "offer price",
    "pension fund regulatory",
    "price band",
    "profit after tax",
    "public offer account bank",
    "red herring prospectus",
    "refund bank",
    "regional language",
    "reserve bank of india",
    "self-certified syndicate bank",
    "securities and exchange board",
    "securities act",
    "sponsor bank",
    "state insurance",
    "tribunal",
    "upi circular",
)

COMPANY_PREFIX_PATTERN = re.compile(
    r"(?i)^(?:(?:registered|corporate)\s+office\s+of\s+(?:our\s+)?company|"
    r"the|our|company|being|namely|formerly)\s+"
)

ROLE_BANK_PATTERN = re.compile(
    r"(?i)\b(?:escrow\s+collection|public\s+offer\s+account|refund|"
    r"self-certified\s*syndicate|sponsor)\s*bank"
)

LEADING_SUFFIX_FRAGMENT_PATTERN = re.compile(
    rf"^(?i:{LEGAL_SUFFIX})\s*[,;:-]\s*(?:and\s+)?"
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
        self.known_company_aliases: set[str] = set()
        self.known_person_surnames: set[str] = set()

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

            if (
                result.entity_type == "PERSON"
                and self._is_full_name(value)
                and self._is_known_or_contextual_person(
                    text,
                    result.start,
                    result.end,
                    value,
                )
            ):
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
                self._remember_person(value)

            if (
                result.entity_type == "ORGANIZATION"
                and self._is_company_name(value)
                and self._is_known_or_formal_company(value)
            ):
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
                self._remember_company(value)

        context_names = self._detect_context_names(text)
        list_names = self._detect_listed_names(text)
        legal_companies = self._detect_legal_company_names(text)
        bank_companies = self._detect_bank_company_names(text)

        for detection in context_names + list_names:
            self._remember_person(detection.text)
        for detection in legal_companies:
            self._remember_company(detection.text)
        for detection in bank_companies:
            self._remember_company(detection.text)

        detections.extend(context_names)
        detections.extend(list_names)
        detections.extend(self._detect_known_surname_names(text))
        detections.extend(self._detect_standalone_name(text))
        detections.extend(legal_companies)
        detections.extend(bank_companies)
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
        normalized = value.casefold()
        if (
            "non-executive" in normalized
            or "non-independent" in normalized
            or normalized == "sittingfees"
        ):
            return False

        tokens = NAME_TOKEN_PATTERN.findall(value)
        if not 2 <= len(tokens) <= 6:
            return False

        lowered_tokens = {token.casefold().strip(".") for token in tokens}
        return lowered_tokens.isdisjoint(PERSON_DENY_TERMS)

    @staticmethod
    def _is_company_name(value: str) -> bool:
        normalized = re.sub(r"\s+", " ", value).strip(" ,.;:-")
        if not 3 <= len(normalized) <= 180:
            return False

        if normalized.upper() in ORGANIZATION_DENY_VALUES:
            return False

        normalized_tokens = set(normalized.casefold().split())
        if normalized_tokens and normalized_tokens.issubset(GENERIC_COMPANY_BASES):
            return False

        lowered = normalized.casefold()
        if any(phrase in lowered for phrase in NON_COMPANY_PHRASES):
            return False

        if LEGAL_SUFFIX_PATTERN.search(normalized) is not None:
            return True

        tokens = NAME_TOKEN_PATTERN.findall(normalized)
        if not 1 <= len(tokens) <= 12:
            return False

        has_commercial_keyword = (
            COMMERCIAL_KEYWORD_PATTERN.search(normalized) is not None
        )
        if has_commercial_keyword:
            return any(
                token.isupper() or token[:1].isupper()
                for token in normalized.split()
            )

        upper_tokens = {token.upper() for token in tokens}
        if not upper_tokens.isdisjoint(ORGANIZATION_DENY_TOKENS):
            return False

        return len(tokens) >= 2 and any(
            token.isupper() and 2 <= len(token) <= 10
            for token in tokens
        )

    @staticmethod
    def _detect_context_names(text: str) -> list[Detection]:
        detections: list[Detection] = []

        for pattern in (
            PERSON_CONTEXT_PATTERN,
            PERSON_ROLE_AFTER_PATTERN,
            TITLED_PERSON_PATTERN,
            CONTACT_PERSON_PATTERN,
            KINSHIP_PERSON_PATTERN,
            HUF_PERSON_PATTERN,
        ):
            for match in pattern.finditer(text):
                start, end = match.span(1)
                value = text[start:end]

                trailing_label = re.search(
                    r"\s+(?:website|telephone|tel|e-?mail|email)$",
                    value,
                    re.IGNORECASE,
                )
                if trailing_label is not None:
                    end = start + trailing_label.start()
                    value = text[start:end]

                if not NERDetector._is_full_name(value):
                    continue

                detections.append(
                    Detection(
                        entity_type=PIIType.FULL_NAME,
                        start=start,
                        end=end,
                        score=0.98,
                        text=value,
                        source="context:person",
                    )
                )

        return detections

    @staticmethod
    def _detect_listed_names(text: str) -> list[Detection]:
        detections: list[Detection] = []

        for pattern in (
            CONTACT_PERSON_LIST_PATTERN,
            PROMOTER_LIST_PATTERN,
            INLINE_PROMOTER_LIST_PATTERN,
            OFFERING_SELLER_LIST_PATTERN,
        ):
            for list_match in pattern.finditer(text):
                start, end = list_match.span("names")
                segment = text[start:end]
                for item_match in re.finditer(r"[^,/]+", segment):
                    item = item_match.group(0).strip()
                    item = re.sub(r"\s+and\s+$", "", item, flags=re.IGNORECASE)
                    item = re.sub(r"^and\s+", "", item, flags=re.IGNORECASE)
                    if " and " in item.casefold():
                        subitems = re.split(r"\s+and\s+", item, flags=re.IGNORECASE)
                    else:
                        subitems = [item]

                    cursor = item_match.start()
                    for subitem in subitems:
                        subitem = subitem.strip()
                        name_match = re.fullmatch(PERSON_NAME, subitem)
                        if name_match is None:
                            cursor += len(subitem) + 5
                            continue
                        value = name_match.group(0)
                        if not NERDetector._is_full_name(value):
                            cursor += len(subitem) + 5
                            continue

                        local_start = segment.find(value, cursor)
                        absolute_start = start + local_start
                        absolute_end = absolute_start + len(value)
                        detections.append(
                            Detection(
                                entity_type=PIIType.FULL_NAME,
                                start=absolute_start,
                                end=absolute_end,
                                score=0.97,
                                text=value,
                                source="context:person_list",
                            )
                        )
                        cursor = local_start + len(value)

        stripped = text.strip()
        slash_parts = re.split(r"\s*/\s*", stripped)
        if len(slash_parts) >= 2 and all(
            re.fullmatch(PERSON_NAME, part) is not None
            and NERDetector._is_full_name(part)
            for part in slash_parts
        ):
            cursor = text.index(stripped)
            for part in slash_parts:
                start = text.find(part, cursor)
                end = start + len(part)
                detections.append(
                    Detection(
                        entity_type=PIIType.FULL_NAME,
                        start=start,
                        end=end,
                        score=0.96,
                        text=part,
                        source="pattern:slash_person_list",
                    )
                )
                cursor = end

        return detections

    @staticmethod
    def _detect_legal_company_names(text: str) -> list[Detection]:
        detections: list[Detection] = []

        quoted_matches = list(QUOTED_COMPANY_PATTERN.finditer(text))
        matches = quoted_matches or list(COMPANY_PATTERN.finditer(text))

        raw_spans: list[tuple[int, int]] = []

        for match in matches:
            match_start, match_end = match.span("name")
            value = text[match_start:match_end]
            split_at = None

            for conjunction in re.finditer(r"\s+and\s+", value, re.IGNORECASE):
                left = value[: conjunction.start()]
                right = value[conjunction.end() :]
                if (
                    LEGAL_SUFFIX_PATTERN.search(left) is not None
                    and LEGAL_SUFFIX_PATTERN.search(right) is not None
                ):
                    split_at = conjunction
                    break

            if split_at is None:
                raw_spans.append((match_start, match_end))
            else:
                raw_spans.extend(
                    [
                        (match_start, match_start + split_at.start()),
                        (match_start + split_at.end(), match_end),
                    ]
                )

        for start, end in raw_spans:
            value = text[start:end]

            fragment = LEADING_SUFFIX_FRAGMENT_PATTERN.match(value)
            if fragment is not None and fragment.end() < len(value):
                start += fragment.end()
                value = text[start:end]

            leading_label = re.match(
                r"(?i)^(?:collectively|statutory\s+auditors|of)\s*,?\s+",
                value,
            )
            if leading_label is not None and leading_label.end() < len(value):
                start += leading_label.end()
                value = text[start:end]

            family_prefix = re.match(
                r"(?i)^.*\bfamily\s+trust\s+and\s+",
                value,
            )
            if family_prefix is not None and family_prefix.end() < len(value):
                start += family_prefix.end()
                value = text[start:end]

            prefix = COMPANY_PREFIX_PATTERN.match(value)
            while prefix is not None and prefix.end() < len(value):
                start += prefix.end()
                value = text[start:end]
                prefix = COMPANY_PREFIX_PATTERN.match(value)

            if not NERDetector._is_company_name(value):
                continue

            detections.append(
                Detection(
                    entity_type=PIIType.COMPANY_NAME,
                    start=start,
                    end=end,
                    score=0.98,
                    text=value,
                    source="pattern:company",
                )
            )

        return detections

    @staticmethod
    def _detect_bank_company_names(text: str) -> list[Detection]:
        detections: list[Detection] = []

        for match in BANK_COMPANY_PATTERN.finditer(text):
            value = match.group(0)
            lowered = text.casefold()

            if any(phrase in lowered for phrase in NON_COMPANY_PHRASES):
                continue
            if ROLE_BANK_PATTERN.search(value) is not None:
                continue

            detections.append(
                Detection(
                    entity_type=PIIType.COMPANY_NAME,
                    start=match.start(),
                    end=match.end(),
                    score=0.97,
                    text=value,
                    source="pattern:bank_company",
                )
            )

        return detections

    @staticmethod
    def _detect_addresses(text: str, location_results: list) -> list[Detection]:
        detections: list[Detection] = []

        for match in EMBEDDED_OFFICE_ADDRESS_PATTERN.finditer(text):
            start, end = match.span("address")
            value = text[start:end]

            detections.append(
                Detection(
                    entity_type=PIIType.PHYSICAL_ADDRESS,
                    start=start,
                    end=end,
                    score=0.98,
                    text=value,
                    source="pattern:embedded_office_address",
                )
            )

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
            contains_embedded_address = any(
                detection.source == "pattern:embedded_office_address"
                and detection.start >= start
                and detection.end <= end
                for detection in detections
            )
            if contains_embedded_address:
                continue
            if ADDRESS_EXCLUSION_PATTERN.search(candidate) is not None:
                continue

            has_location = any(
                location.start < end and location.end > start
                for location in location_results
            )
            has_postal_code = POSTAL_CODE_PATTERN.search(candidate) is not None
            has_address_term = ADDRESS_TERM_PATTERN.search(candidate) is not None
            has_address_cue = ADDRESS_CUE_PATTERN.search(candidate) is not None
            has_number = any(character.isdigit() for character in candidate)

            high_confidence = (
                has_postal_code
                and has_address_term
                and (has_location or has_number)
            )
            contextual = (
                has_address_cue
                and has_number
                and (has_address_term or has_postal_code)
            )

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

    def _is_known_or_formal_company(self, value: str) -> bool:
        normalized = self._normalize_alias(value)
        if LEGAL_SUFFIX_PATTERN.search(normalized) is not None:
            return True
        return normalized in self.known_company_aliases

    def _remember_company(self, value: str) -> None:
        normalized = self._normalize_alias(value)
        if not normalized:
            return

        self.known_company_aliases.add(normalized)

        without_suffix = LEGAL_SUFFIX_PATTERN.sub("", normalized).strip()
        if (
            len(without_suffix) >= 3
            and without_suffix not in GENERIC_COMPANY_BASES
        ):
            self.known_company_aliases.add(without_suffix)

    def _is_known_or_contextual_person(
        self,
        text: str,
        start: int,
        end: int,
        value: str,
    ) -> bool:
        tokens = NAME_TOKEN_PATTERN.findall(value)
        if tokens and tokens[-1].casefold() in self.known_person_surnames:
            return True

        nearby = text[max(0, start - 80) : min(len(text), end + 80)]
        return PERSON_CUE_PATTERN.search(nearby) is not None

    def _remember_person(self, value: str) -> None:
        tokens = NAME_TOKEN_PATTERN.findall(value)
        if len(tokens) >= 2:
            self.known_person_surnames.add(tokens[-1].casefold())

    def _detect_standalone_name(self, text: str) -> list[Detection]:
        decoration = " \t\r\n*†‡#^&"
        leading = len(text) - len(text.lstrip(decoration))
        candidate = text.strip(decoration)

        if re.fullmatch(PERSON_NAME, candidate) is None:
            return []
        if not self._is_full_name(candidate):
            return []
        if self._is_known_or_formal_company(candidate):
            return []

        return [
            Detection(
                entity_type=PIIType.FULL_NAME,
                start=leading,
                end=leading + len(candidate),
                score=0.86,
                text=candidate,
                source="pattern:standalone_person",
            )
        ]

    def _detect_known_surname_names(self, text: str) -> list[Detection]:
        detections: list[Detection] = []

        for match in re.finditer(PERSON_NAME, text):
            value = match.group(0)
            tokens = NAME_TOKEN_PATTERN.findall(value)
            if not self._is_full_name(value):
                continue
            if tokens[-1].casefold() not in self.known_person_surnames:
                continue

            detections.append(
                Detection(
                    entity_type=PIIType.FULL_NAME,
                    start=match.start(),
                    end=match.end(),
                    score=0.92,
                    text=value,
                    source="pattern:known_surname",
                )
            )

        return detections

    @staticmethod
    def _normalize_alias(value: str) -> str:
        return re.sub(r"\s+", " ", value).strip(" ,.;:-").casefold()