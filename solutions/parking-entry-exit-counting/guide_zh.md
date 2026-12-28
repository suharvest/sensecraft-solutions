## 套餐: IP 摄像头 + 边缘算力盒子 {#ip_camera_box}

出入口的网络摄像头把画面送给旁边的 reComputer，设备在画面里的计数线上统计车辆进出，并把场内车辆数和剩余车位发到你的 MQTT 服务器。

| 设备 | 用途 |
|------|------|
| reComputer J30 / J40（Jetson Orin Nano / Orin NX，JetPack 6.2）或 reComputer RK3588 / RK3576 系列 | 分析摄像头画面、统计进出车辆 |
| 出入口网络摄像头 | 拍摄车道，提供 RTSP 视频流 |
| MQTT 服务器 | 接收进出记录和剩余车位 |

**部署完成后你可以：**

- 每辆车越线时收到一条进出记录（方向、车型）
- 实时拿到场内车辆数和剩余车位
- 把数据接入停车管理系统、余位显示屏或 Home Assistant

**前提条件：** 摄像头 RTSP 地址可用 · 一台 MQTT 服务器（现场已有的或自行安装 Mosquitto） · 首次部署时设备能联网

## 步骤 1: 部署车辆计数应用 {#deploy_counting type=docker_deploy required=true config=devices/jetson_counting.yaml}

在 reComputer 上安装计数应用，填写摄像头和 MQTT 服务器。计数线在步骤 2 画。

### 前置条件

1. 已在电脑上用 VLC 打开过摄像头的 RTSP 地址（支持 H.264 或 H.265，建议关键帧/GOP 间隔 ≤ 2 秒），能看到出入口画面。
   - 常见 RTSP 地址格式：**海康威视** `rtsp://user:pass@<ip>:554/Streaming/Channels/101`（子码流 `/102`）、**大华** `rtsp://user:pass@<ip>:554/cam/realmonitor?channel=1&subtype=0`（子码流 `subtype=1`）、**宇视（Uniview）** `rtsp://user:pass@<ip>:554/media/video1`（子码流 `/media/video2`；NVR `/unicast/c<ch>/s0/live` 或 `s1/live`）。
   - **无实体摄像头时的快速自测（可选）：** 在局域网主机启动本地 RTSP 服务（如监听 `8554` 端口的 MediaMTX），再用 FFmpeg 循环推任意 MP4 录像：`ffmpeg -re -stream_loop -1 -i <video.mp4> -c:v libx264 -preset veryfast -g 15 -bf 0 -an -f rtsp -rtsp_transport tcp rtsp://<主机IP>:8554/gate`（用 `-g 15 -bf 0` 重编码可避免长 GOP 视频在 8 秒内等不到关键帧而超时）。
2. 已知道 MQTT 服务器的 IP 地址和端口（通常是 1883），以及用户名和密码（允许匿名连接则不需要）。
   - **现场暂无 MQTT 服务器（测试可选）：** 在局域网主机启动临时匿名 Mosquitto：`printf 'listener 1883 0.0.0.0\nallow_anonymous true\n' > /tmp/mosquitto.conf && docker run -d --rm --name mosquitto -p 1883:1883 -v /tmp/mosquitto.conf:/mosquitto/config/mosquitto.conf:ro eclipse-mosquitto:2`。
3. reComputer 已开机、接入局域网，并能访问互联网下载应用和模型。
4. Jetson：reComputer J30 / J40（Jetson Orin Nano / Orin NX），系统为 JetPack 6.2。其他模组或系统版本会在部署第一步停止。
5. RK3588 / RK3576：使用 reComputer 出厂系统；自装系统需先安装 Rockchip RKNN 运行库（`librknnrt.so`）、MPP/RGA、`gstreamer1.0-rockchip` 和 `gstreamer1.0-plugins-bad`。
6. 设备上至少有 1 GB 可用磁盘空间。

### 接线

1. 用网线把 reComputer 和摄像头接到同一个局域网（摄像头用 PoE 交换机供电时，reComputer 接在同一台交换机上即可）。
2. 摄像头固定拍摄车道，让车辆从画面一侧驶向另一侧，整辆车能完整入镜；装在较高的位置，减少前后车互相遮挡。夜间给车道补光，让整个车身可见。
3. 填写摄像头地址、MQTT 服务器、停车场编号、出入口编号和车位总数，点击部署。

