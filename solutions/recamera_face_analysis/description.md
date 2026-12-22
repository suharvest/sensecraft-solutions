## What This Solution Does

Measure anonymous audience demographics and expression trends directly on **reCamera 2002** while keeping faces blurred on the outgoing video stream. The native C++ `face-analysis` pipeline runs three on-device models on the SG2002 TPU — `yolov8n_face` (face detection), `fairface` (age bracket and gender estimation), and `enet_b0_8_best_afew` (expression classification) — emitting only structured anonymous JSON over MQTT.

## Key Benefits

| Benefit | Details |
|---------|---------|
| Privacy blur enabled by default | Detected faces are blurred directly on the camera's RTSP stream (`enable_blur=true`), reducing exposure of identifiable faces downstream (note: masking is detection-dependent, so heavily occluded, backlit, or off-angle faces that are not detected will not be blurred) |
| Anonymous attribute analytics — not identity recognition | Extracts aggregate age-group, gender, and emotion labels with no face database, no identity matching, and no cloud biometric upload |
| All-in-one single-camera deployment | Runs three neural models natively on reCamera 2002 without an external GPU server |
| Direct MQTT integration | Streams anonymous audience metrics to CMS triggers, digital signage players, retail BI backends, or Home Assistant on port `1883` |

## Use Cases

| Scenario | How It Helps |
|----------|--------------|
| Digital Out-of-Home (DOOH) & smart signage | Measure viewer count, demographic mix, and engagement expressions to evaluate ad creatives locally |
| Privacy-compliant retail & exhibition booths | Gather anonymous visitor demographics without storing raw facial images or enrolling identities |
| Interactive kiosks | Adapt on-screen language, UI layouts, or promotional loops in response to live MQTT events |

## Requirements & Usage Notes

### Hardware & Framing

- **Supported camera:** reCamera 2002 (`face-analysis` 0.5.3 native C++ package). reCamera Pro is not included in this package yet.
- **Placement:** Mount near eye level beside the display or doorway (1–3 m viewing distance) with even frontal lighting.

### Privacy, Scope & Accuracy Notes

- **Not for access control or identity verification:** This solution analyzes anonymous demographic attributes only. For enrolled identity recognition and door access control, use the dedicated `unmanned_store_access` solution.
- **Compliance & accuracy:** Demographic and expression models (`fairface`, `enet_b0_8_best_afew`) provide statistical estimates whose accuracy varies with lighting, occlusion, and viewing angle. Verify local privacy regulations and signage disclosure requirements before deploying in public spaces.
- **LAN MQTT exposure:** The SG2002 deployment form configures `mqtt_host` and `mqtt_port` only (no MQTT username/password fields) and never alters `/etc/mosquitto/mosquitto.conf`. Use `mqtt_host=localhost` to publish locally on the camera, or point `mqtt_host` to an external LAN MQTT broker. For production or shared networks, isolate the camera VLAN and use a LAN MQTT bridge if upstream broker authentication is required.
