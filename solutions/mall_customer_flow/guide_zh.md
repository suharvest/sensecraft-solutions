## 套餐: 多路 IP 摄像头 + 边缘 AI 主机 {#ip_camera_box}

在连接 RTSP 摄像头的边缘 AI 主机（`reComputer J40` / `reComputer J30` TensorRT FP16，或 `reComputer RK3588` / `reComputer RK3576` RKNNLite NPU）上部署 MallFlow。

## 步骤 1: 部署 MallFlow 容器栈 {#deploy_host type=docker_deploy required=true config=devices/jetson.yaml}

在端口 `8000` 启动 `mallflow-jetson`（`jetson-v1.0.0`，挂载宿主机 CUDA 与 TensorRT 运行时）或 `mallflow-rk`（`rk-v1.0.0`，挂载 `/dev/dri` 与 `/usr/lib/librknnrt.so`）。

### 故障排查

- **Jetson（reComputer J40 / J30）**：请确保部署目录下的 `models/`（含 `models/reid/osnet_x0_5_256x128.engine` 或静态尺寸 `.onnx`）与 `configs/cameras_enhanced.yaml` 已配置 RTSP 流地址与地面单应矩阵。
- **RK3588 / RK3576**：请确保部署目录下的 `models/` 已放置对应板卡的 `.rknn` 检测模型与 `models/reid/osnet_x0_5_rk3588.rknn`（或 `osnet_x0_5_rk3576.rknn`），并在 `configs/cameras_enhanced.yaml` 中配置 RTSP 流地址。
- 控制台默认监听 `0.0.0.0:8000` 以便局域网浏览器访问；如仅限本机访问，请在部署环境变量中设置 `API_HOST=127.0.0.1`。

### 部署目标 {#j40_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson.yaml default=true}

通过 SSH 部署到远程 reComputer J40（Jetson Orin NX）主机的 `/home/<username>/mall_customer_flow`。

### 部署目标 {#j40_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/jetson.yaml}

直接在当前 reComputer J40（Jetson Orin NX）主机上部署。

### 部署目标 {#j30_remote type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/jetson.yaml}

通过 SSH 部署到远程 reComputer J30（Jetson Orin Nano）主机的 `/home/<username>/mall_customer_flow`。

### 部署目标 {#j30_local type=local device=recomputer_j30 device_name="reComputer J30" config=devices/jetson.yaml}

直接在当前 reComputer J30（Jetson Orin Nano）主机上部署。

### 部署目标 {#rk3588_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588.yaml}

通过 SSH 部署到远程 reComputer RK3588 主机的 `/home/<username>/mall_customer_flow_rk3588`。

### 部署目标 {#rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588.yaml}

直接在当前 reComputer RK3588 主机上部署。

### 部署目标 {#rk3576_remote type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576.yaml}

通过 SSH 部署到远程 reComputer RK3576 主机的 `/home/<username>/mall_customer_flow_rk3576`。

### 部署目标 {#rk3576_local type=local device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576.yaml}

直接在当前 reComputer RK3576 主机上部署。

## 步骤 2: 打开 MallFlow 控制台 {#verify_console type=web_dashboard required=true config=devices/dashboard.yaml}

访问 `http://localhost:8000/`（远程部署访问 `http://<host>:8000/`）打开 SenseCraft UI 控制台，查看多路视频画面与平面轨迹融合结果。

### 故障排查

- 若控制台无法打开，请运行 `docker ps | grep mallflow` 并查看 `docker logs mallflow-jetson` 或 `docker logs mallflow-rk` 检查容器状态。
