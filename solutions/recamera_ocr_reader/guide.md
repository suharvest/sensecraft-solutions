## Preset: reCamera 2002 {#recamera_2002}

Install the native C++ PP-OCRv3 service (`ppocr-reader`) and selected Chinese or English models directly on a **reCamera 2002**, then verify live text extraction and MQTT output.

- **Device:** reCamera 2002 reachable over USB (`192.168.42.1`) or LAN SSH.
- **Exclusive camera access:** Only one vision pipeline can own the camera at a time; deploying installs `ppocr-reader_0.6.0_riscv64.deb` and disables `node-red` and `sscma-node` autostart in `/etc/init.d/` (removing an `S*` symlink if it already points to a `K*` script, or renaming `S*` to `K*`). To restore both services later, switch back in Console System Settings, or under `/etc/init.d/` recreate the `S*` symlinks (for symlinked scripts) / rename `K*node-red*` and `K*sscma-node*` back to `S*`.

## Step 1: Deploy PP-OCRv3 Reader {#deploy_ppocr type=recamera_cpp required=true config=devices/recamera_ppocr.yaml}

Choose the recognition language (`chinese` or `english`), optional image enhancement (`none`, `adaptive`, `clahe`, or `gray`), and MQTT broker address. The deployer uploads the `.deb` package and required `.cvimodel` + dictionary files, writes override flags to `/etc/ppocr-reader.conf` when non-default options are selected (removing it to use built-in defaults for default Chinese OCR), and starts `ppocr-reader`.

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

---

## Step 2: Verify Live OCR & MQTT Output {#verify_ocr type=web_dashboard required=true config=devices/verify_ocr_2002.yaml}

Open the camera web console to verify live text overlays and inspect MQTT output.

### Deployment Complete

#### Quick verification

1. Open `http://<camera-ip>/`, sign in with your camera credentials, and open the active **OCR Text Reader** debug view (or play `rtsp://<camera-ip>:8554/live0`).
2. Hold a printed Chinese/English label or point the lens at a meter display — bounding boxes and decoded strings should update in real time.
3. Verify MQTT output (use the `mqtt_port` configured in Step 1, default `1883`):
   - If you configured an external LAN broker:
     ```bash
     mosquitto_sub -h <mqtt-host> -p <mqtt-port> -t '#' -v
     ```
   - If you kept `mqtt_host=localhost`, subscribe locally on the camera over SSH (this deployment does not expose the local broker on `0.0.0.0`):
     ```bash
     ssh recamera@<camera-ip> "mosquitto_sub -h localhost -p <mqtt-port> -t '#' -v"
     ```
   Confirm JSON payloads appear with the recognized text strings.

#### Next steps

- Integrate the MQTT JSON feed into your MES, Node-RED flow, or Home Assistant MQTT sensors by pointing `mqtt_host` to your LAN MQTT broker.
- **MQTT scope & security:** The reCamera 2002 form configures `mqtt_host` and `mqtt_port` only (no username/password inputs) and leaves `/etc/mosquitto/mosquitto.conf` untouched. For production or shared networks, point `mqtt_host` to an external broker on an isolated camera VLAN or bridge upstream authentication.
- If specular glare or faint thermal ink reduces recall, re-deploy Step 1 with `enhance=clahe` or `enhance=adaptive`.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Web page does not load | Wait 30–60 seconds after deployment for the camera service to initialize, then refresh |
| No MQTT messages | Verify `mqtt_host` and your configured `mqtt_port` (default `1883`) are reachable from the camera and your subscriber |
| Low accuracy on dark screens | Add diffused front lighting or enable `clahe` image enhancement |

---

## Preset: reCamera Pro {#recamera_pro}

Configure and activate the `ocr` application from the **reCamera Pro** App Center, optionally forwarding recognized text events to your MQTT broker.

- **Device:** reCamera Pro reachable over USB (`192.168.42.1`) or LAN HTTPS (port 443).
- **Prerequisite:** Ensure the `ocr` app is installed from the camera's own App Center before running Step 1.

## Step 1: Activate OCR App on reCamera Pro {#deploy_pro_ocr type=recamera_pro_app required=true config=devices/recamera_pro_ocr.yaml}

Enter the reCamera Pro web console credentials (default user `admin`) and a device name. Leave `mqtt_host` empty for local preview only, or fill in `mqtt_host`, `mqtt_port` (default `1883`), and optional `mqtt_username` / `mqtt_password` to forward OCR events to an authenticated MQTT broker.

### Prerequisites

1. Connect reCamera Pro via USB (`192.168.42.1`) or local network.
2. Confirm the `ocr` app is installed in the device's **App Center**.
3. Use your web dashboard account (`admin` by default), not SSH credentials.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Login rejected | Use the web console password (default user `admin`), not SSH credentials |
| App not found in App Center | Open the device web panel -> **App Center**, install `ocr`, then re-run this step |
| Connection timeout | Check the camera IP and make sure HTTPS port `443` is reachable |

---

## Step 2: Verify OCR in Live Preview {#verify_pro_ocr type=web_dashboard required=true config=devices/verify_ocr_pro.yaml}

