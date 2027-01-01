## 套餐: 多路 IP 摄像头 + 边缘 AI 主机 {#ip_camera_box}

在连接 RTSP 摄像头的边缘 AI 主机（`reComputer J40` / `reComputer J30` TensorRT FP16，或 `reComputer RK3588` / `reComputer RK3576` RKNNLite NPU）上部署 MallFlow。

## 步骤 1: 部署 MallFlow 容器栈 {#deploy_host type=docker_deploy required=true config=devices/jetson.yaml}

在端口 `8000` 启动 `mallflow` 服务（`jetson-v1.0.3`，挂载宿主机 CUDA 与 TensorRT 运行时；或 `rk-v1.0.3`，挂载 `/dev/dri` 与 `/usr/lib/librknnrt.so`），默认启用 Apache-2.0 **YOLOX-Tiny** 行人检测、**OpenVINO `person-reidentification-retail-0287`** Re-ID（默认校准阈值 `0.25`；可通过 `REID_BACKEND=histogram` 切换回零权重 MIT 颜色直方图兜底，默认阈值 `0.90`）以及自动校验下载的 3 路 CC0 重叠演示视频。

> **离线演示说明**：默认离线演示由单一 CC0 广角实拍切分为 3 路重叠虚拟子摄像头（44%–50% 视场重叠）并配精确投影单应矩阵，用于在无 RTSP 现场设备时开箱演示真实跨镜融合与合并轨迹；生产部署请替换为实际多机位 RTSP 流及现场标定参数。

### 故障排查

- **Jetson（reComputer J40 / J30）**：首次启动时入口脚本会自动从下载的 ONNX 构建 TensorRT FP16 引擎（`yolox_tiny_coco_640.engine` 与 `models/reid/person_reid_retail_0287_fp16.engine`，约 1 分钟）。接入现场 RTSP 摄像头时，可挂载自定义 `configs/` 目录替换摄像头与单应矩阵配置。
- **RK3588 / RK3576**：部署阶段会自动下载并校验对应板卡的 FP16 RKNN 模型（`yolox_tiny_coco_640_rk3588/rk3576.rknn` 与 `models/reid/person_reid_retail_0287_rk3588/rk3576.rknn`）。如需零权重外观匹配，可设置 `REID_BACKEND=histogram`。
- **部署失败，端口 `8000` 已被占用**：本方案固定使用 `8000` 端口。运行 `sudo ss -ltnp "sport = :8000"` 查看是哪个程序在用。不需要它就先停掉，再重新部署；需要保留它，就把本方案部署到另一台设备。
- 控制台默认监听 `127.0.0.1:8000`；在受信任局域网远程访问时，请在部署环境变量中设置 `API_HOST=0.0.0.0`（或前置反向代理）。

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

- 若控制台无法打开，请运行 `docker ps | grep mallflow` 检查容器状态，并用 `docker compose -p <项目名> logs` 查看日志。项目名：Jetson 为 `mall_customer_flow`，Rockchip 为 `mall_customer_flow_rk3588` 或 `mall_customer_flow_rk3576`。
