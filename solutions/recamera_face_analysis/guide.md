## Preset: AI Camera {#ai_camera}

Run privacy-first face attribute analysis directly on an all-in-one AI camera — choose **reCamera Pro** (App Center `face-analysis` 0.3.0 running YuNet-640 + FairFace-R34 FP16) or **reCamera 2002** (native C++ `face-analysis` with on-stream RTSP privacy blur).

- **Devices:** reCamera Pro (USB `192.168.42.1` or LAN HTTPS port `443`) or reCamera 2002 (USB `192.168.42.1` or LAN SSH).
- **Privacy default:** `enable_blur` defaults to `true` so detected faces are masked on the live video stream.

## Step 1: Deploy Face Analysis App {#deploy_face_analysis type=recamera_pro_app required=true config=devices/recamera_pro_face_analysis.yaml}

Select the mode matching your camera hardware below to activate **reCamera Pro** (App Center) or install native C++ Face Analysis on **reCamera 2002** (SSH).

### Troubleshooting

| Symptom | Fix |
|---|---|
| Wrong deployment fields shown | Select the mode below that matches your camera (**reCamera Pro** for HTTPS App Center or **reCamera 2002** for SSH). |
| Cannot reach camera IP | Confirm the camera is powered on and on the same LAN (USB default `192.168.42.1`). |

### Mode: reCamera Pro {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/recamera_pro_face_analysis.yaml default=true}

Configure and activate the pre-installed `face-analysis` (`0.3.0`) application from the **reCamera Pro** App Center (YuNet-640 + FairFace-R34 FP16 on RV1126B NPU). Keep `enable_blur=true` to blur faces by default; leave `mqtt_host` empty for local preview only, or fill in `mqtt_host`, `mqtt_port` (default `1883`), and optional `mqtt_username` / `mqtt_password` to forward anonymous demographic events over MQTT (set a unique `device_name` per camera when sharing one broker, because `device_name` also scopes the MQTT client ID).

### Prerequisites

1. Connect reCamera Pro via USB (`192.168.42.1`) or local network (HTTPS port `443`).
2. Confirm `face-analysis` (`0.3.0`) is installed in the device's **App Center** (exact package reference and checksum live in `devices/recamera_pro_face_analysis.yaml`).
3. Use your web dashboard account (`admin` by default), not SSH credentials.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Login rejected | Use the web console password (default user `admin`), not SSH credentials |
| App not found in App Center | Open the device web panel -> **App Center**, install `face-analysis` (`0.3.0`), then re-run this step |
| Connection timeout | Check the camera IP and make sure HTTPS port `443` is reachable |

### Mode: reCamera 2002 {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/recamera_face_analysis.yaml}

Install `face-analysis_0.6.4_riscv64.deb` and three CV181x `.cvimodel` files on **reCamera 2002** over SSH. Choose whether to keep on-stream privacy blur enabled (`true` recommended) and configure your MQTT broker address; the MQTT settings are written to `/etc/face-analysis.conf`. Your Privacy Blur choice replaces the setting in the camera console and applies to every app on this camera that can blur.

### Prerequisites

1. Connect reCamera 2002 over USB (`192.168.42.1`) or join it to your local network.
2. Default SSH credentials: username `recamera`, password `recamera` (`recamera.2` on earlier firmware).
3. On brand new units, enable SSH under `http://192.168.42.1/#/security` first.

### Troubleshooting

| Symptom | Fix |
|---|---|
| SSH connection failed | Over USB use `192.168.42.1`; over Wi-Fi or Ethernet check your router DHCP table |
| Password rejected | Try `recamera` or `recamera.2` |
| `Could not save the Privacy Blur setting` | Free up space on the camera's `/userdata` partition, then re-run this step. The app is not started until the setting is saved |
| Service exits immediately | Another camera app still holds the video pipeline; reboot the camera and re-run this step |
| Faces are not blurred on RTSP | Turn on Privacy masking in the camera console, or re-deploy Step 1 with `enable_blur=true`; `/userdata/local/blur.conf` then contains `BLUR_ENABLED=1` |

---

## Step 2: Verify Privacy Blur & MQTT Output {#verify_face_analysis type=web_dashboard required=true config=devices/verify_face_analysis_pro.yaml}

