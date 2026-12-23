## 套餐: IP 摄像头 + 边缘主机 {#ip_camera_box}

保留停车场现有的 IP 摄像头，在同一网络里加一台边缘主机分析画面。你在网页上给每个车位画框，主机把每个车位的「占用 / 空闲」状态发到你的 MQTT 服务器。

| 设备 | 用途 |
|------|------|
| reComputer J30 / J40（Jetson Orin Nano / Orin NX，JetPack 6.2）或 reComputer RK3588 / RK3576 | 分析所有摄像头画面，判断每个车位有没有车 |
| IP 摄像头 | 现场已有的摄像头，输出 H.264 编码的 RTSP 视频流 |
| MQTT 服务器 | 接收车位状态，供余位屏、停车管理系统或 Home Assistant 使用 |

**部署完成后你可以：**
- 在网页上对着实时画面给每个车位画框、命名
- 车位一有变化，就在 MQTT 上收到这路摄像头所有车位的最新状态
- 看到某路摄像头断流（它下面的车位变成「未知」）

**前提条件：** 边缘主机与摄像头、MQTT 服务器在同一局域网 · 部署时主机能上网 · 已有 MQTT 服务器（例如 Mosquitto）

## 步骤 1: 部署车位检测 {#deploy_occupancy type=docker_deploy required=true config=devices/jetson_occupancy.yaml}

在边缘主机上安装车位检测服务，填好摄像头地址和 MQTT 服务器即可，不需要手动改配置文件。

### 前置条件

1. 用 reComputer J30 / J40 时：必须是 Jetson Orin Nano 或 Orin NX 模组，系统为 JetPack 6.2。其他 Jetson 模组或系统版本会在部署第一步被拦下。
2. 用 reComputer RK3588 或 RK3576 时：系统需自带 Rockchip 的 AI 加速（RKNN）、视频解码（MPP）和 RGA 库。
3. 每路摄像头的 RTSP 地址都已用 VLC 打开过，能看到画面。
4. 知道 MQTT 服务器的地址和端口；服务器要求登录的话，准备好用户名和密码。
5. 主机上 8080 端口（车位编辑页）和 8099 端口（状态检查）没有被其他服务占用。端口被占用时，可以在表单里换一个车位编辑页端口或状态检查端口。

### 接线

1. 摄像头装在高处、斜向下拍，让每个车位都能看清，不被相邻车辆完全挡住。
2. 摄像头和边缘主机用网线接入同一个交换机或路由器（摄像头可用 PoE 交换机供电）。
3. 在摄像头的网页设置里，把要用的码流（子码流即可）设为 H.264 编码。
4. 记下每路摄像头的 RTSP 地址。以海康摄像头为例：`rtsp://用户名:密码@摄像头IP:554/Streaming/Channels/102`（102 为子码流）。
5. 在表单里填写摄像头地址（多路用英文逗号分隔）、站点编号和 MQTT 服务器，点击部署。

部署时每路摄像头会先放一个示例车位 P-01（画面中间偏下的一个框），步骤 2 里删掉它或拖到真实车位上。

### 故障排查

| 问题 | 解决方法 |
|------|----------|
| 部署停在「UNSUPPORTED_JETSON_MODULE」 | 这台 Jetson 不是 Orin Nano 或 Orin NX 模组。本方案只支持 reComputer J30 / J40（Jetson Orin Nano / Orin NX） |
| 部署停在「UNSUPPORTED_JETPACK」或「UNSUPPORTED_TENSORRT」 | 系统不是 JetPack 6.2，重刷 JetPack 6.2 后再部署 |
| RK3588 / RK3576 检查提示「missing …」 | 提示下方给出了实际路径时，把它填到对应的输入框（如「RKNN 运行库」）再部署；没有给出路径，说明板卡缺少该库，先安装 RKNN 运行库（rknpu2）、MPP、RGA 和 gstreamer1.0-plugins-bad、gstreamer1.0-rockchip |
| 提示「Not an RTSP address」 | 摄像头地址要以 `rtsp://` 开头，多个地址之间用英文逗号分隔 |
| 提示摄像头地址和编号数量不一致 | 摄像头编号要和地址一一对应，或者把编号留空让它自动编号 |
| 下载识别模型失败 | 确认边缘主机能上网，然后重新部署 |
| 部署停在「等待车位检测服务启动」 | 在主机上运行 `docker logs edge-parking-occupancy-jetson`（RK3588 为 `edge-parking-occupancy-rk3588`，RK3576 为 `edge-parking-occupancy-rk3576`）查看原因；常见原因是 8080 或 8099 端口被占用，换一个车位编辑页端口或状态检查端口 |

