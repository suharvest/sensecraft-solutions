## Preset: Rockchip RK3576 Edge Box {#rk3576_box}

Deploy 2-stage violence detection on a Rockchip RK3576 host using RKNN FP16 inference.

| Device | Purpose |
|---|---|
| reComputer RK3576 | Runs 2-stage RKNN NPU inference, MQTT publisher, and SenseCraft Web UI |

**Important**: Not a life-safety certification. Model licence: non-commercial (training data CC BY-NC 4.0 and RWF-2000; detector YOLO11n AGPL-3.0). For commercial use, the models can be retrained on your own site data; contact us.

## Step 1: Deploy on RK3576 {#rk3576_deploy type=docker_deploy config=devices/rk3576_violence.yaml}


### Target: Deploy on This Host {#local type=local config=devices/rk3576_violence.yaml}

Deploy directly on this host.

### Target: Deploy to Remote Host {#remote type=remote config=devices/rk3576_violence.yaml}

Deploy over SSH to a remote edge host.
### Prerequisites

- Docker and `docker compose` installed on the RK3576 host.
- Host `/usr/lib/librknnrt.so` available for bind-mount.

### Troubleshooting

| Issue | Solution |
|---|---|
| `librknnrt.so` not found | Verify host RKNN runtime (`2.3.2`) and bind-mount path |

### Deployment Complete

#### Quick verification

1. Open `http://<host>:8081/?lang=en` to view the live SenseCraft Web Monitor.
2. Subscribe to `vision/violence/#` on MQTT port `1883` to verify `violence.alert/1` payloads.

#### Next steps

- Tune `max_dist_pct` and `min_fight_confidence` in `config.yaml` for your camera view.

## Step 2: Verify on SenseCraft Web Monitor {#verify_rk3576 type=web_dashboard config=devices/verify_web.yaml}

Confirm live person detections and 8-frame fight probability in the SenseCraft Web Monitor.

### Troubleshooting

| Issue | Solution |
|---|---|
| Web Monitor page does not open | Verify the container is running (`docker ps`) and port `8081` is allowed by the host firewall. |
| No video detections displayed | Check container logs (`docker logs`) to confirm the RTSP stream and RKNN model initialized cleanly. |

---

## Preset: Rockchip RK3588 Edge Box {#rk3588_box}

Deploy 2-stage violence detection on a Rockchip RK3588 host using RKNN FP16 inference.

| Device | Purpose |
|---|---|
| reComputer RK3588 | Runs 2-stage RKNN NPU inference, MQTT publisher, and SenseCraft Web UI |

**Important**: Not a life-safety certification. Model licence: non-commercial (training data CC BY-NC 4.0 and RWF-2000; detector YOLO11n AGPL-3.0). For commercial use, the models can be retrained on your own site data; contact us.

## Step 1: Deploy on RK3588 {#rk3588_deploy type=docker_deploy config=devices/rk3588_violence.yaml}


### Target: Deploy on This Host {#local type=local config=devices/rk3588_violence.yaml}

Deploy directly on this host.

### Target: Deploy to Remote Host {#remote type=remote config=devices/rk3588_violence.yaml}

Deploy over SSH to a remote edge host.
### Prerequisites

- Docker and `docker compose` installed on the RK3588 host.

### Troubleshooting

| Issue | Solution |
|---|---|
| `librknnrt.so` mismatch | Match host kernel NPU driver and `/usr/lib/librknnrt.so` |

### Deployment Complete

#### Quick verification

1. Open `http://<host>:8081/?lang=en` to view the live SenseCraft Web Monitor.

#### Next steps

- Connect your RTSP camera URL in `config.yaml`.

## Step 2: Verify on SenseCraft Web Monitor {#verify_rk3588 type=web_dashboard config=devices/verify_web.yaml}

Confirm live person detections and 8-frame fight probability in the SenseCraft Web Monitor.

### Troubleshooting

| Issue | Solution |
|---|---|
| Web Monitor page does not open | Verify the container is running (`docker ps`) and port `8081` is allowed by the host firewall. |
| No video detections displayed | Check container logs (`docker logs`) to confirm the RTSP stream and RKNN model initialized cleanly. |

---

## Preset: NVIDIA Jetson Orin NX {#jetson_box}

Deploy 2-stage violence detection on NVIDIA Jetson Orin NX using TensorRT FP16 inference.

| Device | Purpose |
|---|---|
| reComputer J40 (Jetson Orin NX) | Runs 2-stage TensorRT FP16 inference, MQTT publisher, and SenseCraft Web UI |

**Important**: Not a life-safety certification. Model licence: non-commercial (training data CC BY-NC 4.0 and RWF-2000; detector YOLO11n AGPL-3.0). For commercial use, the models can be retrained on your own site data; contact us.

## Step 1: Deploy on Jetson Orin NX {#jetson_deploy type=docker_deploy config=devices/jetson_violence.yaml}


### Target: Deploy on This Host {#local type=local config=devices/jetson_violence.yaml}

Deploy directly on this host.

### Target: Deploy to Remote Host {#remote type=remote config=devices/jetson_violence.yaml}

Deploy over SSH to a remote edge host.
### Prerequisites

- JetPack 6.x with NVIDIA container runtime and `trtexec` available on host.

### Troubleshooting

| Issue | Solution |
|---|---|
| CUDA error 999 inside container | Verify `NVIDIA_VISIBLE_DEVICES=all` and `runtime: nvidia` |

### Deployment Complete

#### Quick verification

1. Open `http://<host>:8081/?lang=en` to view the live SenseCraft Web Monitor.

#### Next steps

- Connect your RTSP camera URL in `config.yaml`.

## Step 2: Verify on SenseCraft Web Monitor {#verify_jetson type=web_dashboard config=devices/verify_web.yaml}

Confirm live person detections and 8-frame fight probability in the SenseCraft Web Monitor.

### Troubleshooting

| Issue | Solution |
|---|---|
| Web Monitor page does not open | Verify the container is running (`docker ps`) and port `8081` is allowed by the host firewall. |
| No video detections displayed | Check container logs (`docker logs`) to confirm the RTSP stream and TensorRT engine initialized cleanly. |
