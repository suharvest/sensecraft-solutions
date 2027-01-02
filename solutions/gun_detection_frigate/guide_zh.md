## 套餐: IP 摄像头 + 边缘 AI 主机 {#ip_camera_box}

在边缘 AI 主机（`reComputer J30` / `J40` / `J50`、`reComputer AI Industrial R21` + Hailo 或 `reComputer RK3588` / `RK3576`）上用 Frigate NVR 做实时枪支检测，检测到枪支时自动录像和截图，可通过 MQTT 对接报警系统。

- **设备：** 边缘 AI 主机（`reComputer J30 / J40 / J50`、`reComputer AI Industrial R21 + Hailo`、`reComputer RK3588` 或 `reComputer RK3576`）；网络摄像头可选，不接时用演示视频。
- **软件：** 目标设备已安装 Docker 及对应硬件运行时（Jetson 需 NVIDIA Container Toolkit，R21 需 HailoRT 4.21.0，RK3588/RK3576 需瑞芯微 NPU/MPP 运行时），以及足够可用磁盘（Jetson 需至少 **15 GB** 以容纳 12.7 GB 解压镜像与引擎缓存；R21 / RK3588 / RK3576 至少 **4 GB**）。
- **网络：** 摄像头、边缘 AI 主机和这台电脑在同一网络。

## 步骤 1: 初始化摄像头 {#init_cameras type=manual required=false}

获取网络摄像头的 RTSP 视频流地址。只用演示视频时跳过。

### 接线

1. 将网络摄像头接入与边缘 AI 主机相同的网络
2. 在路由器 DHCP 客户端列表或厂商搜索工具里查到摄像头 IP
3. 打开摄像头 Web 管理界面（通常为 `http://<摄像头IP>`），确认已启用 RTSP
4. 记录 RTSP 地址，用 VLC（**媒体 > 打开网络串流**）测试能播放

> **常见 RTSP 地址格式：**
> - **海康威视：** `rtsp://admin:password@<ip>:554/Streaming/Channels/101`（主码流）或 `/102`（子码流）
> - **大华：** `rtsp://admin:password@<ip>:554/cam/realmonitor?channel=1&subtype=0`（主码流）或 `&subtype=1`（子码流）
> - **宇视（Uniview）：** `rtsp://admin:password@<ip>:554/media/video1`（主码流）或 `/media/video2`（子码流）；NVR 通道流：`rtsp://admin:password@<nvr-ip>:554/unicast/c<ch>/s0/live`（主）或 `s1/live`（子）
> - **通用 ONVIF：** 使用摄像头的 ONVIF 发现工具获取流地址

检测建议用子码流，录像用主码流。建议将视频编码设为 **H.264** 以保证跨平台最佳兼容性（如遇解码失败请关闭 Ultra 265 等私有编码扩展）。

### 故障排查

| 现象 | 处理 |
|------|------|
| 无法访问摄像头管理界面 | 用 `ping <摄像头IP>` 测试，确认摄像头与电脑在同一子网 |
| RTSP 流无法播放 | 确认已启用 RTSP，核对用户名和密码，先用 VLC 测试 |
| 网络上找不到摄像头 | 重启摄像头电源，检查网线，用厂商搜索工具（如海康 SADP、大华 ConfigTool） |

## 步骤 2: 部署 Frigate {#deploy_frigate type=docker_deploy required=true config=devices/jetson_deploy.yaml}

将 Frigate NVR 和枪支检测模型部署到你的边缘 AI 主机。

### 接线

1. 将边缘 AI 主机接入与电脑相同的网络（R21 需确认 `ls /dev/hailo*` 显示 `/dev/hailo0`；RK3588/RK3576 需确认存在 `/dev/rknpu` 或 `/dev/dri`）
2. 远程部署时输入主机 IP 地址和 SSH 凭据
3. 可选填写 RTSP 摄像头地址（最多 2 个；所有远程目标及本机 RK3588 / RK3576 目标自动写入）
4. 点击 **部署**。首次启动在 Jetson 上编译模型或 R21 上检查驱动约需 5-10 分钟