### 故障排查

| 问题 | 解决方法 |
|------|----------|
| 提示 UNSUPPORTED_JETSON_MODULE 或 UNSUPPORTED_JETPACK | 本方案只支持 reComputer J30 / J40（Jetson Orin Nano / Orin NX）+ JetPack 6.2，换用对应设备或重刷系统 |
| 提示 MISSING_BOARD_LIBRARIES（RK3588 / RK3576） | 提示里列出了缺少的库，按板卡厂商的说明安装 RKNN 运行库、MPP/RGA、gstreamer1.0-rockchip 和 gstreamer1.0-plugins-bad 后重新部署 |
| 下载模型或应用失败 | 确认设备能访问互联网，然后重新部署；已下载的部分会复用 |
| 磁盘空间不足 | 清理设备上不用的文件或镜像，保证至少 1 GB 可用空间 |
| 计数服务没有启动，或等待就绪超时 | 在设备上运行 `docker logs edge-parking-counting-jetson`（RK3588 为 `edge-parking-counting-rk3588`，RK3576 为 `edge-parking-counting-rk3576`）查看报错 |
| 就绪检查报 `HTTP 503` 或日志出现 `add timed out after 8.0s` | 容器 8 秒内未解出首帧：检查 RTSP 连通性与 H.264/H.265 编码设置，并将摄像头关键帧/GOP 间隔调至 ≤ 2 秒（自测 MP4 推流时请加 `-g 15 -bf 0`），改好后重新部署 |
| RK3588 / RK3576 上 Docker 启动报 `iptables: Failed to initialize nft` | 具备 sudo 权限时部署前检查会自动切换 `iptables-legacy`；也可手动执行 `sudo update-alternatives --set iptables /usr/sbin/iptables-legacy && sudo update-alternatives --set ip6tables /usr/sbin/ip6tables-legacy && sudo systemctl restart docker` |
| 日志里出现 Address already in use | 设备上已有其他程序占用端口：8080 被占用时改「计数服务端口」；8099 被占用时改「状态检查端口」。改好后重新部署 |
| 查看或清理设备上的 `data/` 目录提示 Permission denied | 容器以 `root` 运行并将 `data/`（`state_dir`）权限设为 `0700`；查看 `data/app-options.override.json` 或清理部署目录时请加 `sudo` |
| 填写的编号被拒绝 | 停车场编号和出入口编号只能用字母、数字、- 和 _ |

### 部署完成

部署最后一步会等计数服务就绪，日志显示部署成功即表示服务已在运行。接着在步骤 2 画计数线。

### 部署目标: reComputer J30（远程部署） {#counting_remote type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_counting.yaml default=true}

从这台电脑通过 SSH 部署到局域网里的 reComputer J30（Jetson Orin Nano，JetPack 6.2）。

### 部署目标: reComputer J30（本机部署） {#counting_local type=local device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_counting.yaml}

在 reComputer J30（Jetson Orin Nano，JetPack 6.2）本机上直接部署。

### 部署目标: reComputer J40（远程部署） {#j40_counting_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_counting.yaml}

从这台电脑通过 SSH 部署到局域网里的 reComputer J40（Jetson Orin NX，JetPack 6.2）。

### 部署目标: reComputer J40（本机部署） {#j40_counting_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_counting.yaml}

在 reComputer J40（Jetson Orin NX，JetPack 6.2）本机上直接部署。

### 部署目标: RK3588（远程部署） {#rk3588_counting_remote type=remote device=recomputer_rk3588 device_name="RK3588" config=devices/rk3588_counting.yaml}

从这台电脑通过 SSH 部署到局域网里的 reComputer RK3588 系列，实测每秒处理 30 帧。

### 部署目标: RK3588（本机部署） {#rk3588_counting_local type=local device=recomputer_rk3588 device_name="RK3588" config=devices/rk3588_counting.yaml}

在 reComputer RK3588 系列本机上直接部署，实测每秒处理 30 帧。

### 部署目标: RK3576（远程部署） {#rk3576_counting_remote type=remote device=recomputer_rk3576 device_name="RK3576" config=devices/rk3576_counting.yaml}

从这台电脑通过 SSH 部署到局域网里的 reComputer RK3576 系列，实测每秒处理 30 帧。

