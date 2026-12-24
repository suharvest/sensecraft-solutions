## 套餐: AI 摄像头 {#ai_camera}

在一体化 AI 摄像头端侧直接运行两阶段 OCR 识别——可选 **reCamera Pro**（应用中心 `ppocr-reader` 应用，支持可选认证 MQTT 转发）或 **reCamera 2002**（原生 C++ PP-OCRv3，支持中英文模型与图像增强）。

- **设备：** reCamera Pro（USB `192.168.42.1` 或局域网 HTTPS `443` 端口）或 reCamera 2002（USB `192.168.42.1` 或局域网 SSH）。
- **摄像头独占（reCamera 2002）：** 部署运行时会停用内置的 Node-RED 与 SSCMA 服务，后续可随时在摄像头控制台的系统设置中恢复。

## 步骤 1: 部署 OCR 应用 {#deploy_ocr_camera type=recamera_pro_app required=true config=devices/recamera_pro_ocr.yaml}

在下方选择与实际硬件对应的模式，激活 **reCamera Pro** 应用中心 OCR 应用，或通过 SSH 在 **reCamera 2002** 安装原生 C++ PP-OCRv3 服务。

### 故障排查

| 现象 | 解决方法 |
|---|---|
| 显示的部署表单与硬件不符 | 在下方选择与摄像头一致的模式（**reCamera Pro** 走 HTTPS 应用中心，**reCamera 2002** 走 SSH） |
| 无法访问摄像头 IP | 确认设备已上电并与本电脑在同一局域网（USB 直连默认 `192.168.42.1`） |

### 模式: reCamera Pro {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/recamera_pro_ocr.yaml default=true}

配置并激活 **reCamera Pro** 应用中心里的 `ppocr-reader` 应用。填写 Web 控制台账号密码（默认用户 `admin`）与设备名称；仅需本地预览时留空 `mqtt_host`，如需转发至 MES 或 Home Assistant，填写 `mqtt_host`、`mqtt_port`（默认 `1883`）及可选的 `mqtt_username` / `mqtt_password`。

### 前置条件

1. 通过 USB（`192.168.42.1`）或局域网（HTTPS `443` 端口）连接 reCamera Pro。
2. 确认设备「应用中心」已安装 `ppocr-reader` 应用。
3. 使用 Web 控制台账号（默认 `admin`），而非 SSH 账号。

### 故障排查

| 现象 | 解决方法 |
|---|---|
| 登录被拒绝 | 请使用 Web 控制台密码（默认用户 `admin`），而非 SSH 密码 |
| 应用中心未找到该应用 | 先在设备 Web 面板进入「应用中心」安装 `ppocr-reader`，再重新运行本步骤 |
| 连接超时 | 检查摄像头 IP 地址以及 HTTPS `443` 端口可达性 |

### 模式: reCamera 2002 {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/recamera_ppocr.yaml}

通过 SSH 在 **reCamera 2002** 上安装 `ppocr-reader_0.6.1_riscv64.deb` 及所选的中英文 `.cvimodel` 模型与字典。按需选择识别语言 `language`（`chinese` 或 `english`）、图像增强 `enhance`（`none` / `adaptive` / `clahe` / `gray`）与 MQTT 服务器地址；非默认选项会自动写入 `/etc/ppocr-reader.conf`。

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
| 恢复内置 Node-RED / SSCMA 服务 | 在控制台系统设置中切回，或在 `/etc/init.d/` 中重建对应 `S*` 软链接 / 将 `K*node-red*` 与 `K*sscma-node*` 改回 `S*` |

---

## 步骤 2: 验证实时 OCR 与 MQTT 输出 {#verify_ocr_camera type=web_dashboard required=true config=devices/verify_ocr_camera_pro.yaml}

按对应硬件打开摄像头 Web 控制台（**reCamera Pro** 使用 HTTPS `443` 端口，**reCamera 2002** 使用 HTTP `80` 端口），检查实时文字叠加画面与 MQTT 结构化消息输出。

### 故障排查

