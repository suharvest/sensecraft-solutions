## Preset: IP Camera + Edge Compute Box {#ip_camera_box}

The entrance IP camera sends its picture to a reComputer next to it. The reComputer counts vehicles crossing a line in the picture and sends vehicles inside and free spaces to your MQTT server.

| Device | Purpose |
|--------|---------|
| reComputer J30 / J40 (Jetson Orin Nano / Orin NX, JetPack 6.2) or reComputer RK3588 / RK3576 Series | Analyses the camera picture and counts vehicles in and out |
| Entrance IP camera | Films the lane and provides an RTSP stream |
| MQTT server | Receives crossing records and free spaces |

**What you'll get:**

- A record for every vehicle that crosses the line (direction, vehicle type)
- Live vehicles-inside and free-space figures
- Data ready for a parking management system, a free-space sign or Home Assistant

**Requirements:** A working camera RTSP address · An MQTT server (an existing one or a Mosquitto install) · Internet access on the device for the first deployment

## Step 1: Deploy the vehicle counting app {#deploy_counting type=docker_deploy required=true config=devices/jetson_counting.yaml}

Install the counting app on the reComputer and enter the camera and the MQTT server. You draw the counting line in Step 2.

### Prerequisites

1. You have opened the camera's RTSP address (H.264 or H.265, recommended keyframe/GOP interval ≤ 2 s) in VLC on a computer and can see the entrance.
   - Common RTSP URL formats: **Hikvision** `rtsp://user:pass@<ip>:554/Streaming/Channels/101` (sub `/102`), **Dahua** `rtsp://user:pass@<ip>:554/cam/realmonitor?channel=1&subtype=0` (sub `subtype=1`), **Uniview** `rtsp://user:pass@<ip>:554/media/video1` (sub `/media/video2`; NVR `/unicast/c<ch>/s0/live` or `s1/live`).
   - **Bench testing without a physical camera (optional):** Start a local RTSP server (such as MediaMTX listening on port `8554`) on a LAN host and loop any MP4 clip with a short keyframe interval: `ffmpeg -re -stream_loop -1 -i <video.mp4> -c:v libx264 -preset veryfast -g 15 -bf 0 -an -f rtsp -rtsp_transport tcp rtsp://<host-ip>:8554/gate` (re-encoding with `-g 15 -bf 0` avoids startup timeouts on clips with long keyframe intervals).
2. You know the MQTT server's IP address and port (usually 1883), and its user name and password (not needed if it accepts anonymous connections).
   - **No MQTT server yet (optional for testing):** Start a temporary anonymous Mosquitto broker on a LAN host: `printf 'listener 1883 0.0.0.0\nallow_anonymous true\n' > /tmp/mosquitto.conf && docker run -d --rm --name mosquitto -p 1883:1883 -v /tmp/mosquitto.conf:/mosquitto/config/mosquitto.conf:ro eclipse-mosquitto:2`.
3. The reComputer is powered on, connected to the LAN, and can reach the internet to download the app and model.
4. Jetson: a reComputer J30 / J40 (Jetson Orin Nano / Orin NX) running JetPack 6.2. Any other module or system version stops at the first deployment check.
5. RK3588 / RK3576: use the reComputer factory OS, or pre-install the Rockchip RKNN runtime (`librknnrt.so`), MPP/RGA, `gstreamer1.0-rockchip`, and `gstreamer1.0-plugins-bad`.
6. At least 1 GB of free disk space on the device.

### Wiring

1. Connect the reComputer and the camera to the same LAN with Ethernet cables (if the camera is powered by a PoE switch, plug the reComputer into the same switch).
2. Mount the camera so it looks at the lane, with vehicles moving from one side of the picture to the other and each vehicle fully in view. Mount it high enough that vehicles hide each other less. Light the lane at night so that the whole vehicle is visible.
3. Enter the camera address, MQTT server, site ID, entrance ID and total spaces, then click Deploy.

