## 套餐: IP 摄像头 + 边缘 AI 主机 {#ip_camera_box}

在连接 RTSP 摄像头的边缘 AI 主机（`reComputer RK3576`、`reComputer RK3588`、`reComputer J40` 或 `reComputer J30`）上部署明火与烟雾检测方案。

| 设备 | 用途 |
|---|---|
| reComputer RK3576 / RK3588 | 运行 RKNN FP16 NPU 推理、滑窗防抖、MQTT 发布与 SenseCraft Web 面板 |
| reComputer J40 / J30（Jetson Orin NX / Orin Nano） | 运行 TensorRT FP16 推理、滑窗防抖、MQTT 发布与 SenseCraft Web 面板 |
| IP 摄像头 | 现有户外或园区 RTSP 监控摄像头，提供视频流输入 |

**重要提示**：本可部署方案不是认证消防报警或人身安全设备。

## 步骤 1: 部署明火烟雾检测服务栈 {#deploy_host type=docker_deploy required=true config=devices/rk3576_fire_smoke.yaml}

选择与你的边缘 AI 主机和部署位置一致的目标。

### 前置条件

- 目标主机已安装 Docker 与 `docker compose`。
- **RK3576 / RK3588**：宿主 `/usr/lib/librknnrt.so`（`2.3.2`）与内核 NPU 驱动匹配，可正常只读挂载。
- **reComputer J40 / J30**：主机已安装 JetPack 6.x、NVIDIA 容器运行时与 `trtexec`。

### 部署完成

#### 快速验证

1. 浏览器打开 `http://<host>:8082/?lang=zh` 查看 SenseCraft 实时监控面板。
2. 订阅 MQTT `1883` 端口 `vision/fire-smoke/#`，确认每秒收到 `fire_smoke.alert/1` 载荷。

#### 下一步

- 在 `config.yaml` 中填入实际摄像头 RTSP 地址，并按机位微调 `conf_threshold` 与 `min_hits`。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 找不到 `librknnrt.so` 或版本不匹配（RK3576 / RK3588） | 检查宿主内核 NPU 驱动与 `/usr/lib/librknnrt.so`（`2.3.2`）挂载路径 |
| 容器连不上摄像头 | 确认使用 `network_mode: host` 并测试 RTSP 地址可达性 |
| 容器内报 CUDA error 999（Jetson） | 检查 `NVIDIA_VISIBLE_DEVICES=all` 与 `runtime: nvidia` 配置 |

### 部署目标 {#rk3576_remote type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_fire_smoke.yaml default=true}

通过 SSH 部署到远程 reComputer RK3576 主机。

### 部署目标 {#rk3576_local type=local device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_fire_smoke.yaml}

直接在当前 reComputer RK3576 主机上部署。

### 部署目标 {#rk3588_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_fire_smoke.yaml}

通过 SSH 部署到远程 reComputer RK3588 主机。

### 部署目标 {#rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_fire_smoke.yaml}

直接在当前 reComputer RK3588 主机上部署。

### 部署目标 {#jetson_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_fire_smoke.yaml}

通过 SSH 部署到远程 reComputer J40（Jetson Orin NX）主机。

### 部署目标 {#jetson_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_fire_smoke.yaml}

直接在当前 reComputer J40（Jetson Orin NX）主机上部署。

### 部署目标 {#j30_remote type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_fire_smoke.yaml}

通过 SSH 部署到远程 reComputer J30（Jetson Orin Nano 8GB）主机。

### 部署目标 {#j30_local type=local device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_fire_smoke.yaml}

直接在当前 reComputer J30（Jetson Orin Nano 8GB）主机上部署。

## 步骤 2: 在 SenseCraft 监控面板验证 {#verify_web type=web_dashboard required=true config=devices/verify_web.yaml}

打开 SenseCraft 监控面板确认实时视频检测框与告警状态。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 监控面板无法打开 | 运行 `docker ps` 确认容器处于运行状态，并检查宿主机防火墙已放行 `8082` 端口。 |
| 画面无检测框或无告警 | 查看容器日志确认 RTSP 视频流地址可达且 RKNN / TensorRT 模型加载成功。 |

## 套餐: 边缘 AI 摄像头 {#ai_camera}

直接在一体化 AI 摄像头上运行明火烟雾检测与滑窗防抖（`vb.config/1` + `temporal_debounce` + `fire_smoke_v1`），可选 **reCamera Pro**（`vision-generic`，RV1126B NPU）或 **reCamera 2002**（`vision-edge`，SG2002 TPU）。

**重要提示**：本可部署方案不是认证消防报警或人身安全设备。两款摄像头目标的端到端实机验证尚在进行中。

## 步骤 1: 部署明火烟雾 AI 摄像头 {#deploy_ai_camera type=recamera_pro_app required=true config=devices/recamera_pro_fire_smoke.yaml}

