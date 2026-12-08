# Eldercare Safety Monitor Deployment Guide

Deploy an all-in-one edge eldercare safety monitoring system on reCamera Pro, integrating visual pose-based fall detection and offline voice distress recognition for zero-latency local alerts.

---

## Preset: reCamera Pro {#recamera_pro}

A single reCamera Pro camera performs video capture, YOLO11n-Pose estimation, SenseVoice offline speech recognition, and event dispatch.

## Step 1: Check or Update Camera Firmware {#firmware_recamera_pro type=manual required=false config=devices/recamera_pro_firmware.yaml}

Only needed if your camera has no App Center yet. Official firmware V1.3.4 includes it.

### What to check

- If the camera's page (`https://<device-ip>/`) already shows **App Center**, skip this step.
- **Devices → Embedded → reCamera Pro**: enter the camera's address (`192.168.42.1` over USB) and its web console password, then **Check/Update Firmware**.
- If an update is available, about 1.4 GB is downloaded and you confirm before it installs; the camera then reboots — keep it powered.
- Apps and data in `/userdata` are kept. There is no rollback to the previous version.

### Troubleshooting

| Symptom | Action |
|---|---|
| Login fails | Use the password of the `admin` account on the camera's web console |
| Cannot reach the camera | Check the address: this computer must be able to open the camera's web page |
| "Already up to date" | Reload the camera's web console; continue to Step 2 once App Center is visible |
| App Center still missing afterwards | Reload the page; the camera needs a moment after its reboot |

## Step 2: Deploy Eldercare Monitor {#deploy_recamera_pro_eldercare type=recamera_pro_app required=true config=devices/recamera_pro_eldercare.yaml}

The deployer inspects App Center on the device. If the app is missing, it automatically downloads and uploads the official signed package (`eldercare-monitor-0.1.5-arm64.tar.gz` and companion `.sig`), verifies and installs it, then configures and activates it.

### Deployment Notes

- **Single active app**: Activating this app stops any previously running app.
- **MQTT is optional**: Leave it empty to inspect results on the device web page; provide a host to forward alerts to Home Assistant or IoT brokers.
- Authentication uses the camera's **web console credentials** (default `admin`/`admin`).

### Troubleshooting

| Symptom | Action |
|---|---|
| Login rejected | Repeated wrong passwords lock your IP. Verify web credentials before retrying |
| Signature verification error | Verify the presence and integrity of `eldercare-monitor-0.1.5-arm64.tar.gz.sig` |
| No detections on startup | Check application logs in App Center to ensure the camera sensor is not held by another process |

### Target {#recamera_pro_device type=remote device_name="reCamera Pro" config=devices/recamera_pro_eldercare.yaml}

## Step 3: View Eldercare Monitor Dashboard {#verify_eldercare type=web_dashboard required=false config=devices/verify_eldercare.yaml}

Open the camera web console to observe skeleton pose overlays and voice recognition logs.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Page does not open | Use `https://<device-ip>/` and sign in with the web console account. Accept the self-signed certificate warning. |
| No alert is received over MQTT | MQTT is optional in Step 2; if the broker host was left empty, alerts only appear on the device page. Otherwise check the broker host and port (default 1883). |

### Deployment Complete

- Navigate to `https://<device-ip>/`.
- Select Eldercare Monitor in App Center to inspect live skeleton pose tracking and voice distress logs.
- When a fall occurs or a distress phrase ("Help", "救命") is spoken, an alarm is triggered immediately and published over MQTT.

### Target {#verify_eldercare_device type=remote device_name="reCamera Pro" config=devices/verify_eldercare.yaml}
