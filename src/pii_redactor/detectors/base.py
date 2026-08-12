from typing import Protocol

from pii_redactor.models import Detection


class Detector(Protocol):
    name: str

    def detect(self, text: str) -> list[Detection]: ...