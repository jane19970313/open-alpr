#!/usr/bin/env python3
"""Download the FastALPR project's own sample image for a reproducible smoke test."""

from pathlib import Path
from urllib.request import Request, urlopen

SAMPLE_URL = (
    "https://raw.githubusercontent.com/ankandrew/fast-alpr/master/assets/test_image.png"
)
OUTPUT = Path("data/samples/fast_alpr_test_image.png")


def main() -> int:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    request = Request(SAMPLE_URL, headers={"User-Agent": "open-alpr-sample-downloader"})
    with urlopen(request, timeout=30) as response:
        content_type = response.headers.get("Content-Type", "")
        data = response.read()

    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise RuntimeError(
            f"Downloaded file is not a PNG (Content-Type: {content_type!r}). "
            "Check the upstream sample URL."
        )

    OUTPUT.write_bytes(data)
    print(f"Downloaded {len(data):,} bytes: {OUTPUT}")
    print("Source: FastALPR upstream repository (see docs/anpr.md for attribution).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
