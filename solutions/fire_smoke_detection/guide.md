## Preset: IP Camera + Edge AI Box {#ip_camera_box}

Deploy fire & smoke detection on an edge AI host (`reComputer RK3576`, `reComputer RK3588`, `reComputer J40`, or `reComputer J30`) connected to your RTSP cameras.

| Device | Purpose |
|---|---|
| reComputer RK3576 / RK3588 | Runs RKNN FP16 NPU inference, temporal debouncer, MQTT publisher, and SenseCraft Web UI |
| reComputer J40 / J30 (Jetson Orin NX / Orin Nano) | Runs TensorRT FP16 inference, temporal debouncer, MQTT publisher, and SenseCraft Web UI |
| IP Camera | Existing outdoor or campus RTSP camera supplying the video stream |

**Important**: This deployable solution is not a certified life-safety or fire-alarm system.

## Step 1: Deploy Fire & Smoke Detection Stack {#deploy_host type=docker_deploy required=true config=devices/rk3576_fire_smoke.yaml}

Choose the target that matches your edge AI host and deployment location.

### Prerequisites

- Docker and `docker compose` v2 installed on the target host.
- **Host ports & security**: The compose stack uses `network_mode: host`, so host ports `8082` (Web Monitor) and `1883` (local Mosquitto broker) must be free (stop any conflicting host Mosquitto service before deploying). Note that the bundled `mosquitto.conf` sets `allow_anonymous true` for PoC convenience — bind to loopback or enable ACL/TLS credentials in production.
- **SSH username**: The form defaults to `recomputer`; adjust to your host's actual SSH user (for example `nvidia` on stock Jetson images) if different.
- **IP camera stream**: If using a live RTSP camera (for example Uniview cameras that default to Ultra 265 / H.265), switch the stream codec to **H.264** and test the URL in VLC first.
- **reComputer RK3576 / RK3588**: Host `/usr/lib/librknnrt.so` (`2.3.2`) matching the kernel NPU driver available for read-only bind-mount. Keep only the target `.rknn` file in `./models` on RK3588.
- **reComputer J40 / J30**: JetPack 6.x (L4T R36.x) with NVIDIA container runtime (`runtime: nvidia`), host CUDA (`/usr/local/cuda` including `libcudart.so.12` and `libcudla.so.1` from `libcudla-12-6`), TensorRT 10.3 shared libraries (`libnvinfer10`: `libnvinfer.so.10`, `libnvinfer_plugin.so.10`, `libnvonnxparser.so.10`), and Python bindings (`python3-libnvinfer` at `/usr/lib/python3.10/dist-packages/tensorrt`). First boot compiles `fire_smoke_yolo11n.engine` (FP16) automatically in-process from `.onnx` — allow **~3 minutes** without interrupting startup (174 s measured on reComputer J40; warm restarts reuse the cached `.engine` in ~12 s).

### Deployment Complete

#### Quick verification

1. **Choose video source (`rtsp_url`)**:
   - **Built-in demo fallback**: Leaving `rtsp_url` empty automatically plays the bundled looping demo clips (`fire_smoke_alert.mp4` and `normal_scene.mp4`).
   - **Live RTSP mode**: Fill in `rtsp_url` in the deployment form, or set/update it at runtime in the Web Monitor (`POST /api/rtsp`), which persists to `./data/rtsp_source.json` across container restarts via `./data:/app/data`.
2. Open `http://<host>:8082/?lang=en` to view the live SenseCraft Web Monitor.
3. Subscribe to `vision/fire-smoke/#` on MQTT port `1883` to verify 1 Hz `fire_smoke.alert/1` payloads.

#### Next steps

- Set or update your live camera `RTSP_URL` in the Web Monitor (persisted under `./data/rtsp_source.json`), and tune `conf_threshold`, `min_hits`, or `device_id` in `config/config.yaml` (followed by `docker compose restart`) for your camera angle and multi-host MQTT topics.

### Troubleshooting