### Troubleshooting

| Issue | Solution |
|-------|----------|
| UNSUPPORTED_JETSON_MODULE or UNSUPPORTED_JETPACK | This solution supports only reComputer J30 / J40 (Jetson Orin Nano / Orin NX) with JetPack 6.2; use one of those or reflash the system |
| MISSING_BOARD_LIBRARIES (RK3588 / RK3576) | The message lists what is missing; install the RKNN runtime, MPP/RGA, gstreamer1.0-rockchip and gstreamer1.0-plugins-bad following the board vendor's instructions, then deploy again |
| Model or app download fails | Make sure the device can reach the internet, then deploy again; parts already downloaded are reused |
| Not enough disk space | Remove unused files or images on the device so that at least 1 GB is free |
| The counting service does not start, or waiting for it times out | Run `docker logs edge-parking-counting-jetson` on the device (`edge-parking-counting-rk3588` on RK3588, `edge-parking-counting-rk3576` on RK3576) to see the error |
| Readiness check fails with `HTTP 503` or logs show `add timed out after 8.0s` | The container cannot decode an initial frame from the RTSP stream within 8 s: verify RTSP reachability and H.264/H.265 codec match, set the camera's I-frame/GOP interval to ≤ 2 s (or re-encode bench MP4 clips with `-g 15 -bf 0`), and deploy again |
| Docker fails to start with `iptables: Failed to initialize nft` (RK3588 / RK3576) | The pre-check switches to `iptables-legacy` automatically when sudo is available; if needed, run `sudo update-alternatives --set iptables /usr/sbin/iptables-legacy && sudo update-alternatives --set ip6tables /usr/sbin/ip6tables-legacy && sudo systemctl restart docker` |
| The log shows Address already in use | Another program on the device uses the port: for 8080, change "Counter service port"; for 8099, change "Status port". Then deploy again |
| Permission denied when reading or removing the `data/` directory on the device | The container runs as `root` and sets `data/` (`state_dir`) to `0700`; use `sudo` when inspecting `data/app-options.override.json` or cleaning up the deployment directory |
| An ID is rejected | Site ID and entrance ID may only contain letters, digits, - and _ |

### Deployment Complete

The last deploy step waits until the counting service is ready, so a successful deploy means it is running. Next, draw the counting line in Step 2.

### Target: reComputer J30 (remote) {#counting_remote type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_counting.yaml default=true}

Deploy over SSH from this computer to a reComputer J30 (Jetson Orin Nano, JetPack 6.2) on the LAN.

### Target: reComputer J30 (this device) {#counting_local type=local device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_counting.yaml}

Deploy directly on the reComputer J30 (Jetson Orin Nano, JetPack 6.2) you are using.

### Target: reComputer J40 (remote) {#j40_counting_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_counting.yaml}

Deploy over SSH from this computer to a reComputer J40 (Jetson Orin NX, JetPack 6.2) on the LAN.

### Target: reComputer J40 (this device) {#j40_counting_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_counting.yaml}

Deploy directly on the reComputer J40 (Jetson Orin NX, JetPack 6.2) you are using.

### Target: RK3588 (remote) {#rk3588_counting_remote type=remote device=recomputer_rk3588 device_name="RK3588" config=devices/rk3588_counting.yaml}

Deploy over SSH from this computer to a reComputer RK3588 Series on the LAN; 30 frames per second measured.

### Target: RK3588 (this device) {#rk3588_counting_local type=local device=recomputer_rk3588 device_name="RK3588" config=devices/rk3588_counting.yaml}

Deploy directly on the reComputer RK3588 Series you are using; 30 frames per second measured.

### Target: RK3576 (remote) {#rk3576_counting_remote type=remote device=recomputer_rk3576 device_name="RK3576" config=devices/rk3576_counting.yaml}

Deploy over SSH from this computer to a reComputer RK3576 Series on the LAN; measured at 30 frames per second.

