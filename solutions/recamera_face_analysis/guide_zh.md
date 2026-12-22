## 套餐: reCamera 2002 {#recamera_2002}

在 **reCamera 2002** 上直接安装原生 C++ 人脸分析服务（`face-analysis`）与三套 CV181x `.cvimodel` 模型，并默认开启视频流端侧隐私打码。

- **设备：** 通过 USB（`192.168.42.1`）或局域网 SSH 可达的 reCamera 2002。
- **隐私默认值：** `enable_blur` 默认为 `true`（`BLUR_ENABLED=1`），确保 RTSP 视频流中检测到的人脸自动打码。

## 步骤 1: 部署人脸分析与隐私打码服务 {#deploy_face_analysis type=recamera_cpp required=true config=devices/recamera_face_analysis.yaml}

选择是否开启视频流隐私打码（推荐保持 `true`）并填写 MQTT 服务器地址。部署器会安装 `face-analysis_0.5.3_riscv64.deb`，下发三套模型至 `/userdata/local/models`，写入 `/etc/face-analysis.conf` 并启动服务。

### 前置条件

1. 通过 USB（`192.168.42.1`）连接 reCamera 2002，或将其接入同一局域网。
2. 默认 SSH 凭据：用户名 `recamera`，密码 `recamera`（早期固件为 `recamera.2`）。
3. 全新出厂设备请先访问 `http://192.168.42.1/#/security` 开启 SSH。

### 故障排查

| 现象 | 解决方法 |
|---|---|
| SSH 连接失败 | USB 连接使用 `192.168.42.1`；Wi-Fi 或以太网连接请查看路由器 DHCP 列表 |
| 密码被拒绝 | 尝试 `recamera` 或 `recamera.2` |
| 服务启动后立刻退出 | 其他摄像头应用仍占用视频管线；重启摄像头后重新执行本步骤 |
| RTSP 画面未打码 | 确认步骤 1 中 `enable_blur=true` 并检查 `/etc/face-analysis.conf` 中 `BLUR_ENABLED=1` |

---

## 步骤 2: 验证隐私打码与 MQTT 输出 {#verify_face_analysis type=web_dashboard required=true config=devices/verify_face_analysis.yaml}

打开摄像头 Web 控制台，检查视频流实时打码效果与匿名人群属性 MQTT 消息输出。

### 部署完成

#### 快速验证

1. 打开 `http://<摄像头 IP>/`，使用摄像头凭据登录，进入 **人脸分析** 调试视图（或播放 `rtsp://<摄像头 IP>:8554/live0`）。
2. 站在镜头前 1–2 米处，确认人脸区域已自动打码（当 `enable_blur=true` 时），同时年龄段、性别与表情标签实时刷新。
3. 验证 MQTT 输出（端口填写步骤 1 配置的 `mqtt_port`，默认 `1883`）：
   - 若填写了外部局域网 MQTT 服务器：
     ```bash
     mosquitto_sub -h <mqtt_host> -p <mqtt_port> -t '#' -v
     ```
   - 若保持默认 `mqtt_host=localhost`，通过 SSH 在摄像头本机订阅（本部署不会改动本机 Mosquitto 以向 `0.0.0.0` 暴露匿名端口）：
     ```bash
     ssh recamera@<摄像头IP> "mosquitto_sub -h localhost -p <mqtt_port> -t '#' -v"
     ```
   确认所配置的端口收到匿名属性 JSON 消息。

#### 后续集成

- 将 `mqtt_host` 指向局域网 MQTT 服务器即可接入数字标牌播控系统、门店客群统计看板或 Home Assistant。
- **MQTT 范围与安全边界：** SG2002 部署表单仅支持配置 `mqtt_host` 与 `mqtt_port`（不含用户名/密码字段），且不会修改 `/etc/mosquitto/mosquitto.conf`。生产或共享局域网环境建议将 `mqtt_host` 指向隔离 VLAN 内的外部 broker，或经局域网 MQTT 桥接服务完成上游鉴权。
- 在公共场所预览或接入 NVR 时，请保持 `enable_blur=true` 开启状态。

### 故障排查

| 现象 | 解决方法 |
|---|---|
| 页面无法打开 | 部署完成后等待 30–60 秒让三套模型完成加载，再刷新页面 |
| 检测不到人脸 | 站在距离镜头 1–3 米正前方，保持正面光线充足 |
| 收不到 MQTT 消息 | 确认 `mqtt_host` 与所配置的 `mqtt_port`（默认 `1883`）在摄像头与订阅端之间网络可达 |