> **RTSP 摄像头参数说明：** 表单中的 `rtsp_url_1` 和 `rtsp_url_2` 分别配置两路独立摄像头（`rtsp_camera_1` 和 `rtsp_camera_2`），每路单流同时用于检测与录像。表单自动写入 RTSP 地址支持**所有远程 SSH 目标**以及**本机 RK3588 / RK3576** 目标；**本机 Jetson（`j30_local`、`jetson_local`、`j50_local`）与本机 R21 Hailo（`r2000_local`）** 部署仅启动两路内置演示视频，需按步骤 3 手动编辑 `config/config.yml` 并重启以添加 RTSP 摄像头。如需单摄像头双码流（子码流检测 + 主码流录像），需在部署后手动编辑 `config/config.yml`，为同一摄像头配置两条 `inputs`。

### 部署完成

打开 **http://\<设备IP\>:5000**（本机部署打开 **http://localhost:5000**），能看到两路演示视频上的枪支检测框；远程部署及本机 RK3588 / RK3576 部署填写的 RTSP 摄像头也会自动出现（本机 Jetson 与本机 R21 Hailo 请按步骤 3 编辑 `config/config.yml` 并重启添加摄像头）。

### 故障排查

| 现象 | 处理 |
|------|------|
| 找不到 NVIDIA 运行时（Jetson） | `sudo apt install nvidia-container-toolkit && sudo systemctl restart docker` |
| 找不到 Hailo 设备或 HailoRT 版本不匹配（R21） | 检查 Hailo 是否插好 M.2 插槽（`ls /dev/hailo*` 显示 `/dev/hailo0`），并确认已安装 HailoRT **4.21.0**（`dpkg -l hailort`） |
| 找不到 NPU 或硬解设备节点（RK3588 / RK3576） | 确认目标运行带瑞芯微 NPU/MPP 驱动的系统镜像（`ls /dev/rknpu /dev/dri`） |
| 磁盘空间不足 | Jetson 至少需要 15 GB（镜像解压 12.7 GB + 引擎缓存），R21 / RK3588 / RK3576 至少需要 4 GB；先执行 `docker system df` 排查占用并清理无用容器或镜像 |
| 端口 5000 被占用 | 先执行 `docker ps --filter publish=5000 --format 'table {{.ID}}\t{{.Names}}\t{{.Image}}\t{{.Ports}}'` 排查占用容器，再执行 `docker stop <container_name>` 停止指定容器 |
| 部署失败：端口 `1883` 已被占用 | 本方案固定使用 `1883` 端口。运行 `sudo ss -ltnp "sport = :1883"` 查看是哪个程序在用。不需要它就先停掉，再重新部署；需要保留它，就把本方案部署到另一台设备。 |
| 容器反复重启 | 查看日志：Jetson `docker compose -p gun-detection-frigate logs`；R21 Hailo `docker compose -p gun-detection-r2000-hailo logs`；RK3588 `docker compose -p gun-detection-rk3588 logs`（远程 `~/gun-detection-rk3588/rk3588_deploy` 或本机 `assets/rk3588/`）；RK3576 `docker compose -p gun-detection-rk3576 logs`（远程 `~/gun-detection-rk3576/rk3576_deploy` 或本机 `assets/rk3576/`） |
| RTSP 摄像头未显示 | 用 VLC 验证地址，按步骤 3 修改 `config/config.yml` 后重启（本机 Jetson 与本机 R21 Hailo 必须按步骤 3 手动添加） |

### 部署目标 {#j30_remote type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_deploy.yaml}

通过 SSH 部署到 reComputer J30（Jetson Orin Nano 8GB，JetPack 6.2），需已安装 Docker、NVIDIA Container Toolkit 及至少 15 GB 可用磁盘。

### 部署目标 {#j30_local type=local device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_deploy.yaml}

直接在当前 reComputer J30（Jetson Orin Nano 8GB，JetPack 6.2）本机上部署，需已安装 Docker、NVIDIA Container Toolkit 及至少 15 GB 可用磁盘。

