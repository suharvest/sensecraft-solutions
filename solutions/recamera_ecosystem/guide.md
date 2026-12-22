## Preset: App Gallery & Starter Vision {#object_detection}

Upgrade the reCamera console and try built-in starter vision apps (`yolo-detector`, `qrcode-reader`, `fitness-trainer`, `weather-classifier`) or install any app from the 12-app cloud catalog, then optionally forward MQTT detections to Home Assistant.

- **Hardware:** reCamera 2002 (SG2002) or reCamera Pro (RV1126B); optional Home Assistant integration requires a PC or reComputer R1100.
- **Built-in Starter Apps (C-class):** `yolo-detector` (80 COCO classes, SG2002 & Pro), `qrcode-reader` (multi-QR decode), `fitness-trainer` (rep counting), `weather-classifier` (5-class weather demo, SG2002 only).
- **Dedicated Vertical Solutions:** For end-to-end commercial workflows, use `recamera_ocr_reader` (`ppocr-reader`), `recamera_drowsiness_detection` (`facemesh-reader`), `recamera_face_analysis` (`face-analysis`), `fall_detection` (`fall-detection`), `recamera_heatmap_grafana` (`retail-vision`), `crayfish_behavior_recognition` (`crayfish-behavior`), `rehab_posture_analysis` (`rehab-posture-analysis`), or `rebot_agent_arm` (`rebot-teleop`).
- **Quick Tryout:**
  1. Hold a phone, mug, or hand in front of the lens with `yolo-detector` active and observe real-time bounding boxes and confidence scores;
  2. Switch to `qrcode-reader` or `fitness-trainer` in the console Apps page to test one-click app switching on reCamera 2002.

## Step 1: Upgrade reCamera Console (SG2002) {#deploy_console type=recamera_cpp required=false config=devices/recamera_console.yaml}

Install console version 0.5.11 (`supervisor_0.5.11_riscv64.deb`). Existing 0.5.11 installations are skipped automatically. If using reCamera Pro, skip directly to Step 2.

### Prerequisites

1. Connect the camera over USB (address `192.168.42.1`) or place it on the same network.
2. Username `recamera`, default password `recamera` (older firmware uses `recamera.2`).
3. For brand new units, enable SSH under `http://192.168.42.1/#/security` first.

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| Connection failed | Use `192.168.42.1` over USB; check router DHCP list over network |
| Wrong password | Default is `recamera` (older firmware uses `recamera.2`) |
| Installation failed | Reboot camera and rerun this step |
| Node-RED unavailable | Console takes over the camera; switch back under Console System Settings |
| Factory reset | Hold **User** button while powering up until red LED turns solid |

---

## Step 2: Install Object Detection App {#obj_install_app type=recamera_console_app required=false config=devices/recamera_console_app.yaml}

Choose your camera mode below: **reCamera 2002 (SG2002)** selects from the 12-app cloud catalog dropdown, while **reCamera Pro (RV1126B)** configures and activates `yolo-detector` from its built-in App Center.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Camera is not reachable | Over USB use `192.168.42.1`; otherwise use the IP shown by your router. reCamera Pro answers on HTTPS port 443. |
| Login rejected | reCamera 2002 (SG2002): `recamera` / `recamera` (`recamera.2` on earlier firmware). reCamera Pro: the web console account, default user `admin`. |
| App does not start after deployment | Check the app status on the console Apps page (SG2002) or in App Center (Pro); deploy again if files are missing. |

### Mode: reCamera (SG2002) {#recamera_sg2002 config=devices/recamera_console_app.yaml default=true}

Select **Object Detection (`yolo-detector`)**, **QR Code Reader (`qrcode-reader`)**, **Fitness Trainer (`fitness-trainer`)**, **Weather Classification (`weather-classifier`)**, or any other app from the 12-app cloud catalog dropdown and click **Deploy**.

### Prerequisites

1. Your computer has internet access; the camera does not need internet access (the host computer downloads packages and models).
2. Connect the camera via USB (`192.168.42.1`) or via local network IP.
3. Default credentials are `recamera` / `recamera` (or `recamera.2` on earlier firmware).
4. Console version must be 0.5.5 or higher (Step 1 installs 0.5.11).