### Target: RK3576 (this device) {#rk3576_counting_local type=local device=recomputer_rk3576 device_name="RK3576" config=devices/rk3576_counting.yaml}

Deploy directly on the reComputer RK3576 Series you are using; measured at 30 frames per second.

## Step 2: Draw the counting line {#draw_line type=web_dashboard required=false config=devices/counting_editor.yaml}

Open the counting line page, draw the line across the lane, check the in/out sides and enter the vehicles already inside.

### Wiring

1. The device IP and counter service port are carried over from Step 1 (127.0.0.1 for a deployment on this device). Open the page; it shows the live camera picture.
2. Press and drag on the picture to draw a line across the whole lane; drag the dot at either end to fine-tune it. Put the line where vehicles drive through steadily and are fully visible, away from the picture edge, parked vehicles and the spot where they queue for the barrier.
3. Check the "IN" (entry) and "OUT" (exit) labels shown on the editor page on either side of the line (the editor defaults to English with an EN/ZH toggle button): IN must be the side a vehicle is on after it has entered the car park. If they are reversed, click "Swap in/out".
4. Click "Save". The line applies immediately and is kept across restarts and redeployments.
5. Under "Vehicles inside now", enter the number of vehicles parked inside right now and click "Set".

### Deployment Complete

The counting line is active. When a vehicle crosses it, a crossing record and the car park status are sent to your MQTT server.

#### Initial Setup

1. Missed and extra counts add up in the number of vehicles inside, more so at night and where many motorcycles pass. When it no longer matches the car park, enter the correct number under "Vehicles inside now" on this page at any time and click "Set".
2. "Total spaces" is used to work out free spaces and is entered in Step 1. To change it, enter the new value in Step 1 and deploy again; the saved counting line is kept.

#### Quick Verification

1. Keep the page open and drive a vehicle in. It is boxed, and after it crosses the line "In" goes up by 1, "Inside" up by 1 and "Free" down by 1.
2. Drive it out. "Out" goes up by 1 and "Inside" down by 1.
3. If entering vehicles are counted as leaving, click "Swap in/out", then "Save".
4. On a computer that can reach the MQTT server, subscribe to the counting topics (replace `demo-lot` with your site ID). Within a few seconds of a crossing you receive a `.../crossing` message (`direction` `in` or `out`) and a `.../occupancy` message:

   ```bash
   mosquitto_sub -h <MQTT server IP> -p 1883 -t 'demo-lot/parking/#' -v
   ```

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Page does not open | Check that the IP is the counting device's address, the port matches "Counter service port" in Step 1, and this computer is on the same network; use `/counting/editor` (not legacy `/preview`) for the EN-default bilingual editor |
| Browser console logs `HTTP 429` on `/preview.jpg` | Benign rate limit (1 frame/s per stream) when reloading quickly or opening multiple tabs; wait 1 second and the next snapshot loads normally |
| Page opens but shows no picture | The device cannot reach the camera: open the RTSP address in VLC on the same network and check the path, user name and password; on RK3588 / RK3576 also check that "Camera video format" matches the camera setting. Then deploy again |
| A vehicle crosses but the counts do not change | Move the line to where vehicles are fully visible and drive through steadily, then click "Save"; the line must cross the whole lane |
| Entries and exits are swapped | Click "Swap in/out", then "Save" |
| "Line too short" | The drag was too short; drag a longer line on the picture |
| "Save failed" after clicking Save | Reload the page and draw the line again; if it still fails, run `docker logs edge-parking-counting-jetson` on the device (`edge-parking-counting-rk3588` on RK3588, `edge-parking-counting-rk3576` on RK3576) to see the error |
| No MQTT messages arrive | Check the MQTT server address, port, user name and password, and that the device can reach port 1883 on the server, then deploy again |

## Preset: Smart AI Camera {#ai_camera}

