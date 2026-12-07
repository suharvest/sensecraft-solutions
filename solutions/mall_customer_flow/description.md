## What it does

Runs multi-camera pedestrian tracking and floor-plan spatial fusion on a single edge host. Existing RTSP IP cameras stream to `recomputer_j30` / `recomputer_j40` (NVIDIA TensorRT FP16) or `recomputer_rk3588` / `recomputer_rk3576` (Rockchip RKNNLite NPU), maintaining continuous global visitor IDs across overlapping and blind-zone views.

## What you get

- **Cross-Camera Global ID Fusion**: Combines homography ground projection, Mahalanobis $\chi^2$ gating, and OSNet Re-ID appearance similarity (`0.8411` IDF1 on the 5-camera calibrated fusion benchmark).
- **Zero-Torch Slim Runtime**: Prebuilt ARM64 containers (`jetson-v1.0.0` / `rk-v1.0.0`) without PyTorch or Ultralytics, holding peak RSS to `602–774 MB` in 4-camera offline benchmarks.
- **Bilingual SenseCraft Console**: Exposes port `8000` with a 4-camera video wall, synchronized floor-plan trajectory map, per-stage latency telemetry, and WebSocket/REST trajectory feeds.

## Where it fits

- Retail stores, shopping mall atriums, exhibition halls, and transit concourses that already have fixed RTSP cameras and need floor-wide visitor paths rather than isolated doorway counts.

## Usage Notes

- Place the target board's detector and OSNet Re-ID weights under `./models/` and configure RTSP camera URLs plus homography matrices in `./configs/cameras_enhanced.yaml` before starting the container.
- Video streams remain on the local edge host; only structured trajectory data is served on port `8000`.