| 现象 | 解决方法 |
|---|---|
| 页面无法打开 | 部署完成后等待 30–60 秒让服务初始化，再刷新页面 |
| 浏览器提示证书不受信任（reCamera Pro） | 本地设备自签名证书属正常现象，选择继续访问即可 |
| 画面无识别框 | reCamera Pro 确认「应用中心」中 `ppocr-reader` 处于运行状态；reCamera 2002 核对 `language` 并在柔和补光下复测 |
| 收不到 MQTT 消息 | 确认 `mqtt_host`、`mqtt_port`（默认 `1883`）与 broker 认证凭据（reCamera Pro）均正确可达 |

### 模式: reCamera Pro {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/verify_ocr_camera_pro.yaml default=true}

直接打开 `https://<摄像头 IP>/`（HTTPS `443` 端口；本地自签名证书提示属正常现象，继续访问即可），登录后在「应用中心」确认 `ppocr-reader` 处于运行状态，再打开左侧「实时预览」（Live Preview / Live View），将测试标签或仪表屏置于镜头前，确认文本框与识读结果实时更新。

### 部署完成

- 若在步骤 1 填写了 `mqtt_host`，可在 broker 上订阅 `<device_name>/#` 验证结构化 OCR 事件到达。
- 可将 MQTT JSON 流接入工厂 MES、Node-RED 流程或 Home Assistant MQTT 传感器。

### 模式: reCamera 2002 {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/verify_ocr_camera.yaml}

打开 `http://<摄像头 IP>/`，使用摄像头凭据登录，进入当前运行的 **OCR 文字识别** 调试画面（或用播放器打开 `rtsp://<摄像头 IP>:8554/live0`）。将中英文印刷标签或数显仪表置于镜头前，确认文本框与识读字符串实时刷新。

### 部署完成

- 验证 MQTT 输出（端口填写步骤 1 配置的 `mqtt_port`，默认 `1883`）：
  - 外部局域网 MQTT 服务器：
    ```bash
    mosquitto_sub -h <mqtt_host> -p <mqtt_port> -t '#' -v
    ```
  - 默认 `mqtt_host=localhost`（通过 SSH 在摄像头本机订阅；本部署不会向 `0.0.0.0` 暴露匿名端口）：
    ```bash
    ssh recamera@<摄像头IP> "mosquitto_sub -h localhost -p <mqtt_port> -t '#' -v"
    ```
- **reCamera 2002 MQTT 范围与安全边界：** 部署表单仅支持配置 `mqtt_host` 与 `mqtt_port`（不含用户名/密码字段），且不会修改 `/etc/mosquitto/mosquitto.conf`。生产或共享局域网环境建议将 `mqtt_host` 指向隔离 VLAN 内的外部 broker，或经局域网 MQTT 桥接服务完成上游鉴权。
- 如遇覆膜反光或热敏字迹偏淡导致漏识，在 reCamera 2002 上重新运行步骤 1 并启用 `enhance=clahe` 或 `enhance=adaptive`。

---

## 套餐: IP 摄像头 + 边缘 AI 主机 {#ip_camera_box}

在 **reComputer J40 / J30**（`edge-ocr-trt`，**PP-OCRv5-server**）或 **reComputer RK3588 / RK3576**（`edge-ocr-rknn`，**PP-OCRv4-mobile**）上运行共享两阶段边缘 OCR 容器，拉取现有 RTSP 摄像头画面，在 `8080` 端口提供只读调试页并向 MQTT 发布通过契约校验的 JSON。

- **摄像头：** 任意一台对准产线标签、铭牌或仪表屏的 RTSP / IP 摄像头；部署前先用 VLC 验证 RTSP 地址可播。
- **共享后处理与契约：** 四款边缘主机共用同一套 DBNet 轮廓展开、透视裁剪、图像增强（`none` / `adaptive` / `clahe` / `gray`）、CTC 解码与批量 v1.0.0 MQTT 契约校验；推理后端、模型代际与字典按平台适配（Rockchip 运行 PP-OCRv4-mobile RKNN 并可选 `chinese` / `english`；Jetson 运行 PP-OCRv5-server TensorRT 并采用统一多语种 `ppocrv5_dict.txt`）。
- **随包 MQTT 与 Compose 项目：** 仅监听 `127.0.0.1:1883` 供本机调试；`.env` 已持久化 `COMPOSE_PROJECT_NAME`，在部署目录执行 `docker compose` 命令即可直接作用于当前部署栈。接入远端 MES / SCADA 时，部署后修改 `config/config.json` 中的 `mqtt.host`、`mqtt.port` 与认证凭据，再执行 `docker compose up -d --force-recreate ocr` 重建容器以生效。

