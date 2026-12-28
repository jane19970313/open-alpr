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

The command prints the detected plate/OCR result as JSON and saves an annotated image. The first inference may download ONNX models. Once cached, inference runs locally. The sample image is for a software smoke test; it is not a substitute for a representative multi-country parking-lot test set.

## Run another still image
```bash
python scripts/run_anpr_image.py /path/to/vehicle.jpg
python scripts/run_anpr_image.py /path/to/vehicle.jpg --output runs/annotated.jpg
```

## Milestones
1. Still-image plate detection and OCR (current).
2. Stable recognition DTO, confidence handling, country-specific validation.
3. RTSP cameras and multi-frame event debouncing.
4. Vehicle registration, memberships, parking sessions and fees.
5. Access decisions, safety inputs, barrier and LED integration.
6. Web-based administration and reports.

ANPR only reports observations. Access authorization and physical safety remain separate subsystems.