### 部署目标 {#occupancy_remote type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_occupancy.yaml default=true}

从这台电脑通过网络（SSH）部署到 reComputer J30（Jetson Orin Nano，JetPack 6.2）。

### 部署完成

部署最后一步会等车位检测服务就绪，日志显示部署成功即表示服务已在运行。在浏览器打开 `http://<主机IP>:8080/slots/editor`（端口以「车位编辑页端口」为准），能看到摄像头画面。接下来用步骤 2 画车位。

### 部署目标 {#occupancy_local type=local device=recomputer_j30 device_name="reComputer J30（本机）" config=devices/jetson_occupancy.yaml}

本应用就运行在这台 reComputer J30 上时，直接装在本机。

### 部署完成

部署最后一步会等车位检测服务就绪，日志显示部署成功即表示服务已在运行。在浏览器打开 `http://127.0.0.1:8080/slots/editor`（端口以「车位编辑页端口」为准），能看到摄像头画面。接下来用步骤 2 画车位。

### 部署目标 {#j40_occupancy_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_occupancy.yaml}

从这台电脑通过网络（SSH）部署到 reComputer J40（Jetson Orin NX，JetPack 6.2）。

### 部署完成

部署最后一步会等车位检测服务就绪，日志显示部署成功即表示服务已在运行。在浏览器打开 `http://<主机IP>:8080/slots/editor`（端口以「车位编辑页端口」为准），能看到摄像头画面。接下来用步骤 2 画车位。

### 部署目标 {#j40_occupancy_local type=local device=recomputer_j40 device_name="reComputer J40（本机）" config=devices/jetson_occupancy.yaml}

本应用就运行在这台 reComputer J40 上时，直接装在本机。

### 部署完成

部署最后一步会等车位检测服务就绪，日志显示部署成功即表示服务已在运行。在浏览器打开 `http://127.0.0.1:8080/slots/editor`（端口以「车位编辑页端口」为准），能看到摄像头画面。接下来用步骤 2 画车位。

### 部署目标 {#rk3588_occupancy_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_occupancy.yaml}

从这台电脑通过网络（SSH）部署到 reComputer RK3588。

### 部署完成

部署最后一步会等车位检测服务就绪，日志显示部署成功即表示服务已在运行。在浏览器打开 `http://<主机IP>:8080/slots/editor`（端口以「车位编辑页端口」为准），能看到摄像头画面。接下来用步骤 2 画车位。

### 部署目标 {#rk3588_occupancy_local type=local device=recomputer_rk3588 device_name="reComputer RK3588（本机）" config=devices/rk3588_occupancy.yaml}

本应用就运行在这台 reComputer RK3588 上时，直接装在本机。

### 部署完成

部署最后一步会等车位检测服务就绪，日志显示部署成功即表示服务已在运行。在浏览器打开 `http://127.0.0.1:8080/slots/editor`（端口以「车位编辑页端口」为准），能看到摄像头画面。接下来用步骤 2 画车位。

### 部署目标 {#rk3576_occupancy_remote type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_occupancy.yaml}

从这台电脑通过网络（SSH）部署到 reComputer RK3576。

### 部署完成

部署最后一步会等车位检测服务就绪，日志显示部署成功即表示服务已在运行。在浏览器打开 `http://<主机IP>:8080/slots/editor`（端口以「车位编辑页端口」为准），能看到摄像头画面。接下来用步骤 2 画车位。

### 部署目标 {#rk3576_occupancy_local type=local device=recomputer_rk3576 device_name="reComputer RK3576（本机）" config=devices/rk3576_occupancy.yaml}

本应用就运行在这台 reComputer RK3576 上时，直接装在本机。

### 部署完成

部署最后一步会等车位检测服务就绪，日志显示部署成功即表示服务已在运行。在浏览器打开 `http://127.0.0.1:8080/slots/editor`（端口以「车位编辑页端口」为准），能看到摄像头画面。接下来用步骤 2 画车位。

## 步骤 2: 画车位 {#draw_slots type=web_dashboard required=true config=devices/slot_editor.yaml}

在每路摄像头的画面上给每个车位画一个框，填上车位编号，并看到每个车位的实时状态。

### 接线

