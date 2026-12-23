## Preset: IP Cameras + Edge AI Box {#ip_camera_box}

Deploy MallFlow on an edge AI host (`reComputer J40` / `reComputer J30` with TensorRT FP16, or `reComputer RK3588` / `reComputer RK3576` with RKNNLite NPU) connected to your RTSP cameras.

## Step 1: Deploy MallFlow Stack {#deploy_host type=docker_deploy required=true config=devices/jetson.yaml}

Starts `mallflow-jetson` (`jetson-v1.0.1`, host CUDA/TensorRT mounts) or `mallflow-rk` (`rk-v1.0.1`, `/dev/dri` and `/usr/lib/librknnrt.so` mounts) on port `8000` with Apache-2.0 **YOLOX-Tiny** detection, **OpenVINO `person-reidentification-retail-0287`** Re-ID (default; set `REID_BACKEND=histogram` for zero-weight MIT color-histogram fallback), and 3 CC0/Public-Domain demo streams auto-downloaded with SHA256 verification.

### Troubleshooting

- **Jetson (reComputer J40 / J30)**: On first boot, the entrypoint automatically builds TensorRT FP16 engines (`yolox_tiny_coco_640.engine` and `models/reid/person_reid_retail_0287_fp16.engine`) from the downloaded ONNX files (~1 minute). To switch from the bundled CC0/PD demo streams to your own RTSP cameras, mount a custom `configs/` directory with your `cameras_enhanced.yaml` and homography matrices.
- **RK3588 / RK3576**: Prebuilt FP16 RKNN models (`yolox_tiny_coco_640_rk3588/rk3576.rknn` and `models/reid/person_reid_retail_0287_rk3588/rk3576.rknn`) are downloaded automatically during deployment. Set `REID_BACKEND=histogram` if you prefer zero-weight appearance matching.
- The console binds `127.0.0.1:8000` by default for security; set `API_HOST=0.0.0.0` in the deployment environment on a trusted LAN (or behind a reverse proxy) for remote browser access.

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
