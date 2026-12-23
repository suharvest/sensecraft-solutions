## 套餐: reCamera 2002 {#recamera_2002}

在 **reCamera 2002** 上直接安装原生 C++ PP-OCRv3 服务（`ppocr-reader`）及所选的中英文识别模型，随后验证实时文字识读与 MQTT 输出。

- **设备：** 通过 USB（`192.168.42.1`）或局域网 SSH 可达的 reCamera 2002。
- **摄像头独占：** 同一时间只能运行一个视觉管线；部署时会安装 `ppocr-reader_0.6.0_riscv64.deb` 并禁用 `/etc/init.d/` 下 `node-red` 与 `sscma-node` 自启动（若 `S*` 是指向对应 `K*` 的软链接则删除该软链接，否则将 `S*` 重命名为 `K*`）。后续如需恢复两项服务，可在控制台系统设置中切回，或在 `/etc/init.d/` 中重新建立对应 `S*` 软链接 / 将 `K*node-red*` 与 `K*sscma-node*` 改回 `S*`。

## 步骤 1: 部署 PP-OCRv3 文字识别 {#deploy_ppocr type=recamera_cpp required=true config=devices/recamera_ppocr.yaml}

在表单中选择识别语言（`chinese` 或 `english`）、可选图像增强模式（`none` / `adaptive` / `clahe` / `gray`）以及 MQTT 服务器地址。部署器会自动下发 `.deb` 包、对应 `.cvimodel` 模型与字典文件，在设置了非默认选项时将覆盖参数写入 `/etc/ppocr-reader.conf`（默认中文无覆盖项时移除该文件以沿用内置默认配置），并启动 `ppocr-reader`。

### 前置条件

1. 通过 USB（`192.168.42.1`）连接 reCamera 2002，或将其接入与本电脑同一局域网。
2. 默认 SSH 凭据：用户名 `recamera`，密码 `recamera`（早期固件为 `recamera.2`）。
3. 全新出厂设备请先访问 `http://192.168.42.1/#/security` 开启 SSH。

### 故障排查

| 现象 | 解决方法 |
|---|---|
| SSH 连接失败 | USB 连接使用 `192.168.42.1`；Wi-Fi 或以太网连接请查看路由器 DHCP 列表 |
| 密码被拒绝 | 尝试 `recamera` 或 `recamera.2` |
| 服务启动后立刻退出 | 其他摄像头应用仍占用视频管线；重启摄像头后重新执行本步骤 |
| 识别乱码或无输出 | 确认所选 `language` 与目标文字一致，检查对焦与照明，或切换 `enhance=clahe` |

---

## 步骤 2: 验证实时 OCR 与 MQTT 输出 {#verify_ocr type=web_dashboard required=true config=devices/verify_ocr_2002.yaml}

打开摄像头 Web 控制台，检查实时文字叠加画面与 MQTT 结构化消息输出。

### 部署完成

#### 快速验证

1. 打开 `http://<摄像头 IP>/`，使用摄像头凭据登录，进入当前运行的 **OCR 文字识别** 调试画面（或用播放器打开 `rtsp://<摄像头 IP>:8554/live0`）。
2. 将中英文印刷标签或数显仪表置于镜头前，确认文本框与识读字符串实时刷新。
3. 验证 MQTT 输出（端口填写步骤 1 配置的 `mqtt_port`，默认 `1883`）：
   - 若填写了外部局域网 MQTT 服务器：
     ```bash
     mosquitto_sub -h <mqtt_host> -p <mqtt_port> -t '#' -v
     ```
   - 若保持默认 `mqtt_host=localhost`，通过 SSH 在摄像头本机订阅（本部署不会改动本机 Mosquitto 以向 `0.0.0.0` 暴露匿名端口）：
     ```bash
     ssh recamera@<摄像头IP> "mosquitto_sub -h localhost -p <mqtt_port> -t '#' -v"
     ```
   确认收到包含识别文字的 JSON 负载。

#### 后续集成

- 将 `mqtt_host` 指向局域网 MQTT 服务器即可接入工厂 MES、Node-RED 流程或 Home Assistant MQTT 传感器。
- **MQTT 范围与安全边界：** reCamera 2002 部署表单仅支持配置 `mqtt_host` 与 `mqtt_port`（不含用户名/密码字段），且不会修改 `/etc/mosquitto/mosquitto.conf`。生产或共享局域网环境建议将 `mqtt_host` 指向隔离 VLAN 内的外部 broker，或经局域网 MQTT 桥接服务完成上游鉴权。
- 如遇覆膜反光或热敏字迹偏淡导致漏识，可重新运行步骤 1 并启用 `enhance=clahe` 或 `enhance=adaptive`。

### 故障排查

| 现象 | 解决方法 |
|---|---|
| 页面无法打开 | 部署完成后等待 30–60 秒让服务初始化，再刷新页面 |
| 收不到 MQTT 消息 | 确认摄像头与订阅端均可访问 `mqtt_host` 与所配置的 `mqtt_port`（默认 `1883`） |
| 暗光屏幕准确率低 | 补充柔和漫反射补光或开启 `clahe` 图像增强 |