1. 打开车位编辑页（地址为 `http://<边缘主机 IP>:8080/slots/editor`，端口以部署时填写的为准），在「摄像头」下拉框里选一路摄像头，能看到实时画面。
2. 先处理示例车位 P-01：在右侧列表里点它后面的 ✕ 删除；或者拖动它的四个角对齐到一个真实车位，再在列表里把 P-01 改成真实编号。
3. 在画面上没有车位框的地方按住鼠标拖出一个矩形，松开后就新建了一个车位。
4. 拖动这个车位的四个角，贴合画面里车位的四个角。
5. 在右侧列表里把自动生成的编号改成车位编号（例如 B1-023）。
6. 对这路摄像头能看到的每个车位重复第 3–5 步。删除车位点列表里的 ✕。
7. 点「保存」。看到「已保存并生效，重启后保留」即完成，保存后立即生效。
8. 在「摄像头」里切换到下一路，重复以上步骤。

画好后每个车位按实时状态着色：红色为占用，绿色为空闲，灰色为未知（摄像头没有画面或刚保存还没判定）。右侧「实时状态」里的「占用」「空闲」是这路摄像头的车位数。

画框时注意：

- 一个框只框一个车位，沿车位线拖四个角即可，框必须是凸的（不能有向内凹的角）。
- 车停进去后，车身在画面中要占到框面积的三分之一左右才会判为占用。框住好几个车位，或框住很远处的小车，都不会判为占用。
- 被前排车辆挡住大半的车位，换一路角度更好的摄像头来画。

### 部署完成

车位检测已经在运行，画好的车位会持续上报状态。

#### 初始设置

1. 确认每路摄像头的示例车位 P-01 都已删除或改成了真实车位。
2. 在你的余位屏、停车管理系统或 Home Assistant 里订阅主题 `<站点编号>/parking/<摄像头编号>/slots`。摄像头编号就是部署时填的编号；没填时依次为 `cam-01`、`cam-02`……

#### 快速验证

1. 在能访问 MQTT 服务器的电脑上运行：`mosquitto_sub -h <MQTT服务器IP> -t '<站点编号>/parking/+/slots' -v`
2. 每路摄像头都会收到消息，消息里的 `stream_ok` 为 `true`。
3. 让一辆车开进一个画好的车位，约 3 秒后该车位变成 `occupied`；车开走后约 5 秒变回 `free`。

#### 怎么读车位状态

每条消息对应一路摄像头，内容是这路摄像头下所有车位的当前状态：

| 字段 | 含义 |
|------|------|
| `camera_id` | 摄像头编号 |
| `slots` | 每个车位一项：`id` 车位编号，`state` 为 `occupied`（占用）/ `free`（空闲）/ `unknown`（未知） |
| `occupied` / `free` / `unknown` | 这路摄像头下占用、空闲、未知的车位数 |
| `changed` | 这次状态发生变化的车位编号；为空表示这条消息是摄像头断流、恢复或车位表更新引起的 |
| `stream_ok` | 摄像头画面是否正常。断流约 10 秒后为 `false`，车位变为 `unknown` |

把所有摄像头消息里的 `free` 相加，就是全场空闲车位数。

#### 后续步骤

- 车位调整随时回到车位编辑页修改，保存后立即生效。
- 要加摄像头，重新执行步骤 1，把新摄像头的地址加在最后（填了摄像头编号的话，原有摄像头沿用原来的编号）。已画好的车位会保留。

### 故障排查

| 问题 | 解决方法 |
|------|----------|
| 页面打不开 | 确认端口与部署时填的「车位编辑页端口」一致，且电脑能访问边缘主机 |
| 画面一片黑或加载失败 | 这路摄像头还没出画面：等几秒，画面每秒自动刷新；仍不行就检查摄像头 RTSP 地址 |
| 某路摄像头的车位一直是 `unknown`（灰色） | 主机连不上这路摄像头：用 VLC 在同一网络里打开它的 RTSP 地址，检查地址、用户名密码和编码（需为 H.264） |
| 提示车位「不是凸四边形」 | 有一个角向内凹了，拖动那个角，让四个角都朝外 |
| 提示「车位 id 不能为空」 | 在右侧列表里给这个车位填上编号 |
| 提示「车位 id 重复」 | 同一路摄像头里车位编号不能重复，换一个编号 |
| 拖矩形时选中了已有车位 | 在已有车位框内拖动会移动它；从没有车位框的地方开始拖 |
| 车停进去了，状态还是 `free` | 框太大或车太远，车身占不到框的三分之一：把框收紧到单个车位 |

## 套餐: 边缘 AI 摄像头 {#ai_camera}