### 部署目标: RK3576（本机部署） {#rk3576_counting_local type=local device=recomputer_rk3576 device_name="RK3576" config=devices/rk3576_counting.yaml}

在 reComputer RK3576 系列本机上直接部署，实测每秒处理 30 帧。

## 步骤 2: 画计数线 {#draw_line type=web_dashboard required=false config=devices/counting_editor.yaml}

打开计数线设置页，把计数线画在车道上，确认进出方向，填写场内现有车辆数。

### 接线

1. 设备 IP 和计数服务端口自动带入步骤 1 的值（本机部署时为 127.0.0.1），打开设置页，能看到摄像头实时画面。
2. 在画面上按住鼠标拖出一条线，横穿整条车道；拖动线两端的圆点可以微调。线放在车辆连续行驶通过、整车可见的位置，离开画面边缘，避开停着的车和排队等候抬杆的地方。
3. 看线两侧的「IN」（驶入）和「OUT」（驶出）标注（页面默认英文，可点击中/英切换按钮切至中文）：驶入一侧要在车辆驶入停车场后的方向。反了就点「Swap in/out / 交换进出」。
4. 点「保存」。保存后立即生效，设备重启或重新部署后保留。
5. 在「场内现有车辆数」填入现在场内已停的车辆数，点「设置」。

### 部署完成

计数线已生效。车辆越过计数线时，进出记录和场内概况会发送到你的 MQTT 服务器。

#### 初始设置

1. 漏计和多计会累积到场内车辆数，夜间和摩托车多的出入口更明显。与实际不符时，随时在本页「场内现有车辆数」填入正确的数，点「设置」。
2. 「车位总数」用于计算剩余车位，在步骤 1 填写。要修改时在步骤 1 填入新值重新部署，已保存的计数线保留。

#### 快速验证

1. 保持设置页打开，让一辆车驶入出入口。车辆被框出，越线后「今日驶入」加 1，「在场」加 1，「空余」减 1。
2. 让车辆驶出，「今日驶出」加 1，「在场」减 1。
3. 驶入被记成驶出时，点「交换进出」，再点「保存」。
4. 在能访问 MQTT 服务器的电脑上订阅计数主题（把 `demo-lot` 换成你填写的停车场编号）。车辆越线后几秒内会收到一条 `.../crossing` 消息（`direction` 为 `in` 或 `out`）和一条 `.../occupancy` 消息：

   ```bash
   mosquitto_sub -h <MQTT 服务器 IP> -p 1883 -t 'demo-lot/parking/#' -v
   ```

### 故障排查

| 问题 | 解决方法 |
|------|----------|
| 页面打不开 | 确认 IP 是计数设备的地址、端口与步骤 1 的「计数服务端口」一致，电脑和设备在同一网络；请访问 `/counting/editor`（默认英文并带中/英切换，旧路径 `/preview` 为只读预览页） |
| 浏览器控制台出现 `/preview.jpg` 返回 `HTTP 429` | 正常限流（单路每秒最多 1 张快照），快速刷新页面或多开标签页时可能触发，等待 1 秒后会自动恢复 |
| 页面打开了但没有画面 | 设备连不上摄像头：在同一网络里用 VLC 重新打开 RTSP 地址，检查路径、用户名和密码；RK3588 / RK3576 还要确认「摄像头视频编码」与摄像头设置一致。改好后重新部署 |
| 车辆越线了但计数不变 | 把线挪到整车清晰可见、车辆连续行驶通过的位置，点「保存」；线要横穿整条车道 |
| 驶入和驶出记反了 | 点「交换进出」，再点「保存」 |
| 提示「线太短」 | 拖动距离太短，重新在画面上拖出一条更长的线 |
| 点「保存」提示保存失败 | 刷新页面重新画线；仍然失败时在设备上运行 `docker logs edge-parking-counting-jetson`（RK3588 为 `edge-parking-counting-rk3588`，RK3576 为 `edge-parking-counting-rk3576`）查看报错 |
| 收不到 MQTT 消息 | 检查 MQTT 服务器地址、端口、用户名和密码，并确认设备能访问该服务器的 1883 端口，改好后重新部署 |

## 套餐: 边缘 AI 摄像头 {#ai_camera}

直接在 **reCamera Pro**（`vision-generic` 0.1.1，RV1126B NPU）或 **reCamera 2002**（`vision-edge` 0.2.0，SG2002 TPU）机内运行车辆越线计数（`vb.config/1` + `line_cross` + `parking_counting_v1`），无需外接边缘算力盒子。

