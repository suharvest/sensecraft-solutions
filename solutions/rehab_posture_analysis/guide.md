## Preset: Smart AI Camera {#ai_camera}

Deploy repetition counting and movement hints on **reCamera Pro**, and view the skeleton, repetitions and angles on the camera's web page.

**The reCamera Pro app has not been released yet and cannot be installed for now.**

- **Hardware:** reCamera Pro powered on and connected to the local network or computer via USB-C/Ethernet.
- **Model:** MediaPipe Pose (33 landmarks), running on the camera.
- **Privacy:** All posture analysis runs locally on the camera with no cloud video upload.
- **Note:** One person at a time, within about 4 m, head and whole body in view. Movement hints are for exercise guidance only, not for medical use.

## Step 1: Deploy Rehab Posture Analysis {#deploy_rehab type=recamera_pro_app required=true config=devices/recamera_pro.yaml}

Install and activate the exercise counting application on reCamera Pro via its App Center.

### Prerequisites

1. Connect reCamera Pro to your local network router via Ethernet, or connect via USB-C to your computer.
2. Position the camera so the user stands or sits **2.0–3.5 m** away with the head and whole body in frame. Film squats from the side or at an angle; squats filmed from the front are not counted.
3. Ensure the device IP is reachable (default HTTPS on port 443 with a self-signed certificate).
4. Enter your web console credentials (default user: `admin`) and select the exercise to count (Squat, Shoulder Abduction, Bicep Curl, or Seated Knee Extension).

### Troubleshooting

| Symptom | Fix |
|---|---|
| Login rejected or connection refused | The step logs in to the web console on HTTPS port 443 with the `admin` account. Check the device IP and the web console password. |
| Wrong exercise is running | The exercise (Squat, Shoulder Abduction, Bicep Curl, Seated Knee Extension) is set in this step; run the step again with the intended exercise. |
| Browser shows a certificate warning | The camera uses a self-signed certificate on port 443; continue to the page. |

---

## Step 2: Open Rehab Live Dashboard {#verify_rehab type=web_dashboard required=true config=devices/verify_recamera_pro.yaml}

Open the live web dashboard (`https://<camera-ip>/#/apps/rehab-posture-analysis`) to see the skeleton, joint angles, repetitions and movement hints.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Page does not open | Use `https://<camera-ip>/#/apps/rehab-posture-analysis` and confirm Step 1 finished. Accept the self-signed certificate warning. |
| Not all 33 landmarks are tracked | Stand or sit 2.0–3.5 m from the camera so the whole body is in frame. |
| Repetitions do not increase | Check that the exercise selected in Step 1 matches the movement. For squats, film from the side or at an angle, bend the knees to about 100° and stand up straight. |
| Several people are in view | The app starts with the person who looks largest. Keep the person exercising closest to the camera, or ask others to leave the view. |

### Deployment Complete

- Open `https://<camera-ip>/#/apps/rehab-posture-analysis` in your browser.
- **Position:** Stand or sit 2.0–3.5 m in front of the camera and check that the skeleton follows the whole body.
- **Counting:** Do a few repetitions of the selected exercise and check that the count goes up and the joint angle follows the movement.
- **Movement hint:** Select bicep curl, hold the upper arms about 45° out to the side and curl; the arm lines turn red and "elbow flare" appears. Squats are counted only and give no hints.