直接在 **reCamera Pro**（`vision-generic` 0.1.1，RV1126B NPU）或 **reCamera 2002**（`vision-edge` 0.2.0，SG2002 TPU）机内运行车位占用检测（`vb.config/1` + `slot_coverage` + `parking_slots_v1`），无需外接边缘主机。

- **一致的 MQTT 契约：** 按相同主题发布 retained `parking.slots/1`（`<site_id>/parking/<camera_id>/slots`），支持单调递增 `seq` 持久化、逐车位 `occupied`/`free`/`unknown` 状态及超 `unknown_after_s` 自动置 `stream_ok: false`。
- **车位配置：** 在步骤 1 的 `slots_json` 中填写 1–64 个归一化凸多边形车位（默认示例车位 `P-01`：`[{"id":"P-01","polygon":[[0.35,0.55],[0.65,0.55],[0.65,0.90],[0.35,0.90]]}]`）；对照抓图微调顶点坐标后重新运行步骤 1 即可生效。
- **验证状态：** reCamera Pro 与 reCamera 2002 端到端实机验证尚在进行中。

## 步骤 1: 在 AI 摄像头上部署车位占用检测 {#deploy_occupancy_ai_camera type=recamera_pro_app required=true config=devices/recamera_pro_occupancy.yaml}

选择与你摄像头型号一致的模式（**reCamera Pro** 走 HTTPS 应用中心，**reCamera 2002** 走 SSH `.deb` 安装），填写 MQTT 服务器、小写 `site_id` / `camera_id` 及 `slots_json`。

### 故障排查

| 问题 | 解决方法 |
|------|----------|
| 表单字段与摄像头不匹配 | 请在下方切换与设备一致的模式（**reCamera Pro** 对应应用中心 HTTPS，**reCamera 2002** 对应 SSH）。 |
| `site_id` 或 `camera_id` 校验失败 | 须以小写字母开头，仅限小写字母、数字和 `-`（最长 32 字符）。 |
| `slots_json` 被拒绝 | 确认是无首尾空白的单行可见 ASCII JSON 数组（reCamera 2002 不超过 8,192 字符，1–64 个车位），每项须按唯一 `id`（`[A-Za-z0-9_-]{1,32}`）在前、`polygon` 在后的顺序排列，顶点为 3–16 个 `[0, 1]` 十进制坐标（最多 6 位小数）的简单凸多边形。 |

### 模式: reCamera Pro {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/recamera_pro_occupancy.yaml default=true}

通过 HTTPS 443 端口配置并激活设备已预装的 `vision-generic`（`0.1.1`）的 `parking_slots_v1` 模式，开启 `slot_coverage`（`occupied_ratio: 0.30`、`free_ratio: 0.15`、`occupied_hold_s: 3.0`、`free_hold_s: 5.0`）并加载内置 `yolo8n_rawhead_int8.rknn` 模型。

### 前置条件

1. 先在 reCamera Pro 应用中心预装 `vision-generic`（`0.1.1`，归档参考地址 `https://sensecraft-statics.seeed.cc/solution-app/vision-generic/packages/vision-generic-0.1.1-arm64.tar.gz`，SHA-256 `73ebe6033859a5b9af2ac3e3b0f671dd7826cd758ede6d51e3ba9d57a5aba3a5`）；其内置 `yolo8n_rawhead_int8.rknn` 模型（SHA-256 `5379721bb9b16fa3b9caceb8958175b2e8b0665d4ebcfe4e2524ad1db80d30da`）提供 COCO 车辆类别（`car`、`motorcycle`、`bus`、`truck`）。
2. 确认摄像头可访问 MQTT 服务器的 `mqtt_port`（默认 `1883`）；若启用 broker 鉴权，请同时填写 `mqtt_username` 与 `mqtt_password`，且两者均须使用不含空白的可见 ASCII 并至少包含一个 `0-9`、`+`、`-`、`.`、`e`、`E` 以外的字符。

### 故障排查

| 问题 | 解决方法 |
|------|----------|
| 提示 `'vision-generic' is not installed` | 请先在 reCamera Pro 应用中心安装 `vision-generic`（`0.1.1`），随后重试步骤 1。 |
| 激活时报模型或协议不匹配 | 确认设备已安装 `vision-generic` `0.1.1`（旧版 `0.1.0` 不含 `parking_slots_v1` 与 `slot_coverage`）。 |
| 443 端口登录被拒 | 检查摄像头 IP 与 `admin` Web 控制台密码。 |

### 模式: reCamera 2002 {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/recamera_2002_occupancy.yaml}

