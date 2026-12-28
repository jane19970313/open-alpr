# Open-ALPR

Local-first automatic number plate recognition and parking access platform.

## Supported development environment
- Ubuntu 22.04 LTS
- Python 3.10.12 (the project intentionally requires Python >=3.10,<3.11)

## Initial ANPR backend
FastALPR + ONNX Runtime CPU. The detector and OCR models are replaceable; recognition does not make barrier decisions.

## Install
```bash
sudo apt update
sudo apt install -y python3.10 python3.10-venv python3.10-dev build-essential
git clone https://github.com/jane19970313/open-alpr.git
cd open-alpr
python3.10 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

## First ANPR smoke test
Download the sample image maintained by the FastALPR project and run it through this project's pipeline:

```bash
python scripts/download_anpr_samples.py
python scripts/run_anpr_image.py data/samples/fast_alpr_test_image.png --output runs/fast_alpr_test_result.jpg
```

The command prints standardized ANPR observations as JSON and saves an annotated image. The first inference may download ONNX models. Once cached, inference runs locally. The sample image is for a software smoke test; it is not a substitute for a representative multi-country parking-lot test set.

## Standard ANPR observation
Every detected plate is converted from the engine-specific result into an application-owned observation with these fields:

- `plate_text`: recognized text, or null when OCR did not return text.
- `region` and `region_confidence`: optional country/region estimate.
- `detection_confidence`: detector confidence.
- `ocr_confidence`: arithmetic mean when OCR returns per-character confidence values; otherwise the single OCR confidence.
- `character_confidences`: original per-character confidence values, when provided.
- `bounding_box`: `x1`, `y1`, `x2`, `y2` in source-image pixels.
- `observed_at`: UTC time when the observation was processed.
- `source`: source image/video path or camera identifier.
- `detector_label`: detector-provided label.
- `frame_index` and `media_timestamp_ms`: video frame position and timestamp; null for still images.

This keeps the parking and access modules independent of FastALPR's internal result classes.

## Run another still image
```bash
python scripts/run_anpr_image.py /path/to/vehicle.jpg
python scripts/run_anpr_image.py /path/to/vehicle.jpg --output runs/annotated.jpg
```

## Run ANPR on a video file
The video pipeline samples frames at the configured rate (default: 2 FPS), passes BGR frames directly to FastALPR, and writes one JSON object per detected plate to a JSONL file.

```bash
python scripts/run_anpr_video.py /path/to/parking_lot.mp4
python scripts/run_anpr_video.py /path/to/parking_lot.mp4 --sample-fps 5
python scripts/run_anpr_video.py /path/to/parking_lot.mp4 --sample-fps 2 --output runs/parking_lot.jsonl
```

The default output is `runs/<video-name>_anpr.jsonl`. Each record includes the source video, frame index, media timestamp in milliseconds, and the UTC processing timestamp. Frames are processed sequentially; the entire video is not loaded into memory.

## Milestones
1. Still-image plate detection, OCR and standardized observations (complete).
2. Video-file input with configurable frame sampling (implemented; local validation pending).
3. Country-specific plate validation and confidence policy.
4. RTSP cameras and multi-frame event debouncing.
5. Vehicle registration, memberships, parking sessions and fees.
6. Access decisions, safety inputs, barrier and LED integration.
7. Web-based administration and reports.

ANPR only reports observations. Access authorization and physical safety remain separate subsystems.
