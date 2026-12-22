## Preset: reCamera 2002 {#recamera_2002}

Install the native C++ FaceMesh drowsiness detector (`facemesh-reader`) and face/landmark `.cvimodel` files directly on a **reCamera 2002**, then verify live eye-closure and yawn alerts.

- **Device:** reCamera 2002 reachable over USB (`192.168.42.1`) or LAN SSH.
- **Important:** Assistive fatigue alert only — not a certified automotive DMS or life-safety device.

## Step 1: Deploy Drowsiness Detection {#deploy_drowsiness type=recamera_cpp required=true config=devices/recamera_drowsiness.yaml}

Choose EAR (eye closure) and MAR (yawn) sensitivity thresholds and your MQTT broker address. The deployer installs `facemesh-reader_0.4.0_riscv64.deb`, pushes the face and 468-point landmark models to `/userdata/local/models`, writes `/etc/facemesh-reader.conf`, and starts the service.

### Prerequisites

1. Connect reCamera 2002 via USB (`192.168.42.1`) or join it to your local network.
2. Default SSH credentials: username `recamera`, password `recamera` (`recamera.2` on earlier firmware).
3. On brand new units, enable SSH under `http://192.168.42.1/#/security` first.

### Troubleshooting

| Symptom | Fix |
|---|---|
| SSH connection failed | Over USB use `192.168.42.1`; over Wi-Fi or Ethernet check your router DHCP table |
| Password rejected | Try `recamera` or `recamera.2` |
| Service exits immediately | Another camera app still holds the video pipeline; reboot the camera and re-run this step |
| Too many false drowsiness alerts | Re-deploy with lower EAR sensitivity (`0.18`) and check camera angle so eyes are not angled downward |

---

## Step 2: Verify Drowsiness Alerts & MQTT {#verify_drowsiness type=web_dashboard required=true config=devices/verify_drowsiness.yaml}

Open the camera web console to verify live 468-point FaceMesh tracking and test drowsiness triggers.

### Deployment Complete

#### Quick verification

1. Open `http://<camera-ip>/`, sign in with your camera credentials, and inspect the live **Drowsiness Detection** debug view (or play `rtsp://<camera-ip>:8554/live0`).
2. Sit 0.5–1.5 m in front of the lens and keep your eyes closed for 2–3 seconds — confirm the EAR value drops below threshold and triggers a drowsiness state.
3. Yawn deliberately to confirm MAR crosses the configured threshold.
4. Verify MQTT output (use the `mqtt_port` configured in Step 1, default `1883`):
   - If you configured an external LAN broker:
     ```bash
     mosquitto_sub -h <mqtt-host> -p <mqtt-port> -t '#' -v
     ```
   - If you kept `mqtt_host=localhost`, subscribe locally on the camera over SSH (this deployment does not expose the local broker on `0.0.0.0`):
     ```bash
     ssh recamera@<camera-ip> "mosquitto_sub -h localhost -p <mqtt-port> -t '#' -v"
     ```
   Verify JSON alertness payloads arrive in real time.

#### Next steps

- Wire the MQTT topic into a local buzzer relay, fleet alerting gateway, or Home Assistant automation by pointing `mqtt_host` to your LAN MQTT broker.
- **MQTT scope & security:** The SG2002 form configures `mqtt_host` and `mqtt_port` only (no username/password inputs) and leaves `/etc/mosquitto/mosquitto.conf` untouched. For production or shared networks, point `mqtt_host` to an external broker on an isolated camera VLAN or bridge upstream authentication.
- Validate EAR/MAR thresholds under real cabin or control-room lighting before enabling audible alarms.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Web page does not load | Wait 30–60 seconds after install for the service to start, then refresh |
| Face not tracked | Improve frontal lighting, remove dark sunglasses, and keep face within 0.5–1.5 m |
| No MQTT messages | Confirm `mqtt_host` and your configured `mqtt_port` (default `1883`) are reachable from both camera and subscriber |