Run vehicle line-crossing counting (`vb.config/1` + `line_cross` + `parking_counting_v1`) directly on a **reCamera Pro** (`vision-generic` 0.1.1, RV1126B NPU) or **reCamera 2002** (`vision-edge` 0.2.0, SG2002 TPU) without an external compute host.

- **Same MQTT contract:** Publishes `parking.crossing/1` (`<site_id>/parking/<entrance_id>/crossing`) and retained `parking.occupancy/1` (`<site_id>/parking/<entrance_id>/occupancy`) with monotonic persisted sequence numbers and daily rollover.
- **Line configuration:** Set normalized endpoints `A (line_a_x, line_a_y)` and `B (line_b_x, line_b_y)` in `[0.0, 1.0]` directly in Step 1 (default vertical midline `[0.5, 0.2]` → `[0.5, 0.8]`); re-run Step 1 if you adjust camera tilt or want to swap `entry_direction`.
- **Verification status:** Hardware end-to-end verification on reCamera Pro and reCamera 2002 is pending.

## Step 1: Deploy Vehicle Counting on AI Camera {#deploy_counting_ai_camera type=recamera_pro_app required=true config=devices/recamera_pro_counting.yaml}

Choose the mode matching your camera hardware (**reCamera Pro** via HTTPS App Center or **reCamera 2002** via SSH `.deb` package) and enter your MQTT broker, site/entrance IDs (`a-z`, `0-9`, `-`), capacity, and counting line endpoints.

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Wrong deployment fields appear | Select the mode below matching your camera (**reCamera Pro** for HTTPS App Center or **reCamera 2002** for SSH). |
| `site_id` or `entrance_id` rejected | Both must start with a lowercase letter and use only lowercase letters, digits, and `-` (max 32 chars). |
| Counting line rejected | Ensure `line_a_x`, `line_a_y`, `line_b_x`, `line_b_y` are in `[0.0, 1.0]` and endpoints A and B do not coincide. |

### Mode: reCamera Pro {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/recamera_pro_counting.yaml default=true}

Configures and activates the pre-installed `vision-generic` (`0.1.1`) app in `parking_counting_v1` mode with tracker enabled, `line_cross` analyzer (`classes: [2, 3, 5, 7]`), and its bundled `yolo8n_rawhead_int8.rknn` COCO vehicle model.

### Prerequisites

1. Pre-install `vision-generic` (`0.1.1`, archive reference `https://sensecraft-statics.seeed.cc/solution-app/vision-generic/packages/vision-generic-0.1.1-arm64.tar.gz`, SHA-256 `73ebe6033859a5b9af2ac3e3b0f671dd7826cd758ede6d51e3ba9d57a5aba3a5`) via App Center on reCamera Pro; its bundled `yolo8n_rawhead_int8.rknn` model (SHA-256 `5379721bb9b16fa3b9caceb8958175b2e8b0665d4ebcfe4e2524ad1db80d30da`) provides COCO vehicle classes (`car`, `motorcycle`, `bus`, `truck`).
2. Ensure your MQTT broker is reachable from the camera on `mqtt_port` (default `1883`). If using broker credentials, fill in both `mqtt_username` and `mqtt_password` using printable non-whitespace ASCII containing at least one character outside `0-9`, `+`, `-`, `.`, `e`, and `E`.

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Deployer reports `'vision-generic' is not installed` | Install `vision-generic` (`0.1.1`) in reCamera Pro App Center first, then re-run Step 1. |
| App activation fails with model or profile mismatch | Confirm `vision-generic` is version `0.1.1` (older `0.1.0` lacks `parking_counting_v1` and `yolo8n_rawhead_int8.rknn`). |
| Login rejected on port 443 | Check the camera IP and `admin` web console password. |

### Mode: reCamera 2002 {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/recamera_2002_counting.yaml}

