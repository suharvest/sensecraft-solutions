## Preset: IP Cameras + Edge Box {#ip_camera_box}

Keep the IP cameras already in your car park and add one edge box on the same network to analyse their pictures. You draw a box around each bay in a web page; the box sends every bay's occupied / free state to your MQTT server.

| Device | Purpose |
|--------|---------|
| reComputer J30 / J40 (Jetson Orin Nano / Orin NX, JetPack 6.2) or reComputer RK3588 / RK3576 | Analyses every camera picture and decides whether each bay has a car |
| IP camera | Your existing cameras, sending an H.264 RTSP stream |
| MQTT server | Receives the bay states for guidance signs, a parking system or Home Assistant |

**What you'll get:**
- Draw and name every bay over the live camera picture in a web page
- Whenever a bay changes, an MQTT message with the latest state of every bay on that camera
- A visible signal when a camera stream drops (its bays turn `unknown`)

**Requirements:** Edge box, cameras and MQTT server on the same LAN · Internet access on the edge box during deployment · An MQTT server (for example Mosquitto)

## Step 1: Deploy Bay Detection {#deploy_occupancy type=docker_deploy required=true config=devices/jetson_occupancy.yaml}

Install the bay detection service on the edge box. Enter the camera addresses and the MQTT server; there is no config file to edit.

### Prerequisites

1. With a reComputer J30 / J40: it must be a Jetson Orin Nano or Orin NX module on JetPack 6.2. Other Jetson modules or system versions are stopped at the first deploy step.
2. With a reComputer RK3588 or RK3576: its system must include Rockchip's AI accelerator (RKNN), video decode (MPP) and RGA libraries.
3. Every camera's RTSP address has been opened in VLC and shows a picture.
4. You know the MQTT server's address and port, plus a username and password if it requires login.
5. Ports 8080 (slot editor) and 8099 (status check) are free on the box. If one is taken, enter a different slot editor port or status port in the form.

### Wiring

1. Mount each camera high and angled down so every bay is clearly visible and not fully hidden by the car next to it.
2. Connect the cameras and the edge box by Ethernet to the same switch or router (a PoE switch can power the cameras).
3. In each camera's web settings, set the stream you will use (the sub-stream is enough) to H.264.
4. Note each camera's RTSP address. For a Hikvision camera: `rtsp://user:password@camera-ip:554/Streaming/Channels/102` (102 is the sub-stream).
5. Fill in the camera addresses (comma-separated for several cameras), the site ID and the MQTT server, then click Deploy.

Each camera starts with one example bay, P-01 (a box in the lower middle of the picture). Delete it or drag it onto a real bay in Step 2.

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Deploy stops at "UNSUPPORTED_JETSON_MODULE" | This Jetson is not an Orin Nano or Orin NX module. This solution supports reComputer J30 / J40 (Jetson Orin Nano / Orin NX) only |
| Deploy stops at "UNSUPPORTED_JETPACK" or "UNSUPPORTED_TENSORRT" | The system is not JetPack 6.2; reflash JetPack 6.2 and deploy again |
| The RK3588 / RK3576 check reports "missing …" | If a path is printed below it, enter that path in the matching field (for example "RKNN runtime library") and deploy again. If no path is printed, the board lacks that library: install the RKNN runtime (rknpu2), MPP, RGA, gstreamer1.0-plugins-bad and gstreamer1.0-rockchip first |
| "Not an RTSP address" | Camera addresses must start with `rtsp://`, with commas between addresses |
| Camera addresses and camera IDs do not match in number | Give one ID per address, or leave the IDs empty to number them automatically |
| Downloading the detection model fails | Make sure the edge box can reach the internet, then deploy again |
| Deploy stops at "Wait for the parking service to start" | On the box, run `docker logs edge-parking-occupancy-jetson` (RK3588: `edge-parking-occupancy-rk3588`, RK3576: `edge-parking-occupancy-rk3576`). The usual cause is port 8080 or 8099 in use: choose another slot editor port or status port |

