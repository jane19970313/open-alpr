#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 || $# -gt 2 ]]; then
  echo "Usage: $0 <video-file> [rtsp-url]" >&2
  echo "Default RTSP URL: rtsp://127.0.0.1:8554/entrance_01" >&2
  exit 2
fi

VIDEO_PATH="$1"
RTSP_URL="${2:-rtsp://127.0.0.1:8554/entrance_01}"

if [[ ! -f "$VIDEO_PATH" ]]; then
  echo "Video file not found: $VIDEO_PATH" >&2
  exit 1
fi

if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "ffmpeg is required. Install it with: sudo apt install ffmpeg" >&2
  exit 1
fi

echo "Publishing video as an RTSP camera: $RTSP_URL"
echo "Press Ctrl+C to stop."
exec ffmpeg -hide_banner -loglevel info \
  -re -stream_loop -1 -i "$VIDEO_PATH" \
  -an -c:v libx264 -preset ultrafast -tune zerolatency \
  -pix_fmt yuv420p -g 30 -f rtsp -rtsp_transport tcp "$RTSP_URL"
