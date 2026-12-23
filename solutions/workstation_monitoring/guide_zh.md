# 部署生产工位工时与物料监测

## 套餐: Jetson 边缘部署 {#jetson_local}

准备 Orin NX 8GB/16GB 或 Orin Nano 8GB，系统须为 Ubuntu 22.04、L4T 36.4.3、5.15.148-tegra 内核。安装 JetPack NVIDIA Container Toolkit 和 Docker Compose v2。运行 Docker 的用户应可免 sudo 使用 Docker，并可写入主目录。首次部署至少预留 18GB 用于下载、解压和回滚备份，数据集另计。升级前先停止训练。

## 步骤 1: 部署应用 {#jetson_worktime type=docker_deploy config=devices/jetson_deploy.yaml}

准备设备配置、拉取应用镜像、校验 GPU 可用性，然后启动网页与训练服务。尚未配置摄像头不影响部署。

### 部署目标 {#jetson_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_deploy.yaml default=true}

通过 SSH 部署到远程 Jetson。填写目标设备地址、SSH 用户及密码或密钥。选择空闲网页端口（默认 8088），编码方式保留自动，然后开始部署。

### 接线

将 Jetson 接通电源并接入局域网，观看网页的浏览器需要直接访问它。局域网防火墙需对外放行网页端口（默认 8088 TCP）和 WebRTC 媒体端口（8189 TCP/UDP，修改媒体端口偏移时会随之变化）。8554 TCP、8889 TCP 与 9997 TCP 仅绑定在 Jetson 本机回环接口，无需对外放行；仅当本机其他程序占用了 8189、8554、8889 或 9997 中任一端口时，再修改媒体端口偏移。

### 部署完成

部署过程会自动拉取应用镜像、初始化默认配置与基础模型、校验 GPU 可用性，并启动网页与训练服务。尚未配置摄像头不影响部署成功。

目标 Jetson 无网络时，可先在可联网电脑上使用离线导出功能生成 ARM64 离线包，将包含镜像归档的完整离线包拷贝到部署电脑后执行离线部署。只复制 Compose 文件不足以离线运行。

### 故障排查

| 问题 | 处理方法 |
|------|----------|
| 升级服务过程中部署失败 | 设备会自动恢复先前的配置、数据库和服务；请等待数分钟恢复完成后再重试 |
| 部署期间 SSH 断开 | 请等待数分钟让设备完成自动恢复后再重新部署 |
| 保留已有数据 | 持久化数据（配置、数据库与模型）保存在 Jetson 的 `~/.sensecraft/deployments/jetson_worktime/persistent/` 目录；请定期备份该目录并妥善保管摄像头凭据 |
| 清理镜像后无法回滚 | 升级期间请勿执行强制清理未使用镜像的操作，以免删除回滚所需的上一版镜像 |

### 部署目标 {#jetson_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_deploy.yaml}

直接在当前运行本工具的 Jetson 本机上部署。选择空闲网页端口（默认 8088），编码方式保留自动，点击 **部署**。

### 接线

1. 将 Jetson 接通电源并接入局域网；如使用 USB 摄像头请直接插到 Jetson 上。
2. 如需在局域网其他终端访问看板，需放行网页端口（默认 8088 TCP）和 WebRTC 媒体端口（8189 TCP/UDP，修改媒体端口偏移时会随之变化）；8554 TCP、8889 TCP 与 9997 TCP 仅在本机回环接口监听。

### 部署完成

本机部署会初始化配置、校验 GPU 可用性，并启动网页与训练服务。

### 故障排查

| 问题 | 处理方法 |
|------|----------|
| 升级服务过程中部署失败 | 自动恢复或重新部署会还原先前的配置、数据库和服务；请等待数分钟后再重试 |
| 端口被占用 | 在步骤 1 修改网页端口或媒体端口偏移后重新部署 |
| 缺少 NVIDIA 运行时 | 安装 NVIDIA Container Toolkit 并重启 Docker 后重试 |

### 部署目标 {#j30_remote type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_deploy.yaml}

通过 SSH 部署到远程 reComputer J30（Jetson Orin Nano 8GB，JetPack 6.2）。填写设备地址、SSH 用户及密码或密钥，选择空闲网页端口（默认 8088），然后开始部署。

### 部署目标 {#j30_local type=local device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_deploy.yaml}

直接在当前这台 reComputer J30（Jetson Orin Nano 8GB，JetPack 6.2）本机上部署。选择空闲网页端口（默认 8088），点击 **部署**。

## 步骤 2: 打开监测看板 {#verify_dashboard type=web_dashboard required=false config=devices/dashboard.yaml}

在部署完成的 Jetson 上打开看板。地址自动带入步骤 1 的主机与网页端口（默认 8088），确认页面可访问后完成摄像头配置。

### 部署完成

1. 打开部署完成页显示的 Jetson 地址。在设置中添加 RTSP 摄像头或选择 USB V4L2 设备，测试连接后保存。摄像头凭据仅保存在目标设备的本地持久化配置中。
2. 绘制工位、座位及物料区域后再开启统计；隐私模式默认开启。
3. 官方基础模型已预置。8GB 设备建议从 YOLO11n、batch 1 开始；需要时在模型页上传兼容的 YOLO `.pt` 模型。

Nano 自动选择较低预览规格的软件 H.264，NX 默认使用 NVIDIA 硬件 H.264。运行中接入 USB 摄像头后可刷新设备列表（通过宿主机 video 用户组访问）。升级前先完成或暂停训练；服务重启后未完成任务会标记为已中断，可在训练页从最新完整检查点继续。

### 故障排查

| 问题 | 处理方法 |
|------|----------|
| 页面无法打开 | 等待步骤 1 部署完成后刷新；确认浏览器可直接访问 Jetson 网页端口且防火墙已放行 |
| 无摄像头画面 | 重新测试 RTSP 地址或刷新 USB 设备列表；宿主用户需具备 video 组权限 |
| Nano 预览卡顿 | 在步骤 1 选择软件 H.264 后重新部署，保留较低预览规格 |
| 硬件编码不可用 | 在步骤 1 选择软件 H.264 后重新部署；宿主多媒体驱动需符合本方案 L4T 基线 |
| 重启后训练中断 | 在训练页从最新完整检查点继续 |
