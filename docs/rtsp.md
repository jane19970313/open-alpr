# RTSP camera development

## Data flow

`MediaMTX` (RTSP server) receives an FFmpeg-published test video. The live RTSP pipeline
opens the same URL format that a physical IP camera will expose:

`RTSP URL -> OpenCV/FFmpeg capture -> sampled BGR frames -> FastALPR -> normalized observations -> temporal events`

The camera ID is used as the stable observation source. Do not use the RTSP URL as the source:
real camera URLs can contain credentials and can change when network settings change.

## Simulated camera

1. Install Docker Engine and FFmpeg.
2. Start MediaMTX with `sudo systemctl enable --now docker` and
   `sudo docker run -d --name open-alpr-mediamtx --restart unless-stopped -p 8554:8554/tcp bluenviron/mediamtx:latest`.
   Alternatively, use the included Compose file if the Compose plugin is installed.
3. Publish a local video with `bash scripts/stream_video_as_rtsp.sh <video-file>`.
4. Run `python scripts/run_anpr_rtsp.py --camera-id entrance_01`.

The publisher loops the file continuously. The RTSP receiver samples at the configured rate
and advances temporal aggregation on every sampled frame, including frames with no detections.

## Physical camera replacement

Keep the camera ID stable and replace only the RTSP source in a local camera YAML file.
Do not commit credentials. The real camera should provide H.264 over RTSP, wired Ethernet/PoE,
ONVIF, 4MP resolution, a motorized 2.8–12mm varifocal lens, IR night illumination, and WDR.
The final zoom/focus must be set using actual plate samples at the installed 3–5m distance.

## Reliability behavior

- RTSP open and read timeout: 5 seconds.
- Reconnect delay: 2 seconds by default.
- Reconnect attempts: unlimited unless bounded with the CLI option.
- Capture handles are released after each connection attempt.
- Ctrl+C stops processing and flushes active temporal tracks to the event JSONL file.
- A frame with zero plate detections still advances inactivity timers.

The current CLI starts one camera per process. Multi-camera orchestration and a web-based
camera health dashboard are later steps; the pipeline itself is camera-ID scoped.
