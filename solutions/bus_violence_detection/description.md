## What it does

Detects physical altercations on public buses and outdoor CCTV using a two-stage pipeline: Stage 1 detects persons and checks close-proximity interaction; Stage 2 scores temporal fight probability before debounced `violence.alert/1` MQTT publishing.

## What you get

- **Fight alerts over MQTT**: when the program rates a scene as a fight, the web monitor shows `VIOLENCE ALERT` and the MQTT message carries `alarm.active: true`. Read the limits below first.
- **Drop-in RTSP camera integration**: Connects directly to onboard bus or outdoor CCTV streams without cloud round-trips.
- **SenseCraft Web Showcase**: Bilingual (`zh`/`en`) live video overlay, 4 KPI cards, and per-person normalized coordinate table.

## Where it fits

- Public transit bus cabins (corner & fisheye cameras)
- Outdoor plazas and transit stations

## How well it works

> **Important**: For demonstration only. The bundled models must not be used commercially. Do not use the alert to trigger actions or to call staff. Not a life-safety certification or commercial security product.

**Known limits**

- **Normal scenes raise false alerts.** On RK3588, a recording of an ordinary bus ride kept the alert on for the whole 40 s test.
- **Most fights are missed.** Only 38% of 81 fight clips of 5 seconds raised an alert.
- **Alerts stay on too long.** An alert is meant to end after 5 s. Estimated from the processing speed on RK3588, it lasts about 46 s; in a 40 s recording on the device the alert was still on at the end.
- **The picture falls behind the camera.** Tested on a computer at the speed of the device, the program got through about 4 to 6 s of a live stream in 45 s, and the delay kept growing.

| Metric | Value | Conditions | Source |
|---|---|---|---|
| Stage-1 `person` mAP@50 | 0.915 | Bus Violence + RWF-2000 val (3,163 frames) | Measured in this work |
| Fight clips of 5 s that raise an alert | 38% of 81 | Validation clips, the program's own steps replayed on a computer; most source videos were also used for training | Measured in this work |
| Normal clips of 5 s that raise an alert | 8% of 80 | Same method | Measured in this work |
| Time in alert on longer normal videos | 20% of 301 s, in 4 of 8 videos | Same method; stations, streets, school halls and one bus | Measured in this work |
| Time in alert on a normal bus ride | 100% of 40 s | RK3588, looped 1.6 s training clip | Measured in this work |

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