## 步骤 1: 部署边缘 OCR AI 主机 {#deploy_ocr_box type=docker_deploy required=true config=devices/jetson_ocr.yaml}

选择目标边缘主机、填写 RTSP 地址、可选图像增强模式（`none` / `adaptive` / `clahe` / `gray`），并在 Rockchip 主机按需选择识别语言（`chinese` 或 `english`；Jetson 默认采用多语种统一 PP-OCRv5-server）。本步骤会校验模型摘要、暂存宿主原生推理绑定、生成 `config/config.json`，并启动 OCR 容器与本地 Mosquitto 服务。

### 前置条件

- **Jetson（reComputer J40 / J30）：**
  - 已装 JetPack 6.x、Docker、NVIDIA 容器运行时与 TensorRT 工具包。
  - 设备可联网拉取 OCR 镜像与 PP-OCRv5-server ONNX 模型（离线环境请预先准备镜像与模型文件，详见下方故障排查）。
  - 首次启动会在设备端编译 FP16 TensorRT 引擎（Orin NX 约 7–10 分钟），后续重启直接复用。
- **Rockchip NPU（reComputer RK3588 / RK3576）：**
  - 已装 Docker，且系统 Python 3 已就绪 Rockchip `rknpu2`（2.3.x）与 `rknn_toolkit_lite2`。
  - 设备可联网拉取 OCR 镜像与 PP-OCRv4-mobile `.rknn` 模型（离线环境请预先准备镜像与模型文件，详见下方故障排查）。

### 故障排查

| 现象 | 解决方法 |
|---|---|
| 提示 `download failed` 或 `sha256 mismatch` | 确认设备可访问 `sensecraft-statics.seeed.cc`，或将已校验模型文件预置到 `models/` / 填写 `model_base_url` |
| 提示 `Failed to pull OCR image` | 确认设备可访问 `sensecraft-missionpack.seeed.cn`，或预加载镜像并指定 `ocr_image` |
| 提示 `librknnrt.so not found` 或 `rknnlite is not importable` | 在系统 `python3` 安装 Rockchip `rknpu2`（2.3.x）与 `rknn_toolkit_lite2` |
| 提示 `trtexec not found`（Jetson） | 先安装 JetPack 6 TensorRT 开发工具包（`/usr/src/tensorrt/bin/trtexec`）后重新部署 |
| `8080` 或 `1883` 端口被占用 | 停止主机上冲突服务后重试本步骤 |

> **离线 / 内网部署说明：** 离线设备须预先加载 `eclipse-mosquitto:2` 以及固定 digest 的 OCR 容器镜像（或通过 `ocr_image` 指定内网镜像库），并将已校验的 ONNX（Jetson）或 `.rknn`（Rockchip）模型预置到 `models/`（或通过 `model_base_url` 指定内网镜像地址）。具体锁定的镜像 digest 与模型校验值见 `devices/*.yaml` 与 `assets/*/docker-compose.yml`。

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

1. 打开 `http://<主机 IP>:8080/`，确认 MJPEG 画面在标签或仪表屏上正常绘制绿色文本框与识读文字。在 Jetson（`reComputer J40 / J30`）首次编译 TensorRT 引擎后，请结合现场实际印刷标签或仪表屏核对 `http://<主机 IP>:8080/events` 中的文字召回率。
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
| 识别乱码或漏字 | 核对 `language` 与目标文字一致（Rockchip），检查对焦与照明，尝试 `enhance=clahe` 或 `enhance=adaptive`；Jetson 端可按需微调 `config/config.json` 中的 `det_threshold` / `box_threshold` 后重建容器 |
