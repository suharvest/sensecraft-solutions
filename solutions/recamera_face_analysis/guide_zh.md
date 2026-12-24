## 套餐: AI 摄像头 {#ai_camera}

在一体化 AI 摄像头端侧直接运行隐私打码与人群属性分析——可选 **reCamera Pro**（应用中心 `face-analysis` 0.3.0，YuNet-640 + FairFace-R34 FP16）或 **reCamera 2002**（原生 C++ `face-analysis`，支持 RTSP 隐私打码）。

- **设备：** reCamera Pro（USB `192.168.42.1` 或局域网 HTTPS `443` 端口）或 reCamera 2002（USB `192.168.42.1` 或局域网 SSH）。
- **隐私默认值：** `enable_blur` 默认为 `true`，确保实时画面中检测到的人脸自动打码。

## 步骤 1: 部署人脸分析应用 {#deploy_face_analysis type=recamera_pro_app required=true config=devices/recamera_pro_face_analysis.yaml}

在下方选择与实际硬件对应的模式，激活 **reCamera Pro** 应用中心 `face-analysis` 应用，或通过 SSH 在 **reCamera 2002** 安装原生 C++ 人脸分析服务。

### 故障排查

| 现象 | 解决方法 |
|---|---|
| 显示的部署表单与硬件不符 | 在下方选择与摄像头一致的模式（**reCamera Pro** 走 HTTPS 应用中心，**reCamera 2002** 走 SSH） |
| 无法访问摄像头 IP | 确认设备已上电并与本电脑在同一局域网（USB 直连默认 `192.168.42.1`） |

### 模式: reCamera Pro {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/recamera_pro_face_analysis.yaml default=true}

配置并激活 **reCamera Pro** 应用中心已安装的 `face-analysis`（`0.3.0`）应用（RV1126B NPU 运行 YuNet-640 + FairFace-R34 FP16）。推荐保持 `enable_blur=true` 默认开启人脸打码；仅需本地预览时留空 `mqtt_host`，如需转发匿名人群属性事件至外部 MQTT 服务器，填写 `mqtt_host`、`mqtt_port`（默认 `1883`）及可选 `mqtt_username` / `mqtt_password`（多台摄像头接入同一 broker 时须为每台设备填写唯一的 `device_name`，以避免 MQTT 客户端 ID 冲突）。

### 前置条件

1. 通过 USB（`192.168.42.1`）或局域网（HTTPS `443` 端口）连接 reCamera Pro。
2. 确认设备「应用中心」已安装 `face-analysis`（`0.3.0`；应用包地址与校验值见 `devices/recamera_pro_face_analysis.yaml`）。
3. 使用 Web 控制台账号（默认 `admin`），而非 SSH 账号。

### 故障排查

| 现象 | 解决方法 |
|---|---|
| 登录被拒绝 | 请使用 Web 控制台密码（默认用户 `admin`），而非 SSH 密码 |
| 应用中心未找到该应用 | 先在设备 Web 面板进入「应用中心」安装 `face-analysis`（`0.3.0`），再重新运行本步骤 |
| 连接超时 | 检查摄像头 IP 地址以及 HTTPS `443` 端口可达性 |

### 模式: reCamera 2002 {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/recamera_face_analysis.yaml}

通过 SSH 在 **reCamera 2002** 上安装 `face-analysis_0.6.4_riscv64.deb` 与三套 CV181x `.cvimodel` 模型。选择是否开启视频流隐私打码（推荐保持 `true`）并填写 MQTT 服务器地址，MQTT 配置会写入 `/etc/face-analysis.conf`。隐私打码以这次的选择为准，会覆盖摄像头控制台里的设置，并对这台摄像头上所有支持打码的应用生效。

### 前置条件

1. 通过 USB（`192.168.42.1`）连接 reCamera 2002，或将其接入同一局域网。
2. 默认 SSH 凭据：用户名 `recamera`，密码 `recamera`（早期固件为 `recamera.2`）。
3. 全新出厂设备请先访问 `http://192.168.42.1/#/security` 开启 SSH。

### 故障排查

| 现象 | 解决方法 |
|---|---|
| SSH 连接失败 | USB 连接使用 `192.168.42.1`；Wi-Fi 或以太网连接请查看路由器 DHCP 列表 |
| 密码被拒绝 | 尝试 `recamera` 或 `recamera.2` |
| 提示 `Could not save the Privacy Blur setting` | 清理摄像头 `/userdata` 分区的空间，再重新执行本步骤。设置没有保存成功时，应用不会启动 |
| 服务启动后立刻退出 | 其他摄像头应用仍占用视频管线；重启摄像头后重新执行本步骤 |
| RTSP 画面未打码 | 在摄像头控制台打开「隐私打码」，或用 `enable_blur=true` 重新执行步骤 1；此时 `/userdata/local/blur.conf` 里有 `BLUR_ENABLED=1` |

---

