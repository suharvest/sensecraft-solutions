## Preset: IP Camera + Edge AI Box {#ip_camera_box}

Deploy fire & smoke detection on an edge AI host (`reComputer RK3576`, `reComputer RK3588`, or `reComputer J40`) connected to your RTSP cameras.

| Device | Purpose |
|---|---|
| reComputer RK3576 / RK3588 | Runs RKNN FP16 NPU inference, temporal debouncer, MQTT publisher, and SenseCraft Web UI |
| reComputer J40 (Jetson Orin NX) | Runs TensorRT FP16 inference, temporal debouncer, MQTT publisher, and SenseCraft Web UI |
| IP Camera | Existing outdoor or campus RTSP camera supplying the video stream |

**Important**: This deployable solution is not a certified life-safety or fire-alarm system.

## Step 1: Deploy Fire & Smoke Detection Stack {#deploy_host type=docker_deploy required=true config=devices/rk3576_fire_smoke.yaml}

Choose the target that matches your edge AI host and deployment location.

### Prerequisites

- Docker and `docker compose` installed on the target host.
- **RK3576 / RK3588**: Host `/usr/lib/librknnrt.so` (`2.3.2`) matching the kernel NPU driver available for bind-mount.
- **reComputer J40**: JetPack 6.x with NVIDIA container runtime and `trtexec` available on host.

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

## Step 2: Verify on SenseCraft Web Monitor {#verify_web type=web_dashboard required=true config=devices/verify_web.yaml}

Confirm live video detections and debounced alerts in the SenseCraft Web Monitor.

### Troubleshooting

| Issue | Solution |
|---|---|
| Web Monitor page does not open | Verify the container is running (`docker ps`) and port `8082` is allowed by the host firewall. |
| No video detections displayed | Check container logs (`docker logs`) to confirm the RTSP stream and RKNN / TensorRT model initialized cleanly. |
