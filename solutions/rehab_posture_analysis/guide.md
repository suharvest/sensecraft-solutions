## Preset: Smart AI Camera {#ai_camera}

Deploy real-time 33-keypoint clinical rehabilitation posture analysis directly on **reCamera Pro** (RV1126B RKNN INT8 NPU with Result Hub v2 interactive HUD dashboard) or **reCamera 2002** (SG2002 CVI TPU INT8 with lightweight web stream and OSD).

- **Privacy:** All kinematics processing runs locally on the camera with no cloud video upload.
- **Note:** Assistive rehabilitation training tool only, not a medical diagnosis device.

## Step 1: Deploy Rehab Posture Analysis {#deploy_rehab type=recamera_pro_app required=true config=devices/recamera_pro.yaml}

Select your camera hardware mode below to install and activate the rehabilitation posture analysis pipeline.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Wrong deployment fields shown | Select the mode below matching your camera hardware (**reCamera Pro** for App Center HTTPS or **reCamera 2002** for SSH). |
| Cannot reach camera IP | Confirm the camera is powered on and reachable on your LAN (or USB default `192.168.42.1`). |

### Mode: reCamera Pro {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/recamera_pro.yaml default=true}

Install and activate the rehabilitation posture analysis application (`rehab-posture-analysis-v0.1.0-core.tar.gz`) on reCamera Pro via its native App Center runtime.

### Prerequisites

1. Connect reCamera Pro to your local network router via Ethernet, or connect via USB-C to your workstation.
2. Ensure the device IP is reachable (default HTTPS on port 443 with self-signed certificate).
3. Enter your web console credentials (default user: `admin`) and select your target rehabilitation exercise (Squat, Shoulder Abduction, Bicep Curl, or Seated Knee Extension).

### Troubleshooting

| Symptom | Fix |
|---|---|
| Login rejected or connection refused | The step logs in to the web console on HTTPS port 443 with the `admin` account. Check the device IP and the web console password. |
| Wrong exercise is running | The exercise (Squat, Shoulder Abduction, Bicep Curl, Seated Knee Extension) is set in this step; run the step again with the intended exercise. |
| Browser shows a certificate warning | The camera uses a self-signed certificate on port 443; continue to the page. |

### Mode: reCamera 2002 {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/recamera_2002.yaml}

Transfer the 33-point INT8 `.cvimodel` and launch the native C++ rehabilitation posture analysis service (`rehab-posture-analysis`) on reCamera 2002 over SSH.

### Prerequisites

1. Connect reCamera 2002 via USB (default IP `192.168.42.1`) or local Wi-Fi/Ethernet.
2. Default SSH login: user `recamera`, password `recamera.1` (pre-filled in the form) or `recamera`.
3. Camera exclusivity: active conflicting video pipelines are automatically managed.

### Troubleshooting

| Symptom | Fix |
|---|---|
| SSH connection fails | Over USB use `192.168.42.1`; over Wi-Fi or Ethernet use the IP shown by your router. The SSH user is `recamera`. |
| Password rejected | Try `recamera.1` (pre-filled in the form) or `recamera`. |
| No video or metrics after deployment | Only one camera pipeline runs at a time. Reboot the camera and run the step again. |

---

## Step 2: Open Rehab Live Dashboard {#verify_rehab type=web_dashboard required=true config=devices/verify_recamera_pro.yaml}

Select the mode matching your camera from Step 1 to open the live dashboard and verify 33-point skeletal tracking, ROM angles, and repetition counts.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Dashboard URL opens wrong protocol or route | Select the same camera mode used in Step 1 (**reCamera Pro** uses HTTPS; **reCamera 2002** uses HTTP). |
| Camera feed or landmarks missing | Confirm Step 1 completed cleanly and stand 2.0–3.5 m facing the camera with full-body visibility. |

### Mode: reCamera Pro {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/verify_recamera_pro.yaml default=true}

Open the interactive Result Hub v2 dashboard (`https://<camera-ip>/#/apps/rehab-posture-analysis`) to observe live skeletal tracking, joint angles, and real-time compensation alerts.

**Verification checklist:**
- Open `https://<camera-ip>/#/apps/rehab-posture-analysis` in your browser.
- **Patient Verification:** Stand or sit 2.0–3.5 m in front of the camera and verify all 33 anatomical landmarks are tracked.
- **Kinematics & Repetitions:** Perform the selected exercise and observe the repetition counter, ROM angle gauge, and dynamic quality score (100.0 max).
- **Compensation Warning:** Trigger a slight compensation (e.g. knee valgus or shoulder shrug) to verify the joint highlights red with a guidance prompt.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Page does not open | Use `https://<camera-ip>/#/apps/rehab-posture-analysis` and confirm Step 1 finished. Accept the self-signed certificate warning. |
| Not all 33 landmarks are tracked | Stand or sit 2.0–3.5 m from the camera so the whole body is in frame. |
| No compensation warning appears | Confirm the exercise selected in Step 1 matches the movement being performed. |

### Mode: reCamera 2002 {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/verify_recamera_2002.yaml}

Open the reCamera 2002 console (`http://<camera-ip>/`) to verify camera video streaming and real-time rehabilitation kinematics overlay.

**Verification checklist:**
- Open `http://<camera-ip>/` in your browser.
- Confirm live video stream display with 33 skeletal joints and real-time repetition/ROM metrics.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Page does not open | Use `http://<camera-ip>/` (HTTP, not HTTPS) and confirm Step 1 finished. |
| Joints or repetition metrics missing | Keep the whole body in frame and in good lighting. |
