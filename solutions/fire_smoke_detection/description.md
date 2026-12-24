## What it does

Takes an RTSP IP camera stream (or local MP4 feed), detects `smoke` and `fire` in real time, applies temporal debouncing, and publishes `fire_smoke.alert/1` JSON messages over MQTT alongside a SenseCraft Web Monitor.

## What you get

- **Drop-in RTSP camera integration**: Connects directly to existing IP cameras without cloud round-trips.
- **Night glare suppression**: Trained on D-Fire with hard negatives and gated by consecutive-frame confirmation (`min_hits=5` in `window_size=8`).
- **SenseCraft Web Showcase**: Bilingual (`zh`/`en`) live video overlay, 4 KPI cards, and per-detection normalized coordinate table.

## Where it fits

- Outdoor campuses, warehouses, and storage yards
- Transit hubs, garages, and tunnel entrances

## How well it works

> **Important**: This reference design is **not a life-safety or certified fire-alarm system**. Always keep certified physical smoke/heat detectors in place.

| Metric | Value | Conditions | Source |
|---|---|---|---|
| Validation mAP@50 (all) | 0.786 | D-Fire val (1,722 images, 80 epochs, 640×640) | Measured in this work |
| Validation Precision / Recall | 0.807 / 0.706 | D-Fire val (1,722 images, 80 epochs) | Measured in this work |
| Single-frame parity (RK3576 / RK3588 / Orin NX) | 5 fire + 1 smoke | Same D-Fire val frame (`smoke` 0.874 / 0.874 / 0.873) | Measured on hardware |
| Runtime inference on reComputer J40 (`0.1.0-ippfix`) | 9.9 ms avg (median 9.35 ms, ~4.5 fps under 5 fps UI cap) | 1280×720 input, TensorRT 10.3 FP16 640×640; first-boot engine build 174 s, warm restart 12 s | Measured on hardware |
| Runtime inference on reComputer RK3576 (`0.1.0-ippfix`) | 96.0 ms avg (median 94.6 ms, ~3.0–3.1 fps) | 1280×720 input, RKNN 2.3.2 FP16 640×640; cold start 5 s | Measured on hardware |

## Output Interfaces

| Interface | Preset | Endpoint / Topic | Schema |
|---|---|---|---|
| MQTT | `ip_camera_box` / `ai_camera` (optional on camera) | `vision/fire-smoke/<device_id>/<stream_id>` | `fire_smoke.alert/1` (batched JSON) |
| Web UI | `ip_camera_box` | `http://<host>:8082/` | SenseCraft Web Monitor (`zh` / `en`) |
| Camera OSD | `ai_camera` (`reCamera Pro`) | `https://<camera-ip>/` | On-camera App Center status & live bounding-box overlay |
| Health Check | `ai_camera` (`reCamera 2002`) | `http://127.0.0.1:8099/healthz` | Runtime JSON readiness (`status`, `frames`, `infer_failed`, `mqtt_connected`) |
| Loopback Snapshot | `ai_camera` (`reCamera 2002`) | `http://127.0.0.1:8099/snapshot.jpg` | Loopback JPEG frame (or `/preview/<stream_id>.jpg`) |

## Deployment Comparison

- **IP Camera + Edge AI Box (`ip_camera_box`)**:
  - **reComputer RK3576 / RK3588**: Use Rockchip NPU edge boxes (`librknnrt.so` `2.3.2` bind-mounted read-only from host). End-to-end `0.1.0-ippfix` deployment (demo fallback, live RTSP, `./data` persistence, Web UI, MQTT) verified on reComputer RK3576.
  - **reComputer J40 / J30 (Jetson Orin NX / Orin Nano)**: Use TensorRT 10.3 FP16 compiled directly on the target Jetson (`libcudart.so` + JetPack 6 read-only host CUDA/TRT mounts). End-to-end `0.1.0-ippfix` deployment verified on reComputer J40; reComputer J30 uses the same Jetson compose stack (tagged `verified: [hardware]` in `solution.yaml`, JetPack 6.2 CUDA/TRT/cuDLA packages verified identical to J40; J30 `0.1.0-ippfix` throughput benchmark to be added).
- **Smart AI Camera (`ai_camera`)**:
  - **reCamera Pro (`vision-generic` 0.1.1)**: Run INT8 fire & smoke detection (`fire_smoke_yolo11n.rv1126b.int8.rknn`) and `temporal_debounce` directly on the RV1126B NPU via App Center, publishing `fire_smoke.alert/1` over MQTT without an external compute host. Hardware end-to-end verification on reCamera Pro is pending.
  - **reCamera 2002 (`vision-edge`)**: Run INT8 fire & smoke detection and `temporal_debounce` directly on the camera, publishing the same `fire_smoke.alert/1` MQTT payload without a separate compute box (tagged `verified: [hardware]` in `solution.yaml`).

## Usage Notes

- Keep camera tilt stable; extreme backlight or direct headlights may still require adjusting `conf_threshold` or `min_hits`.

## Licensing note

- Model trained on `Stevebirth/fire-ulm-dfire` (originally `gaia-solutions-on-demand/DFireDataset`, `CC0-1.0` with third-party image disclaimer).
