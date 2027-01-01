## What it does

Detects physical altercations on public buses and outdoor CCTV using a two-stage pipeline: Stage 1 detects persons and checks close-proximity interaction; Stage 2 scores temporal fight probability before debounced `violence.alert/1` MQTT publishing.

## What you get

- **Fight alerts over MQTT**: a recorded bus fight scores `0.98–1.00` and raises `VIOLENCE ALERT`.
- **Drop-in RTSP camera integration**: Connects directly to onboard bus or outdoor CCTV streams without cloud round-trips.
- **SenseCraft Web Showcase**: Bilingual (`zh`/`en`) live video overlay, 4 KPI cards, and per-person normalized coordinate table.

## Where it fits

- Public transit bus cabins (corner & fisheye cameras)
- Outdoor plazas and transit stations

## How well it works

> **Important**: For demonstration only. **Normal scenes raise false alerts**: in our test a recording of an ordinary bus ride kept the alert on the whole time. Do not use it to trigger actions or to call staff. Not a life-safety certification or commercial security product.

| Metric | Value | Conditions | Source |
|---|---|---|---|
| Stage-1 `person` mAP@50 | 0.915 | Bus Violence + RWF-2000 val (3,163 frames) | Measured in this work |
| Stage-2 8-frame clip accuracy | 85.69% (569/664) | Bus Violence + RWF-2000 video-level split val | Measured in this work |
| Recorded bus fight | Fight probability 0.98–1.00, alert raised | RK3588, looped 1.6 s clip | Measured in this work |
| Recorded normal bus ride | **False alert during all 40 s** | RK3588, looped 1.6 s clip | Measured in this work |

## Output Interfaces

| Interface | Endpoint / Topic | Schema |
|---|---|---|
| MQTT | `vision/violence/<device_id>/<stream_id>` | `violence.alert/1` (batched JSON) |
| Web UI | `http://<host>:8081/` | SenseCraft Web Monitor (`zh` / `en`) |

## Deployment Comparison

- **RK3576 / RK3588**: Use Rockchip NPU edge boxes (`librknnrt.so` bind-mounted from host).
- **Jetson Orin NX**: Use TensorRT FP16 engines compiled on the target Jetson.

## Usage Notes

- `max_dist_pct` defaults to `35.0` for wide bus-cabin fisheye views; tighten to `18.0–22.0` for narrow outdoor corridors.

## Licensing note

- Training data: `Bus Violence` (Zenodo `10.5281/zenodo.7044203`, `CC BY-NC 4.0`) and `RWF-2000` (non-commercial research terms).
- Stage-1 detector: YOLO11n (Ultralytics, `AGPL-3.0`).
- Model licence: non-commercial (CC BY-NC). The bundled models are for evaluation only and must not be used commercially. Before commercial use, retrain them on your own site data and clear the Ultralytics licence; contact us.