### 部署目标 {#jetson_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_deploy.yaml default=true}

通过 SSH 部署到 reComputer J40（Jetson Orin NX），需已安装 Docker 和 NVIDIA Container Toolkit。

### 部署目标 {#jetson_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_deploy.yaml}

直接在当前 reComputer J40（Jetson Orin NX）本机上部署，需已安装 Docker 和 NVIDIA Container Toolkit。

### 部署目标 {#j50_remote type=remote device=recomputer_j50 device_name="reComputer J50" config=devices/jetson_deploy.yaml}

通过 SSH 部署到 reComputer J50（Jetson AGX Orin），需已安装 Docker 和 NVIDIA Container Toolkit。

### 部署目标 {#j50_local type=local device=recomputer_j50 device_name="reComputer J50" config=devices/jetson_deploy.yaml}

直接在当前 reComputer J50（Jetson AGX Orin）本机上部署，需已安装 Docker 和 NVIDIA Container Toolkit。

### 部署目标 {#r2000_remote type=remote device=recomputer_r21_industrial_ai device_name="reComputer AI Industrial R21" config=devices/r2000_hailo_deploy.yaml}

通过 SSH 部署到带 Hailo 加速器的 reComputer AI Industrial R21（部署时自动检查并安装 HailoRT 4.21.0，需至少 4 GB 可用磁盘）。

### 部署目标 {#r2000_local type=local device=recomputer_r21_industrial_ai device_name="reComputer AI Industrial R21" config=devices/r2000_hailo_deploy.yaml}

直接在当前带 Hailo 加速器的 reComputer AI Industrial R21 本机上部署（需至少 4 GB 可用磁盘）。

### 部署目标 {#rk3588_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_deploy.yaml}

通过 SSH 部署到 reComputer RK3588，需已安装瑞芯微 NPU 运行时及至少 4 GB 可用磁盘。

### 部署目标 {#rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_deploy.yaml}

直接在当前 reComputer RK3588 本机上部署，需已安装瑞芯微 NPU 运行时及至少 4 GB 可用磁盘。

### 部署目标 {#rk3576_remote type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_deploy.yaml}

通过 SSH 部署到 reComputer RK3576，需已安装瑞芯微 NPU 运行时及至少 4 GB 可用磁盘。

### 部署目标 {#rk3576_local type=local device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_deploy.yaml}

直接在当前 reComputer RK3576 本机上部署，需已安装瑞芯微 NPU 运行时及至少 4 GB 可用磁盘。

## 步骤 3: 打开面板 {#dashboard type=web_dashboard required=true config=devices/dashboard.yaml}

点击下方按钮打开 Frigate 面板。

### 故障排查

| 现象 | 处理 |
|------|------|
| 页面无法加载 | 确认上一步部署成功 |
| 主机/端口错误 | 部署到远程设备时，把地址换成设备 IP |

### 部署完成

#### 快速验证

1. 打开 Frigate 面板，在 **Birdseye** 视图查看所有摄像头
2. 确认演示视频上出现枪支检测框
3. 点击事件，能看到带时间戳的截图

#### 添加或修改摄像头

按平台与部署方式进入对应的 Frigate 配置目录，然后编辑 `config/config.yml`：

| 平台 | 远程 SSH 目录 | 本机目录（方案目录内） | 重启命令 |
|---|---|---|---|
| reComputer J30 / J40 / J50 | `~/gun-detection-frigate/jetson_deploy` | `assets/jetson/` | `docker compose -p gun-detection-frigate restart` |
| reComputer AI Industrial R21（Hailo） | `~/gun-detection-r2000-hailo/r2000_hailo_deploy` | `assets/r2000-hailo/` | `docker compose -p gun-detection-r2000-hailo restart` |
| reComputer RK3588 | `~/gun-detection-rk3588/rk3588_deploy` | `assets/rk3588/` | `docker compose -p gun-detection-rk3588 restart` |
| reComputer RK3576 | `~/gun-detection-rk3576/rk3576_deploy` | `assets/rk3576/` | `docker compose -p gun-detection-rk3576 restart` |