| Issue | Solution |
|---|---|
| `librknnrt.so` not found or mismatch (reComputer RK3576 / RK3588) | Verify host kernel NPU driver and `/usr/lib/librknnrt.so` (`2.3.2`) bind-mount path. |
| Port `8082` or `1883` already in use | Run `ss -tulpn \| grep -E '8082\|1883'` and stop any conflicting local service (such as an existing host Mosquitto broker). |
| Container cannot reach camera or fails to decode RTSP | Ensure `network_mode: host`, test the RTSP URL in VLC from the host LAN, and switch Ultra 265 / H.265 streams to **H.264**. |
| `eclipse-mosquitto:2.0` pull fails on rate-limited mirrors in Mainland China | Some third-party mirrors (e.g. `docker.xuanyuan.me`) rate-limit anonymous pulls; deploy via the SenseCraft deployment tool (auto-rewrites to `docker.m.daocloud.io`) or put `https://docker.m.daocloud.io` first in `/etc/docker/daemon.json`. |
| CUDA error 999 or missing `libnvinfer.so.10` / `tensorrt` (Jetson) | Verify `NVIDIA_VISIBLE_DEVICES=all`, `runtime: nvidia`, and JetPack 6 packages `libnvinfer10` + `python3-libnvinfer`. |
| `libcudla.so.1` empty-directory / `Is a directory` error (Jetson) | A previous broken bind-mount may have created an unowned empty directory at `/usr/lib/aarch64-linux-gnu/nvidia/libcudla.so.1` (`libcudla.so.1` actually lives in `/usr/local/cuda/targets/aarch64-linux/lib/`). Verify with `ls -ld` and `dpkg -S`, then remove the empty directory with `sudo rmdir /usr/lib/aarch64-linux-gnu/nvidia/libcudla.so.1`. |
| TensorRT `.engine` fails to deserialize after board swap or JetPack upgrade | Delete `./models/fire_smoke_yolo11n.engine` and restart the container to rebuild from `fire_smoke_yolo11n.onnx`. |

### Target {#rk3576_remote type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_fire_smoke.yaml default=true}

Deploy over SSH to a remote reComputer RK3576 host.

### Target {#rk3576_local type=local device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_fire_smoke.yaml}

Deploy directly on this reComputer RK3576 host.

### Target {#rk3588_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_fire_smoke.yaml}

Deploy over SSH to a remote reComputer RK3588 host.

### Target {#rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_fire_smoke.yaml}

Deploy directly on this reComputer RK3588 host.

### Target {#jetson_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_fire_smoke.yaml}

Deploy over SSH to a remote reComputer J40 (Jetson Orin NX) host.

### Target {#jetson_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_fire_smoke.yaml}

Deploy directly on this reComputer J40 (Jetson Orin NX) host.

### Target {#j30_remote type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_fire_smoke.yaml}

Deploy over SSH to a remote reComputer J30 (Jetson Orin Nano 8GB) host.

### Target {#j30_local type=local device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_fire_smoke.yaml}

Deploy directly on this reComputer J30 (Jetson Orin Nano 8GB) host.

## Step 2: Verify on SenseCraft Web Monitor {#verify_web type=web_dashboard required=true config=devices/verify_web.yaml}

Confirm live video detections and debounced alerts in the SenseCraft Web Monitor.

### Troubleshooting

| Issue | Solution |
|---|---|
| Web Monitor page does not open | Verify the container is running (`docker ps`) and port `8082` is allowed by the host firewall. |
| No video detections displayed | Check container logs (`docker logs`) to confirm the RTSP stream and RKNN / TensorRT model initialized cleanly. |

## Preset: Smart AI Camera {#ai_camera}

Run fire & smoke detection with temporal debouncing (`vb.config/1` + `temporal_debounce` + `fire_smoke_v1`) directly on a **reCamera Pro** (`vision-generic` 0.1.1, RV1126B NPU) or **reCamera 2002** (`vision-edge`, SG2002 TPU) without an external compute host.