## 步骤 2: 验证隐私打码与 MQTT 输出 {#verify_face_analysis type=web_dashboard required=true config=devices/verify_face_analysis_pro.yaml}

按对应硬件打开摄像头 Web 控制台（**reCamera Pro** 使用 HTTPS `443` 端口，**reCamera 2002** 使用 HTTP `80` 端口），检查视频流实时打码效果与匿名人群属性 MQTT 消息输出。

### 故障排查

| 现象 | 解决方法 |
|---|---|
| 页面无法打开 | 部署完成后等待 30–60 秒让模型完成加载，再刷新页面 |
| 浏览器提示证书不受信任（reCamera Pro） | 本地设备自签名证书属正常现象，选择继续访问即可 |
| 检测不到人脸 | 站在距离镜头 1–3 米正前方，保持正面光线充足 |
| 收不到 MQTT 消息 | 确认 `mqtt_host`、`mqtt_port`（默认 `1883`）、唯一 `device_name` 与 broker 认证凭据（reCamera Pro）均正确可达 |

### 模式: reCamera Pro {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/verify_face_analysis_pro.yaml default=true}

直接打开 `https://<摄像头 IP>/`（HTTPS `443` 端口；本地自签名证书提示属正常现象，继续访问即可），登录后在「应用中心」确认 `face-analysis` 处于运行状态，再打开「实时预览」（Live Preview / Live View），确认人脸自动打码（开启 `enable_blur=true` 时）且人群属性实时刷新。

### 部署完成

- 若在步骤 1 填写了 `mqtt_host`，可在 broker 上订阅 `<device_name>/#` 验证匿名属性事件到达（多台 Pro 接入同一 broker 时确保每台 `device_name` 唯一）。
- 在公共场所预览或接入 NVR 时，请保持 `enable_blur=true` 开启状态。

### 模式: reCamera 2002 {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/verify_face_analysis.yaml}

打开 `http://<摄像头 IP>/`，使用摄像头凭据登录，进入 **人脸分析** 调试视图（或播放 `rtsp://<摄像头 IP>:8554/live0`）。站在镜头前 1–2 米处，确认人脸区域已自动打码（当 `enable_blur=true` 时），同时年龄段、性别与表情标签实时刷新。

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

---

## 套餐: IP 摄像头 + 边缘 AI 主机 {#ip_camera_box}

在 **reComputer J40 / J30**（`edge-face-trt`）或 **reComputer RK3588 / RK3576**（`edge-face-rknn`）上运行共享边缘人脸分析容器（`--mode attributes`，YuNet-640 + FairFace-R34 + 默认高斯隐私打码），拉取现有 RTSP 摄像头画面，默认在回环地址 `127.0.0.1:8080` 提供只读调试页并向 MQTT 发布通过契约校验的匿名 JSON。

- **摄像头：** 任意一台平视对准观看区或门店入口的 RTSP / IP 摄像头；部署前先用 VLC 验证 RTSP 地址可播。
- **共享后处理与契约：** 四款边缘主机共用同一套 YuNet 解码、FairFace ROI 裁剪（`crop_pad=-0.05`、`min_face_px=48`）、高斯人脸打码与 MQTT 契约校验；仅推理后端（TensorRT / RKNN）按平台切换。
- **随包 MQTT 与 Compose 项目：** Mosquitto 默认仅监听 `127.0.0.1:1883`，只读调试页默认仅绑定 `127.0.0.1:8080`；`.env` 已持久化 `COMPOSE_PROJECT_NAME`，在部署目录执行 `docker compose` 命令即可直接作用于当前部署栈。接入远端 BI / CMS 时，部署后修改 `config/config.json` 中的 `mqtt.host`、`mqtt.port` 与认证凭据，再执行 `docker compose up -d --force-recreate face-analysis` 重建容器以生效。

## 步骤 1: 部署边缘人脸分析 AI 主机 {#deploy_face_box type=docker_deploy required=true config=devices/jetson_face_analysis.yaml}

选择目标边缘主机、填写 RTSP 地址、采样帧率与隐私打码开关（推荐 `true`）。本步骤会校验模型摘要、暂存宿主原生推理绑定、生成 `config/config.json`，并启动人脸分析容器与本地 Mosquitto 服务。

### 前置条件

- **Jetson（reComputer J40 / J30）：**
  - 已装 JetPack 6.x、Docker、NVIDIA 容器运行时与 TensorRT 工具包。
  - 设备可联网拉取人脸分析镜像与 ONNX 模型（离线环境请预先准备镜像与模型文件，详见下方故障排查）。
  - 首次启动会在设备端编译 FP16 TensorRT 引擎（Orin Nano 约 2–3 分钟），后续重启直接复用。
- **Rockchip NPU（reComputer RK3588 / RK3576）：**
  - 已装 Docker，且系统 Python 3 已就绪 Rockchip `rknpu2`（2.3.x）与 `rknn_toolkit_lite2`。
  - 设备可联网拉取人脸分析镜像与 `.rknn` 模型（离线环境请预先准备镜像与模型文件，详见下方故障排查）。