选择与你摄像头型号一致的部署模式（**reCamera Pro** 走 HTTPS 应用中心，**reCamera 2002** 走 SSH `.deb` 安装）。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 表单字段与摄像头不匹配 | 请在下方切换与设备一致的模式（**reCamera Pro** 对应应用中心 HTTPS，**reCamera 2002** 对应 SSH）。 |
| 无法连接摄像头 IP | 确认摄像头已上电且处于同一局域网（reCamera 2002 USB 默认 `192.168.42.1`）。 |
| `min_hits` 参数校验失败 | 请确保满足 `1 <= min_hits <= window_size`（默认 `min_hits=5`、`window_size=8`）。 |

### 模式: reCamera Pro {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/recamera_pro_fire_smoke.yaml default=true}

通过 HTTPS 443 端口在 reCamera Pro 上配置并激活 `vision-generic`（`0.1.0`）的 `fire_smoke_v1` 协议模式。

### 前置条件

1. 在 reCamera Pro 应用中心安装 `vision-generic` 通用包（`https://sensecraft-statics.seeed.cc/solution-app/recamera_pro/packages/vision-generic-0.1.0-arm64.tar.gz`，SHA-256 `d6d402571872c6dd7102dbc69dad84d75ae09c7f7272e09b92c357c039779041`）。
2. 激活前为 `vision-generic` 挂载明火烟雾 RV1126B INT8 模型（`https://sensecraft-statics.seeed.cc/solution-app/recamera_pro/models/vision-generic/models/fire_smoke_yolo11n.rv1126b.int8.rknn`，SHA-256 `64b1b194143e4cf4a424b9702eafe913e905ef82383fc1672424c049a036b294`，类别 `["smoke", "fire"]`）——若仍为默认人体模型，`fire_smoke_v1` 将在启动时主动拒绝运行。
3. 准备好摄像头 IP 与 Web 控制台凭据（用户 `admin`，HTTPS 443 端口）。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 激活时报错模型类别或 SHA-256 不匹配 | 确认 `fire_smoke_yolo11n.rv1126b.int8.rknn`（SHA-256 `64b1b194143e4cf4a424b9702eafe913e905ef82383fc1672424c049a036b294`）已绑定到 `vision-generic` 且类别声明为 `["smoke", "fire"]`。 |
| 443 端口登录被拒 | 检查摄像头 IP 与 `admin` 控制台密码；浏览器打开时如提示自签名证书警告，确认继续访问即可。 |

### 模式: reCamera 2002 {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/recamera_2002_fire_smoke.yaml}

通过 SSH 安装 `vision-edge_0.1.0_riscv64.deb` 与 `fire_smoke_yolo11n_cv181x_int8.cvimodel`，写入 `/userdata/local/apps/vision-edge.config.json`（`vb.config/1`、`fire_smoke_v1`、`temporal_debounce`；如填写 MQTT 密码则单独写入 `0600` 凭据文件），并以 WebSocket 模式（`STREAM_MODE=ws`）启动 `K92vision-edge`。

### 前置条件

1. 通过 USB（默认 IP `192.168.42.1`）或局域网以太网/PoE 连接 reCamera 2002。
2. 准备好 SSH 用户 `recamera` 及设备密码。
3. 可选：后续如需开启鉴权 RTSP（`rtsp://<camera-ip>:8554/live0`），请在 `0600` 权限的 `/etc/vision-edge.secrets` 中写入 `VE_RTSP_USER` 与 `VE_RTSP_PASS`，并将 `/etc/vision-edge.conf` 的 `STREAM_MODE` 改为 `both`。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| `K92vision-edge` 启动失败 | 通过 SSH 查看 `/var/log/vision-edge.log`，确认 `/userdata/local/apps/vision-edge.config.json` 与模型 SHA-256（`5432481c4a6e7fb802899312b5a33e335725d873d684e91f1a9f24df95634a2b`）一致。 |
| 摄像头被其他应用占用 | `K92vision-edge` 会向冲突 VPSS 进程发送温和的 `SIGTERM`；如仍被占用，请先停止旧应用或重启摄像头。 |

## 步骤 2: 验证摄像头实时检测流 {#verify_ai_camera type=video_stream required=true verify=true}

查看摄像头画面叠加检测框；如已配置 MQTT 服务器，可订阅 `vision/fire-smoke/<device_id>/<stream_id>` 验证 `fire_smoke.alert/1` 告警载荷。

### 部署完成

- **reCamera Pro**：浏览器打开 `https://<camera-ip>/` 查看实时检测画面，确认 `vision-generic` 处于运行状态。
- **reCamera 2002**：通过 WebSocket 调试流 `ws://<camera-ip>:8001/`（`/results` 为 JSON 结果）或在摄像头本机访问 `http://127.0.0.1:8099/healthz` 校验状态。
- **MQTT（可选）**：订阅你配置的 MQTT 服务器上的 `vision/fire-smoke/#`，确认收到 `fire_smoke.alert/1` 载荷。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 未收到 MQTT 告警消息 | 确认步骤 1 已填写 `mqtt_host`，且摄像头所在网段可访问 `mqtt_port`（默认 `1883`）。 |
| 浏览器提示证书警告（reCamera Pro） | 摄像头 443 端口使用自签名 HTTPS 证书，确认继续访问即可打开控制台。 |
