## 套餐: Jetson 一键深度估计演示 {#jetson_depth}

通过本平台一键将 Depth Anything V3 部署到 Jetson 设备。

| 设备 | 用途 |
|------|------|
| NVIDIA Jetson (reComputer) | 运行 Depth Anything V3 Docker 容器 |
| USB 摄像头（可选） | 提供实时深度推理输入 |

**部署后你将获得：**
- 通过 SSH 自动远程部署
- 预配置 GPU 运行时的 Docker 容器
- Jetson 上可直接使用的 Depth Anything V3 运行环境

**前提条件：** 运行 JetPack 6.x 的 Jetson Orin · 已安装 Docker 与 NVIDIA Container Toolkit · 开启 SSH（远程部署） · 至少 15 GB 可用磁盘空间 · 首次部署可联网

## 步骤 1: 部署 Depth Anything V3 {#deploy_depth_anything type=docker_deploy required=true config=devices/jetson_deploy.yaml}

将 Depth Anything V3 容器部署到 Jetson。容器启动后会自动运行深度推理，并在 `rtsp://<jetson-ip>:8554/depth` 发布实时 RTSP 视频流。

### 前置条件

- 运行 JetPack 6.x、已安装 Docker 与 NVIDIA Container Toolkit 的 NVIDIA Jetson Orin。
- 至少 15 GB 可用磁盘空间用于容器镜像和模型文件。
- 远程部署需开启 Jetson 的 SSH 服务，首次部署需联网拉取镜像与模型。

### 部署目标 {#jetson_remote type=remote config=devices/jetson_deploy.yaml default=true}

通过 SSH 一键部署到 Jetson。

### 接线

1. 将 Jetson 连接到与电脑相同的网络
2. 如需实时深度推理，请接入 USB 摄像头
3. 填写 Jetson 的 IP、SSH 用户名和密码
4. 点击 **部署**

### 部署完成

1. Docker 容器已在 Jetson 上运行
2. USB 摄像头推理已在容器中自动启动
3. RTSP 推流地址：`rtsp://<jetson-ip>:8554/depth`

### 故障排查

| 问题 | 解决方案 |
|------|----------|
| SSH 连接失败 | 检查 IP、用户名、密码，并确认 Jetson 已开启 SSH 服务 |
| Docker 运行时检查失败 | 确认 Jetson 已安装 Docker 且可用 NVIDIA runtime |
| Docker 权限不足（未加入 docker 组） | 在 Jetson 执行 `sudo usermod -aG docker <ssh-user>`，然后执行 `newgrp docker`（或退出重登），用 `docker info` 验证后重试 |
| 磁盘空间不足 | 清理 Jetson 根分区空间后重试 |
| 部署超时 | 保持 Jetson 在线，检查网络质量后重试 |
| 没有 RTSP 视频流 | 确认摄像头出现在 `/dev/video*` 下，并查看日志：`docker logs depth_anything_v3` |
| 日志出现 `Failed to read frame from camera` | 把 **Camera ID** 设为 `auto` 或试 `1`（部分 USB 摄像头的采集节点是 `/dev/video1`） |

### 部署目标 {#jetson_local type=local config=devices/jetson_deploy.yaml}

直接在当前机器上部署（需要 NVIDIA GPU）。

### 前置条件

1. 确保已安装 Docker 和 NVIDIA Container Toolkit
2. 点击 **部署** 开始安装

> **提示：** 首次启动需要 5-10 分钟下载镜像并准备模型。

### 部署完成

1. Docker 容器已在本机运行
2. USB 摄像头推理已在容器中自动启动
3. RTSP 推流地址：`rtsp://localhost:8554/depth`
4. 使用 **步骤 2：预览深度视频流** 查看实时画面

### 故障排查

| 问题 | 解决方法 |
|------|----------|
| 找不到 NVIDIA 运行时 | 安装 NVIDIA Container Toolkit：`sudo apt install nvidia-container-toolkit && sudo systemctl restart docker` |
| 端口 8554 被占用 | 停止占用 8554 端口的服务 |
| 容器反复重启 | 查看日志：`docker logs depth_anything_v3`——可能是 GPU 内存或驱动问题 |

## 步骤 2: 预览深度视频流 {#preview_depth_stream type=preview required=false config=devices/preview.yaml}

通过该步骤在平台页面直接查看步骤 1 容器已自动发布的深度估计 RTSP 视频流（`rtsp://<jetson-ip>:8554/depth`，本机部署为 `rtsp://localhost:8554/depth`）。

### 操作步骤

1. 确认步骤 1 已部署完成且 `depth_anything_v3` 容器正常运行（如需实时画面，请先将 USB 摄像头接入 Jetson）
2. 在本步骤填写步骤 1 发布的 RTSP 地址（`rtsp://<jetson-ip>:8554/depth`，本机部署填 `rtsp://localhost:8554/depth`）
3. 点击 **连接** 开始预览

### 部署完成

Depth Anything V3 运行环境已成功部署到 Jetson。

1. 预览窗口可以看到实时深度估计视频流
2. 无需重新部署步骤 1，可随时断开或重连预览

#### 验证清单

1. 步骤 1 部署状态为成功
2. `depth_anything_v3` 容器保持运行状态
3. 步骤 2 能正常播放 `rtsp://<jetson-ip>:8554/depth` 实时深度流

### 故障排查

| 问题 | 解决方案 |
|------|----------|
| 预览黑屏 | 先用 VLC 验证 `rtsp://<jetson-ip>:8554/depth` 可播放，再回到页面重试 |
| 连接超时 | 检查运行本平台的电脑是否可访问 Jetson 的 `8554` 端口 |
| 只看到原始画面 | 确认 RTSP 地址以 `/depth` 结尾，并查看 `docker logs depth_anything_v3` |
