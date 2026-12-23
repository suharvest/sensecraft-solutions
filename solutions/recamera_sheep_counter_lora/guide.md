## Preset: LoRa Gateway (Full System) {#lora_gateway}

Count sheep at the gate and see real-time totals on your phone and in a Home Assistant dashboard — even on an off-grid farm with no WiFi in the field.

| Device | Purpose |
|--------|---------|
| reCamera 2002 | Runs YOLO sheep detector and gate-crossing counter |
| XIAO ESP32-S3 + Wio-SX1262 (×2) | Pair of Meshtastic LoRa nodes: one transmitter wired to reCamera at the gate, one USB receiver plugged into the gateway |
| reComputer R1100 / Raspberry Pi | Gateway — bridges LoRa messages to MQTT and Home Assistant |

**What you'll get:**
- Automatic IN / OUT / INSIDE sheep counts every time an animal crosses the gate
- LoRa heartbeat every 15 minutes to keep all displays in sync
- Real-time Home Assistant dashboard with daily totals and trend history
- Works off-grid — only the gateway computer needs a LAN connection to HA

**Requirements:** reCamera connected via USB or Ethernet · 2× XIAO ESP32-S3 with Wio-SX1262 LoRa boards (gate transmitter + gateway USB receiver) · reComputer or Raspberry Pi running Home Assistant on the local network

---

## Step 1: Deploy Sheep Counter to reCamera {#deploy_recamera type=recamera_cpp required=true config=devices/recamera.yaml}

Deploy the sheep counter to your reCamera; it starts automatically on boot.

### Wiring

