## What it does

> **Non-Commercial PoC Notice**: The bundled model weights are trained on `Bus Violence` (`CC BY-NC 4.0`) and `RWF-2000` (non-commercial research license). This package is provided strictly for **non-commercial PoC / evaluation**. Replace weights with commercially licensed data before commercial deployment.

Detects physical altercations on public buses and outdoor CCTV using a two-stage pipeline: Stage 1 (`YOLO11n`, static 640×640) detects persons and checks close-proximity interaction; Stage 2 (8-frame stacked `MobileNetV3-Small`, static 1×24×224×224) scores fight probability before debounced 1 Hz `violence.alert/1` MQTT publishing.

## What you get

- **Two-stage false-alarm suppression**: Crowded bus boarding with close proximity (`fight_prob = 0.06`) stays `NORMAL` while real aisle fights (`fight_prob = 1.00`) trigger `VIOLENCE ALERT`.
- **Cross-accelerator parity**: Identical `violence_core` logic across RK3576, RK3588, and Jetson Orin NX.
- **SenseCraft Web Showcase**: Bilingual (`zh`/`en`) live video overlay, 4 KPI cards, and per-person normalized coordinate table.

## Where it fits

- Public transit bus cabins (corner & fisheye cameras) — PoC evaluation
- Outdoor plazas and transit stations — PoC evaluation

## How well it works

> **Important**: Not a life-safety certification or commercial security product.

| Metric | Value | Conditions | Source |
|---|---|---|---|
| Stage-1 `person` mAP@50 | 0.915 | Bus Violence + RWF-2000 val (3,163 frames) | Measured in this work |
| Stage-2 8-frame clip accuracy | 85.69% (569/664) | Bus Violence + RWF-2000 video-level split val | Measured in this work |
| Real bus fight vs normal clip | 1.00 vs 0.06 | `VIOLENCE_58.mp4` vs `NONVIOLENCE_100.mp4` | Measured in UI |

## Output Interfaces

| Interface | Endpoint / Topic | Schema |
|---|---|---|
| MQTT | `vision/violence/<device_id>/<stream_id>` | `violence.alert/1` (1 Hz batch) |
| Web UI | `http://<host>:8081/` | SenseCraft Web Monitor (`zh` / `en`) |

## Deployment Comparison

- **RK3576 / RK3588**: Use Rockchip NPU edge boxes (`librknnrt.so` bind-mounted from host).
- **Jetson Orin NX**: Use TensorRT FP16 engines compiled on the target Jetson.

## Usage Notes

- `max_dist_pct` defaults to `35.0` for wide bus-cabin fisheye views; tighten to `18.0–22.0` for narrow outdoor corridors.

## Licensing note

- Trained on `Bus Violence` (Zenodo `10.5281/zenodo.7044203`, `CC BY-NC 4.0`) and `RWF-2000` (non-commercial research). **Non-Commercial PoC only.**
