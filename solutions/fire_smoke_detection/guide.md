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

- Docker and `docker compose` installed on the target host.
- **RK3576 / RK3588**: Host `/usr/lib/librknnrt.so` (`2.3.2`) matching the kernel NPU driver available for bind-mount.
- **reComputer J40 / J30**: JetPack 6.x with NVIDIA container runtime and `trtexec` available on host.

### Deployment Complete

#### Quick verification

1. Open `http://<host>:8082/?lang=en` to view the live SenseCraft Web Monitor.
2. Subscribe to `vision/fire-smoke/#` on MQTT port `1883` to verify `fire_smoke.alert/1` payloads.

#### Next steps

- Connect your RTSP camera URL and adjust `conf_threshold` and `min_hits` in `config.yaml` for your camera angle.

### Troubleshooting

| Issue | Solution |
|---|---|
| `librknnrt.so` not found or mismatch (RK3576 / RK3588) | Verify host kernel NPU driver and `/usr/lib/librknnrt.so` (`2.3.2`) bind-mount path |
| Container cannot reach camera | Ensure `network_mode: host` and test RTSP URL reachability |
| CUDA error 999 inside container (Jetson) | Verify `NVIDIA_VISIBLE_DEVICES=all` and `runtime: nvidia` |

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

Run fire & smoke detection with temporal debouncing (`vb.config/1` + `temporal_debounce` + `fire_smoke_v1`) directly on an all-in-one AI camera — select **reCamera Pro** (`vision-generic`, RV1126B NPU) or **reCamera 2002** (`vision-edge`, SG2002 TPU).

**Important**: This deployable solution is not a certified life-safety or fire-alarm system. Hardware end-to-end verification on both camera targets is pending.

## Step 1: Deploy Fire & Smoke AI Camera {#deploy_ai_camera type=recamera_pro_app required=true config=devices/recamera_pro_fire_smoke.yaml}

Choose the mode matching your camera hardware (**reCamera Pro** via HTTPS App Center or **reCamera 2002** via SSH `.deb` package).

### Troubleshooting

| Issue | Solution |
|---|---|
| Wrong deployment form fields appear | Select the mode below matching your camera model (**reCamera Pro** for App Center HTTPS or **reCamera 2002** for SSH). |
| Cannot reach camera IP | Confirm the camera is powered on and reachable on your LAN (or USB default `192.168.42.1` for reCamera 2002). |
| `min_hits` validation error | Ensure `1 <= min_hits <= window_size` (default `min_hits=5`, `window_size=8`). |

### Mode: reCamera Pro {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/recamera_pro_fire_smoke.yaml default=true}

Configures and activates `vision-generic` (`0.1.0`) in `fire_smoke_v1` profile on reCamera Pro over HTTPS port 443.

### Prerequisites

1. Install the `vision-generic` App Center package (`https://sensecraft-statics.seeed.cc/solution-app/recamera_pro/packages/vision-generic-0.1.0-arm64.tar.gz`, SHA-256 `d6d402571872c6dd7102dbc69dad84d75ae09c7f7272e09b92c357c039779041`) on reCamera Pro.
2. Stage the fire/smoke RV1126B INT8 model (`https://sensecraft-statics.seeed.cc/solution-app/recamera_pro/models/vision-generic/models/fire_smoke_yolo11n.rv1126b.int8.rknn`, SHA-256 `64b1b194143e4cf4a424b9702eafe913e905ef82383fc1672424c049a036b294`, classes `["smoke", "fire"]`) for `vision-generic` before activation — `fire_smoke_v1` fails closed if the default person model is still active.
3. Have your camera IP and web console credentials (user `admin`, HTTPS port 443) ready.

### Troubleshooting

| Issue | Solution |
|---|---|
| Activation fails with model class or SHA-256 mismatch | Confirm `fire_smoke_yolo11n.rv1126b.int8.rknn` (SHA-256 `64b1b194143e4cf4a424b9702eafe913e905ef82383fc1672424c049a036b294`) is bound to `vision-generic` with classes `["smoke", "fire"]`. |
| Login rejected on port 443 | Verify the camera IP and the `admin` web console password; accept the self-signed HTTPS certificate when viewing in a browser. |

### Mode: reCamera 2002 {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/recamera_2002_fire_smoke.yaml}

Installs `vision-edge_0.1.0_riscv64.deb` and `fire_smoke_yolo11n_cv181x_int8.cvimodel` over SSH, writes `/userdata/local/apps/vision-edge.config.json` (`vb.config/1`, `fire_smoke_v1`, `temporal_debounce`) plus `0600` MQTT password isolation when configured, and starts `K92vision-edge` in WebSocket mode (`STREAM_MODE=ws`).

### Prerequisites

1. Connect reCamera 2002 via USB (`192.168.42.1`) or LAN Ethernet/PoE.
2. Have SSH user `recamera` and your device password ready.
3. Optional: if you later want authenticated RTSP (`rtsp://<camera-ip>:8554/live0`), add `VE_RTSP_USER` and `VE_RTSP_PASS` to `0600` `/etc/vision-edge.secrets` and switch `STREAM_MODE=both` in `/etc/vision-edge.conf`.

### Troubleshooting

| Issue | Solution |
|---|---|
| `K92vision-edge` fails to start | Check `/var/log/vision-edge.log` over SSH to verify `/userdata/local/apps/vision-edge.config.json` and model SHA-256 (`5432481c4a6e7fb802899312b5a33e335725d873d684e91f1a9f24df95634a2b`). |
| Conflicting camera app running | `K92vision-edge` sends graceful `SIGTERM` to conflicting VPSS apps; if another daemon holds VPSS, stop it cleanly or reboot the camera. |

## Step 2: Verify Live Fire & Smoke Stream {#verify_ai_camera type=video_stream required=true verify=true}

Inspect live detections on the camera interface and subscribe to MQTT `vision/fire-smoke/<device_id>/<stream_id>` (if a broker was configured) to confirm `fire_smoke.alert/1` payloads.

### Deployment Complete

- **reCamera Pro**: Open `https://<camera-ip>/` in your browser to inspect live OSD detections and verify `vision-generic` is active.
- **reCamera 2002**: Connect to WebSocket debug stream `ws://<camera-ip>:8001/` (`/results` for JSON) or local preview `http://127.0.0.1:8099/healthz` on the camera.
- **MQTT (optional)**: Subscribe to `vision/fire-smoke/#` on your broker to inspect `fire_smoke.alert/1` payloads.

### Troubleshooting

| Issue | Solution |
|---|---|
| No MQTT messages arrive | Confirm `mqtt_host` was filled in during Step 1 and that the broker accepts connections on `mqtt_port` (default `1883`) from the camera subnet. |
| Browser shows HTTPS certificate warning (reCamera Pro) | The camera uses a self-signed certificate on port 443; proceed past the warning to view the console. |
