## What it does

Runs multi-camera pedestrian tracking and floor-plan spatial fusion on a single edge host. Existing RTSP IP cameras stream to reComputer J30 / J40 (NVIDIA TensorRT FP16) or reComputer RK3588 / RK3576 (Rockchip RKNNLite NPU), maintaining continuous global visitor IDs across overlapping and blind-zone views.

## What you get

- **Cross-Camera Global ID Fusion**: Combines homography ground projection, Mahalanobis $\chi^2$ gating, and **OpenVINO `person-reidentification-retail-0287`** Re-ID (`0.8411` IDF1 on the 5-situation calibrated fusion benchmark; calibrated default `reid_threshold=0.25`, with zero-weight `REID_BACKEND=histogram` fallback at `0.90`).
- **Zero-Torch Slim Runtime**: Prebuilt ARM64 containers (`jetson-v1.0.3` / `rk-v1.0.3`) running Apache-2.0 **YOLOX-Tiny** without PyTorch or Ultralytics, auto-downloading verified models and CC0 demo clips on deployment.
- **Bilingual SenseCraft Console**: Exposes port `8000` (`127.0.0.1` by default; set `API_HOST=0.0.0.0` on a trusted LAN or behind a reverse proxy) serving the multi-camera web console, camera preview endpoints, and WebSocket/REST trajectory feeds.

## Where it fits

- Retail stores, shopping mall atriums, exhibition halls, and transit concourses that already have fixed RTSP cameras and need floor-wide visitor paths rather than isolated doorway counts.

## Usage Notes

- **Offline Demo Disclosure**: The bundled default offline demo splits a single CC0 wide-angle clip into 3 spatially overlapping virtual sub-cameras (44%–50% overlap) with exact projective homographies to demonstrate real cross-camera merging and continuous floor trajectories out of the box. For production deployments, replace with live multi-angle RTSP streams and site homography calibration.
- Video streams remain on the local edge host; port `8000` serves the web console, camera preview endpoints, and structured trajectory APIs.
