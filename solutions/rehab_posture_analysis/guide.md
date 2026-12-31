## Preset: Smart AI Camera {#ai_camera}

Count exercise repetitions on **reCamera Pro** and view the skeleton, repetitions and angles on the camera's web page.

- **Hardware:** reCamera Pro powered on and connected to the local network. The camera needs internet access to install from the App Store.
- **Position:** Place the camera level, about 1 m high. Stand or sit 2.5–3 m away with **head and feet in view**. Only one person is followed at a time.
- **Privacy:** Pose analysis runs on the camera. No video is uploaded.
- **Limits:** Squat counting has been checked with videos, not with a person in front of the camera. Raising a hand while sitting close to the camera can be counted by mistake.
- **Use:** Movement hints are for exercise guidance only, not a medical diagnosis.

## Step 1: Install the App from the App Store {#install_app type=manual required=true}

Install the app on the camera's web page first. The later steps do not install it.

1. Open `https://camera-ip/` in a browser and sign in as `admin`. Continue past the certificate warning.
2. Go to **App Center → App Store**, find **Rehab Posture Analysis** and click **Install**.
3. When the download is finished, open **Tasks** and click **Review installation**, approve the permissions and click **Confirm install**.

### Troubleshooting

| Symptom | Fix |
|---|---|
| The web page has no App Center | Update the camera firmware. This solution was checked on firmware V1.3.4. |
| The App Store does not open | Check that the camera can reach the internet, then check its clock. The store also fails when the time is wrong. |
| The camera has no internet access | Install it on a network with internet access. The app does not need the internet afterwards. |

---

## Step 2: Start the App and Select the Exercise {#deploy_rehab type=recamera_pro_app required=true config=devices/recamera_pro.yaml}

Apply the settings and start the app. **This step stops any other app running on the camera.**

### Prerequisites

1. Step 1 is finished.
2. The computer can reach the camera on HTTPS port 443.
3. Have the `admin` password of the web page ready.
4. Choose the exercise to count: squat / sit-to-stand, shoulder abduction, bicep curl or seated knee extension.

### Troubleshooting

| Symptom | Fix |
|---|---|
| `rehab-posture-analysis` is reported as not installed | Install the app in Step 1, then run this step again. |
| Login rejected or connection refused | Check the camera IP and the `admin` password of the web page. |
| Wrong exercise is running | Select the exercise and run this step again, or change it in the app's settings in the App Center. Changes apply at once. |

---

## Step 3: Turn On Browser Rendering {#enable_overlay type=manual required=true}

The skeleton and the panel are hidden after installation. Turn them on once.

1. Open the **App Center** and click **Configure** on the **Rehab Posture Analysis** card.
2. Go to **Result display** and turn on **Browser rendering**.
3. Click **Save**.

### Troubleshooting

| Issue | Solution |
|---|---|
| Rehab Posture Analysis is not in the App Center | The app is not installed yet. Go back to Step 1 and finish the installation. |
| No skeleton after turning it on | Check that you clicked **Save**, then refresh the live preview page. |

---

## Step 4: Open the Live Preview {#verify_rehab type=web_dashboard required=true config=devices/verify_recamera_pro.yaml}

Open the camera's live preview (`https://camera-ip/preview`) to see the skeleton, joint angles, repetitions and movement hints.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Video only, no skeleton or panel | Finish Step 3, then reload the page. |
| The skeleton does not appear at once | This is normal. A new person is shown after about 2 seconds; movements made in that time still count. |
| Repetitions do not increase | Check that the selected exercise matches the movement and that head and feet are in view. For squats, keep the knees and feet clear of tables, bend the knees to about 120° and stand up straight. |
| Several people are in view | The app starts with the person who looks largest. Keep the person exercising closest to the camera, or ask others to leave the view. |
| The panel keeps the old language | Reload the page after changing the language. |

### Deployment Complete

- **Position:** Stand or sit 2.5–3 m in front of the camera and check that the skeleton follows the whole body.
- **Counting:** Do a few repetitions of the selected exercise and check that the count goes up and the joint angle follows the movement.
- **Movement hint:** Select bicep curl, face the camera, hold the upper arms about 45° out to the side and curl; the arm lines turn red and "elbow flare" appears.
