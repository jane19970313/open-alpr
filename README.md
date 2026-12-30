# Open-ALPR

Local-first automatic number plate recognition and parking access platform.

The first development target is a local ANPR pipeline. Camera ingestion, plate recognition,
temporal event aggregation, vehicle registration, parking sessions, and access control are
kept as separate modules in one Python project. ANPR observations never directly open a barrier.

## Supported development environment

- Ubuntu 22.04 LTS
- Python 3.10.12
- The project intentionally requires Python `>=3.10,<3.11`.
- The commands below use `/media/hs/Work/car/open-alpr`; change to the actual checkout path if needed.

## 1. Get the project and install it

```bash
cd /media/hs/Work/car
git clone https://github.com/jane19970313/open-alpr.git
cd open-alpr
python3.10 --version
python3.10 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

For an existing checkout:

```bash
cd /media/hs/Work/car/open-alpr
git pull origin main
source .venv/bin/activate
pip install -e ".[dev]"
```

## 2. Run the automated tests

```bash
cd /media/hs/Work/car/open-alpr
source .venv/bin/activate
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 pytest -q
```

ROS 2 Humble installs pytest plugins globally on this development machine. Disabling
third-party plugin autoload avoids unrelated ROS plugin import errors; project tests remain enabled.

Optional lint check:

```bash
ruff check .
```

## 3. First ANPR smoke test: still image

```bash
python scripts/download_anpr_samples.py
python scripts/run_anpr_image.py data/samples/fast_alpr_test_image.png --output runs/fast_alpr_test_result.jpg
```

The command prints standardized ANPR observations as JSON and saves an annotated image.
The first inference may download ONNX models. Once cached, inference runs locally.

## 4. ANPR on a video file

Download the public sample video:

```bash
mkdir -p data/samples
wget -O data/samples/anpr-demo-video.mp4 https://github.com/ultralytics/assets/releases/download/v0.0.0/anpr-demo-video.mp4
```

Run the video pipeline from the repository root:

```bash
python scripts/run_anpr_video.py data/samples/anpr-demo-video.mp4
```

The default frame sampling rate is `2 FPS`. Override it with:

```bash
python scripts/run_anpr_video.py data/samples/anpr-demo-video.mp4 --sample-fps 5
```

The command creates two JSONL files:

- `runs/anpr-demo-video_anpr.jsonl`: raw ANPR observation for each detected plate in each sampled frame.
- `runs/anpr-demo-video_events.jsonl`: temporally aggregated vehicle observation events, including syntax validation.

Change the output paths when needed:

```bash
python scripts/run_anpr_video.py data/samples/anpr-demo-video.mp4 --sample-fps 2 --output runs/sample_observations.jsonl --events-output runs/sample_events.jsonl
```

Inspect results:

```bash
cat runs/anpr-demo-video_anpr.jsonl
cat runs/anpr-demo-video_events.jsonl
```

Frames are read sequentially; the complete video is not loaded into memory.
Raw observations include source, frame index, media timestamp, UTC processing time, plate text,
country estimate, and confidence values.

## 5. Temporal aggregation

The aggregator groups observations with the same normalized plate text from the same source.
Spaces, hyphens, and letter case are ignored for matching. A new event starts when the same
plate has been absent longer than the configured gap.

Default settings in `config/anpr.yaml`:

| Setting | Default | Meaning |
|---|---:|---|
| `max_gap_ms` | 1500 | Close an event after this much time without another matching observation |
| `min_observations` | 2 | Minimum readings required for confidence confirmation |
| `min_mean_detection_confidence` | 0.60 | Minimum average detector confidence |
| `min_mean_ocr_confidence` | 0.85 | Minimum average OCR confidence |

An event is `confirmed` only when all temporal confidence thresholds pass. Otherwise it is written
with status `review` and explicit `rejection_reasons`. Country syntax validation is an independent
field and does not change this confidence status.

**Current limitations:** matching requires the same normalized OCR string. It does not yet
track vehicle identity, associate different OCR spellings with one vehicle, or merge sightings
across cameras. Single-frame readings are retained as `review` events, not discarded.

For a live camera loop, call `advance_time(source, sampled_frame_timestamp_ms)` on every
sampled frame, including frames where no plate is detected. This closes inactive tracks
without waiting for another successful OCR result. The video-file CLI finalizes all remaining
tracks at end of file.

Run only the temporal tests:

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 pytest -q tests/test_anpr_temporal.py
```

