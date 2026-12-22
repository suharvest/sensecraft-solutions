## What This Solution Does

Monitor driver or night-shift operator alertness directly on **reCamera 2002**. A two-stage native C++ pipeline detects faces (`yolov8n_face`) and extracts 468 facial landmarks (`face_landmark`) on the SG2002 TPU to compute Eye Aspect Ratio (EAR), PERCLOS eye-closure percentage, and Mouth Aspect Ratio (MAR) yawn frequency — publishing structured fatigue events over MQTT with all inference running locally and no cloud video upload.

## Key Benefits

| Benefit | Details |
|---------|---------|
| Local inference, no cloud upload | All face and landmark processing runs on-device without cloud APIs; authorized local viewers can still inspect the LAN console or RTSP stream (`:8554/live0`) during framing and verification |
| Tunable EAR & MAR thresholds | Select low, default, or high sensitivity for eye closure (`0.18 / 0.21 / 0.25`) and yawning (`0.75 / 0.65 / 0.55`) directly in the deployment form |
| Works without cloud or external GPU | Runs standalone on reCamera 2002 over USB, Wi-Fi, or PoE — ideal for cabins, substations, and guard posts |
| Open MQTT alert integration | Connect downstream buzzers, cab relays, fleet telematics, or Home Assistant automations via standard MQTT on port `1883` |

## Use Cases

| Scenario | How It Helps |
|----------|--------------|
| Commercial & industrial vehicle cabins (DMS) | Provide assistive drowsiness reminders for forklifts, yard trucks, and mining/agricultural equipment |
| Night-shift control rooms & electrical substations | Alert supervisors or trigger local desk chimes when a solo watch operator nods off |
| Safety research & classroom ergonomics | Stream real-time EAR/MAR/PERCLOS telemetry into local dashboards without uploading personal video |

## Requirements & Usage Notes

### Hardware & Mounting

- **Supported camera:** reCamera 2002 (`facemesh-reader` 0.4.0 native C++ package). reCamera Pro is not included in this package yet.
- **Mounting:** Position the camera 0.5–1.5 m in front of the operator's face with minimal steering-wheel or monitor occlusion.
- **Lighting:** Standard RGB optics require adequate cabin or room illumination; heavy dark sunglasses or severe nighttime darkness degrade landmark tracking.

### Safety & Integration Boundary

- **Assistive alert only — not a certified automotive or life-safety system.** Do not rely on this software alone for regulatory DMS compliance or safety-critical interlocks; always pair with site validation and human oversight.
- **LAN MQTT & RTSP exposure:** The SG2002 deployment form configures `mqtt_host` and `mqtt_port` only (no MQTT username/password fields) and never alters `/etc/mosquitto/mosquitto.conf`. Use `mqtt_host=localhost` to publish locally on the camera, or point `mqtt_host` to an external LAN MQTT broker. The camera also exposes local RTSP (`:8554/live0`) for bench framing. For production or shared networks, isolate the camera VLAN and use a LAN MQTT bridge if upstream broker authentication is required.