### Deployment Complete

The camera is running the selected gallery application. The app supports ONVIF and RTSP for NVR and video management systems.

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Dropdown empty or incomplete | Host cannot reach `sensecraft-statics.seeed.cc`; verify network and refresh |
| Login rejected | Use camera credentials (default `recamera` / `recamera` or `recamera.2`) |
| Console unresponsive | Camera may still be rebooting; wait one minute and retry |
| Busy prompt | Console is processing another operation; retry when finished |
| App failed to start | Check status in console App page; redeploy if files are missing |

### Mode: reCamera Pro (RV1126B) {#recamera_pro config=devices/recamera_pro_yolo.yaml}

Configure and activate the object detection app (`yolo-detector`) on reCamera Pro.

### Prerequisites

1. Camera is connected via USB (`192.168.42.1`) or on the local network.
2. Enter the camera web dashboard admin username and password (default `admin`).
3. Ensure the app is installed in the device's App Center. If not, install it from App Center first.

### Deployment Complete

The object detection app is activated and running on reCamera Pro.

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Login failed | Ensure you use Web console credentials (not SSH), default user is `admin` |
| App not installed | Install the app from the device App Center catalog first |
| Connection timeout | Verify camera IP and HTTPS (port 443) reachability |

---

## Step 3: Open the Console {#open_console type=web_dashboard required=false config=devices/console_dashboard.yaml}

Open the camera web console to inspect real-time inference and detections.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Page does not open | SG2002 console: `http://<camera-ip>/`. reCamera Pro: the HTTPS control panel on port 443, where a self-signed certificate warning is expected. |
| Live video is black or does not load | No app is active. Return to Step 2 and deploy or activate an app. |

### Mode: reCamera (SG2002) {#recamera_sg2002 config=devices/console_dashboard.yaml default=true}

Open the camera console to inspect real-time video stream and detection results.

### Prerequisites

1. Sign in with the camera credentials from Step 2.
2. In the **Apps** page, click **Debug** on the active app to view bounding boxes or detections.

### Deployment Complete

Console is available at `http://<camera-ip>/` to inspect video, tune thresholds, switch among installed apps, and adjust network settings.

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Page does not open | Wait a minute for the camera to finish booting, then refresh |
| Live video is black | No app is active; return to Step 2 to deploy an app |

### Mode: reCamera Pro (RV1126B) {#recamera_pro config=devices/recamera_pro_apps.yaml}

Open the reCamera Pro control panel to view inference results in Live Preview.

### Prerequisites

1. Sign in with the web control panel credentials (default `admin`).
2. Open **Live Preview** in the left sidebar to view the video stream and AI detections.

### Deployment Complete

Control panel is open. You can view detection boxes and confidence scores in Live Preview.

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Page does not open | Prefix the URL with `http://` to allow redirects |
| Certificate warning | Self-signed certificate is expected when HTTPS is enabled; proceed safely |
| Video not loading | Confirm the application was successfully activated in the previous step |

---

## Step 4: Deploy Home Assistant (Optional) {#deploy_ha type=docker_deploy required=false config=devices/homeassistant_deploy.yaml}

Start Home Assistant and an MQTT broker. Skip if both are already running.

### Target {#ha_local type=local device=recomputer_r11 config=devices/homeassistant_deploy.yaml default=true}

Deploy Home Assistant on the local machine. Requires Docker Desktop running with ports 8123 and 1883 available.

### Prerequisites

1. Docker Desktop installed and running.
2. At least 2 GB free disk space.
3. Ports 8123 and 1883 available.

### Deployment Complete

1. Open **http://localhost:8123** and follow the onboarding wizard.
2. MQTT broker runs on port 1883 on this machine; supply this address in Step 5.

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Port 8123 or 1883 in use | Stop existing Home Assistant or Mosquitto instance |
| Docker fails to start | Launch Docker Desktop |
| Container crash loop | Ensure at least 2 GB of memory is available |