在 `config/config.yml` 的 `cameras:` 下添加摄像头配置：

```yaml
  my_camera:
    enabled: true
    ffmpeg:
      inputs:
        - path: rtsp://admin:password@192.168.1.100:554/Streaming/Channels/101
          roles:
            - detect
            - record
    detect:
      width: 1920
      height: 1080
      fps: 5
    objects:
      track:
        - gun
```

保存后在对应目录执行上表对应的 `docker compose -p <project> restart` 命令。

#### 后续步骤

- 通过 MQTT（端口 1883）配置告警通知
- 在 `config/config.yml` 中调整检测阈值（`objects.filters.gun.threshold`）
- 设置录像保留天数（`record.retain.days`）
- [Frigate 官方文档](https://docs.frigate.video/)

## 步骤 4: 部署 Home Assistant（可选） {#deploy_ha type=docker_deploy required=false config=devices/ha_host.yaml}

仅在尚未安装 Home Assistant 时勾选此步骤。如果目标主机 8123 端口已运行 Home Assistant，部署器会自动检测并跳过安装；如果已有独立的 HAOS 或外部 HA 实例，直接取消勾选并跳到步骤 5。

### 故障排查

| 现象 | 处理 |
|------|------|
| 8123 端口已运行 Home Assistant | 部署器会检测到已有实例并自动跳过安装，直接进入步骤 5 |
| 在 macOS 或 Windows 上本地安装失败 | 容器使用 Docker host 网络模式，Docker Desktop 在 macOS/Windows 上默认未开启该模式（需 Docker Desktop 4.34+ 并在设置中手动开启 host networking，否则请改用远程 SSH 部署到 Linux 主机或接入已有 HA 实例） |

### 部署目标: 通过 SSH 远程部署 {#ha_remote type=remote default=true}

通过 SSH 在远程 Linux 主机（如边缘 AI 主机或局域网内其他服务器）上部署 Home Assistant（推荐）。

### 部署目标: 本地部署 {#ha_local type=local}

通过本地 Docker 在当前机器部署 Home Assistant（建议在 Linux 主机使用；macOS / Windows 的 Docker Desktop 默认关闭 host 网络模式）。

## 步骤 5: 将 Frigate 接入 Home Assistant（可选） {#connect_ha type=ha_integration required=false config=devices/ha_integration.yaml}

自动安装官方 `frigate-hass-integration`（`v5.15.7`，兼容 HAOS、本机 Docker 与远程 Docker 版 HA）并重启 Home Assistant，完成 Frigate 集成与 MQTT 集成配置，同时创建默认枪支检测持久化告警自动化（`gun_detection_ha_alert`）。

### 前置条件

- **远程 Docker 版 HA：** 需在顶部 SSH 区域填写 HA 宿主机 SSH 凭据，在下方填写 HA Web UI 管理员账号密码（全新部署的 HA 将自动用此账号完成初始化）；HAOS 或本机 Docker 版无需额外手动配置 SSH Add-on。
- **跨设备部署：** 若 Frigate 本地部署（`localhost`）但 HA 运行在另一台设备，需将 `Frigate URL` 和 `MQTT Broker` 中的地址改为 Frigate 设备的局域网 IP。
- **已有 MQTT 集成：** 如果 Home Assistant 之前已经配置并加载了 MQTT 集成，引擎会直接复用现有连接而不会覆盖其 Broker 地址；此时必须确保 Frigate（`config/config.yml` 中的 `mqtt.host`）与 Home Assistant 使用同一个 MQTT Broker，并在启用告警前于 Home Assistant 中验证能收到 `frigate/events` 消息。
- **MQTT 安全提示：** 默认随 Frigate 启动的 Mosquitto 为局域网内匿名连接以简化初次配置；生产环境部署建议配置 Mosquitto 账号密码与 ACL，并在步骤 5 填写 `MQTT 用户名`（`MQTT Username`）和 `MQTT 密码`（`MQTT Password`）。

### 部署完成

> **注意：** 请勿直接修改自动创建的 `[Managed by SenseCraft: gun_detection_frigate] Gun Detection Alert` 自动化——重新部署方案会覆盖受管自动化并导致自定义修改丢失。

如需将枪支检测告警推送到手机并确保重新部署后配置不丢失，可通过以下两种方式配置：

1. **新建一条独立的自定义自动化：**
   在 HA「设置 → 自动化与场景 → 创建自动化 → 创建新自动化」中切换为 YAML 编辑模式，新建独立自动化并使用 Frigate 集成代理的抓拍图路径 `/api/frigate/notifications/{{ trigger.payload_json.after.id }}/snapshot.jpg`（外网经 HA 代理即可看图，无需直接暴露 Frigate）。

   **iOS Critical Alert 示例：**

   ```yaml
   alias: "Gun Detection Mobile Push (iOS)"
   mode: queued
   max: 10
   trigger:
     - platform: mqtt
       topic: "frigate/events"
   condition:
     - condition: template
       value_template: "{{ trigger.payload_json is defined and trigger.payload_json.get('type') == 'new' and trigger.payload_json.get('after', {}).get('label') == 'gun' and trigger.payload_json.get('after', {}).get('camera') not in ['handgun_demo', 'machinegun_demo'] }}"
   action:
     - action: notify.mobile_app_<your_phone>
       data:
         title: "Gun Detected"
         message: "Camera: {{ trigger.payload_json.after.camera }}"
         data:
           image: "/api/frigate/notifications/{{ trigger.payload_json.after.id }}/snapshot.jpg"
           push:
             sound:
               name: default
               critical: 1
               volume: 1.0
   ```

   **Android 高优先级通道示例：**

   ```yaml
   alias: "Gun Detection Mobile Push (Android)"
   mode: queued
   max: 10
   trigger:
     - platform: mqtt
       topic: "frigate/events"
   condition:
     - condition: template
       value_template: "{{ trigger.payload_json is defined and trigger.payload_json.get('type') == 'new' and trigger.payload_json.get('after', {}).get('label') == 'gun' and trigger.payload_json.get('after', {}).get('camera') not in ['handgun_demo', 'machinegun_demo'] }}"
   action:
     - action: notify.mobile_app_<your_phone>
       data:
         title: "Gun Detected"
         message: "Camera: {{ trigger.payload_json.after.camera }}"
         data:
           image: "/api/frigate/notifications/{{ trigger.payload_json.after.id }}/snapshot.jpg"
           ttl: 0
           priority: high
           channel: alarm_stream
   ```

   > **提示：** 上述示例已默认排除内置演示摄像头（`handgun_demo`、`machinegun_demo`），避免演示循环视频刷屏误报；如需用内置演示视频测试告警推送，临时移除条件中的 `and trigger.payload_json.get('after', {}).get('camera') not in ['handgun_demo', 'machinegun_demo']` 即可。

2. **使用社区 Blueprint：**
   在 HA 中导入 **Frigate Notifications Blueprint**，可视化选择摄像头、`gun` 标签、目标手机以及强提醒或静音按钮。该方式创建的自动化同样独立于受管自动化，重新部署方案后不会丢失。

### 故障排查

| 现象 | 处理 |
|------|------|
| Home Assistant 登录失败 | 核对 HA Web UI 管理员账号密码，并确认 8123 端口网络可达 |
| HA 无法访问 Frigate 或 MQTT | 当 HA 与 Frigate 运行在不同设备时，将 `Frigate URL` 和 `MQTT Broker` 中的 `localhost` 改为 Frigate 设备的局域网 IP |
| 已有 HA MQTT 集成收不到 `frigate/events` | 若 HA 中已配置并加载了 MQTT 集成，引擎会直接复用现有连接而不会覆盖其 Broker 地址；请确保 Frigate（`config/config.yml` 中的 `mqtt.host`）与 HA 使用同一个 MQTT Broker，并在启用告警前于 HA 中验证能收到 `frigate/events` 消息 |
