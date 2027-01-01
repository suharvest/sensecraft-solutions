## Preset: IP Camera + Edge AI Box {#ip_camera_box}

Deploy 2-stage violence detection on an edge AI host (`reComputer RK3576`, `reComputer RK3588`, or `reComputer J40`) connected to your RTSP cameras.

| Device | Purpose |
|---|---|
| reComputer RK3576 / RK3588 | Runs 2-stage RKNN FP16 NPU inference, MQTT publisher, and SenseCraft Web UI |
| reComputer J40 (Jetson Orin NX) | Runs 2-stage TensorRT FP16 inference, MQTT publisher, and SenseCraft Web UI |
| IP Camera | Existing RTSP CCTV or bus cabin camera supplying the video stream |

**Important**: For demonstration only. Normal scenes raise false alerts, most fights are missed, and an alert can stay on for tens of seconds. Do not use it to trigger actions. Not a life-safety certification. The bundled models are for evaluation only and must not be used commercially (training data CC BY-NC 4.0 and RWF-2000; detector YOLO11n AGPL-3.0). For commercial use, the models can be retrained on your own site data; contact us.

## Step 1: Deploy Violence Detection Stack {#deploy_host type=docker_deploy required=true config=devices/rk3576_violence.yaml}

Choose the target that matches your edge AI host and deployment location.

### Prerequisites

- Docker and `docker compose` installed on the target host.
- **RK3576 / RK3588**: Host `/usr/lib/librknnrt.so` (`2.3.2`) matching the kernel NPU driver available for bind-mount.
- **reComputer J40**: JetPack 6.x with NVIDIA container runtime and `trtexec` available on host.

### Deployment Complete

#### Quick verification

1. Open `http://<host>:8081/?lang=en` to view the live SenseCraft Web Monitor. The clean `0.1.0-ippfix-nosamples` image ships without bundled demo videos: if you left `RTSP_URL` empty at deploy time, the server boots cleanly in waiting mode until you enter a camera RTSP URL in the Web UI.
2. Subscribe to `vision/violence/#` on MQTT port `1883` to verify `violence.alert/1` payloads.

#### Next steps

- Set or update your camera `RTSP_URL` in the Web UI (persisted under `./data`) and tune `max_dist_pct` and `min_fight_confidence` in `config.yaml` for your camera view.

### Troubleshooting

| Issue | Solution |
|---|---|
| `librknnrt.so` not found or mismatch (RK3576 / RK3588) | Match host kernel NPU driver and `/usr/lib/librknnrt.so` (`2.3.2`) bind-mount path |
| Deployment fails and `mosquitto` keeps restarting: port `1883` is already in use | This solution always uses port `1883`. Run `sudo ss -ltnp "sport = :1883"` to see which program has it. If you do not need that program, stop it and deploy again. If you do, deploy this solution to another device. |
| CUDA error 999 inside container (Jetson) | Verify `NVIDIA_VISIBLE_DEVICES=all` and `runtime: nvidia` |

### Target {#rk3576_remote type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_violence.yaml default=true}

Deploy over SSH to a remote reComputer RK3576 host.

### Target {#rk3576_local type=local device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_violence.yaml}

Deploy directly on this reComputer RK3576 host.

### Target {#rk3588_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_violence.yaml}

Deploy over SSH to a remote reComputer RK3588 host.

### Target {#rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_violence.yaml}

Deploy directly on this reComputer RK3588 host.

### Target {#jetson_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_violence.yaml}

Deploy over SSH to a remote reComputer J40 (Jetson Orin NX) host.

### Target {#jetson_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_violence.yaml}

Deploy directly on this reComputer J40 (Jetson Orin NX) host.

## Step 2: Verify on SenseCraft Web Monitor {#verify_web type=web_dashboard required=true config=devices/verify_web.yaml}

Confirm live person detections and 8-frame fight probability in the SenseCraft Web Monitor.

### Troubleshooting

| Issue | Solution |
|---|---|
| Web Monitor page does not open | Verify the container is running (`docker ps`) and port `8081` is allowed by the host firewall. |
| No video detections displayed | Check container logs (`docker logs`) to confirm the RTSP stream and RKNN / TensorRT model initialized cleanly. |
