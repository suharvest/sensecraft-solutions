## What it does

Runs multi-camera pedestrian tracking and floor-plan spatial fusion on a single edge host. Existing RTSP IP cameras stream to reComputer J30 / J40 (NVIDIA TensorRT FP16) or reComputer RK3588 / RK3576 (Rockchip RKNNLite NPU), maintaining continuous global visitor IDs across overlapping and blind-zone views.

## What you get

- **Cross-Camera Global ID Fusion**: Combines homography ground projection, Mahalanobis $\chi^2$ gating, and OSNet Re-ID appearance similarity (`0.8411` IDF1 on the 5-situation calibrated fusion benchmark).
- **Zero-Torch Slim Runtime**: Prebuilt ARM64 containers (`jetson-v1.0.0` / `rk-v1.0.0`) without PyTorch or Ultralytics, holding peak RSS to `602–774 MB` in 4-camera offline benchmarks.
- **Bilingual SenseCraft Console**: Exposes port `8000` (`0.0.0.0` by default for LAN access; set `API_HOST=127.0.0.1` for localhost-only or place behind a firewall/reverse proxy) serving the 4-camera web console, camera preview endpoints, and WebSocket/REST trajectory feeds.

## Where it fits

- Retail stores, shopping mall atriums, exhibition halls, and transit concourses that already have fixed RTSP cameras and need floor-wide visitor paths rather than isolated doorway counts.

## Usage Notes

- Place the target board's detector and `models/reid/` OSNet weights into the deployment workspace's `models/` directory, and update `configs/cameras_enhanced.yaml` with your RTSP camera URLs (avoid embedding credentials in logged URLs when possible) and homography matrices before starting.
- Video streams remain on the local edge host; port `8000` serves the web console, camera preview endpoints, and structured trajectory APIs.
