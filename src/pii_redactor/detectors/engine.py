from collections.abc import Sequence

from pii_redactor.models import Detection

from .base import Detector
from .ner_detector import NERDetector
from .resolver import OverlapResolver
from .structured_detector import StructuredDetector


class DetectionEngine:
    def __init__(
        self,
        detectors: Sequence[Detector] | None = None,
        resolver: OverlapResolver | None = None,
    ) -> None:
        self.detectors = (
            tuple(detectors)
            if detectors is not None
            else (StructuredDetector(), NERDetector())
        )
        self.resolver = resolver or OverlapResolver()

    def detect(self, text: str) -> list[Detection]:
        if not text.strip():
            return []

        detections = [
            detection
            for detector in self.detectors
            for detection in detector.detect(text)
        ]

        return self.resolver.resolve(detections)