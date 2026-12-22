# Deployment Guide: Aquaculture Crayfish Behavior & Fighting Recognition

Deploy real-time edge AI crayfish fight/harassment detection, sex classification, and cannibalism risk monitoring on Seeed reCamera.

---

## Preset: Smart AI Camera {#ai_camera}

Autonomous on-camera aquaculture monitoring — select **reCamera Pro** (RV1126B 3 TOPS NPU, full 4-stage funnel with 8-frame temporal verification mosaic and multi-frame sex voting) or **reCamera 2002** (SG2002 1 TOPS TPU, compact PoE camera running native C++ detection and proximity aggression triage).

## Step 1: Deploy Crayfish Behavior App {#deploy_crayfish type=recamera_pro_app required=true config=devices/recamera_pro.yaml}

Choose your camera mode below to deploy the matching edge pipeline to **reCamera Pro** (App Center) or **reCamera 2002** (native C++ over SSH).

### Troubleshooting

| Symptom | Fix |
|---|---|
| Wrong deployment fields shown | Select the mode below that matches your camera hardware (**reCamera Pro** for HTTPS App Center or **reCamera 2002** for SSH). |
| Cannot reach camera IP | Confirm the camera is powered on and connected to the same LAN (or USB default `192.168.42.1`). |

### Mode: reCamera Pro (High-Res) {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/recamera_pro.yaml default=true}

The deployer inspects App Center on the reCamera Pro, uploads and installs the official signed package (`crayfish-fight-v0.1.2-core.tar.gz`), applies the selected proximity factor, and activates it.

### Prerequisites

1. Connect reCamera Pro to your local network router via Ethernet, or connect via USB-C to your workstation.
2. Ensure the device IP is reachable (default HTTPS on port 443 with self-signed certificate).
3. Enter your web console credentials (default user: `admin`) and select your desired proximity factor for aggression triage.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Login rejected or connection refused | The step logs in to the web console on HTTPS port 443 with the `admin` account. Check the device IP and the web console password. |
| App is not active after the step finishes | The deployer waits up to 90 s for activation. Confirm the computer can download the package (`crayfish-fight-v0.1.2-core.tar.gz`), then run the step again. |
| Browser shows a certificate warning | The camera uses a self-signed certificate on port 443; continue to the page. |

### Mode: reCamera 2002 (Standard) {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/recamera_2002.yaml}

Installs native `crayfish_det_cv181x_bf16.cvimodel` alongside the C++ inference and alert daemon (`crayfish-behavior`) on reCamera 2002 over SSH.

### Prerequisites

1. Connect reCamera 2002 via USB (default IP `192.168.42.1`) or Ethernet/PoE on the same LAN.
2. Default SSH login: user `recamera`, password `recamera.1` (pre-filled in the form) or `recamera` (`recamera.2` on earlier firmware).
3. Camera exclusivity: active conflicting video pipelines are automatically managed.

### Troubleshooting

| Symptom | Fix |
|---|---|
| SSH connection fails | Over USB use `192.168.42.1`; over Wi-Fi or Ethernet use the IP shown by your router. The SSH user is `recamera`. |
| Password rejected | Try `recamera.1` (pre-filled in the form) or `recamera`; earlier firmware uses `recamera.2`. |
| No video or detections after deployment | Only one camera pipeline runs at a time. Reboot the camera and run the step again. |

---

## Step 2: Verify Video Stream {#verify_stream type=video_stream required=true verify=true}

Verify live video streaming and real-time crayfish behavior recognition overlay.

### Deployment Complete

- **reCamera Pro:** Open `https://<camera-ip>/` in your browser and verify real-time crayfish detection bounding boxes, proximity interaction triggers, and 4-stage behavioral classification events.
- **reCamera 2002:** Open `http://<camera-ip>/` in your browser and confirm live video stream display with detected crayfish bounding boxes and proximity alerts.
