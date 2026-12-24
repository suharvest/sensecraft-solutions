## Preset: AI Camera {#ai_camera}

Run two-stage OCR directly on an all-in-one AI camera — choose **reCamera Pro** (App Center `ppocr-reader` app with optional authenticated MQTT forwarding) or **reCamera 2002** (native C++ PP-OCRv3 with selectable Chinese/English models and image enhancement).

- **Devices:** reCamera Pro (USB `192.168.42.1` or LAN HTTPS port `443`) or reCamera 2002 (USB `192.168.42.1` or LAN SSH).
- **Exclusive camera access (reCamera 2002):** Deploying disables the built-in Node-RED and SSCMA services while running; you can restore them later from the camera console's System Settings.

## Step 1: Deploy OCR App {#deploy_ocr_camera type=recamera_pro_app required=true config=devices/recamera_pro_ocr.yaml}

Select the mode matching your camera hardware below to activate **reCamera Pro** (App Center) or install native C++ PP-OCRv3 on **reCamera 2002** (SSH).

### Troubleshooting

| Symptom | Fix |
|---|---|
| Wrong deployment fields shown | Select the mode below that matches your camera (**reCamera Pro** for HTTPS App Center or **reCamera 2002** for SSH). |
| Cannot reach camera IP | Confirm the camera is powered on and on the same LAN (USB default `192.168.42.1`). |

### Mode: reCamera Pro {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/recamera_pro_ocr.yaml default=true}

Configure and activate the `ppocr-reader` application from the **reCamera Pro** App Center. Enter your web console credentials (default user `admin`) and a device name; leave `mqtt_host` empty for local preview only, or fill in `mqtt_host`, `mqtt_port` (default `1883`), and optional `mqtt_username` / `mqtt_password` to forward OCR events to an authenticated MQTT broker.

### Prerequisites

1. Connect reCamera Pro via USB (`192.168.42.1`) or local network (HTTPS port `443`).
2. Confirm the `ppocr-reader` app is installed in the device's **App Center**.
3. Use your web dashboard account (`admin` by default), not SSH credentials.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Login rejected | Use the web console password (default user `admin`), not SSH credentials |
| App not found in App Center | Open the device web panel -> **App Center**, install `ppocr-reader`, then re-run this step |
| Connection timeout | Check the camera IP and make sure HTTPS port `443` is reachable |

### Mode: reCamera 2002 {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/recamera_ppocr.yaml}

Install `ppocr-reader_0.6.0_riscv64.deb` and the selected Chinese or English `.cvimodel` + dictionary files on **reCamera 2002** over SSH. Choose recognition `language` (`chinese` or `english`), optional `enhance` (`none`, `adaptive`, `clahe`, or `gray`), and MQTT broker address; non-default overrides are written to `/etc/ppocr-reader.conf`.

### Prerequisites

1. Connect reCamera 2002 over USB (`192.168.42.1`) or join it to the same local network as this computer.
2. Default SSH credentials: username `recamera`, password `recamera` (earlier firmware uses `recamera.2`).
3. If your camera is brand new, enable SSH at `http://192.168.42.1/#/security` first.

### Troubleshooting

| Symptom | Fix |
|---|---|
| SSH connection failed | Over USB use `192.168.42.1`; over Wi-Fi or Ethernet check your router DHCP table |
| Password rejected | Try `recamera` or `recamera.2` |
| Service exits immediately | Another camera app still holds the video pipeline; reboot the camera and re-run this step |
| Garbled or empty characters | Confirm the selected `language` matches your target text, check focus/lighting, or try `enhance=clahe` |
| Restore built-in Node-RED / SSCMA services | Switch back in Console System Settings, or under `/etc/init.d/` recreate the `S*` symlinks (for symlinked scripts) / rename `K*node-red*` and `K*sscma-node*` back to `S*` |

---

## Step 2: Verify Live OCR & MQTT Output {#verify_ocr_camera type=web_dashboard required=true config=devices/verify_ocr_camera_pro.yaml}

Open the camera web console matching your hardware (**reCamera Pro** over HTTPS port `443`, or **reCamera 2002** over HTTP port `80`) to verify live text overlays and inspect MQTT output.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Web page does not load | Wait 30–60 seconds after deployment for the camera service to initialize, then refresh |
| Certificate warning in browser (reCamera Pro) | Expected for a local device self-signed certificate; proceed to open the dashboard |
| No detections shown | On reCamera Pro verify `ppocr-reader` is Active in **App Center**; on reCamera 2002 confirm `language` matches your label and test under diffused lighting |
| No MQTT messages | Verify `mqtt_host`, `mqtt_port` (default `1883`), and broker credentials (reCamera Pro) are reachable from the camera |

