## Preset: AI Camera {#ai_camera}

Run people detection, tracking, dwell states, and entry/exit counting directly on **reCamera Pro** or **reCamera 2002**, and publish results over MQTT to a computer or reComputer R1100 running the Grafana heatmap dashboard.

- **Devices:** reCamera Pro or reCamera 2002; a computer or reComputer R1100 for the dashboard.
- **Software:** Docker on the dashboard machine, at least 2 GB free disk. (On reCamera Pro, install `retail-vision` from the device's App Center first.)
- **Network:** all devices on the same network.

## Step 1: Start Data Dashboard {#backend type=docker_deploy required=true config=devices/backend_deploy.yaml}

Start the MQTT broker, database, Grafana dashboard and video gateway. Every camera publishes here. Deployment discovers ONVIF cameras on the same subnet; if the backend and cameras are on different subnets, enter the camera addresses in the deploy form.

### Target {#backend_local type=local config=devices/backend_deploy.yaml default=true}

### Wiring

> 📖 **Engineering Reference:** Siting constraints and on-site wiring guidelines are documented in the [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/retail-heatmap-grafana/#how-to-deploy-on-site).

![Wiring](gallery/architecture.svg)

Make sure Docker Desktop is running.

### Troubleshooting

> 💡 **Technical Parameters & Tuning:** For reCamera tilt angle, detection thresholds, and data contract, see [Engineering Wiki · Measured Benchmarks](https://wiki.seeedstudio.com/solutions/retail-heatmap-grafana/#performance-and-measured-data).


| Symptom | Fix |
|---------|-----|
| Port conflict error | Free ports 8086, 3000, 8080 and 1883 |
| Docker not available | Start Docker Desktop |
| Not enough disk | Keep at least 2 GB free |
| Entries Today starts at the wrong hour | Fill in **Site Time Zone** (for example `Europe/Berlin`) in the form and deploy this step again |

### Target {#backend_remote type=remote config=devices/backend_deploy.yaml}

### Wiring

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/retail-heatmap-grafana/#how-to-deploy-on-site).


![Wiring](gallery/architecture.svg)

| Field | Example |
|-------|---------|
| Device IP | 192.168.1.100 or reComputer-R110x.local |
| Username | recomputer |
| Password | Current SSH password of the device (factory default 12345678; changing it is recommended) |

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| Connection timeout | Check the network cable, test with ping |
| SSH authentication failed | Verify username and password |

---

## Step 2: Connect Camera to Dashboard {#deploy_camera type=recamera_pro_app required=true config=devices/recamera_pro.yaml}

Select the mode matching your camera below to configure **reCamera Pro** (App Center) or install the native C++ retail analytics app on **reCamera 2002** (SSH).

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| Wrong deployment fields shown | Select the mode below that matches your camera hardware (**reCamera Pro** for HTTPS App Center or **reCamera 2002** for SSH) |
| No data on the dashboard | Make sure Step 1 completed and the camera and dashboard machine are on the same network |

### Mode: reCamera Pro {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/recamera_pro.yaml default=true}

Configure and activate `retail-vision` on **reCamera Pro** using the device's web console credentials (not SSH), an installation name, and the MQTT address of the machine from Step 1. With the MQTT address empty, results stay on the camera's own page and do not reach the dashboard.

### Prerequisites

1. Install the `retail-vision` app from the reCamera Pro **App Center** before running this step.
2. Connect reCamera Pro on the same network as the Step 1 dashboard host (HTTPS port `443`, default user `admin`).

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| Says retail-vision is not in the App Center | Install it from the device's App Center first, then re-run this step |
| No data on the dashboard | Check the MQTT address points at the machine from Step 1 and both are on the same network |
| Avg Dwell tile stays empty | Expected; the Pro app does not report per-person dwell time. Other tiles are unaffected |

### Mode: reCamera 2002 {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/recamera_cpp.yaml}

Install the native C++ retail analytics app on **reCamera 2002** over SSH and point it at the Step 1 MQTT broker. The app reports dwell state (browsing / engaged / needs assistance) and entry/exit counts. This step disables built-in Node-RED autostart while running. **Privacy Blur** is on by default: people are blurred in the video. With people in view the camera then analyses about 9 frames per second instead of 15; entry counts in our tests stayed in the same range. Your choice replaces the setting in the camera console and applies to every app on this camera that can blur.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/retail-heatmap-grafana/#how-to-deploy-on-site).

1. Over USB the IP is `192.168.42.1`; over Ethernet or WiFi, find the IP in your router admin page.
2. Enter the reCamera IP, the MQTT server IP (the machine from Step 1), an installation name, and a camera ID.
3. Cameras in one store share an installation name and use different camera IDs; the dashboard uses these to tell devices apart.

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| Cannot connect | USB: use `192.168.42.1`; network: check router for IP |
| No data showing | Make sure Step 1 completed and camera and server are on the same network |
| Fails to start with a `device_init` assertion | Reboot the camera |

---

## Step 3: Map Heatmap to Floor Plan (Optional) {#heatmap type=manual required=false}

Map the camera-view heatmap onto your store floor plan (skip if you only need the camera view).

1. Open **http://\<server-ip\>:8080** and click the top-right **gear icon** to open calibration settings.
2. Pick the camera ("All cameras" sets the default) and upload a **camera screenshot** (left) and **floor plan image** (right).
3. Click **4 widely spaced landmarks** (pillars, doorways, corners) on both images, then click **Save** (calibrated cameras share one floor plan).

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| Heatmap doesn't align well | Open settings, click Reset, and recalibrate with different reference points |
| Calibration survives a browser change | Expected; calibration is stored on the server |

## Step 4: Open Dashboard {#dashboard_ai_camera type=web_dashboard required=true config=devices/dashboard.yaml}

Click below to open the Grafana dashboard.

### Troubleshooting
| Symptom | Fix |
|---------|-----|
| Page not loading | Make sure Step 1 deployed successfully; run `docker ps` on the server to check services |
| Wrong host/port | If you deployed to a remote device, use its IP in the URL |
| No data | Make sure Step 2 completed and the MQTT server IP is the machine from Step 1 |

### Deployment Complete


- **Data Dashboard**: http://\<server-ip\>:3000, login `admin` / `admin`, traffic trends
- **Live Heatmap**: http://\<server-ip\>:8080 (calibrate via the gear icon)
- **Video gateway**: http://\<server-ip\>:1984, discovered cameras and preview

---

## Preset: IP Camera + Rockchip NPU {#rk}

Keep your existing IP cameras; a reComputer RK3588 or RK3576 runs people-flow detection locally.

- **Devices:** reComputer RK3588 or RK3576; an IP camera with RTSP output. The dashboard can run on the same board or on another computer.
- **Software:** Docker on the dashboard machine, at least 2 GB free disk.
- **Network:** camera and board on the same network.

## Step 1: Start the Dashboard {#backend_rk type=docker_deploy required=true config=devices/backend_deploy.yaml}

Start the MQTT broker, database, Grafana dashboard and video gateway. Skip if already deployed. Deployment discovers ONVIF cameras on the same subnet; if the backend and cameras are on different subnets, enter the camera addresses in the deploy form.

### Target {#backend_rk_local type=local config=devices/backend_deploy.yaml default=true}

### Target {#backend_rk_remote type=remote config=devices/backend_deploy.yaml}

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| Port conflict error | Free ports 8086, 3000, 8080 and 1883 |
| Docker not available | Local target: start Docker Desktop. Remote target: make sure the Docker service is running on the device |
| Not enough disk | Keep at least 2 GB free |
| Entries Today starts at the wrong hour | Fill in **Site Time Zone** (for example `Europe/Berlin`) in the form and deploy this step again |

## Step 2: Deploy the Detector {#rk_detector type=docker_deploy required=true config=devices/rk_deploy.yaml}

Deploy the detector to the board. Pick the right board model; the wrong one will not load the model. If the dashboard runs on this board, leave the MQTT address at `127.0.0.1`.

### Target {#rk_remote type=remote config=devices/rk_deploy.yaml default=true}

The board needs Docker and the NPU driver (`/usr/lib/librknnrt.so` present).

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| Container fails with a librknnrt error | The NPU driver is missing; check `/usr/lib/librknnrt.so` exists |
| No data on the dashboard | Verify the camera URL with `ffprobe rtsp://...`, and check the MQTT address |
| Low frame rate with a pinned CPU | Hardware decode is not active; check the MPP libraries on the board |

### Target {#rk_local type=local config=devices/rk_deploy.yaml}

Deploy directly on the board you are using. The board needs Docker and the NPU driver (`/usr/lib/librknnrt.so` present).

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| Container fails with a librknnrt error | The NPU driver is missing; check `/usr/lib/librknnrt.so` exists |
| No data on the dashboard | Verify the camera URL with `ffprobe rtsp://...`, and check the MQTT address |
| Low frame rate with a pinned CPU | Hardware decode is not active; check the MPP libraries on the board |

## Step 3: Open the Dashboard {#dashboard_rk type=web_dashboard required=true config=devices/dashboard.yaml}

### Deployment Complete

- **Dashboard**: http://\<server-ip\>:3000, login `admin` / `admin`
- **Live Heatmap**: http://\<server-ip\>:8080
- **Video gateway**: http://\<server-ip\>:1984, discovered cameras and preview

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| Page not loading | Make sure Step 1 deployed successfully; run `docker ps` on the server to check services |
| Wrong host/port | If you deployed to a remote device, use its IP in the URL |

---

## Preset: IP Camera + R2000 (Hailo) {#hailo}

Keep your existing IP cameras; a reComputer Industrial R20 with a Hailo-8 accelerator runs people-flow detection locally.

- **Devices:** reComputer Industrial R20 series (with Hailo-8); an IP camera with RTSP output. The dashboard can run on the same board or on another computer.
- **Software:** Docker on the dashboard machine, at least 2 GB free disk.
- **Network:** camera and board on the same network.
- **Limit:** one Hailo-8 runs one application at a time. If another Hailo app is running on the board, the detector will not start.

## Step 1: Start the Dashboard {#backend_hailo type=docker_deploy required=true config=devices/backend_deploy.yaml}

Start the MQTT broker, database, Grafana dashboard and video gateway. Skip if already deployed. Deployment discovers ONVIF cameras on the same subnet; if the backend and cameras are on different subnets, enter the camera addresses in the deploy form.

### Target {#backend_hailo_local type=local config=devices/backend_deploy.yaml default=true}

### Target {#backend_hailo_remote type=remote config=devices/backend_deploy.yaml}

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| Port conflict error | Free ports 8086, 3000, 8080 and 1883 |
| Docker not available | Local target: start Docker Desktop. Remote target: make sure the Docker service is running on the device |
| Not enough disk | Keep at least 2 GB free |
| Entries Today starts at the wrong hour | Fill in **Site Time Zone** (for example `Europe/Berlin`) in the form and deploy this step again |

## Step 2: Deploy the Detector {#hailo_detector type=docker_deploy required=true config=devices/hailo_deploy.yaml}

Deploy the detector. The Hailo runtime version is checked first; a mismatch stops the deployment and shows the installed version.

### Target {#hailo_remote type=remote config=devices/hailo_deploy.yaml default=true}

The board needs Docker and HailoRT **4.21** (driver, user library and GStreamer plugin on the same version).

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| `HAILO_OUT_OF_PHYSICAL_DEVICES` | Another application holds the accelerator; stop it first |
| Deploy reports a libhailort version mismatch | Move the board to HailoRT 4.21, changing driver and user library together |
| `/dev/hailo0` missing | The accelerator is not seated, or the `hailo_pci` driver is not loaded |
| No data on the dashboard | Verify the camera URL with `ffprobe rtsp://...`, and check the MQTT address |

### Target {#hailo_local type=local config=devices/hailo_deploy.yaml}

Deploy directly on the board you are using. The board needs Docker and HailoRT **4.21** (driver, user library and GStreamer plugin on the same version).

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| `HAILO_OUT_OF_PHYSICAL_DEVICES` | Another application holds the accelerator; stop it first |
| Deploy reports a libhailort version mismatch | Move the board to HailoRT 4.21, changing driver and user library together |
| `/dev/hailo0` missing | The accelerator is not seated, or the `hailo_pci` driver is not loaded |
| No data on the dashboard | Verify the camera URL with `ffprobe rtsp://...`, and check the MQTT address |

## Step 3: Open the Dashboard {#dashboard_hailo type=web_dashboard required=true config=devices/dashboard.yaml}

### Deployment Complete

- **Dashboard**: http://\<server-ip\>:3000, login `admin` / `admin`
- **Live Heatmap**: http://\<server-ip\>:8080
- **Video gateway**: http://\<server-ip\>:1984, discovered cameras and preview

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| Page not loading | Make sure Step 1 deployed successfully; run `docker ps` on the server to check services |
| Wrong host/port | If you deployed to a remote device, use its IP in the URL |

## Preset: Upgrade Existing Cameras {#jetson}

Keep your existing IP cameras; an NVIDIA Jetson runs people-flow detection locally.

- **Devices:** reComputer J30 (8 GB version), J40 or J50; an IP camera with RTSP output. The dashboard can run on the same Jetson or on another computer.
- **Software:** Docker on the dashboard machine, at least 2 GB free disk.
- **Network:** camera and Jetson on the same network.

## Step 1: Start the Dashboard {#backend_jetson type=docker_deploy required=true config=devices/backend_deploy.yaml}

Start the MQTT broker, database, Grafana dashboard and video gateway. Skip if already deployed. Deployment discovers ONVIF cameras on the same subnet; if the backend and cameras are on different subnets, enter the camera addresses in the deploy form.

### Target {#backend_jetson_local type=local config=devices/backend_deploy.yaml default=true}

### Target {#backend_jetson_remote type=remote config=devices/backend_deploy.yaml}

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| Port conflict error | Free ports 8086, 3000, 8080 and 1883 |
| Docker not available | Local target: start Docker Desktop. Remote target: make sure the Docker service is running on the device |
| Not enough disk | Keep at least 2 GB free |
| Entries Today starts at the wrong hour | Fill in **Site Time Zone** (for example `Europe/Berlin`) in the form and deploy this step again |

## Step 2: Deploy the Detector {#jetson_deploy type=docker_deploy required=true config=devices/jetson_deploy.yaml}

Deploy the detector to the Jetson. The first deployment downloads about 1 GB and builds a TensorRT engine; later deployments reuse it.

**Tested on a Jetson Orin Nano 8 GB (same module as the 8 GB reComputer J30):** this step took about 10 minutes the first time. Free memory fell to 2.4 GB during the build, with other services running; the detector then used about 0.3 GB. One 720p stream ran at 15 fps for 10 minutes. The picture was a recorded video, not a real camera, and the dashboard ran on another machine.

### Target {#jetson_remote type=remote config=devices/jetson_deploy.yaml default=true}

The Jetson needs JetPack 6.x, Docker and the NVIDIA runtime.

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| Connection timeout | Check the network, verify the Jetson IP with `ping` |
| NVIDIA runtime error | Run `nvidia-smi` on the Jetson to confirm the GPU is available |
| No data | Verify the RTSP URL with `ffprobe rtsp://...`, and check the MQTT address |
| Slow first start | TensorRT engine build, first time only, 2-10 minutes |

### Target {#jetson_local type=local config=devices/jetson_deploy.yaml}

Deploy directly on the Jetson you are using. The Jetson needs JetPack 6.x, Docker and the NVIDIA runtime.

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| NVIDIA runtime error | Run `nvidia-smi` on the Jetson to confirm the GPU is available |
| No data | Verify the RTSP URL with `ffprobe rtsp://...`, and check the MQTT address |
| Slow first start | TensorRT engine build, first time only, 2-10 minutes |

## Step 3: Open the Dashboard {#dashboard_jetson type=web_dashboard required=true config=devices/dashboard.yaml}

### Deployment Complete

- **Dashboard**: http://\<server-ip\>:3000, login `admin` / `admin`
- **Live Heatmap**: http://\<server-ip\>:8080
- **Video gateway**: http://\<server-ip\>:1984, discovered cameras and preview

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| Page not loading | Make sure Step 1 deployed successfully; run `docker ps` on the server to check services |
| Wrong host/port | If you deployed to a remote device, use its IP in the URL |

---

### Next Steps
- [View Full Engineering Wiki and Integration Guide](https://wiki.seeedstudio.com/solutions/retail-heatmap-grafana/)
