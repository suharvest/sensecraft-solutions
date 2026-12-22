## Preset: reCamera 2002 {#recamera_2002}

Install the native C++ Face Analysis service (`face-analysis`) and three CV181x `.cvimodel` files directly on a **reCamera 2002**, with on-stream privacy blur enabled by default.

- **Device:** reCamera 2002 reachable over USB (`192.168.42.1`) or LAN SSH.
- **Privacy default:** `enable_blur` defaults to `true` (`BLUR_ENABLED=1`) so detected faces are masked on the RTSP video stream.

## Step 1: Deploy Face Analysis {#deploy_face_analysis type=recamera_cpp required=true config=devices/recamera_face_analysis.yaml}

Choose whether to keep on-stream privacy blur enabled (`true` recommended) and configure your MQTT broker address. The deployer installs `face-analysis_0.5.3_riscv64.deb`, pushes the three models to `/userdata/local/models`, writes `/etc/face-analysis.conf`, and starts the service.

### Prerequisites

1. Connect reCamera 2002 over USB (`192.168.42.1`) or join it to your local network.
2. Default SSH credentials: username `recamera`, password `recamera` (`recamera.2` on earlier firmware).
3. On brand new units, enable SSH under `http://192.168.42.1/#/security` first.

### Troubleshooting

| Symptom | Fix |
|---|---|
| SSH connection failed | Over USB use `192.168.42.1`; over Wi-Fi or Ethernet check your router DHCP table |
| Password rejected | Try `recamera` or `recamera.2` |
| Service exits immediately | Another camera app still holds the video pipeline; reboot the camera and re-run this step |
| Faces are not blurred on RTSP | Re-deploy Step 1 with `enable_blur=true` and verify `BLUR_ENABLED=1` in `/etc/face-analysis.conf` |

---

## Step 2: Verify Privacy Blur & MQTT Output {#verify_face_analysis type=web_dashboard required=true config=devices/verify_face_analysis.yaml}

Open the camera web console to verify blurred video output and inspect anonymous demographic MQTT payloads.

### Deployment Complete

#### Quick verification

1. Open `http://<camera-ip>/`, sign in with your camera credentials, and inspect the live **Face Analysis** debug view (or play `rtsp://<camera-ip>:8554/live0`).
2. Step 1–2 m in front of the lens — confirm your face region is blurred on the stream (when `enable_blur=true`) while age-group, gender, and expression tags update in real time.
3. Verify MQTT output (use the `mqtt_port` configured in Step 1, default `1883`):
   - If you configured an external LAN broker:
     ```bash
     mosquitto_sub -h <mqtt-host> -p <mqtt-port> -t '#' -v
     ```
   - If you kept `mqtt_host=localhost`, subscribe locally on the camera over SSH (this deployment does not expose the local broker on `0.0.0.0`):
     ```bash
     ssh recamera@<camera-ip> "mosquitto_sub -h localhost -p <mqtt-port> -t '#' -v"
     ```
   Confirm anonymous JSON payloads arrive on your configured broker port.

#### Next steps

- Connect the MQTT output to your digital signage CMS, retail analytics pipeline, or Home Assistant dashboard by pointing `mqtt_host` to your LAN MQTT broker.
- **MQTT scope & security:** The SG2002 form configures `mqtt_host` and `mqtt_port` only (no username/password inputs) and leaves `/etc/mosquitto/mosquitto.conf` untouched. For production or shared networks, point `mqtt_host` to an external broker on an isolated camera VLAN or bridge upstream authentication.
- Keep `enable_blur=true` whenever streams are monitored or archived in public venues.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Web page does not load | Wait 30–60 seconds after deployment for the three models to initialize, then refresh |
| No face detected | Stand within 1–3 m facing the lens with even frontal lighting |
| No MQTT messages | Confirm `mqtt_host` and your configured `mqtt_port` (default `1883`) are reachable from both camera and subscriber |
