"""Replaceable recognition engine interface."""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

import numpy as np


class RecognitionEngine(ABC):
    """Interface shared by detector/OCR engine adapters."""

    @abstractmethod
    def predict(self, image: Path | np.ndarray) -> list[Any]:
        """Return raw recognition results for an image path or BGR frame."""