预检输入参数与设备前置条件，通过 SSH 安装 `vision-edge_0.2.0_riscv64.deb` 与 `yolo11n_detection_cv181x_int8.cvimodel`，原子写入 `/userdata/local/apps/vision-edge.config.json`（`vb.config/1`、`parking_slots_v1`、`slot_coverage` 及持久化 `state_file`），交由引擎 `auto_start: true` 统一启动并注册开机自启，默认关闭无鉴权局域网调试视频流（`STREAM_MODE=none`、`DEBUG_ENABLED=0`）。

### 前置条件

1. 将 reCamera 2002 接入可访问 MQTT 服务器的局域网（初次配置也可通过 USB `192.168.42.1` 连接）。
2. 准备好 SSH 用户 `recamera`、设备密码及 MQTT 服务器地址（`mqtt_host`）。
3. 鉴权 MQTT 服务器（可选）：填写 `mqtt_username` 前请先在交互式 SSH TTY 上强制关闭回显读取输入（失败即中止、退出或中断时恢复终端设置，并显式拒绝符号链接祖先）创建严格 `0600` 候选文件：`sudo sh -c 'set -eu; tmp=""; saved=$(stty -g); trap '\''stty "$saved" 2>/dev/null || true; rm -f "${tmp:-}"'\'' EXIT; trap '\''exit 129'\'' HUP; trap '\''exit 130'\'' INT; trap '\''exit 143'\'' TERM; for d in /userdata /userdata/local /userdata/local/apps; do [ ! -L "$d" ] || exit 1; if [ -e "$d" ]; then [ -d "$d" ] || exit 1; else mkdir "$d"; chmod 755 "$d"; fi; done; dst=/userdata/local/apps/vision-edge.mqtt.password.new; [ ! -L "$dst" ] && [ ! -d "$dst" ] || exit 1; tmp=$(umask 077 && mktemp /userdata/local/apps/.ve_pw_stage.XXXXXX); stty -echo; IFS= read -r pw; stty "$saved"; printf "\n"; printf "%s" "$pw" > "$tmp"; chmod 600 "$tmp"; mv -f "$tmp" "$dst"; tmp=""'`（输入密码后回车）。

### 故障排查

| 问题 | 解决方法 |
|------|----------|
| `K92vision-edge` 启动失败 | 通过 SSH 查看 `/var/log/vision-edge.log`，检查 `vision-edge.config.json`、`slots_json`、模型 SHA-256（`bf8a6ffaec83c512c497384b922ba292f4005f2c7dc1424c905c683d01e3bb40`）及 `mqtt_host` 连通性。 |
| 摄像头被其他应用占用 | `K92vision-edge` 会向冲突 VPSS 进程发送温和的 `SIGTERM`；如仍被占用，请先停止旧应用或重启摄像头。 |

## 步骤 2: 通过 MQTT 验证车位占用状态 {#verify_occupancy_ai_camera type=video_stream required=true verify=true}

确认摄像头已稳定向你的 MQTT 服务器发布 retained `parking.slots/1` 车位状态。

### 部署完成

- **订阅 MQTT（双平台通用）**：执行 `mosquitto_sub -h <mqtt_host> -p <mqtt_port> -t '<site_id>/parking/<camera_id>/slots' -v`（若 broker 开启鉴权，请通过 `0600` 权限的 Mosquitto 客户端选项文件传入凭据，勿在命令行使用 `-P` 暴露密码），确认 `stream_ok` 为 `true`，车辆驶入约 3 秒后变为 `occupied`、驶离约 5 秒后变回 `free`。
- **reCamera Pro**：浏览器打开 `https://<camera-ip>/` 查看应用中心运行状态与实时检测框。
- **reCamera 2002（SSH 登录摄像头）**：执行 `curl -fsS http://127.0.0.1:8099/healthz`，确认 `"status": "ok"`、`"infer_failed": false`、`"frame_stale": false` 与 `"mqtt_connected": true`；可抓取 `http://127.0.0.1:8099/snapshot.jpg` 辅助量取车位归一化顶点坐标。

### 故障排查

| 问题 | 解决方法 |
|------|----------|
| 车停进去了，状态仍是 `free` | 收紧 `slots_json` 中的车位多边形，使车身面积覆盖至少 30%（`occupied_ratio: 0.30`），随后重新运行步骤 1。 |
| 收不到 MQTT 消息 | 检查 `mqtt_host` 与 `mqtt_port`（默认 `1883`）在摄像头网段内可达，并确认 broker 鉴权凭据正确。 |