**Important**: This deployable solution is not a certified life-safety or fire-alarm system. Hardware end-to-end verification on reCamera Pro is pending; reCamera 2002 is tagged `verified: [hardware]`.

## Step 1: Deploy Fire & Smoke Runtime on AI Camera {#deploy_ai_camera type=recamera_pro_app required=true config=devices/recamera_pro_fire_smoke.yaml}

Choose the mode matching your camera hardware (**reCamera Pro** via HTTPS App Center or **reCamera 2002** via SSH `.deb` package).

### Troubleshooting

| Issue | Solution |
|---|---|
| Wrong deployment fields appear | Select the mode below matching your camera (**reCamera Pro** for HTTPS App Center or **reCamera 2002** for SSH). |
| `min_hits` validation error | Ensure `1 <= min_hits <= window_size` (default `min_hits=5`, `window_size=8`). |

### Mode: reCamera Pro {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/recamera_pro_fire_smoke.yaml default=true}

Configures and activates the pre-installed `vision-generic` (`0.1.1`) app in `fire_smoke_v1` mode with `temporal_debounce` and its bundled `fire_smoke_yolo11n.rv1126b.int8.rknn` model (`{"0": "smoke", "1": "fire"}`).

### Prerequisites

1. Pre-install `vision-generic` (`0.1.1`, archive reference `https://sensecraft-statics.seeed.cc/solution-app/vision-generic/packages/vision-generic-0.1.1-arm64.tar.gz`, SHA-256 `73ebe6033859a5b9af2ac3e3b0f671dd7826cd758ede6d51e3ba9d57a5aba3a5`) via App Center on reCamera Pro; its bundled `fire_smoke_yolo11n.rv1126b.int8.rknn` model (SHA-256 `64b1b194143e4cf4a424b9702eafe913e905ef82383fc1672424c049a036b294`) provides `smoke` and `fire`.
2. Have the camera LAN IP and `admin` web console password ready (HTTPS port 443).
3. Optional MQTT alerts: fill in `mqtt_host` to publish `fire_smoke.alert/1` to `vision/fire-smoke/<device_id>/<stream_id>`. If using broker credentials, fill in both `mqtt_username` and `mqtt_password` using printable non-whitespace ASCII containing at least one character outside `0-9`, `+`, `-`, `.`, `e`, and `E`.

### Troubleshooting

| Issue | Solution |
|---|---|
| Deployer reports `'vision-generic' is not installed` | Install `vision-generic` (`0.1.1`) in reCamera Pro App Center first, then re-run Step 1. |
| App activation fails with model or profile mismatch | Confirm `vision-generic` is version `0.1.1` (older `0.1.0` lacks the bundled fire & smoke model). |
| Login rejected on port 443 | Check the camera IP and `admin` web console password. |

### Mode: reCamera 2002 {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/recamera_2002_fire_smoke.yaml}

Preflights inputs and device prerequisites, installs `vision-edge_0.1.0_riscv64.deb` and `fire_smoke_yolo11n_cv181x_int8.cvimodel` over SSH, writes `/userdata/local/apps/vision-edge.config.json` (`vb.config/1`, `fire_smoke_v1`, `temporal_debounce`), hands off to engine-managed startup and boot registration (`auto_start: true`), and keeps network debug streaming disabled by default (`STREAM_MODE=none`, `DEBUG_ENABLED=0`).

### Prerequisites