### Target {#occupancy_remote type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_occupancy.yaml default=true}

Deploy to a reComputer J30 (Jetson Orin Nano, JetPack 6.2) over the network (SSH) from this computer.

### Deployment Complete

The last deploy step waits until bay detection is ready, so a successful deploy means the service is running. Open `http://<host-ip>:8080/slots/editor` in a browser (or the slot editor port you entered) and you should see the camera picture. Next, draw the bays in Step 2.

### Target {#occupancy_local type=local device=recomputer_j30 device_name="reComputer J30 (this machine)" config=devices/jetson_occupancy.yaml}

Install on this machine when this app runs on the reComputer J30 itself.

### Deployment Complete

The last deploy step waits until bay detection is ready, so a successful deploy means the service is running. Open `http://127.0.0.1:8080/slots/editor` in a browser (or the slot editor port you entered) and you should see the camera picture. Next, draw the bays in Step 2.

### Target {#j40_occupancy_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_occupancy.yaml}

Deploy to a reComputer J40 (Jetson Orin NX, JetPack 6.2) over the network (SSH) from this computer.

### Deployment Complete

The last deploy step waits until bay detection is ready, so a successful deploy means the service is running. Open `http://<host-ip>:8080/slots/editor` in a browser (or the slot editor port you entered) and you should see the camera picture. Next, draw the bays in Step 2.

### Target {#j40_occupancy_local type=local device=recomputer_j40 device_name="reComputer J40 (this machine)" config=devices/jetson_occupancy.yaml}

Install on this machine when this app runs on the reComputer J40 itself.

### Deployment Complete

The last deploy step waits until bay detection is ready, so a successful deploy means the service is running. Open `http://127.0.0.1:8080/slots/editor` in a browser (or the slot editor port you entered) and you should see the camera picture. Next, draw the bays in Step 2.

### Target {#rk3588_occupancy_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_occupancy.yaml}

Deploy to a reComputer RK3588 over the network (SSH) from this computer.

### Deployment Complete

The last deploy step waits until bay detection is ready, so a successful deploy means the service is running. Open `http://<host-ip>:8080/slots/editor` in a browser (or the slot editor port you entered) and you should see the camera picture. Next, draw the bays in Step 2.

### Target {#rk3588_occupancy_local type=local device=recomputer_rk3588 device_name="reComputer RK3588 (this machine)" config=devices/rk3588_occupancy.yaml}

Install on this machine when this app runs on the reComputer RK3588 itself.

### Deployment Complete

The last deploy step waits until bay detection is ready, so a successful deploy means the service is running. Open `http://127.0.0.1:8080/slots/editor` in a browser (or the slot editor port you entered) and you should see the camera picture. Next, draw the bays in Step 2.

### Target {#rk3576_occupancy_remote type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_occupancy.yaml}

Deploy to a reComputer RK3576 over the network (SSH) from this computer.

### Deployment Complete

The last deploy step waits until bay detection is ready, so a successful deploy means the service is running. Open `http://<host-ip>:8080/slots/editor` in a browser (or the slot editor port you entered) and you should see the camera picture. Next, draw the bays in Step 2.

### Target {#rk3576_occupancy_local type=local device=recomputer_rk3576 device_name="reComputer RK3576 (this machine)" config=devices/rk3576_occupancy.yaml}

Install on this machine when this app runs on the reComputer RK3576 itself.

### Deployment Complete

The last deploy step waits until bay detection is ready, so a successful deploy means the service is running. Open `http://127.0.0.1:8080/slots/editor` in a browser (or the slot editor port you entered) and you should see the camera picture. Next, draw the bays in Step 2.

## Step 2: Draw the Parking Bays {#draw_slots type=web_dashboard required=true config=devices/slot_editor.yaml}

Draw a box around every bay on each camera's picture, give it a bay number, and see each bay's live state.

### Wiring

