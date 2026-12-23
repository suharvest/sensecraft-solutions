## Preset: Smart AI Camera {#ai_camera}

Deploy real-time 33-keypoint clinical rehabilitation posture analysis directly on **reCamera Pro** (RV1126B RKNN INT8 NPU with Result Hub v2 interactive HUD dashboard).

- **Hardware:** reCamera Pro (RV1126B) powered on and connected to the local network or host via USB/Ethernet.
- **Model:** Hardware-accelerated 33-keypoint YOLO11n-Pose INT8 model (`.rknn`).
- **Privacy:** All kinematics processing runs locally on the camera with no cloud video upload.
- **Note:** Assistive rehabilitation training tool only, not a medical diagnosis device.

## Step 1: Deploy Rehab Posture Analysis {#deploy_rehab type=recamera_pro_app required=true config=devices/recamera_pro.yaml}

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

---

## Step 2: Open Rehab Live Dashboard {#verify_rehab type=web_dashboard required=true config=devices/verify_recamera_pro.yaml}

Open the interactive Result Hub v2 dashboard (`https://<camera-ip>/#/apps/rehab-posture-analysis`) to observe live skeletal tracking, joint angles, and real-time compensation alerts.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Page does not open | Use `https://<camera-ip>/#/apps/rehab-posture-analysis` and confirm Step 1 finished. Accept the self-signed certificate warning. |
| Not all 33 landmarks are tracked | Stand or sit 2.0–3.5 m from the camera so the whole body is in frame. |
| No compensation warning appears | Confirm the exercise selected in Step 1 matches the movement being performed. |

### Deployment Complete

- Open `https://<camera-ip>/#/apps/rehab-posture-analysis` in your browser.
- **Patient Verification:** Stand or sit 2.0–3.5 m in front of the camera and verify all 33 anatomical landmarks are tracked.
- **Kinematics & Repetitions:** Perform the selected exercise and observe the repetition counter, ROM angle gauge, and dynamic quality score (100.0 max).
- **Compensation Warning:** Trigger a slight compensation (e.g. knee valgus or shoulder shrug) to verify the joint highlights red with a guidance prompt.
