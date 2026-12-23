## Preset: IP Cameras + Edge AI Box {#ip_camera_box}

Deploy MallFlow on an edge AI host (`reComputer J40` / `reComputer J30` with TensorRT FP16, or `reComputer RK3588` / `reComputer RK3576` with RKNNLite NPU) connected to your RTSP cameras.

## Step 1: Deploy MallFlow Stack {#deploy_host type=docker_deploy required=true config=devices/jetson.yaml}

Starts `mallflow-jetson` (`jetson-v1.0.0`, host CUDA/TensorRT mounts) or `mallflow-rk` (`rk-v1.0.0`, `/dev/dri` and `/usr/lib/librknnrt.so` mounts) on port `8000`.

### Troubleshooting

- **Jetson (reComputer J40 / J30)**: Ensure `models/` (including `models/reid/osnet_x0_5_256x128.engine` or static-shape `.onnx` for first-boot `trtexec`) and `configs/cameras_enhanced.yaml` in the deployment directory are populated with your RTSP streams and homography matrices.
- **RK3588 / RK3576**: Ensure `models/` contains the board's `.rknn` detector and `models/reid/osnet_x0_5_rk3588.rknn` (or `osnet_x0_5_rk3576.rknn`), and `configs/cameras_enhanced.yaml` points to your RTSP streams.
- The console binds `0.0.0.0:8000` by default for LAN browser access; set `API_HOST=127.0.0.1` in the deployment environment if you want localhost-only access.

### Target {#j40_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson.yaml default=true}

Deploy over SSH to `/home/<username>/mall_customer_flow` on a remote reComputer J40 (Jetson Orin NX) host.

### Target {#j40_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/jetson.yaml}

Deploy directly on this reComputer J40 (Jetson Orin NX) host.

### Target {#j30_remote type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/jetson.yaml}

Deploy over SSH to `/home/<username>/mall_customer_flow` on a remote reComputer J30 (Jetson Orin Nano) host.

### Target {#j30_local type=local device=recomputer_j30 device_name="reComputer J30" config=devices/jetson.yaml}

Deploy directly on this reComputer J30 (Jetson Orin Nano) host.

### Target {#rk3588_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588.yaml}

Deploy over SSH to `/home/<username>/mall_customer_flow_rk3588` on a remote reComputer RK3588 host.

### Target {#rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588.yaml}

Deploy directly on this reComputer RK3588 host.

### Target {#rk3576_remote type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576.yaml}

Deploy over SSH to `/home/<username>/mall_customer_flow_rk3576` on a remote reComputer RK3576 host.

### Target {#rk3576_local type=local device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576.yaml}

Deploy directly on this reComputer RK3576 host.

## Step 2: Open MallFlow Console {#verify_console type=web_dashboard required=true config=devices/dashboard.yaml}

Open the SenseCraft UI console (`http://localhost:8000/` locally or `http://<host>:8000/` on remote hosts) to inspect multi-camera feeds and floor-plan trajectories.

### Troubleshooting

- If the console does not load, verify the container is running with `docker ps | grep mallflow` and check `docker logs mallflow-jetson` or `docker logs mallflow-rk`.
