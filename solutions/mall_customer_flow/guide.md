## Preset: NVIDIA Jetson Orin (reComputer J30 / J40) {#jetson}

Deploy MallFlow on NVIDIA Jetson Orin Nano / NX with TensorRT FP16 acceleration.

## Step 1: Deploy MallFlow TensorRT Stack {#deploy_jetson type=docker_deploy required=true config=devices/jetson.yaml}

Starts `mallflow-jetson` (`jetson-v1.0.0`) with host CUDA/TensorRT mounts on port `8000`.

### Target: Deploy on This Host {#local type=local config=devices/jetson.yaml}

Deploy directly on this Jetson Orin host.

### Target: Deploy to Remote Host {#remote type=remote config=devices/jetson.yaml}

Deploy over SSH to `/home/<username>/mall_customer_flow` on a remote Jetson Orin host.

### Troubleshooting

- Ensure `models/` (including `models/reid/osnet_x0_5_256x128.engine` or static-shape `.onnx` for first-boot `trtexec`) and `configs/cameras_enhanced.yaml` in the deployment directory are populated with your RTSP streams and homography matrices.
- For LAN browser access after SSH deployment, set `API_HOST=0.0.0.0` in the deployment environment.

## Step 2: Open MallFlow Console {#verify_jetson type=web_dashboard required=true config=devices/dashboard.yaml}

Open the SenseCraft UI console (`http://localhost:8000/` locally or `http://<host>:8000/` on remote hosts) to inspect multi-camera feeds and floor-plan trajectories.

### Troubleshooting

- If the console does not load, verify the container is running with `docker ps | grep mallflow-jetson` and check `docker logs mallflow-jetson`.

---

## Preset: reComputer RK3588 (Rockchip NPU) {#rk3588}

Deploy MallFlow on Rockchip RK3588 with RKNNLite NPU acceleration.

## Step 1: Deploy MallFlow RKNN Stack {#deploy_rk3588 type=docker_deploy required=true config=devices/rk3588.yaml}

Starts `mallflow-rk` (`rk-v1.0.0`, `BOARD=rk3588`) with `/dev/dri` and `/usr/lib/librknnrt.so` mounted on port `8000`.

### Target: Deploy on This Host {#local type=local config=devices/rk3588.yaml}

Deploy directly on this RK3588 host.

### Target: Deploy to Remote Host {#remote type=remote config=devices/rk3588.yaml}

Deploy over SSH to `/home/<username>/mall_customer_flow_rk3588` on a remote RK3588 host.

### Troubleshooting

- Ensure `models/` contains the RK3588 `.rknn` detector and `models/reid/osnet_x0_5_rk3588.rknn`, and `configs/cameras_enhanced.yaml` points to your RTSP streams.

## Step 2: Open MallFlow Console {#verify_rk3588 type=web_dashboard required=true config=devices/dashboard.yaml}

Open the SenseCraft UI console (`http://localhost:8000/` locally or `http://<host>:8000/` on remote hosts) to inspect multi-camera feeds and floor-plan trajectories.

### Troubleshooting

- If the console does not load, verify the container is running with `docker ps | grep mallflow-rk` and check `docker logs mallflow-rk`.

---

## Preset: reComputer RK3576 (Rockchip NPU) {#rk3576}

Deploy MallFlow on Rockchip RK3576 with RKNNLite NPU acceleration.

## Step 1: Deploy MallFlow RKNN Stack {#deploy_rk3576 type=docker_deploy required=true config=devices/rk3576.yaml}

Starts `mallflow-rk` (`rk-v1.0.0`, `BOARD=rk3576`) with `/dev/dri` and `/usr/lib/librknnrt.so` mounted on port `8000`.

### Target: Deploy on This Host {#local type=local config=devices/rk3576.yaml}

Deploy directly on this RK3576 host.

### Target: Deploy to Remote Host {#remote type=remote config=devices/rk3576.yaml}

Deploy over SSH to `/home/<username>/mall_customer_flow_rk3576` on a remote RK3576 host.

### Troubleshooting

- Ensure `models/` contains the RK3576 `.rknn` detector and `models/reid/osnet_x0_5_rk3576.rknn`, and `configs/cameras_enhanced.yaml` points to your RTSP streams.

## Step 2: Open MallFlow Console {#verify_rk3576 type=web_dashboard required=true config=devices/dashboard.yaml}

Open the SenseCraft UI console (`http://localhost:8000/` locally or `http://<host>:8000/` on remote hosts) to inspect multi-camera feeds and floor-plan trajectories.

### Troubleshooting

- If the console does not load, verify the container is running with `docker ps | grep mallflow-rk` and check `docker logs mallflow-rk`.
