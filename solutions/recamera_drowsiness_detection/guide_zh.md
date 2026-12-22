## 套餐: reCamera 2002 {#recamera_2002}

在 **reCamera 2002** 上直接安装原生 C++ FaceMesh 困倦检测服务（`facemesh-reader`）与人脸/关键点 `.cvimodel` 模型，随后验证闭眼与哈欠预警。

- **设备：** 通过 USB（`192.168.42.1`）或局域网 SSH 可达的 reCamera 2002。
- **重要提示：** 仅作辅助疲劳提醒，非车规 DMS 或生命安全认证设备。

## 步骤 1: 部署困倦检测服务 {#deploy_drowsiness type=recamera_cpp required=true config=devices/recamera_drowsiness.yaml}

在表单中选择 EAR（闭眼）与 MAR（哈欠）灵敏度阈值以及 MQTT 服务器地址。部署器会安装 `facemesh-reader_0.4.0_riscv64.deb`，下发人脸检测与 468 点关键点模型至 `/userdata/local/models`，写入 `/etc/facemesh-reader.conf` 并启动服务。

### 前置条件

1. 通过 USB（`192.168.42.1`）连接 reCamera 2002，或将其接入同一局域网。
2. 默认 SSH 凭据：用户名 `recamera`，密码 `recamera`（早期固件为 `recamera.2`）。
3. 全新出厂设备请先访问 `http://192.168.42.1/#/security` 开启 SSH。

### 故障排查

| 现象 | 解决方法 |
|---|---|
| SSH 连接失败 | USB 连接使用 `192.168.42.1`；Wi-Fi 或以太网连接请查看路由器 DHCP 列表 |
| 密码被拒绝 | 尝试 `recamera` 或 `recamera.2` |
| 服务启动后立刻退出 | 其他摄像头应用仍占用视频管线；重启摄像头后重新运行本步骤 |
| 误报偏多 | 将 EAR 阈值调低至 `0.18` 后重部署，并调整摄像头高度避免俯拍角度过大 |

---

## 步骤 2: 验证困倦告警与 MQTT 输出 {#verify_drowsiness type=web_dashboard required=true config=devices/verify_drowsiness.yaml}

打开摄像头 Web 控制台，检查 468 点 FaceMesh 实时跟踪并实测闭眼/哈欠触发。

### 部署完成

#### 快速验证

1. 打开 `http://<摄像头 IP>/`，使用摄像头凭据登录，进入 **困倦检测** 调试视图（或播放 `rtsp://<摄像头 IP>:8554/live0`）。
2. 在镜头前 0.5–1.5 米处闭眼保持 2–3 秒，确认 EAR 数值跌破阈值并触发困倦状态。
3. 模拟打哈欠动作，确认 MAR 数值越过设定阈值。
4. 验证 MQTT 事件输出（端口填写步骤 1 配置的 `mqtt_port`，默认 `1883`）：
   - 若填写了外部局域网 MQTT 服务器：
     ```bash
     mosquitto_sub -h <mqtt_host> -p <mqtt_port> -t '#' -v
     ```
   - 若保持默认 `mqtt_host=localhost`，通过 SSH 在摄像头本机订阅（本部署不会改动本机 Mosquitto 以向 `0.0.0.0` 暴露匿名端口）：
     ```bash
     ssh recamera@<摄像头IP> "mosquitto_sub -h localhost -p <mqtt_port> -t '#' -v"
     ```
   确认收到实时 JSON 警觉状态消息。

#### 后续集成

- 将 `mqtt_host` 指向局域网 MQTT 服务器即可接入本地蜂鸣器继电器、车队终端或 Home Assistant 自动化触发声光提醒。
- **MQTT 范围与安全边界：** SG2002 部署表单仅支持配置 `mqtt_host` 与 `mqtt_port`（不含用户名/密码字段），且不会修改 `/etc/mosquitto/mosquitto.conf`。生产或共享局域网环境建议将 `mqtt_host` 指向隔离 VLAN 内的外部 broker，或经局域网 MQTT 桥接服务完成上游鉴权。
- 正式启用声音告警前，请在实际驾驶舱或值班室光照条件下完成一轮阈值校准测试。

### 故障排查

| 现象 | 解决方法 |
|---|---|
| 页面无法打开 | 安装完成后等待 30–60 秒让服务启动，再刷新页面 |
| 无法跟踪人脸 | 改善正面照明、摘下深色墨镜，并保持人脸距离镜头 0.5–1.5 米 |
| 收不到 MQTT 消息 | 确认 `mqtt_host` 与所配置的 `mqtt_port`（默认 `1883`）在摄像头和订阅端均网络可达 |