---

## 套餐: reCamera Pro {#recamera_pro}

配置并激活 **reCamera Pro** 应用中心内置的 `ocr` 应用，并按需将识别结果通过 MQTT 转发至业务服务器。

- **设备：** 通过 USB（`192.168.42.1`）或局域网 HTTPS（443 端口）可达的 reCamera Pro。
- **前提条件：** 运行步骤 1 前，请确认已在设备自带的「应用中心」中安装 `ocr` 应用。

## 步骤 1: 激活 reCamera Pro OCR 应用 {#deploy_pro_ocr type=recamera_pro_app required=true config=devices/recamera_pro_ocr.yaml}

填写 reCamera Pro Web 控制台账号密码（默认用户 `admin`）与设备名称。仅需本地预览时留空 `mqtt_host`；如需转发至 MES 或 Home Assistant，填写 `mqtt_host`、`mqtt_port`（默认 `1883`）以及可选的 `mqtt_username` / `mqtt_password`。

### 前置条件

1. 通过 USB（`192.168.42.1`）或局域网连接 reCamera Pro。
2. 确认设备「应用中心」已安装 `ocr` 应用。
3. 使用 Web 控制台账号（默认 `admin`），而非 SSH 账号。

### 故障排查

| 现象 | 解决方法 |
|---|---|
| 登录被拒绝 | 请使用 Web 控制台密码（默认用户 `admin`），而非 SSH 密码 |
| 应用中心未找到该应用 | 先在设备 Web 面板进入「应用中心」安装 `ocr`，再重新运行本步骤 |
| 连接超时 | 检查摄像头 IP 地址以及 HTTPS `443` 端口可达性 |

---

## 步骤 2: 在实时预览中验证 OCR 效果 {#verify_pro_ocr type=web_dashboard required=true config=devices/verify_ocr_pro.yaml}

打开 reCamera Pro Web 控制面板，在实时预览页检查 OCR 识读效果。

### 部署完成

#### 快速验证

1. 打开 `http://<摄像头 IP>/`（若自动跳转至 `443` 端口并提示自签名证书警告，属本地设备正常现象，继续访问即可）。
2. 登录后在「应用中心」确认 `ocr` 处于运行状态，再打开左侧「实时预览」（Live Preview / Live View），将测试标签或仪表屏置于镜头前，确认文本框与识读结果正常更新。
3. 若在步骤 1 填写了 `mqtt_host`，可在 broker 上订阅 `<device_name>/#` 验证结构化 OCR 事件到达。

### 故障排查

| 现象 | 解决方法 |
|---|---|
| 浏览器提示证书不受信任 | 本地设备自签名证书属正常现象，选择继续访问即可 |
| 画面无识别框 | 检查「应用中心」中 `ocr` 是否处于运行状态，并使用光照充足的印刷标签复测 |
| 未收到 MQTT 事件 | 核对步骤 1 填写的 `mqtt_host`、`mqtt_port` 与 broker 认证凭据 |

---

## 套餐: IP 摄像头 + 边缘 AI 主机 {#ip_camera_box}

在 **reComputer J40 / J30**（`edge-ocr-trt`）或 **reComputer RK3588 / RK3576**（`edge-ocr-rknn`）上运行共享两阶段 PP-OCRv3 容器，拉取现有 RTSP 摄像头画面，在 `8080` 端口提供只读调试页并向 MQTT 发布通过契约校验的 JSON。

- **摄像头：** 任意一台对准产线标签、铭牌或仪表屏的 RTSP / IP 摄像头；部署前先用 VLC 验证 RTSP 地址可播。
- **共享后处理与契约：** 四款边缘主机共用同一套 DBNet 轮廓展开、透视裁剪、图像增强（`none` / `adaptive` / `clahe` / `gray`）、CTC 解码（`chinese` / `english`）与批量 v1.0.0 MQTT 契约校验；仅推理后端插件（TensorRT / RKNN）按平台切换。
- **随包 MQTT 服务器：** 仅监听 `127.0.0.1:1883` 供本机调试；接入远端 MES / SCADA 时，部署后修改 `config/config.json` 中的 `mqtt.host`、`mqtt.port` 与认证凭据，再执行 `docker compose up -d --force-recreate ocr` 重建容器以生效。

## 步骤 1: 部署 PP-OCRv3 边缘 AI 主机 {#deploy_ocr_box type=docker_deploy required=true config=devices/jetson_ocr.yaml}

选择目标边缘主机、填写 RTSP 地址、识别语言（`chinese` 或 `english`）与可选图像增强模式（`none` / `adaptive` / `clahe` / `gray`）。本步骤会校验模型摘要、暂存宿主原生推理绑定、生成 `config/config.json`，并启动 OCR 容器与本地 Mosquitto 服务。

### 前置条件

