## 套餐：展会双栏演示看板 {#standard}

部署展会双栏演示看板到任意 ARM64 / Linux 主机（`generic_arm64_host`、reComputer R1000/R1100、RK3576/RK3588 或 Jetson Orin）。

## 步骤 1：部署展台看板 {#deploy_host type=docker_deploy required=true config=devices/host.yaml}

构建并启动 `booth-kiosk-display` 容器（端口 `8088`）。

### 前置条件

- 目标主机已安装并运行 Docker，且 `8088` 端口空闲。
- 展台看板主机与左栏待展示的演示设备处于同一局域网且网络可达。
- 准备好左栏演示设备的访问地址（标准 HTTP/HTTPS 格式，例如 `http://<演示设备IP>:<端口>/`）。

### 部署目标：部署到本机 {#local type=local config=devices/host.yaml}

直接在当前 ARM64 / Linux 设备上部署。

### 部署目标：部署到远程主机 {#remote type=remote config=devices/host.yaml}

通过 SSH 部署到远程 ARM64 / Linux 设备。

### 故障排查

- 若 `8088` 端口被占用，请先停止冲突服务或执行 `docker logs booth-kiosk-display` 查看日志。

## 步骤 2：打开展台看板 {#open_dashboard type=web_dashboard required=true config=devices/dashboard.yaml}

打开 `http://<设备IP>:8088/`（本机部署时为 `http://localhost:8088/`），按 `C` 键配置左栏演示设备地址（例如 `http://<演示设备IP>:<端口>/`）与右栏轮播方案。

### 故障排查

- 若页面无法打开，请执行 `docker ps | grep booth-kiosk-display` 确认容器处于运行状态。
- 若左栏显示提示而不是画面，提示里会写明原因（地址、端口或路径错误，需要登录，视频流中断）。MJPEG 相机请在 **入口路径** 填写视频流路径，例如 `/stream`。
