"""FastALPR adapter using local ONNX inference."""

from pathlib import Path
from typing import Any

import numpy as np
from fast_alpr import ALPR

from open_alpr.anpr.recognition.base import RecognitionEngine


class FastALPREngine(RecognitionEngine):
    """Thin FastALPR adapter; it does not contain parking/access logic."""

    def __init__(self, detector_model: str, ocr_model: str) -> None:
        self._alpr = ALPR(detector_model=detector_model, ocr_model=ocr_model)

    def predict(self, image: Path | np.ndarray) -> list[Any]:
        if isinstance(image, Path):
            if not image.is_file():
                raise FileNotFoundError(f"Image does not exist: {image}")
            image = str(image)
        return self._alpr.predict(image)

    def draw_predictions(self, image):
        return self._alpr.draw_predictions(image)