Open the camera web console matching your hardware (**reCamera Pro** over HTTPS port `443`, or **reCamera 2002** over HTTP port `80`) to verify privacy-blurred video output and inspect anonymous demographic MQTT payloads.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Web page does not load | Wait 30–60 seconds after deployment for the models to initialize, then refresh |
| Certificate warning in browser (reCamera Pro) | Expected for a local device self-signed certificate; proceed to open the dashboard |
| No face detected | Stand within 1–3 m facing the lens with even frontal lighting |
| No MQTT messages | Confirm `mqtt_host`, `mqtt_port` (default `1883`), unique `device_name`, and broker credentials (reCamera Pro) are reachable from the camera |

### Mode: reCamera Pro {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/verify_face_analysis_pro.yaml default=true}

Open `https://<camera-ip>/` (HTTPS port `443`; accept the local self-signed certificate prompt in your browser), sign in, confirm `face-analysis` is Active in **App Center**, then open **Live Preview** (or **Live View**) to verify detected faces are blurred (when `enable_blur=true`) and demographic attributes update in real time.

### Deployment Complete

- If you configured `mqtt_host`, subscribe to `<device_name>/#` on your broker to verify anonymous attribute events arrive (ensure every Pro camera sharing the broker uses a distinct `device_name`).
- Keep `enable_blur=true` whenever streams are monitored or archived in public venues.

### Mode: reCamera 2002 {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/verify_face_analysis.yaml}

Open `http://<camera-ip>/`, sign in with your camera credentials, and inspect the live **Face Analysis** debug view (or play `rtsp://<camera-ip>:8554/live0`). Step 1–2 m in front of the lens and confirm your face region is blurred (when `enable_blur=true`) while age-group, gender, and expression tags update in real time.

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

---

## Preset: IP Camera + Edge AI Box {#ip_camera_box}

Run the shared Edge Face Analysis container (`edge-face-trt` on **reComputer J40 / J30** or `edge-face-rknn` on **reComputer RK3588 / RK3576**) in `--mode attributes` (YuNet-640 + FairFace-R34 + default Gaussian privacy blur) against any existing RTSP camera, exposing a read-only commissioning console on loopback `127.0.0.1:8080` by default and publishing contract-validated JSON to MQTT.

- **Camera:** Any RTSP / IP camera mounted at eye level facing the viewing zone or entrance. Test the RTSP URL in VLC before deploying.
- **Shared post-processing & contract:** All four box targets share identical YuNet decoding, FairFace ROI cropping (`crop_pad=-0.05`, `min_face_px=48`), Gaussian face privacy blur, and MQTT payload validation; only the inference backend (TensorRT vs. RKNN) changes per board.
- **Bundled MQTT broker & Compose project:** Mosquitto listens on `127.0.0.1:1883` and the commissioning UI binds to `127.0.0.1:8080` by default; `.env` persists `COMPOSE_PROJECT_NAME` so `docker compose` commands run from the deployed directory target this stack. To forward to an authenticated external BI / CMS broker post-deploy, update `mqtt.host`, `mqtt.port`, and credentials in `config/config.json`, then recreate the service (`docker compose up -d --force-recreate face-analysis`).

## Step 1: Deploy Edge Face Analysis AI Box {#deploy_face_box type=docker_deploy required=true config=devices/jetson_face_analysis.yaml}

Select your target Edge AI Box, RTSP camera URL, sampling FPS, and privacy blur preference (`true` recommended). The step verifies model digests, stages board-native runtime bindings, writes `config/config.json`, and starts the Face Analysis container and local Mosquitto broker.

### Prerequisites

- **Jetson (reComputer J40 / J30):**
  - JetPack 6.x with Docker, NVIDIA container runtime, and TensorRT tools installed.
  - Internet access to pull the face runtime image and ONNX models (or pre-staged offline artifacts; see Troubleshooting).
  - First boot compiles FP16 TensorRT engines on-device (about 2–3 minutes on Orin Nano); later restarts reuse them.
- **Rockchip NPU (reComputer RK3588 / RK3576):**
  - Docker and Rockchip `rknpu2` (2.3.x) with `rknn_toolkit_lite2` installed under system Python 3.
  - Internet access to pull the face runtime image and `.rknn` models (or pre-staged offline artifacts; see Troubleshooting).

### Troubleshooting

