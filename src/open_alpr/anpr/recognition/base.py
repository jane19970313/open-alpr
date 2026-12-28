"""Replaceable recognition engine interface."""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


class RecognitionEngine(ABC):
    """Interface shared by detector/OCR engine adapters."""

    @abstractmethod
    def predict(self, image_path: Path) -> list[Any]:
        """Return raw recognition results for one image."""