### Mode: reCamera Pro {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/verify_ocr_camera_pro.yaml default=true}

Open `https://<camera-ip>/` (HTTPS port `443`; accept the local self-signed certificate prompt in your browser), sign in, verify `ppocr-reader` is Active in **App Center**, then open **Live Preview** (or **Live View**) in the sidebar to confirm text boxes and decoded strings update on a label or meter screen.

### Deployment Complete

- If you configured `mqtt_host`, subscribe to `<device_name>/#` on your broker to verify structured OCR events arrive.
- Integrate the MQTT JSON feed into your MES, Node-RED flow, or Home Assistant MQTT sensors.

### Mode: reCamera 2002 {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/verify_ocr_camera.yaml}

Open `http://<camera-ip>/`, sign in with your camera credentials, and open the active **OCR Text Reader** debug view (or play `rtsp://<camera-ip>:8554/live0`). Hold a printed Chinese/English label or point the lens at a meter display to confirm bounding boxes and decoded strings update in real time.

### Deployment Complete

- Verify MQTT output (use the `mqtt_port` configured in Step 1, default `1883`):
  - External LAN broker:
    ```bash
    mosquitto_sub -h <mqtt-host> -p <mqtt-port> -t '#' -v
    ```
  - Default `mqtt_host=localhost` (subscribe over SSH; this deployment does not expose the local broker on `0.0.0.0`):
    ```bash
    ssh recamera@<camera-ip> "mosquitto_sub -h localhost -p <mqtt-port> -t '#' -v"
    ```
- **reCamera 2002 MQTT scope & security:** The form configures `mqtt_host` and `mqtt_port` only (no username/password inputs) and leaves `/etc/mosquitto/mosquitto.conf` untouched. For production or shared networks, point `mqtt_host` to an external broker on an isolated camera VLAN or bridge upstream authentication.
- If specular glare or faint thermal ink reduces recall on reCamera 2002, re-deploy Step 1 with `enhance=clahe` or `enhance=adaptive`.

---

## Preset: IP Camera + Edge AI Box {#ip_camera_box}

Run the shared two-stage Edge OCR container (`edge-ocr-trt` with **PP-OCRv5-server** on **reComputer J40 / J30** or `edge-ocr-rknn` with **PP-OCRv4-mobile** on **reComputer RK3588 / RK3576**) against any existing RTSP camera, exposing a read-only commissioning console on port `8080` and publishing contract-validated JSON to MQTT.

- **Camera:** Any RTSP / IP camera pointed at the label, nameplate, or meter screen. Test the RTSP URL in VLC before deploying.
- **Shared post-processing & contract:** All four box targets share identical DBNet unclip decoding, perspective cropping, image enhancement (`none` / `adaptive` / `clahe` / `gray`), CTC decoding, and batched v1.0.0 MQTT payload validation, while the inference backend, model tier, and dictionary match each board (PP-OCRv4-mobile RKNN with selectable `chinese` / `english` on Rockchip; PP-OCRv5-server TensorRT with unified multilingual `ppocrv5_dict.txt` on Jetson).
- **Bundled MQTT broker & Compose project:** Listens on `127.0.0.1:1883` for local commissioning; `.env` persists `COMPOSE_PROJECT_NAME` so `docker compose` commands run from the deployed directory target this stack. To forward to an authenticated external MES / SCADA broker post-deploy, update `mqtt.host`, `mqtt.port`, and credentials in `config/config.json`, then recreate the service (`docker compose up -d --force-recreate ocr`) so the bind-mounted file inode refreshes cleanly.

## Step 1: Deploy Edge OCR AI Box {#deploy_ocr_box type=docker_deploy required=true config=devices/jetson_ocr.yaml}

Select your target Edge AI Box, RTSP camera URL, optional image enhancement (`none`, `adaptive`, `clahe`, or `gray`), and on Rockchip boards your recognition language (`chinese` or `english`; Jetson uses unified multilingual PP-OCRv5-server). The step verifies model digests, stages board-native runtime bindings, writes `config/config.json`, and starts the OCR container and local Mosquitto broker.

### Prerequisites

- **Jetson (reComputer J40 / J30):**
  - JetPack 6.x with Docker, NVIDIA container runtime, and TensorRT tools installed.
  - Internet access to pull the OCR image and PP-OCRv5-server ONNX models (or pre-staged offline artifacts; see Troubleshooting).
  - First boot compiles FP16 TensorRT engines on-device (about 7–10 minutes on Orin NX); later restarts reuse them.