1. Connect reCamera 2002 via USB (`192.168.42.1`) or LAN Ethernet/PoE.
2. Have SSH user `recamera` and your device password ready.
3. Authenticated MQTT broker (optional): to avoid passing secrets in remote command arguments or overwriting an existing password file before deployment, stage a separate root-owned exact `0600` candidate file interactively on a TTY over SSH (requiring `stty -echo` before reading, saving/restoring terminal settings on exit or interrupt, and refusing symlink ancestors) before filling in `mqtt_username`: `sudo sh -c 'set -eu; tmp=""; saved=$(stty -g); trap '\''stty "$saved" 2>/dev/null || true; rm -f "${tmp:-}"'\'' EXIT; trap '\''exit 129'\'' HUP; trap '\''exit 130'\'' INT; trap '\''exit 143'\'' TERM; for d in /userdata /userdata/local /userdata/local/apps; do [ ! -L "$d" ] || exit 1; if [ -e "$d" ]; then [ -d "$d" ] || exit 1; else mkdir "$d"; chmod 755 "$d"; fi; done; dst=/userdata/local/apps/vision-edge.mqtt.password.new; [ ! -L "$dst" ] && [ ! -d "$dst" ] || exit 1; tmp=$(umask 077 && mktemp /userdata/local/apps/.ve_pw_stage.XXXXXX); stty -echo; IFS= read -r pw; stty "$saved"; printf "\n"; printf "%s" "$pw" > "$tmp"; chmod 600 "$tmp"; mv -f "$tmp" "$dst"; tmp=""'`.
4. Optional video streams: to expose the unauthenticated debug WebSocket stream (`ws://<camera-ip>:8001/`) on an isolated commissioning LAN, select **Enabled on LAN** for `debug_stream`; for authenticated RTSP (`rtsp://<camera-ip>:8554/live0`), add `VE_RTSP_USER` and `VE_RTSP_PASS` to `0600` `/etc/vision-edge.secrets` and switch `STREAM_MODE=both` in `/etc/vision-edge.conf`.

### Troubleshooting

| Issue | Solution |
|---|---|
| `K92vision-edge` / `S92vision-edge` fails to start or `/healthz` readiness fails | Check `/var/log/vision-edge.log` over SSH to verify `/userdata/local/apps/vision-edge.config.json`, model SHA-256 (`5432481c4a6e7fb802899312b5a33e335725d873d684e91f1a9f24df95634a2b`), and broker reachability. |
| Conflicting camera app running | `K92vision-edge` sends graceful `SIGTERM` to conflicting VPSS apps; if another daemon holds VPSS, stop it cleanly or reboot the camera. |

## Step 2: Verify Camera Health and Alerts {#verify_ai_camera type=video_stream required=true verify=true}

Confirm the camera runtime is active and publishing `fire_smoke.alert/1` alerts.

### Deployment Complete

- **reCamera Pro**: Open `https://<camera-ip>/` in a browser, confirm `vision-generic` is active in App Center with live OSD boxes, and check MQTT if configured.
- **reCamera 2002 (SSH on camera)**: Run `curl -fsS http://127.0.0.1:8099/healthz` and verify `"status": "ok"`, `"infer_failed": false`, `"frame_stale": false`, `"frames" > 0`, and (when MQTT is configured) `"mqtt_connected": true` (note: HTTP 200 may still return `"status": "degraded"`). Check daemon status with `[ -x /etc/init.d/S92vision-edge ] && /etc/init.d/S92vision-edge status || /etc/init.d/K92vision-edge status`, and fetch `http://127.0.0.1:8099/snapshot.jpg` (or `/preview/<stream_id>.jpg`) for a loopback snapshot.
- **MQTT alerts (both cameras, recommended)**: Run `mosquitto_sub -h <mqtt_host> -p <mqtt_port> -t 'vision/fire-smoke/<device_id>/<stream_id>' -v` (for authenticated brokers, pass credentials via a `0600` Mosquitto client options file rather than `-P` in CLI arguments) to verify `fire_smoke.alert/1` payloads from this camera.
- **Optional LAN debug stream (reCamera 2002)**: If you explicitly enabled `debug_stream=ws_lan` on an isolated commissioning LAN, connect to `ws://<camera-ip>:8001/` (`/results` for JSON).

### Troubleshooting

| Issue | Solution |
|---|---|
| No MQTT messages arrive | Confirm `mqtt_host` was filled in during Step 1 and that the broker accepts connections on `mqtt_port` (default `1883`) from the camera subnet. |
| Port 8001 connection refused (reCamera 2002) | Port 8001 is closed by default (`debug_stream=disabled`); re-run Step 1 with `debug_stream=ws_lan` only if you need temporary LAN debug streaming. |
