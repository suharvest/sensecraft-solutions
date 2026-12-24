## What This Solution Does

Measure anonymous audience demographics directly on **reCamera Pro**, **reCamera 2002**, or an existing IP camera paired with a **reComputer J40 / J30 / RK3588 / RK3576** Edge AI Box while keeping faces blurred on the outgoing video stream by default. On reCamera Pro and Edge AI Box targets, a commercially clean two-stage neural cascade runs `YuNet-640` (face detection) and `FairFace-R34` (age bracket, gender, and race estimation) with optional Gaussian face blur; on reCamera 2002, the native C++ `face-analysis` package runs `yolov8n_face`, `fairface`, and `enet_b0_8_best_afew` on the SG2002 TPU — emitting only structured anonymous JSON over MQTT.

## Key Benefits

| Benefit | Details |
|---------|---------|
| Privacy blur enabled by default | Detected faces are blurred directly on the outgoing preview or RTSP stream (`enable_blur=true`), reducing exposure of identifiable faces downstream (note: masking is detection-dependent, so heavily occluded, backlit, or off-angle faces that are not detected will not be blurred) |
| Anonymous attribute analytics — not identity recognition | Extracts aggregate demographic labels with no face database, no identity matching, and no cloud biometric upload |
| Flexible AI Camera or Edge AI Box deployment | Run standalone on reCamera Pro / reCamera 2002, or connect existing RTSP cameras to a reComputer J40 / J30 (TensorRT FP16) or RK3588 / RK3576 (RKNN FP16) |
| Direct MQTT integration | Streams anonymous audience metrics to CMS triggers, digital signage players, retail BI backends, or Home Assistant on port `1883` |

## Use Cases

| Scenario | How It Helps |
|----------|--------------|
| Digital Out-of-Home (DOOH) & smart signage | Measure viewer count and demographic mix to evaluate ad creatives locally |
| Privacy-compliant retail & exhibition booths | Gather anonymous visitor demographics without storing raw facial images or enrolling identities |
| Interactive kiosks | Adapt on-screen language, UI layouts, or promotional loops in response to live MQTT events |

## Requirements & Usage Notes

### Hardware & Framing

- **Supported hardware:** reCamera Pro (App Center `face-analysis` 0.3.0, YuNet-640 + FairFace-R34 FP16), reCamera 2002 (native C++ `face-analysis` 0.6.4), or IP Camera + Edge AI Box (`reComputer J40 / J30` TensorRT FP16, `reComputer RK3588 / RK3576` RKNN FP16).
- **Speed on reCamera 2002** (`face-analysis` 0.6.4): 10 results per second with nobody in view, which is the limit set for inference. With one person in view, about 5 with Privacy Blur on (the default) and about 6 with it off. Measured on one camera with OS 0.2.2; the one-person figures used recorded video fed to the app, not a live person.
- **Placement:** Mount near eye level beside the display or doorway (1–3 m viewing distance) with even frontal lighting.

### Privacy, Scope & Accuracy Notes

- **Not for access control or identity verification:** This solution analyzes anonymous demographic attributes only. For enrolled identity recognition and door access control, use the dedicated `unmanned_store_access` solution.
- **Compliance & accuracy:** Demographic models provide statistical estimates whose accuracy varies with lighting, occlusion, and viewing angle. Verify local privacy regulations and signage disclosure requirements before deploying in public spaces.
- **LAN MQTT & HTTP exposure:** On reCamera 2002, the deployment form configures `mqtt_host` and `mqtt_port` only (no MQTT username/password fields) and never alters `/etc/mosquitto/mosquitto.conf`. On reCamera Pro, leave `mqtt_host` empty for local preview only or configure an authenticated external MQTT broker. On Edge AI Box targets, both the bundled Mosquitto broker (`127.0.0.1:1883`) and the read-only commissioning console (`127.0.0.1:8080`) bind strictly to loopback by default (use SSH port forwarding remotely, or explicitly set `HTTP_BIND_HOST` in `.env` on an isolated VLAN); point `mqtt.host` in `config/config.json` to an authenticated external broker for remote BI consumers.
- **Attribute model attribution:** Age, gender and race estimates use FairFace by Kimmo Kärkkäinen and Jungseock Joo (WACV 2021), converted for each device. The official repository states [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) in its data section only and gives no separate licence for the code or weights. Sources: [NOTICE](https://github.com/Seeed-Solution/edge-face-runtime/blob/main/NOTICE).

## Source Code

Edge AI box: [edge-face-runtime](https://github.com/Seeed-Solution/edge-face-runtime) · reCamera Pro: [face-analysis](https://github.com/Seeed-Studio/recamera-pro-ext-api/tree/main/apps/face-analysis) · reCamera 2002: [face-analysis](https://github.com/suharvest/sscma-example-sg200x/tree/main/solutions/face-analysis)