1. Open the slot editor (`http://<edge-box-ip>:8080/slots/editor`, or the port you entered when deploying) and pick a camera in the Camera list; the live picture appears.
2. Deal with the example bay P-01 first: click the ✕ next to it in the list on the right to delete it, or drag its four corners onto a real bay and change P-01 to the real bay number in the list.
3. Press and drag on an empty area of the picture (outside any bay) to draw a rectangle; releasing the mouse adds a bay.
4. Drag the bay's four corners onto the four corners of the parking bay in the picture.
5. In the list on the right, replace the generated number with the bay number (for example B1-023).
6. Repeat steps 3–5 for every bay this camera can see. To delete a bay, click its ✕ in the list.
7. Click Save. The message "Saved, applied, kept across restarts" means it is done; the bays apply immediately.
8. Switch to the next camera in the Camera list and repeat.

Once drawn, each bay is coloured by its live state: red is occupied, green is free, grey is unknown (no camera picture, or just saved and not judged yet). The Occupied and Free tiles under "Live status" count this camera's bays.

When drawing:

- One box per bay. Drag the four corners along the bay lines; the shape must be convex (no corner pointing inwards).
- A parked car must cover roughly a third of its box in the picture to count as occupied. A box spanning several bays, or around distant small cars, never turns occupied.
- If a bay is mostly hidden by cars in front, draw it on a camera with a better angle.

### Deployment Complete

Bay detection is running and every bay you drew reports its state.

#### Initial Setup

1. Make sure the example bay P-01 has been deleted or turned into a real bay on every camera.
2. Subscribe your guidance signs, parking system or Home Assistant to `<site-id>/parking/<camera-id>/slots`. The camera ID is the one you entered when deploying; if you left it empty they are `cam-01`, `cam-02`, …

#### Quick Verification

1. On a computer that can reach the MQTT server, run `mosquitto_sub -h <mqtt-server-ip> -t '<site-id>/parking/+/slots' -v`
2. Every camera sends messages, with `stream_ok` set to `true`.
3. Drive a car into a bay you drew: about 3 s later that bay turns `occupied`; about 5 s after it leaves it turns back to `free`.

#### Reading the Bay States

Each message covers one camera and carries the current state of every bay on it:

| Field | Meaning |
|-------|---------|
| `camera_id` | Camera ID |
| `slots` | One entry per bay: `id` is the bay number, `state` is `occupied`, `free` or `unknown` |
| `occupied` / `free` / `unknown` | Number of occupied, free and unknown bays on this camera |
| `changed` | Bays whose state changed in this message; empty when the message comes from a stream dropping, recovering or a bay-list update |
| `stream_ok` | Whether the camera picture is fine. About 10 s after the stream drops it becomes `false` and the bays turn `unknown` |

Add up `free` across all cameras to get the free bays for the whole car park.

#### Next Steps

- Adjust bays at any time in the slot editor; changes apply on save.
- To add cameras, run Step 1 again and append the new camera's address at the end (if you entered camera IDs, keep the existing IDs for the existing cameras). Bays you have drawn are kept.

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Page does not open | Check the port matches the slot editor port from the deploy step and that this computer can reach the edge box |
| Picture is black or fails to load | That camera has no picture yet: wait a few seconds, the picture refreshes every second; if it persists, check the camera's RTSP address |
| One camera's bays stay `unknown` (grey) | The box cannot reach that camera: open its RTSP address in VLC on the same network and check the address, username, password and encoding (must be H.264) |
| "Bay … is not convex" | One corner points inwards; drag that corner so all four point outwards |
| "Bay id cannot be empty" | Type a bay number for that bay in the list |
| "Duplicate bay id" | Bay numbers must be unique on one camera; choose another |
| Dragging moves an existing bay instead of drawing a new one | Dragging inside a bay moves it; start the drag outside any bay |
| A car is parked but the bay stays `free` | The box is too large or the car too far away to cover a third of it; tighten the box to a single bay |

## Preset: Smart AI Camera {#ai_camera}

Run parking bay occupancy detection (`vb.config/1` + `slot_coverage` + `parking_slots_v1`) directly on a **reCamera Pro** (`vision-generic` 0.1.1, RV1126B NPU) or **reCamera 2002** (`vision-edge` 0.2.0, SG2002 TPU) without an external compute box.