| Symptom | Fix |
|---|---|
| `download failed` or `sha256 mismatch` | Confirm access to `sensecraft-statics.seeed.cc`, or pre-stage the verified model files in `models/` / supply `model_base_url` |
| `Failed to pull face runtime image` | Confirm access to `sensecraft-missionpack.seeed.cn`, or pre-load the image and set `face_image` |
| `librknnrt.so not found` or `rknnlite is not importable` | Install Rockchip `rknpu2` (2.3.x) and `rknn_toolkit_lite2` under system `python3` |
| `trtexec not found` (Jetson) | Install JetPack 6 TensorRT development tools (`/usr/src/tensorrt/bin/trtexec`) before redeploying |
| Port `8080` or `1883` already in use | Stop the conflicting service on the host and re-run this step |

> **Offline / air-gapped deployment:** Pre-load both `eclipse-mosquitto:2` and the digest-pinned face runtime image (or override it via `face_image` to a private registry), and pre-stage the verified ONNX (Jetson) or `.rknn` (Rockchip) model files in `models/` (or point `model_base_url` to an internal mirror). Exact pinned image digests and model checksums live in `devices/*.yaml` and `assets/*/docker-compose.yml`.

### Target {#jetson_j40_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_face_analysis.yaml default=true}

Deploy over SSH to a reComputer J40 (Jetson Orin NX, TensorRT FP16).

### Target {#jetson_j40_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_face_analysis.yaml}

Deploy directly on this reComputer J40 (Jetson Orin NX, TensorRT FP16).

### Target {#jetson_j30_remote type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_face_analysis.yaml}

Deploy over SSH to a reComputer J30 (Jetson Orin Nano, TensorRT FP16).

### Target {#jetson_j30_local type=local device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_face_analysis.yaml}

Deploy directly on this reComputer J30 (Jetson Orin Nano, TensorRT FP16).

### Target {#rk3588_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_face_analysis.yaml}

Deploy over SSH to a reComputer RK3588 (6 TOPS RKNN NPU, FP16).

### Target {#rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_face_analysis.yaml}

Deploy directly on this reComputer RK3588 (6 TOPS RKNN NPU, FP16).

### Target {#rk3576_remote type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_face_analysis.yaml}

Deploy over SSH to a reComputer RK3576 (6 TOPS RKNN NPU, FP16).

### Target {#rk3576_local type=local device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_face_analysis.yaml}

Deploy directly on this reComputer RK3576 (6 TOPS RKNN NPU, FP16).

---

## Step 2: Verify Privacy Blur & MQTT Output {#verify_face_box type=web_dashboard required=true config=devices/verify_face_box.yaml}

Open the Edge AI Box commissioning page on loopback `127.0.0.1:8080` (locally on the box or over an SSH tunnel) to verify live blurred overlays, backend health counters, and MQTT JSON output.

### Deployment Complete

#### Quick verification

1. On the Edge AI Box, open `http://127.0.0.1:8080/`. From a remote workstation, forward port `8080` over SSH first and then open `http://127.0.0.1:8080/` locally:
   ```bash
   ssh -L 8080:127.0.0.1:8080 <user>@<device-ip>
   ```
   Confirm the MJPEG preview shows blurred faces (when `enable_blur=true`) and demographic labels. (To expose port `8080` on an isolated camera VLAN only, set `HTTP_BIND_HOST=<box-vlan-ip>` in `.env` and run `docker compose up -d --force-recreate face-analysis` from the deployed directory.)
2. Open `http://127.0.0.1:8080/healthz` and check `backend` (`tensorrt` or `rknn`), `mode == "attributes"`, `frames_processed` advancing, and `mqtt.rejected == 0`.
3. Subscribe on the host loopback broker to inspect anonymous attribute messages:
   ```bash
   mosquitto_sub -h 127.0.0.1 -p 1883 -t '<device_name>/attributes/#' -v
   ```

### Troubleshooting

| Symptom | Fix |
|---|---|
| Commissioning page does not load | Run `docker ps` on the box and check `docker logs edge-face-attributes-app` |
| Preview is blank or frozen | Verify the camera RTSP URL is reachable from the Edge AI Box |
| Faces are gated without attributes | Move closer to the camera so the face box exceeds `min_face_px` (`48` px) |
