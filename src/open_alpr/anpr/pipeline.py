"""Still-image ANPR pipeline."""

from pathlib import Path
from typing import Any

import cv2

from open_alpr.anpr.recognition.fast_alpr_engine import FastALPREngine


class ImageANPRPipeline:
    def __init__(self, detector_model: str, ocr_model: str) -> None:
        self.engine = FastALPREngine(detector_model, ocr_model)

    def run(self, image_path: Path, output_path: Path | None = None) -> list[Any]:
        if not image_path.is_file():
            raise FileNotFoundError(f"Input image not found: {image_path}")
        results = self.engine.predict(image_path)

        if output_path is not None:
            image = cv2.imread(str(image_path))
            if image is None:
                raise ValueError(f"OpenCV could not read image: {image_path}")
            annotated = self.engine.draw_predictions(image)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            if not cv2.imwrite(str(output_path), annotated.image):
                raise OSError(f"Could not write annotated image: {output_path}")
        return results