- **一致的 MQTT 契约：** 按相同主题发布 `parking.crossing/1`（`<site_id>/parking/<entrance_id>/crossing`）与 retained `parking.occupancy/1`（`<site_id>/parking/<entrance_id>/occupancy`），支持单调递增 `seq` 持久化与自然日清零。
- **计数线配置：** 在步骤 1 中直接填写归一化端点 `A (line_a_x, line_a_y)` 与 `B (line_b_x, line_b_y)`（范围 `[0.0, 1.0]`，默认画面中线 `[0.5, 0.2]` → `[0.5, 0.8]`）；调整机位或对调进出方向时重新运行步骤 1 即可。
- **验证状态：** reCamera Pro 与 reCamera 2002 端到端实机验证尚在进行中。

## 步骤 1: 在 AI 摄像头上部署车辆计数 {#deploy_counting_ai_camera type=recamera_pro_app required=true config=devices/recamera_pro_counting.yaml}

选择与你摄像头型号一致的模式（**reCamera Pro** 走 HTTPS 应用中心，**reCamera 2002** 走 SSH `.deb` 安装），填写 MQTT 服务器、站点/出入口编号（仅限小写字母、数字和 `-`）、总车位数及计数线坐标。

### 故障排查

| 问题 | 解决方法 |
|------|----------|
| 表单字段与摄像头不匹配 | 请在下方切换与设备一致的模式（**reCamera Pro** 对应应用中心 HTTPS，**reCamera 2002** 对应 SSH）。 |
| `site_id` 或 `entrance_id` 校验失败 | 须以小写字母开头，仅限小写字母、数字和 `-`（最长 32 字符）。 |
| 计数线坐标被拒绝 | 确认 `line_a_x`、`line_a_y`、`line_b_x`、`line_b_y` 均在 `[0.0, 1.0]` 内，且 A、B 两点不重合。 |

### 模式: reCamera Pro {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/recamera_pro_counting.yaml default=true}

通过 HTTPS 443 端口配置并激活设备已预装的 `vision-generic`（`0.1.1`）的 `parking_counting_v1` 模式，开启跟踪与 `line_cross` 分析器（车辆类别 `[2, 3, 5, 7]`），并加载内置 `yolo8n_rawhead_int8.rknn` 模型。

### 前置条件

1. 先在 reCamera Pro 应用中心预装 `vision-generic`（`0.1.1`，归档参考地址 `https://sensecraft-statics.seeed.cc/solution-app/vision-generic/packages/vision-generic-0.1.1-arm64.tar.gz`，SHA-256 `73ebe6033859a5b9af2ac3e3b0f671dd7826cd758ede6d51e3ba9d57a5aba3a5`）；其内置 `yolo8n_rawhead_int8.rknn` 模型（SHA-256 `5379721bb9b16fa3b9caceb8958175b2e8b0665d4ebcfe4e2524ad1db80d30da`）提供 COCO 车辆类别（`car`、`motorcycle`、`bus`、`truck`）。
2. 确认摄像头可访问 MQTT 服务器的 `mqtt_port`（默认 `1883`）；若启用 broker 鉴权，请同时填写 `mqtt_username` 与 `mqtt_password`，且两者均须使用不含空白的可见 ASCII 并至少包含一个 `0-9`、`+`、`-`、`.`、`e`、`E` 以外的字符。

### 故障排查

| 问题 | 解决方法 |
|------|----------|
| 提示 `'vision-generic' is not installed` | 请先在 reCamera Pro 应用中心安装 `vision-generic`（`0.1.1`），随后重试步骤 1。 |
| 激活时报模型或协议不匹配 | 确认设备已安装 `vision-generic` `0.1.1`（旧版 `0.1.0` 不含 `parking_counting_v1` 与 `yolo8n_rawhead_int8.rknn`）。 |
| 443 端口登录被拒 | 检查摄像头 IP 与 `admin` Web 控制台密码。 |

### 模式: reCamera 2002 {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/recamera_2002_counting.yaml}