- **Rockchip NPU (reComputer RK3588 / RK3576):**
  - Docker and Rockchip `rknpu2` (2.3.x) with `rknn_toolkit_lite2` installed under system Python 3.
  - Internet access to pull the OCR image and PP-OCRv4-mobile `.rknn` models (or pre-staged offline artifacts; see Troubleshooting).

### Troubleshooting

| Symptom | Fix |
|---|---|
| `download failed` or `sha256 mismatch` | Confirm access to `sensecraft-statics.seeed.cc`, or pre-stage the verified model files in `models/` / supply `model_base_url` |
| `Failed to pull OCR image` | Confirm access to `sensecraft-missionpack.seeed.cn`, or pre-load the image and set `ocr_image` |
| `librknnrt.so not found` or `rknnlite is not importable` | Install Rockchip `rknpu2` (2.3.x) and `rknn_toolkit_lite2` under system `python3` |
| `trtexec not found` (Jetson) | Install JetPack 6 TensorRT development tools (`/usr/src/tensorrt/bin/trtexec`) before redeploying |
| Port `8080` or `1883` already in use | Stop the conflicting service on the host and re-run this step |

> **Offline / air-gapped deployment:** Pre-load both `eclipse-mosquitto:2` and the digest-pinned OCR runtime image (or override it via `ocr_image` to a private registry), and pre-stage the verified ONNX (Jetson) or `.rknn` (Rockchip) model files in `models/` (or point `model_base_url` to an internal mirror). Exact pinned image digests and model checksums live in `devices/*.yaml` and `assets/*/docker-compose.yml`.

### Target {#jetson_j40_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_ocr.yaml default=true}

Deploy over SSH to a reComputer J40 (Jetson Orin NX, TensorRT FP16).

### Target {#jetson_j40_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_ocr.yaml}

Deploy directly on this reComputer J40 (Jetson Orin NX, TensorRT FP16).

### Target {#jetson_j30_remote type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_ocr.yaml}

Deploy over SSH to a reComputer J30 (Jetson Orin Nano, TensorRT FP16).

### Target {#jetson_j30_local type=local device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_ocr.yaml}

Deploy directly on this reComputer J30 (Jetson Orin Nano, TensorRT FP16).

### Target {#rk3588_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_ocr.yaml}

Deploy over SSH to a reComputer RK3588 (6 TOPS RKNN NPU, FP16).

### Target {#rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_ocr.yaml}

Deploy directly on this reComputer RK3588 (6 TOPS RKNN NPU, FP16).

### Target {#rk3576_remote type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_ocr.yaml}

Deploy over SSH to a reComputer RK3576 (6 TOPS RKNN NPU, FP16).

### Target {#rk3576_local type=local device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_ocr.yaml}

Deploy directly on this reComputer RK3576 (6 TOPS RKNN NPU, FP16).

---

## Step 2: Verify Live OCR & MQTT Output {#verify_ocr_box type=web_dashboard required=true config=devices/verify_ocr_box.yaml}

Open the Edge AI Box commissioning page on port `8080` to verify live OCR overlays, backend health counters, and MQTT JSON output.

### Deployment Complete

#### Quick verification

1. Open `http://<device-ip>:8080/` and confirm the MJPEG preview shows green text polygons and decoded strings over your label or meter display. On Jetson (`reComputer J40 / J30`), also inspect `http://<device-ip>:8080/events` against your actual printed labels or meter screens after the first TensorRT engine build to confirm text recall under site lighting.
2. Open `http://<device-ip>:8080/healthz` and check `backend` (`tensorrt` or `rknn`), `frames_processed` advancing, and `mqtt.rejected == 0`.
3. Subscribe on the host loopback broker to inspect batched v1.0.0 OCR messages:
   ```bash
   mosquitto_sub -h 127.0.0.1 -p 1883 -t '<device_name>/ocr/#' -v
   ```

### Troubleshooting

| Symptom | Fix |
|---|---|
| Commissioning page does not load | Run `docker ps` on the box and check `docker logs edge-ocr-app` |
| Preview is blank or frozen | Verify the camera RTSP URL is reachable from the Edge AI Box |
| Garbled or missing characters | Confirm `language` matches your label (Rockchip), verify lighting/focus, try `enhance=clahe` or `enhance=adaptive`, and on Jetson tune `det_threshold` / `box_threshold` in `config/config.json` before recreating the container |