1. Connect reCamera to your computer via USB-C or Ethernet
2. Connect the gate XIAO ESP32-S3 LoRa transmitter to reCamera's UART port (`/dev/ttyS3`) after disabling Meshtastic GPS in Step 2 (so GPIO 43/44 are free for Serial Module):
   - XIAO `D6` (`GPIO 43`, TX) → reCamera RX
   - XIAO `D7` (`GPIO 44`, RX) → reCamera TX
   - Shared GND
   - *(Optional for Detection Sensor alerts)* Wire reCamera header pin **D1** (SG2002 Linux sysfs `GPIO 490`, 3.3 V output pulsed for 0.5 s on each crossing) to a free XIAO ESP32-S3 input pin — use **`D1` (`GPIO 2`)**, **`D2` (`GPIO 3`)**, or **`D3` (`GPIO 4`)** (do **not** use `D0`/`GPIO 1`, which Meshtastic's `seeed_xiao_s3` firmware reserves as `PIN_GPS_STANDBY`, nor I2C `D4`/`D5`, UART `D6`/`D7`, or LoRa SPI `D8`–`D10`)
3. Enter your reCamera IP address (USB default: `192.168.42.1`) and SSH password

### Deployment Complete

Deployment stops the reCamera's default Node-RED service. After deployment, SSH into the camera and tail the log to confirm it's running:

```
ssh recamera@192.168.42.1
tail -f /var/log/sheep_counter.log
```

You should see detection events like `EVT,IN,1,0,1,123` appearing when sheep cross the gate line.

### Troubleshooting

| Issue | Solution |
|-------|---------|
| SSH connection failed | Check cable; try password `recamera.2` if `recamera` doesn't work |
| Counter exits immediately | Check `/var/log/sheep_counter.log`, then run `/etc/init.d/S85sscma-keepalive restart` |
| No log output after 2 min | Ensure SSCMA inference daemon is running: `/etc/init.d/S85sscma-keepalive start` |
| No UART events reaching XIAO | Confirm XIAO GND is shared with reCamera; check wiring on `/dev/ttyS3` |

---

## Step 2: Configure the XIAO LoRa Nodes {#configure_xiao type=manual required=true}

Flash Meshtastic firmware to both XIAO ESP32-S3 LoRa nodes (the gate transmitter and the gateway receiver) and configure the transmitter as a Serial + Detection Sensor node.

### Wiring

1. Connect the **gate transmitter** XIAO ESP32-S3 to your computer via USB-C
2. Open the [Meshtastic Web Flasher](https://flasher.meshtastic.org/) in Chrome/Edge
3. Select **XIAO ESP32-S3** as the target device and flash the latest stable Meshtastic firmware
4. After flashing, open the [Meshtastic Web Client](https://client.meshtastic.org/) to configure:
   - **Position → GPS Mode** → set to **`NOT_PRESENT`** (or **`DISABLED`**) first and save/reboot — the `seeed_xiao_s3` Meshtastic board definition otherwise binds `GPIO 43`/`44` (`D6`/`D7`) to GPS UART and `GPIO 1` (`D0`) to `PIN_GPS_STANDBY`
   - **Serial Module** → Enable → **Mode: `TEXTMSG`** (required so `EVT` / `HB` lines arrive as decoded text messages that `sheep-meshtastic-bridge` parses; `SIMPLE` sends raw bytes that the bridge ignores) → Baud Rate: `115200` → TX Pin: `43` (`D6`), RX Pin: `44` (`D7`)
   - **Detection Sensor Module** *(optional, if you wired reCamera D1 to a XIAO input pin)* → Enable → **Monitor GPIO**: enter the free XIAO ESP32-S3 GPIO number you wired (`2` for `D1`, `3` for `D2`, or `4` for `D3`; do **not** enter `1`/`D0` which is reserved for `PIN_GPS_STANDBY`, and do **not** enter `490` which is the reCamera SG2002 output pin number) → Detection high → Alert message prefix: `SHEEP`
   - Set the LoRa **Region**, matching **Channel Preset** (keep the primary channel aligned across both nodes), and a unique **Node name** (e.g. `SheepGate1`) so you can identify it on the mesh
5. Repeat steps 1–3 for the **second XIAO ESP32-S3 + Wio-SX1262 (gateway receiver)** and set the exact same LoRa **Region**, **Channel Preset**, and primary channel settings (give it a distinct name such as `SheepGateway1`); you will plug this receiver into the gateway USB port in Step 3

### Deployment Complete

Once configured and wired to reCamera, trigger a test crossing in front of the camera (do **not** apply 3.3 V externally while reCamera D1 is connected, because `S99sheep-counter` actively drives GPIO 490 LOW when idle; if you want to bench-test the XIAO Detection Sensor input directly, disconnect the reCamera D1 wire first). You should see:
- The raw `EVT,IN,...` line appearing in your Meshtastic channel as a decoded text message
- A "SHEEP" alert on your Meshtastic phone app within 30 seconds (when Detection Sensor is wired and enabled)

### Troubleshooting

| Issue | Solution |
|-------|---------|
| Flasher can't detect XIAO | Hold BOOT while plugging in USB; release after the port appears |
| No messages on the mesh | Check RF region and frequency match on both XIAO nodes (and your phone app); confirm channel preset is the same |
| Serial data arrives garbled | Confirm baud rate is 115200 on both the XIAO Serial Module and the reCamera UART |
| GPIO alerts not firing | Confirm reCamera D1 (SG2002 `GPIO 490`, pulsed ~0.5 s by `S99sheep-counter` on each `EVT` line) is wired to the exact XIAO ESP32-S3 GPIO number entered in **Monitor GPIO**, with shared GND |

---

## Step 3: Deploy Gateway Bridge to reComputer {#deploy_gateway type=docker_deploy required=true config=devices/gateway.yaml}

Deploy the bridge services to your gateway computer over SSH as two Docker containers (`sheep-meshtastic-bridge`, `sheep-ha-bridge`). They publish the sheep counts received over LoRa to Home Assistant via MQTT.

Before you start, ensure Home Assistant is running on your LAN and its MQTT integration is connected to the same broker with discovery enabled. You will enter the gateway SSH connection, MQTT broker IP, and Meshtastic receiver serial port in the deploy form.

### Prerequisites

- Docker and the Docker Compose plugin installed on the gateway (`docker compose version` prints a version).
- The gateway can pull `python:3.11-slim` and install Python packages (`paho-mqtt`, `meshtastic`) from PyPI on first start. A PyPI mirror is applied automatically on networks in China.
- The MQTT broker IP is reachable from the gateway on port 1883. Use the broker's LAN IP; `127.0.0.1` points to the container itself.
- If the gateway was set up with the earlier `install.sh` of this solution, stop and disable its two systemd services first. They run from `/opt/sheep-gateway`, restart automatically, and hold the Meshtastic serial port that the new container needs:

  ```
  sudo systemctl disable --now meshtastic-bridge ha-bridge
  sudo rm /etc/systemd/system/meshtastic-bridge.service /etc/systemd/system/ha-bridge.service
  sudo systemctl daemon-reload
  ```

  `/opt/sheep-gateway` is no longer used and can be removed with `sudo rm -rf /opt/sheep-gateway`.

### Wiring

1. Connect the LoRa receiver node (a second Meshtastic device, e.g. reComputer serial or a plugged-in USB Meshtastic radio) to the gateway computer

### Deployment Complete

After deployment, verify both containers are running:

```
ssh recomputer@<gateway-ip>
docker ps --filter name=sheep- --format '{{.Names}}\t{{.Status}}'
```

`sheep-meshtastic-bridge` and `sheep-ha-bridge` should both show `Up`. The first start installs Python packages and takes about a minute longer than later restarts.

Trigger a test crossing in front of reCamera and confirm decoded `EVT` text reaches the gateway bridge:

```
docker logs --tail 20 sheep-meshtastic-bridge
```

Look for a line such as `[mesh] ch=0 text=EVT,IN,...` (if the container stays `Up` but never logs `[mesh]`, verify the transmitter Serial Module is set to `TEXTMSG`, not `SIMPLE`).

Add the sheep counter dashboard in Home Assistant using the `ha_dashboard.yaml` file mounted inside the running `sheep-ha-bridge` container at `/app/ha_dashboard.yaml`:
1. Print the YAML from the gateway (works identically for remote SSH and local deployments) and copy its contents:
   ```
   ssh recomputer@<gateway-ip> "docker exec sheep-ha-bridge cat /app/ha_dashboard.yaml"
   ```
   *(If you deployed locally on the gateway, run `docker exec sheep-ha-bridge cat /app/ha_dashboard.yaml` directly, or read `assets/gateway/ha_dashboard.yaml` in the local solution directory.)*
2. In Home Assistant, go to **Settings → Dashboards → Add Dashboard → New dashboard from scratch** (for example, name it `Sheep Counter`) and open the new dashboard.
3. Click the **pencil icon (Edit Dashboard)** in the top right → click the **⋮ (three-dot menu)** → **Raw configuration editor**, replace the contents with the copied YAML, and click **Save**.

### Troubleshooting

| Issue | Solution |
|-------|---------|
| sheep-meshtastic-bridge restarting | Confirm the Meshtastic USB radio is plugged into the gateway and the serial port path matches (`ls /dev/ttyACM*`); check `docker logs sheep-meshtastic-bridge` |
| sheep-ha-bridge fails to connect | Confirm the MQTT broker IP is reachable on port 1883 and accepts the gateway connection |
| No MQTT messages | Verify the MQTT broker IP and that the broker accepts unauthenticated connections on port 1883 |
| sheep-meshtastic-bridge cannot open the serial port on a gateway set up with the earlier `install.sh` | The old `meshtastic-bridge` systemd service still holds the port; check with `systemctl is-active meshtastic-bridge ha-bridge` and disable both as described in Prerequisites |
| Containers missing after reboot | Containers use `restart: unless-stopped`; confirm Docker starts at boot with `systemctl is-enabled docker` |
| `pip install` fails in the container log | The gateway cannot reach PyPI; check its network or DNS, then run `docker compose -p sheep_gateway restart` in `~/sheep-gateway/gateway` (remote target) or redeploy this step |

### Target: Gateway (remote) {#gateway_remote type=remote device=recomputer_r11 device_name="reComputer / Raspberry Pi" config=devices/gateway.yaml default=true}

Deploy over SSH from this machine to the gateway. Enter the gateway IP address and SSH credentials, then the MQTT broker IP and serial port.

### Target: Gateway (this device) {#gateway_local type=local device=recomputer_r11 device_name="reComputer / Raspberry Pi" config=devices/gateway.yaml}

Run the deployment on the gateway itself. Enter the MQTT broker IP and serial port.

---

## Step 4: Open Sheep Counter Dashboard {#verify_dashboard type=web_dashboard required=true config=devices/ha_dashboard.yaml}

The full system is now running. Click below to open the Home Assistant sheep counter dashboard and confirm live counts are coming in.

### Deployment Complete

Your sheep counter is live! After Home Assistant opens, select the **Sheep Counter** dashboard you created in Step 3 from the sidebar. On the dashboard you will see:

- **IN / OUT / INSIDE** — real-time counters since the last dashboard reset
- **Last Event** (`sensor.sheep_last_event`) — displays the most recent crossing direction (`IN` / `OUT`); click the entity to inspect the gateway receipt timestamp and counts in its attributes
- **Daily history** — 24-hour trend graph

#### Quick Verification

1. Wave your hand in front of the camera (or walk past the gate line) to simulate a crossing
2. Watch the `EVT,IN,...` line appear in `/var/log/sheep_counter.log` on the reCamera
3. Within ~30 s, the IN counter should increment on the HA dashboard

#### Tips

- Mount reCamera at an angle to the gate so sheep cross the virtual line cleanly
- Adjust the gate-line position in the counter config if your crossing rate is low
- The LoRa heartbeat (`HB` messages every 15 min) keeps displays in sync after radio gaps

#### Next Steps

- [Project source & documentation](https://github.com/biancayoung/recamera-sheep-counter-lora)
- Add a Meshtastic phone app to get mobile alerts in the field

### Troubleshooting

| Issue | Solution |
|-------|---------|
| Dashboard page shows no data | Confirm ha-bridge is running, MQTT discovery is enabled in HA, and the `sensor.sheep_*` entities exist |
| Counts not updating | Trigger a manual crossing; check MQTT traffic with `mosquitto_sub -t sheep/# -v` |
| HA entities show unavailable | Confirm `sheep-ha-bridge` is running and re-save `ha_dashboard.yaml` in Home Assistant's **Raw configuration editor** |