Preflights inputs and device prerequisites, installs `vision-edge_0.2.0_riscv64.deb` and `yolo11n_detection_cv181x_int8.cvimodel` over SSH, writes `/userdata/local/apps/vision-edge.config.json` (`vb.config/1`, `parking_counting_v1`, `line_cross`, durable `state_file`), hands off to engine-managed startup and boot registration (`auto_start: true`), and keeps unauthenticated WebSocket streaming disabled by default (`STREAM_MODE=none`, `DEBUG_ENABLED=0`).

### Prerequisites

1. Connect reCamera 2002 to the LAN with access to your MQTT broker (or USB `192.168.42.1` during initial setup).
2. Have SSH user `recamera`, device password, and MQTT broker host (`mqtt_host`) ready.
3. Authenticated MQTT broker (optional): stage a separate root-owned exact `0600` candidate file interactively on a TTY over SSH (requiring `stty -echo` before reading, saving/restoring terminal settings on exit or interrupt, and refusing symlink ancestors) before filling in `mqtt_username`: `sudo sh -c 'set -eu; tmp=""; saved=$(stty -g); trap '\''stty "$saved" 2>/dev/null || true; rm -f "${tmp:-}"'\'' EXIT; trap '\''exit 129'\'' HUP; trap '\''exit 130'\'' INT; trap '\''exit 143'\'' TERM; for d in /userdata /userdata/local /userdata/local/apps; do [ ! -L "$d" ] || exit 1; if [ -e "$d" ]; then [ -d "$d" ] || exit 1; else mkdir "$d"; chmod 755 "$d"; fi; done; dst=/userdata/local/apps/vision-edge.mqtt.password.new; [ ! -L "$dst" ] && [ ! -d "$dst" ] || exit 1; tmp=$(umask 077 && mktemp /userdata/local/apps/.ve_pw_stage.XXXXXX); stty -echo; IFS= read -r pw; stty "$saved"; printf "\n"; printf "%s" "$pw" > "$tmp"; chmod 600 "$tmp"; mv -f "$tmp" "$dst"; tmp=""'`.

### Troubleshooting

| Issue | Solution |
|-------|----------|
| `K92vision-edge` fails to start | Check `/var/log/vision-edge.log` over SSH to verify `vision-edge.config.json`, model SHA-256 (`bf8a6ffaec83c512c497384b922ba292f4005f2c7dc1424c905c683d01e3bb40`), and `mqtt_host` reachability. |
| Conflicting camera app running | `K92vision-edge` sends graceful `SIGTERM` to conflicting VPSS apps; stop any remaining VPSS daemon or reboot the camera. |

## Step 2: Verify Counting Events on MQTT {#verify_counting_ai_camera type=video_stream required=true verify=true}

Confirm the camera is publishing `parking.crossing/1` and `parking.occupancy/1` messages to your MQTT broker.

### Deployment Complete

- **Subscribe on MQTT (both cameras)**: Run `mosquitto_sub -h <mqtt_host> -p <mqtt_port> -t '<site_id>/parking/<entrance_id>/crossing' -t '<site_id>/parking/<entrance_id>/occupancy' -v` (for authenticated brokers, pass credentials via a `0600` Mosquitto client options file rather than `-P` in CLI arguments) and confirm a retained `.../occupancy` message arrives on connect and a `.../crossing` + `.../occupancy` pair arrives whenever a vehicle crosses the line.
- **reCamera Pro**: Open `https://<camera-ip>/` to check App Center status and live bounding boxes.
- **reCamera 2002 (SSH on camera)**: Run `curl -fsS http://127.0.0.1:8099/healthz` and verify `"status": "ok"`, `"infer_failed": false`, `"frame_stale": false`, and `"mqtt_connected": true`; fetch `http://127.0.0.1:8099/snapshot.jpg` to inspect camera framing when tuning line coordinates.

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Entries and exits are swapped | Re-run Step 1 with `entry_direction` toggled between `forward` and `backward`. |
| No MQTT messages arrive | Confirm `mqtt_host` and `mqtt_port` (default `1883`) are reachable from the camera subnet and broker credentials match. |
