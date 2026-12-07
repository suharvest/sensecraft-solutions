## Preset: NVIDIA Jetson Orin (reComputer J30 / J40) {#jetson}

在 NVIDIA Jetson Orin Nano / NX 上以 TensorRT FP16 加速部署 MallFlow。

## Step 1: 部署 MallFlow TensorRT 容器栈 {#deploy_jetson type=docker_deploy required=true config=devices/jetson.yaml}

在端口 `8000` 启动 `mallflow-jetson`（`jetson-v1.0.0`），挂载宿主机 CUDA 与 TensorRT 运行时。

### Target: 部署到本机 {#local type=local config=devices/jetson.yaml}

直接在当前 Jetson Orin 主机上部署。

### Target: 部署到远程主机 {#remote type=remote config=devices/jetson.yaml}

通过 SSH 部署到远程 Jetson Orin 主机。

### 故障排查

- 请确保 `./models/` 目录已放置对应 `.engine`（或静态输入尺寸 `.onnx` 供首次启动 `trtexec` 构建），并在 `./configs/cameras_enhanced.yaml` 中配置 RTSP 流地址。

## Step 2: 打开 MallFlow 控制台 {#verify_jetson type=web_dashboard required=true config=devices/dashboard.yaml}

访问 `http://localhost:8000/` 打开 SenseCraft UI 控制台，查看多路视频画面与平面轨迹融合结果。

---

## Preset: reComputer RK3588 (Rockchip NPU) {#rk3588}

在 Rockchip RK3588 上以 RKNNLite NPU 加速部署 MallFlow。

## Step 1: 部署 MallFlow RKNN 容器栈 {#deploy_rk3588 type=docker_deploy required=true config=devices/rk3588.yaml}

在端口 `8000` 启动 `mallflow-rk`（`rk-v1.0.0`，`BOARD=rk3588`），挂载 `/dev/dri` 与 `/usr/lib/librknnrt.so`。

### Target: 部署到本机 {#local type=local config=devices/rk3588.yaml}

直接在当前 RK3588 主机上部署。

### Target: 部署到远程主机 {#remote type=remote config=devices/rk3588.yaml}

通过 SSH 部署到远程 RK3588 主机。

### 故障排查

- 请确保 `./models/` 目录已放置 RK3588 `.rknn` 检测模型与 `osnet_x0_5_rk3588.rknn` Re-ID 模型。

## Step 2: 打开 MallFlow 控制台 {#verify_rk3588 type=web_dashboard required=true config=devices/dashboard.yaml}

访问 `http://localhost:8000/` 打开 SenseCraft UI 控制台，查看多路视频画面与平面轨迹融合结果。

---

## Preset: reComputer RK3576 (Rockchip NPU) {#rk3576}

在 Rockchip RK3576 上以 RKNNLite NPU 加速部署 MallFlow。

## Step 1: 部署 MallFlow RKNN 容器栈 {#deploy_rk3576 type=docker_deploy required=true config=devices/rk3576.yaml}

在端口 `8000` 启动 `mallflow-rk`（`rk-v1.0.0`，`BOARD=rk3576`），挂载 `/dev/dri` 与 `/usr/lib/librknnrt.so`。

### Target: 部署到本机 {#local type=local config=devices/rk3576.yaml}

直接在当前 RK3576 主机上部署。

### Target: 部署到远程主机 {#remote type=remote config=devices/rk3576.yaml}

通过 SSH 部署到远程 RK3576 主机。

### 故障排查

- 请确保 `./models/` 目录已放置 RK3576 `.rknn` 检测模型与 `osnet_x0_5_rk3576.rknn` Re-ID 模型。

## Step 2: 打开 MallFlow 控制台 {#verify_rk3576 type=web_dashboard required=true config=devices/dashboard.yaml}

访问 `http://localhost:8000/` 打开 SenseCraft UI 控制台，查看多路视频画面与平面轨迹融合结果。