## 6. Country-specific plate syntax validation

Validation is deliberately separate from OCR and temporal confidence. It checks only whether
the recognized string matches a syntax rule for the country estimated by the recognition model.
It does not prove the plate is genuine, identify a vehicle, or authorize entry.

The initial rule registry supports:

| Country | Rule | Coverage |
|---|---|---|
| Belarus | `belarus_standard` | Four digits, two Latin letters, one region digit (1–7) |
| Monaco | `monaco_standard_numeric` | Four-digit standard numeric series |

Special, diplomatic, personalized, temporary, historic, and other country-specific series are
not covered by these initial rules. Add and test a rule before listing another country as supported.

Every consolidated event contains `plate_validation`:

- `valid`: syntax matches the implemented rule.
- `invalid`: a supported country's rule exists but the string does not match it.
- `unknown`: country is missing or no rule is implemented for that country.

An `invalid` syntax result must not erase the OCR observation or change the independent temporal
confidence status. For example, an event may be temporally `confirmed` while its plate syntax is
`invalid`; this means the same OCR string was repeatedly read confidently, but its format needs review.

Run the country validation tests:

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 pytest -q tests/test_anpr_validation.py
```

Run temporal tests, including the integration checks:

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 pytest -q tests/test_anpr_temporal.py
```

### Add another country rule

1. Create `src/open_alpr/anpr/validation/countries/<country>.py`.
2. Implement a pure `matches(plate: str) -> bool` function. The input is uppercase alphanumeric text with spaces and separators removed.
3. Register the country key and rule name in `validation/registry.py`.
4. Add positive, negative, and unsupported/special-series tests in `tests/test_anpr_validation.py`.
5. Update this table only after the rule's source and supported scope have been reviewed.
6. Run the focused tests and then the full test suite.

Example rule module:

```python
import re

_PATTERN = re.compile(r"^YOUR_COUNTRY_PATTERN$")


def matches(plate: str) -> bool:
    return _PATTERN.fullmatch(plate) is not None
```

## 7. Standard ANPR observation

Every engine result is normalized into an application-owned observation:

- `plate_text`: recognized text, or null when OCR did not return text.
- `region` and `region_confidence`: optional country/region estimate.
- `detection_confidence`: detector confidence.
- `ocr_confidence`: mean of per-character confidence values, or the single OCR confidence.
- `character_confidences`: original per-character confidence values, when provided.
- `bounding_box`: `x1`, `y1`, `x2`, `y2` in source-image pixels.
- `observed_at`: UTC processing time.
- `source`: source image/video path or camera identifier.
- `detector_label`: detector-provided label.
- `frame_index` and `media_timestamp_ms`: video frame position and timestamp; null for still images.

## 8. Run another still image

```bash
python scripts/run_anpr_image.py /path/to/vehicle.jpg
python scripts/run_anpr_image.py /path/to/vehicle.jpg --output runs/annotated.jpg
```

## Development roadmap

1. Still-image plate detection, OCR, and standardized observations (implemented).
2. Video-file input, configurable frame sampling, and JSONL output (implemented).
3. Temporal aggregation and confidence-based review status (implemented; validate locally).
4. Initial country syntax validation for Belarus and Monaco (implemented; validate locally; limited series coverage).
5. Expand country rules using documented official formats and representative test samples.
6. RTSP camera input and multi-camera event handling.
7. Vehicle registration, memberships, parking sessions, and fees.
8. Access decisions, independent safety inputs, barrier and LED integration.
9. Web-based administration and reports.

## System boundaries

- ANPR reports what it observes; it does not decide whether a vehicle may enter.
- Temporal aggregation consolidates repeated readings; it does not prove physical vehicle identity.
- Country syntax validation is a format check, not proof of authenticity or legal registration.
- Vehicle registration and parking policy belong to the parking/access domain.
- Physical safety devices (vehicle presence, anti-crush protection, emergency opening) must remain
  independent of ANPR and access authorization.