- **Same MQTT contract:** Publishes retained `parking.slots/1` (`<site_id>/parking/<camera_id>/slots`) with monotonic persisted sequence numbers, `occupied`/`free`/`unknown` per bay, and automatic `stream_ok: false` transition after `unknown_after_s`.
- **Bay configuration:** Pass 1–64 convex normalized polygons in `slots_json` during Step 1 (default example bay `P-01`: `[{"id":"P-01","polygon":[[0.35,0.55],[0.65,0.55],[0.65,0.90],[0.35,0.90]]}]`); re-run Step 1 after adjusting coordinates against a camera snapshot.
- **Verification status:** Hardware end-to-end verification on reCamera Pro and reCamera 2002 is pending.

## Step 1: Deploy Bay Occupancy on AI Camera {#deploy_occupancy_ai_camera type=recamera_pro_app required=true config=devices/recamera_pro_occupancy.yaml}

Choose the mode matching your camera hardware (**reCamera Pro** via HTTPS App Center or **reCamera 2002** via SSH `.deb` package) and enter your MQTT broker, lowercase `site_id` / `camera_id`, and `slots_json`.

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Wrong deployment fields appear | Select the mode below matching your camera (**reCamera Pro** for HTTPS App Center or **reCamera 2002** for SSH). |
| `site_id` or `camera_id` rejected | Both must start with a lowercase letter and use only lowercase letters, digits, and `-` (max 32 chars). |
| `slots_json` rejected | Ensure it is a single-line printable ASCII JSON array with no outer whitespace (<=8,192 chars on reCamera 2002, 1–64 bays) where each object lists unique `id` (`[A-Za-z0-9_-]{1,32}`) before a simple convex 3–16-vertex `polygon` using decimal `[0, 1]` coordinates with up to 6 fractional digits. |

### Mode: reCamera Pro {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/recamera_pro_occupancy.yaml default=true}

Configures and activates the pre-installed `vision-generic` (`0.1.1`) app in `parking_slots_v1` mode with `slot_coverage` (`occupied_ratio: 0.30`, `free_ratio: 0.15`, `occupied_hold_s: 3.0`, `free_hold_s: 5.0`) and its bundled `yolo8n_rawhead_int8.rknn` COCO vehicle model.

### Prerequisites

1. Pre-install `vision-generic` (`0.1.1`, archive reference `https://sensecraft-statics.seeed.cc/solution-app/vision-generic/packages/vision-generic-0.1.1-arm64.tar.gz`, SHA-256 `73ebe6033859a5b9af2ac3e3b0f671dd7826cd758ede6d51e3ba9d57a5aba3a5`) via App Center on reCamera Pro; its bundled `yolo8n_rawhead_int8.rknn` model (SHA-256 `5379721bb9b16fa3b9caceb8958175b2e8b0665d4ebcfe4e2524ad1db80d30da`) provides COCO vehicle classes (`car`, `motorcycle`, `bus`, `truck`).
2. Ensure your MQTT broker is reachable from the camera on `mqtt_port` (default `1883`). If using broker credentials, fill in both `mqtt_username` and `mqtt_password` using printable non-whitespace ASCII containing at least one character outside `0-9`, `+`, `-`, `.`, `e`, and `E`.

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Deployer reports `'vision-generic' is not installed` | Install `vision-generic` (`0.1.1`) in reCamera Pro App Center first, then re-run Step 1. |
| App activation fails with model or profile mismatch | Confirm `vision-generic` is version `0.1.1` (older `0.1.0` lacks `parking_slots_v1` and `slot_coverage`). |
| Login rejected on port 443 | Check the camera IP and `admin` web console password. |

### Mode: reCamera 2002 {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/recamera_2002_occupancy.yaml}