Open the reCamera Pro web dashboard and verify real-time OCR detections in Live Preview.

### Deployment Complete

#### Quick verification

1. Open `http://<camera-ip>/` (accept the local self-signed HTTPS certificate prompt if redirected to port `443`).
2. Sign in, verify `ocr` is Active in **App Center**, then open **Live Preview** (or **Live View**) in the sidebar to confirm text boxes and decoded strings appear on a test label or meter screen.
3. If you configured `mqtt_host`, subscribe to `<device_name>/#` on your broker to verify structured OCR events arrive.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Certificate warning in browser | Expected for a local device self-signed certificate; proceed to open the dashboard |
| No detections shown | Verify the `ocr` app shows Active in **App Center**, and re-test with a well-lit printed label |
| No MQTT events | Confirm `mqtt_host`, `mqtt_port`, and broker credentials entered in Step 1 |

---

## Preset: IP Camera + Edge AI Box {#ip_camera_box}

Run the shared two-stage PP-OCRv3 container (`edge-ocr-trt` on **reComputer J40 / J30** or `edge-ocr-rknn` on **reComputer RK3588 / RK3576**) against any existing RTSP camera, exposing a read-only commissioning console on port `8080` and publishing contract-validated JSON to MQTT.

- **Camera:** Any RTSP / IP camera pointed at the label, nameplate, or meter screen. Test the RTSP URL in VLC before deploying.
- **Shared post-processing & contract:** All four box targets share identical DBNet unclip decoding, perspective cropping, image enhancement (`none` / `adaptive` / `clahe` / `gray`), CTC decoding (`chinese` / `english`), and batched v1.0.0 MQTT payload validation; only the inference backend plugin (TensorRT vs. RKNN) changes per board.
- **Bundled MQTT broker:** Listens on `127.0.0.1:1883` for local commissioning. To forward to an authenticated external MES / SCADA broker post-deploy, update `mqtt.host`, `mqtt.port`, and credentials in `config/config.json`, then recreate the service (`docker compose up -d --force-recreate ocr`) so the bind-mounted file inode refreshes cleanly.

## Step 1: Deploy PP-OCRv3 Edge AI Box {#deploy_ocr_box type=docker_deploy required=true config=devices/jetson_ocr.yaml}

Select your target Edge AI Box, RTSP camera URL, recognition language (`chinese` or `english`), and optional image enhancement (`none`, `adaptive`, `clahe`, or `gray`). The step verifies model digests, stages board-native runtime bindings, writes `config/config.json`, and starts the OCR container and local Mosquitto broker.

### Prerequisites

1. **Jetson (reComputer J40 / J30):** JetPack 6.x with NVIDIA container runtime, `/usr/src/tensorrt/bin/trtexec`, and `/usr/lib/python3.10/dist-packages/tensorrt`. Deployment automatically pulls the digest-pinned `sensecraft-missionpack.seeed.cn/solution/edge-ocr-trt:0.1.0@sha256:4ec6109e19cedbe281059a58c006131848243a1b46247630b1bebaea53835c03` image and downloads SHA-256 verified PP-OCRv3 ONNX weights from the Seeed CDN (`sensecraft-statics.seeed.cc`) to build FP16 engines on-device (about 5–8 minutes on Orin NX). For offline boards, prepare both (1) the pre-loaded container image (or private registry override via `ocr_image`) and (2) the verified ONNX files pre-staged in `models/` (or an internal mirror via `model_base_url`).
2. **Rockchip NPU (reComputer RK3588 / RK3576):** Rockchip `rknpu2` runtime (2.3.x) and `rknn_toolkit_lite2` under system `python3`. Deployment automatically pulls the digest-pinned `sensecraft-missionpack.seeed.cn/solution/edge-ocr-rknn:0.1.0@sha256:f9bcadafdd32080cc6d20063d2dfc284483f882286001a65eae110c1aa670b71` image and downloads the board's SHA-256 verified `.rknn` weights from the Seeed CDN (`sensecraft-statics.seeed.cc`). For offline boards, prepare both (1) the pre-loaded container image (or private registry override via `ocr_image`) and (2) the verified `.rknn` files pre-staged in `models/` (or an internal mirror via `model_base_url`).

### Troubleshooting

| Symptom | Fix |
|---|---|
| `download failed` or `sha256 mismatch` | Confirm access to `sensecraft-statics.seeed.cc`, or pre-stage the verified model files in `models/` / supply `model_base_url` |
| `Failed to pull OCR image` | Confirm access to `sensecraft-missionpack.seeed.cn`, or pre-load the image and set `ocr_image` |
| `librknnrt.so not found` or `rknnlite is not importable` | Install Rockchip `rknpu2` (2.3.x) and `rknn_toolkit_lite2` under system `python3` |
| `trtexec not found` (Jetson) | Install JetPack 6 TensorRT development tools before redeploying |
| Port `8080` or `1883` already in use | Stop the conflicting service on the host and re-run this step |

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

1. Open `http://<device-ip>:8080/` and confirm the MJPEG preview shows green text polygons and decoded strings over your label or meter display.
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
| Garbled or missing characters | Confirm `language` matches your label and try `enhance=clahe` or `enhance=adaptive` |
