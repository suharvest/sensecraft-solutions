## What This Solution Does

Monitor driver or night-shift operator alertness locally on **reCamera Pro**, **reCamera 2002**, or an existing IP camera paired with a **reComputer J40 / J30 / RK3588 / RK3576** Edge AI Box. A multi-stage pipeline detects faces (`YuNet-640` on Pro/Boxes, `yolov8n_face` on 2002), extracts 468 facial landmarks (`FaceMesh-468`), and on Edge AI Box targets also estimates 3D head pose (`6DRepNet`) to compute Eye Aspect Ratio (EAR), PERCLOS eye-closure percentage, Mouth Aspect Ratio (MAR) yawn frequency, and nodding/distraction states — publishing structured fatigue events over MQTT with no cloud video upload.

## Key Benefits

| Benefit | Details |
|---------|---------|
| Local inference, no cloud upload | All face, landmark, and head-pose processing runs locally without cloud APIs; authorized LAN viewers can still inspect the commissioning page or RTSP stream during framing and verification |
| Tunable EAR & MAR thresholds | Select low, default, or high sensitivity for eye closure (`0.18 / 0.21 / 0.25`) and yawning (`0.75 / 0.65 / 0.55`) directly in the deployment form across AI Camera and Edge AI Box targets |
| Flexible AI Camera or Edge AI Box deployment | Run standalone on reCamera Pro / reCamera 2002, or connect existing cabin/console RTSP cameras to reComputer J40 / J30 (TensorRT FP16) or RK3588 / RK3576 (RKNN FP16) with 6DRepNet head pose |
| Open MQTT alert integration | Connect downstream buzzers, cab relays, fleet telematics, or Home Assistant automations via standard MQTT on port `1883` |

## Use Cases

| Scenario | How It Helps |
|----------|--------------|
| Commercial & industrial vehicle cabins (DMS) | Provide assistive drowsiness reminders for forklifts, yard trucks, and mining/agricultural equipment |
| Night-shift control rooms & electrical substations | Alert supervisors or trigger local desk chimes when a solo watch operator nods off |
| Safety research & classroom ergonomics | Stream real-time EAR/MAR/PERCLOS and head-pose telemetry into local dashboards without uploading personal video |

## Requirements & Usage Notes

### Hardware & Mounting

- **Supported hardware:** reCamera Pro (App Center `facemesh-reader` 0.2.0, YuNet-640 + FaceMesh-468 FP16), reCamera 2002 (native C++ `facemesh-reader` 0.4.2), or IP Camera + Edge AI Box (`reComputer J40 / J30` TensorRT FP16, `reComputer RK3588 / RK3576` RKNN FP16 with 6DRepNet head pose).
- **Speed on reCamera 2002** (`facemesh-reader` 0.4.2): about 10 results per second, the limit set for inference, with nobody or one person in view. If Privacy masking is turned on in the camera console, about 4.5 with one person in view; it is off unless you turn it on. Measured on one camera with OS 0.2.2; the one-person figures used recorded video fed to the app, not a live person.
- **Mounting:** Position the camera 0.5–1.5 m in front of the operator's face with minimal steering-wheel or monitor occlusion.
- **Lighting:** Standard RGB optics require adequate cabin or room illumination; heavy dark sunglasses or severe nighttime darkness degrade landmark tracking.

### Safety & Integration Boundary

- **Assistive alert only — not a certified automotive or life-safety system.** Do not rely on this software alone for regulatory DMS compliance or safety-critical interlocks; always pair with site validation and human oversight.
- **LAN MQTT, HTTP & RTSP exposure:** On reCamera 2002, the deployment form configures `mqtt_host` and `mqtt_port` only (no MQTT username/password fields) and never alters `/etc/mosquitto/mosquitto.conf`. On reCamera Pro, leave `mqtt_host` empty for local preview only or configure an authenticated external MQTT broker. On Edge AI Box targets, both the bundled Mosquitto broker (`127.0.0.1:1883`) and the read-only commissioning console (`127.0.0.1:8080`) bind strictly to loopback by default (use SSH port forwarding remotely, or explicitly set `HTTP_BIND_HOST` in `.env` on an isolated VLAN); point `mqtt.host` in `config/config.json` to an authenticated external broker for remote alerting consumers.
- **Head pose model terms (Edge AI Box):** The 6DRepNet code is MIT licensed. Its weights were trained on 300W-LP, which is derived from 300-W; the [300-W website](https://ibug.doc.ic.ac.uk/resources/300-W/) states that the data are for research purposes only and may not be used to train commercial algorithms. The model is on by default. To turn it off, set `model.headpose_path` to `""` in `config/config.json` and restart the `drowsiness` container; nodding and distraction alerts are then unavailable. Deploying again turns it back on. Sources: [NOTICE](https://github.com/Seeed-Solution/edge-face-runtime/blob/main/NOTICE).

## Source Code

Edge AI box: [edge-face-runtime](https://github.com/Seeed-Solution/edge-face-runtime) · reCamera Pro: [facemesh-reader](https://github.com/Seeed-Studio/recamera-pro-ext-api/tree/main/apps/facemesh-reader) · reCamera 2002: [facemesh-reader](https://github.com/suharvest/sscma-example-sg200x/tree/main/solutions/facemesh-reader)