预检输入参数与设备前置条件，通过 SSH 安装 `vision-edge_0.2.0_riscv64.deb` 与 `yolo11n_detection_cv181x_int8.cvimodel`，原子写入 `/userdata/local/apps/vision-edge.config.json`（`vb.config/1`、`parking_counting_v1`、`line_cross` 及持久化 `state_file`），交由引擎 `auto_start: true` 统一启动并注册开机自启，默认关闭无鉴权局域网调试视频流（`STREAM_MODE=none`、`DEBUG_ENABLED=0`）。

### 前置条件

1. 将 reCamera 2002 接入可访问 MQTT 服务器的局域网（初次配置也可通过 USB `192.168.42.1` 连接）。
2. 准备好 SSH 用户 `recamera`、设备密码及 MQTT 服务器地址（`mqtt_host`）。
3. 鉴权 MQTT 服务器（可选）：填写 `mqtt_username` 前请先在交互式 SSH TTY 上强制关闭回显读取输入（失败即中止、退出或中断时恢复终端设置，并显式拒绝符号链接祖先）创建严格 `0600` 候选文件：`sudo sh -c 'set -eu; tmp=""; saved=$(stty -g); trap '\''stty "$saved" 2>/dev/null || true; rm -f "${tmp:-}"'\'' EXIT; trap '\''exit 129'\'' HUP; trap '\''exit 130'\'' INT; trap '\''exit 143'\'' TERM; for d in /userdata /userdata/local /userdata/local/apps; do [ ! -L "$d" ] || exit 1; if [ -e "$d" ]; then [ -d "$d" ] || exit 1; else mkdir "$d"; chmod 755 "$d"; fi; done; dst=/userdata/local/apps/vision-edge.mqtt.password.new; [ ! -L "$dst" ] && [ ! -d "$dst" ] || exit 1; tmp=$(umask 077 && mktemp /userdata/local/apps/.ve_pw_stage.XXXXXX); stty -echo; IFS= read -r pw; stty "$saved"; printf "\n"; printf "%s" "$pw" > "$tmp"; chmod 600 "$tmp"; mv -f "$tmp" "$dst"; tmp=""'`（输入密码后回车）。

### 故障排查

| 问题 | 解决方法 |
|------|----------|
| `K92vision-edge` 启动失败 | 通过 SSH 查看 `/var/log/vision-edge.log`，检查 `vision-edge.config.json`、模型 SHA-256（`bf8a6ffaec83c512c497384b922ba292f4005f2c7dc1424c905c683d01e3bb40`）及 `mqtt_host` 连通性。 |
| 摄像头被其他应用占用 | `K92vision-edge` 会向冲突 VPSS 进程发送温和的 `SIGTERM`；如仍被占用，请先停止旧应用或重启摄像头。 |

## 步骤 2: 通过 MQTT 验证车辆计数消息 {#verify_counting_ai_camera type=video_stream required=true verify=true}

确认摄像头已稳定向你的 MQTT 服务器发布 `parking.crossing/1` 与 `parking.occupancy/1` 消息。

### 部署完成

- **订阅 MQTT（双平台通用）**：执行 `mosquitto_sub -h <mqtt_host> -p <mqtt_port> -t '<site_id>/parking/<entrance_id>/crossing' -t '<site_id>/parking/<entrance_id>/occupancy' -v`（若 broker 开启鉴权，请通过 `0600` 权限的 Mosquitto 客户端选项文件传入凭据，勿在命令行使用 `-P` 暴露密码），确认连接时收到 retained `.../occupancy` 消息，且车辆越线后收到成对的 `.../crossing` 与 `.../occupancy` 消息。
- **reCamera Pro**：浏览器打开 `https://<camera-ip>/` 查看应用中心运行状态与实时检测框。
- **reCamera 2002（SSH 登录摄像头）**：执行 `curl -fsS http://127.0.0.1:8099/healthz`，确认 `"status": "ok"`、`"infer_failed": false`、`"frame_stale": false` 与 `"mqtt_connected": true`；可抓取 `http://127.0.0.1:8099/snapshot.jpg` 辅助核对画面构图与计数线坐标。

### 故障排查

| 问题 | 解决方法 |
|------|----------|
| 驶入与驶出方向相反 | 重新运行步骤 1，将 `entry_direction` 在 `forward` 与 `backward` 之间切换。 |
| 收不到 MQTT 消息 | 检查 `mqtt_host` 与 `mqtt_port`（默认 `1883`）在摄像头网段内可达，并确认 broker 鉴权凭据正确。 |
