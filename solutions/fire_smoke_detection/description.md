## What it does

Takes an RTSP IP camera stream (or local MP4 feed) on an edge AI host, detects `smoke` (class 0) and `fire` (class 1) with a static 640×640 YOLO11n model, applies sliding-window temporal debouncing, and publishes 1 Hz `fire_smoke.alert/1` JSON messages over MQTT alongside a SenseCraft Web Monitor.

## What you get

- **Cross-accelerator parity**: Identical `fire_smoke_core` debouncing and payload builder across RK3576, RK3588, and Jetson Orin NX.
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

## Output Interfaces

| Interface | Endpoint / Topic | Schema |
|---|---|---|
| MQTT | `vision/fire-smoke/<device_id>/<stream_id>` | `fire_smoke.alert/1` (1 Hz batch) |
| Web UI | `http://<host>:8082/` | SenseCraft Web Monitor (`zh` / `en`) |

## Deployment Comparison

- **RK3576 / RK3588**: Use Rockchip NPU edge boxes (`librknnrt.so` bind-mounted from host).
- **Jetson Orin NX**: Use TensorRT FP16 compiled directly on the target Jetson (`libcudart.so` via NVIDIA runtime).

## Usage Notes

- Keep camera tilt stable; extreme backlight or direct headlights may still require adjusting `conf_threshold` or `min_hits`.

## Licensing note

- Model trained on `Stevebirth/fire-ulm-dfire` (originally `gaia-solutions-on-demand/DFireDataset`, `CC0-1.0` with third-party image disclaimer).