1. **Jetson（reComputer J40 / J30）：** 需 JetPack 6.x、NVIDIA 容器运行时、`/usr/src/tensorrt/bin/trtexec` 与 `/usr/lib/python3.10/dist-packages/tensorrt`。部署时会自动拉取固定 digest 镜像 `sensecraft-missionpack.seeed.cn/solution/edge-ocr-trt:0.1.0@sha256:4ec6109e19cedbe281059a58c006131848243a1b46247630b1bebaea53835c03` 并从 Seeed CDN（`sensecraft-statics.seeed.cc`）下载已校验的 PP-OCRv3 ONNX 文件在设备端构建 FP16 引擎（Orin NX 约 5–8 分钟）。离线设备须同时准备：（1）预加载容器镜像（或通过 `ocr_image` 指向内网镜像库）；（2）在 `models/` 预置已校验 ONNX 文件（或通过 `model_base_url` 指定内网镜像地址）。
2. **Rockchip NPU（reComputer RK3588 / RK3576）：** 需系统 `python3` 已装 Rockchip `rknpu2`（2.3.x）与 `rknn_toolkit_lite2`。部署时会自动拉取固定 digest 镜像 `sensecraft-missionpack.seeed.cn/solution/edge-ocr-rknn:0.1.0@sha256:f9bcadafdd32080cc6d20063d2dfc284483f882286001a65eae110c1aa670b71` 并从 Seeed CDN（`sensecraft-statics.seeed.cc`）下载对应板卡的已校验 `.rknn` 权重。离线设备须同时准备：（1）预加载容器镜像（或通过 `ocr_image` 指向内网镜像库）；（2）在 `models/` 预置已校验 `.rknn` 文件（或通过 `model_base_url` 指定内网镜像地址）。

### 故障排查

| 现象 | 解决方法 |
|---|---|
| 提示 `download failed` 或 `sha256 mismatch` | 确认设备可访问 `sensecraft-statics.seeed.cc`，或将已校验模型文件预置到 `models/` / 填写 `model_base_url` |
| 提示 `Failed to pull OCR image` | 确认设备可访问 `sensecraft-missionpack.seeed.cn`，或预加载镜像并指定 `ocr_image` |
| 提示 `librknnrt.so not found` 或 `rknnlite is not importable` | 在系统 `python3` 安装 Rockchip `rknpu2`（2.3.x）与 `rknn_toolkit_lite2` |
| 提示 `trtexec not found`（Jetson） | 先安装 JetPack 6 TensorRT 开发工具包后重新部署 |
| `8080` 或 `1883` 端口被占用 | 停止主机上冲突服务后重试本步骤 |

### 部署目标 {#jetson_j40_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_ocr.yaml default=true}

通过 SSH 远程部署到 reComputer J40（Jetson Orin NX，TensorRT FP16）。

### 部署目标 {#jetson_j40_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_ocr.yaml}

直接在本机 reComputer J40（Jetson Orin NX，TensorRT FP16）部署。

### 部署目标 {#jetson_j30_remote type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_ocr.yaml}

通过 SSH 远程部署到 reComputer J30（Jetson Orin Nano，TensorRT FP16）。

### 部署目标 {#jetson_j30_local type=local device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_ocr.yaml}

直接在本机 reComputer J30（Jetson Orin Nano，TensorRT FP16）部署。

### 部署目标 {#rk3588_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_ocr.yaml}

通过 SSH 远程部署到 reComputer RK3588（6 TOPS RKNN NPU，FP16）。

### 部署目标 {#rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_ocr.yaml}

直接在本机 reComputer RK3588（6 TOPS RKNN NPU，FP16）部署。

### 部署目标 {#rk3576_remote type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_ocr.yaml}

通过 SSH 远程部署到 reComputer RK3576（6 TOPS RKNN NPU，FP16）。

### 部署目标 {#rk3576_local type=local device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_ocr.yaml}

直接在本机 reComputer RK3576（6 TOPS RKNN NPU，FP16）部署。

---

## 步骤 2: 验证实时 OCR 与 MQTT 输出 {#verify_ocr_box type=web_dashboard required=true config=devices/verify_ocr_box.yaml}

打开边缘 AI 主机 `8080` 端口的只读调试页面，核对实时 OCR 叠加画面、后端健康计数与 MQTT JSON 输出。

### 部署完成

#### 快速验证

1. 打开 `http://<主机 IP>:8080/`，确认 MJPEG 画面在标签或仪表屏上正常绘制绿色文本框与识读文字。
2. 打开 `http://<主机 IP>:8080/healthz`，核对 `backend`（`tensorrt` 或 `rknn`）、`frames_processed` 持续增长且 `mqtt.rejected == 0`。
3. 在主机本机回环 broker 订阅批量 v1.0.0 OCR 消息：
   ```bash
   mosquitto_sub -h 127.0.0.1 -p 1883 -t '<device_name>/ocr/#' -v
   ```

### 故障排查

| 现象 | 解决方法 |
|---|---|
| 调试页面打不开 | 在主机执行 `docker ps` 并检查 `docker logs edge-ocr-app` |
| 预览黑屏或卡住 | 确认边缘主机到摄像头的 RTSP 地址可达 |
| 识别乱码或漏字 | 核对 `language` 与目标文字一致，并尝试开启 `enhance=clahe` 或 `enhance=adaptive` |