### Target {#ha_remote type=remote device=recomputer_r11 config=devices/homeassistant_deploy.yaml}

Deploy to a remote host (e.g. reComputer R1100) on the local network.

### Prerequisites

1. Target host reachable via SSH with Docker installed.
2. Provide host IP, username, and password below.

### Deployment Complete

1. Open **http://&lt;host-ip&gt;:8123** and complete the onboarding wizard.
2. MQTT broker runs on port 1883 of the remote host; supply this address in Step 5.

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Connection timeout | Check network connectivity with ping |
| SSH authentication failed | Verify username and password |
| Port 1883 in use | Existing broker detected; keep it and use it in Step 5 |

---

## Step 5: View Results in Home Assistant (Optional) {#ha_dashboard type=web_dashboard required=false config=devices/ha_dashboard.yaml}

Inspect camera live stream and detection entities on the Home Assistant dashboard.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Detection entities are missing or unavailable | The camera and Home Assistant must use the same MQTT broker from Step 4 (port 1883), and the app must be running on the camera. |
| Video is missing in the card | SG2002 uses the console video in a glance card. On reCamera Pro, enable RTSP in Stream Settings and add the URL as a Generic Camera with TCP transport. |

### Mode: reCamera (SG2002) {#recamera_sg2002 config=devices/ha_dashboard.yaml default=true}

Connect Home Assistant and the camera to the same MQTT broker to auto-discover detection entities, then add a video glance card.

### Prerequisites

1. **Add MQTT Integration**: In Home Assistant **Settings → Devices & Services → Add Integration**, add the **MQTT** integration pointing to the Step 4 broker IP, port 1883 (leave username/password empty). Skip if already configured.
2. **Point Camera to Broker**: In camera console **Integrations → Home Assistant**, enter the Step 4 broker IP and port 1883, test connection, then save.
3. **Inspect Entities**: In Home Assistant **Settings → Devices & Services → MQTT**, locate the camera device and entities.
4. **Add Card**: On the dashboard, add a Picture glance card to overlay detection entities onto the video stream.

### Deployment Complete

The dashboard displays camera video and detection entities. Switching apps updates entities automatically.

### Troubleshooting

| Issue | Solution |
|-------|----------|
| No data on broker | Confirm broker IP is reachable from camera |
| Entities unavailable | Confirm the app is actively running on the camera |
| Card has video but no entities | Verify MQTT integration status and entities list |

### Mode: reCamera Pro (RV1126B) {#recamera_pro config=devices/ha_dashboard_pro.yaml}

Add reCamera Pro's RTSP video stream and MQTT detection entities to a Home Assistant dashboard card.

### Prerequisites

1. **Add MQTT Integration**: In Home Assistant **Settings → Devices & Services → Add Integration**, add the **MQTT** integration pointing to the Step 4 broker IP, port 1883 (leave username/password empty). Skip if already configured.
2. **Configure Camera MQTT**: If MQTT Broker Address was filled during Step 2 deployment, it connects automatically. Otherwise, in the camera web console App Center, click Configure on the app, enable MQTT under Result Output, set Output Mode to Home Assistant, and enter the broker IP and port 1883.
3. **Inspect Entities**: In **Settings → Devices & Services → MQTT**, verify camera detection entities exist.
4. **Enable RTSP**: In the camera web console **Video Settings → Stream Settings**, enable RTSP and copy the stream URL.
5. **Add Video**: In Home Assistant **Settings → Devices & Services → Add Integration**, select **Generic Camera** and paste the RTSP URL (use TCP transport).
6. **Add Card**: Add a Picture glance card, select Generic Camera as Camera Entity, and add detection entities.

### Deployment Complete

The dashboard shows the camera stream and detection entities.

### Troubleshooting

| Issue | Solution |
|-------|----------|
| No stream URL displayed | Enable RTSP protocol in streaming settings |
| Generic Camera cannot connect | Test URL in VLC; set RTSP transport to TCP |
| Entities show unknown | A wait for visual changes in front of the lens is normal before first report |
