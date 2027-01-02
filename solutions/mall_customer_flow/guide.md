## Preset: IP Cameras + Edge AI Box {#ip_camera_box}

Deploy MallFlow on an edge AI host (`reComputer J40` / `reComputer J30` with TensorRT FP16, or `reComputer RK3588` / `reComputer RK3576` with RKNNLite NPU) connected to your RTSP cameras.

## Step 1: Deploy MallFlow Stack {#deploy_host type=docker_deploy required=true config=devices/jetson.yaml}

Starts the `mallflow` service (`jetson-v1.0.3`, host CUDA/TensorRT mounts; or `rk-v1.0.3`, `/dev/dri` and `/usr/lib/librknnrt.so` mounts) on port `8000` with Apache-2.0 **YOLOX-Tiny** detection, **OpenVINO `person-reidentification-retail-0287`** Re-ID (default, calibrated `reid_threshold=0.25`; set `REID_BACKEND=histogram` for zero-weight MIT color-histogram fallback at `0.90`), and 3 overlapping CC0 demo streams auto-downloaded with SHA256 verification.

> **Offline Demo Disclosure**: The bundled offline demo clips (`demo_overlap_{west,center,east}.mp4`) are split from a single CC0 wide-angle clip into 3 spatially overlapping virtual sub-cameras (44%–50% FOV overlap) with exact projective ground-plane homographies to demonstrate real cross-camera ID merging and continuous trajectories out of the box. Replace with live multi-angle RTSP streams and site calibration for production deployments.

### Troubleshooting

- **Jetson (reComputer J40 / J30)**: On first boot, the entrypoint automatically builds TensorRT FP16 engines (`yolox_tiny_coco_640.engine` and `models/reid/person_reid_retail_0287_fp16.engine`) from the downloaded ONNX files (~1 minute). To switch from the bundled CC0 virtual overlap demo streams to your own RTSP cameras, mount a custom `configs/` directory with your camera URLs and site homography matrices.
- **RK3588 / RK3576**: Prebuilt FP16 RKNN models (`yolox_tiny_coco_640_rk3588/rk3576.rknn` and `models/reid/person_reid_retail_0287_rk3588/rk3576.rknn`) are downloaded automatically during deployment. Set `REID_BACKEND=histogram` if you prefer zero-weight appearance matching.
- **Deployment fails because port `8000` is already in use**: This solution always uses port `8000`. Run `sudo ss -ltnp "sport = :8000"` to see which program has it. If you do not need that program, stop it and deploy again. If you do, deploy this solution to another device.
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

- If the console does not load, verify the container is running with `docker ps | grep mallflow` and read its log with `docker compose -p <project> logs`. The project is `mall_customer_flow` on Jetson, `mall_customer_flow_rk3588` or `mall_customer_flow_rk3576` on Rockchip.
