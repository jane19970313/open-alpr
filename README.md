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

## Run a still image
```bash
python scripts/run_anpr_image.py /path/to/vehicle.jpg
python scripts/run_anpr_image.py /path/to/vehicle.jpg --output runs/annotated.jpg
```
The first inference may download ONNX models. Once cached, inference runs locally.

## Milestones
1. Still-image plate detection and OCR (current).
2. Stable recognition DTO, confidence handling, country-specific validation.
3. RTSP cameras and multi-frame event debouncing.
4. Vehicle registration, memberships, parking sessions and fees.
5. Access decisions, safety inputs, barrier and LED integration.
6. Web-based administration and reports.

ANPR only reports observations. Access authorization and physical safety remain separate subsystems.
