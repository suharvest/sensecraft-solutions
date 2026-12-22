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