Preflights inputs and device prerequisites, installs `vision-edge_0.2.0_riscv64.deb` and `yolo11n_detection_cv181x_int8.cvimodel` over SSH, writes `/userdata/local/apps/vision-edge.config.json` (`vb.config/1`, `parking_slots_v1`, `slot_coverage`, durable `state_file`), hands off to engine-managed startup and boot registration (`auto_start: true`), and keeps unauthenticated WebSocket streaming disabled by default (`STREAM_MODE=none`, `DEBUG_ENABLED=0`).

### Prerequisites

1. Connect reCamera 2002 to the LAN with access to your MQTT broker (or USB `192.168.42.1` during initial setup).
2. Have SSH user `recamera`, device password, and MQTT broker host (`mqtt_host`) ready.
3. Authenticated MQTT broker (optional): stage a separate root-owned exact `0600` candidate file interactively on a TTY over SSH (requiring `stty -echo` before reading, saving/restoring terminal settings on exit or interrupt, and refusing symlink ancestors) before filling in `mqtt_username`: `sudo sh -c 'set -eu; tmp=""; saved=$(stty -g); trap '\''stty "$saved" 2>/dev/null || true; rm -f "${tmp:-}"'\'' EXIT; trap '\''exit 129'\'' HUP; trap '\''exit 130'\'' INT; trap '\''exit 143'\'' TERM; for d in /userdata /userdata/local /userdata/local/apps; do [ ! -L "$d" ] || exit 1; if [ -e "$d" ]; then [ -d "$d" ] || exit 1; else mkdir "$d"; chmod 755 "$d"; fi; done; dst=/userdata/local/apps/vision-edge.mqtt.password.new; [ ! -L "$dst" ] && [ ! -d "$dst" ] || exit 1; tmp=$(umask 077 && mktemp /userdata/local/apps/.ve_pw_stage.XXXXXX); stty -echo; IFS= read -r pw; stty "$saved"; printf "\n"; printf "%s" "$pw" > "$tmp"; chmod 600 "$tmp"; mv -f "$tmp" "$dst"; tmp=""'`.

### Troubleshooting

| Issue | Solution |
|-------|----------|
| `K92vision-edge` fails to start | Check `/var/log/vision-edge.log` over SSH to verify `vision-edge.config.json`, `slots_json`, model SHA-256 (`bf8a6ffaec83c512c497384b922ba292f4005f2c7dc1424c905c683d01e3bb40`), and `mqtt_host` reachability. |
| Conflicting camera app running | `K92vision-edge` sends graceful `SIGTERM` to conflicting VPSS apps; stop any remaining VPSS daemon or reboot the camera. |

## Step 2: Verify Bay Occupancy on MQTT {#verify_occupancy_ai_camera type=video_stream required=true verify=true}

Confirm the camera is publishing retained `parking.slots/1` bay states to your MQTT broker.

### Deployment Complete

- **Subscribe on MQTT (both cameras)**: Run `mosquitto_sub -h <mqtt_host> -p <mqtt_port> -t '<site_id>/parking/<camera_id>/slots' -v` (for authenticated brokers, pass credentials via a `0600` Mosquitto client options file rather than `-P` in CLI arguments) and confirm `stream_ok: true` with your configured bays transitioning to `occupied` (~3 s after parking) and `free` (~5 s after leaving).
- **reCamera Pro**: Open `https://<camera-ip>/` to check App Center status and live bounding boxes.
- **reCamera 2002 (SSH on camera)**: Run `curl -fsS http://127.0.0.1:8099/healthz` and verify `"status": "ok"`, `"infer_failed": false`, `"frame_stale": false`, and `"mqtt_connected": true`; fetch `http://127.0.0.1:8099/snapshot.jpg` to measure exact normalized bay vertices.

### Troubleshooting

| Issue | Solution |
|-------|----------|
| A parked car stays `free` | Tighten the bay polygon in `slots_json` so the car covers at least 30% (`occupied_ratio: 0.30`) of the polygon area, then re-run Step 1. |
| No MQTT messages arrive | Confirm `mqtt_host` and `mqtt_port` (default `1883`) are reachable from the camera subnet and broker credentials match. |