### 故障排查

| 现象 | 解决方法 |
|---|---|
| 提示 `download failed` 或 `sha256 mismatch` | 确认设备可访问 `sensecraft-statics.seeed.cc`，或将已校验模型文件预置到 `models/` / 填写 `model_base_url` |
| 提示 `Failed to pull face runtime image` | 确认设备可访问 `sensecraft-missionpack.seeed.cn`，或预加载镜像并指定 `face_image` |
| 提示 `librknnrt.so not found` 或 `rknnlite is not importable` | 在系统 `python3` 安装 Rockchip `rknpu2`（2.3.x）与 `rknn_toolkit_lite2` |
| 提示 `trtexec not found`（Jetson） | 先安装 JetPack 6 TensorRT 开发工具包（`/usr/src/tensorrt/bin/trtexec`）后重新部署 |
| `8080` 或 `1883` 端口被占用 | 停止主机上冲突服务后重试本步骤 |

> **离线 / 内网部署说明：** 离线设备须预先加载 `eclipse-mosquitto:2` 以及固定 digest 的人脸分析容器镜像（或通过 `face_image` 指定内网镜像库），并将已校验的 ONNX（Jetson）或 `.rknn`（Rockchip）模型预置到 `models/`（或通过 `model_base_url` 指定内网镜像地址）。具体锁定的镜像 digest 与模型校验值见 `devices/*.yaml` 与 `assets/*/docker-compose.yml`。

### 部署目标 {#jetson_j40_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_face_analysis.yaml default=true}

通过 SSH 远程部署到 reComputer J40（Jetson Orin NX，TensorRT FP16）。

### 部署目标 {#jetson_j40_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_face_analysis.yaml}

直接在本机 reComputer J40（Jetson Orin NX，TensorRT FP16）部署。

### 部署目标 {#jetson_j30_remote type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_face_analysis.yaml}

通过 SSH 远程部署到 reComputer J30（Jetson Orin Nano，TensorRT FP16）。

### 部署目标 {#jetson_j30_local type=local device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_face_analysis.yaml}

直接在本机 reComputer J30（Jetson Orin Nano，TensorRT FP16）部署。

### 部署目标 {#rk3588_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_face_analysis.yaml}

通过 SSH 远程部署到 reComputer RK3588（6 TOPS RKNN NPU，FP16）。

### 部署目标 {#rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_face_analysis.yaml}

直接在本机 reComputer RK3588（6 TOPS RKNN NPU，FP16）部署。

### 部署目标 {#rk3576_remote type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_face_analysis.yaml}

通过 SSH 远程部署到 reComputer RK3576（6 TOPS RKNN NPU，FP16）。

### 部署目标 {#rk3576_local type=local device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_face_analysis.yaml}

直接在本机 reComputer RK3576（6 TOPS RKNN NPU，FP16）部署。

---

## 步骤 2: 验证隐私打码与 MQTT 输出 {#verify_face_box type=web_dashboard required=true config=devices/verify_face_box.yaml}

打开边缘 AI 主机回环地址 `127.0.0.1:8080` 的只读调试页面（主机本机直接访问，或远程通过 SSH 端口转发访问），核对实时打码画面、后端健康计数与 MQTT JSON 输出。

### 部署完成

#### 快速验证

1. 在边缘 AI 主机本机直接打开 `http://127.0.0.1:8080/`；如从远程电脑访问，先建立 SSH 端口转发，再在本机浏览器打开 `http://127.0.0.1:8080/`：
   ```bash
   ssh -L 8080:127.0.0.1:8080 <用户名>@<主机 IP>
   ```
   确认 MJPEG 画面对检测到的人脸正常打码（当 `enable_blur=true` 时）并显示匿名人群属性标签。（仅在隔离摄像头 VLAN 内如需局域网直连，可在 `.env` 设置 `HTTP_BIND_HOST=<主机 VLAN IP>` 后在部署目录执行 `docker compose up -d --force-recreate face-analysis`。）
2. 打开 `http://127.0.0.1:8080/healthz`，核对 `backend`（`tensorrt` 或 `rknn`）、`mode == "attributes"`、`frames_processed` 持续增长且 `mqtt.rejected == 0`。
3. 在主机本机回环 broker 订阅匿名人群属性消息：
   ```bash
   mosquitto_sub -h 127.0.0.1 -p 1883 -t '<device_name>/attributes/#' -v
   ```

### 故障排查

| 现象 | 解决方法 |
|---|---|
| 调试页面打不开 | 在主机执行 `docker ps` 并检查 `docker logs edge-face-attributes-app` |
| 预览黑屏或卡住 | 确认边缘主机到摄像头的 RTSP 地址可达 |
| 人脸被过滤未输出属性 | 靠近镜头或调焦，使画面中人脸尺寸大于 `min_face_px`（`48` 像素） |
