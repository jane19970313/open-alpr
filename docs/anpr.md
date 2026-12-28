# ANPR

## Milestone 1: still image
1. Load a local image.
2. Detect a plate.
3. Run OCR on the detected plate.
4. Print structured recognition output.
5. Optionally save an annotated image.

The initial adapter uses FastALPR with ONNX Runtime CPU. The detector and OCR models are configurable and replaceable.

## Next
- Normalize output into a stable internal recognition DTO.
- Add confidence thresholds and country-specific validation.
- Add multi-frame tracking/debouncing.
- Add RTSP input for entrance and exit cameras.
- Evaluate per-country accuracy against a labeled image set.

OCR output is not an access decision. Low-confidence results must be routed to fallback/review handling.
