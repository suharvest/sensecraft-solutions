## 套餐: IP 摄像头 + 识别主机 {#ip_camera_box}

保留现有出入口摄像头，由一台识别主机在现场读车牌；需要自动抬杆时再加一台 reComputer R1100 系列控制道闸。

| 设备 | 用途 |
|------|------|
| reComputer J30 / J40（Jetson Orin Nano / Orin NX，JetPack 6.2）/ RK3588 系列 / RK3576 系列 | 识别主机，任选其一 |
| 网络摄像头 | 拍摄车道画面，1080p 及以上，支持 RTSP |
| reComputer R1100 系列（R1124-10） | 道闸控制器：比对白名单、给道闸发开闸信号（可选） |
| 中间继电器 | 接在道闸控制器与道闸之间（可选） |

**部署完成后你可以：**
- 在浏览器里实时看到车牌框和最新识别结果
- 每辆车收到一条记录：车牌号、可信度和截图链接
- 白名单车辆到达时道闸自动抬杆

**前提条件：** 摄像头与识别主机在同一局域网 · 首次部署时识别主机能联网

## 步骤 1: 部署车牌识别 {#deploy_host type=docker_deploy required=true config=devices/jetson_plate.yaml}

在识别主机上安装车牌识别服务，并接入出入口摄像头。

### 前置条件

> **识别范围说明：** 部署时可在表单中选择 **车牌地区（Plate Region）**：**全球 / 北美（`global`，默认）**支持拉丁字母数字单行/双行车牌（Jetson 默认 `cct_s_v2`，RK3588 / RK3576 默认 `cct_xs_v2` 并提供 `cct_s_v2` 高精度选项）；**中国大陆（`cn`）**支持单行蓝牌（7 位）和新能源绿牌（8 位）。

1. 摄像头的 RTSP 地址（支持 H.264 或 H.265）；摄像头需要登录时，地址里带上用户名和密码。
   - 常见 RTSP 地址格式：**海康威视** `rtsp://user:pass@<ip>:554/Streaming/Channels/101`、**大华** `rtsp://user:pass@<ip>:554/cam/realmonitor?channel=1&subtype=0`、**宇视（Uniview）** `rtsp://user:pass@<ip>:554/media/video1`（NVR `/unicast/c<ch>/s0/live`）。
2. 摄像头装在距车道 3–8 米处，车牌出现在画面中下部。
3. MQTT 服务器地址：要自动抬杆时填道闸控制器的 IP（步骤 3 会在它上面安装消息服务）；只记录、不接道闸时填你已有的 MQTT 服务器地址。
4. 识别主机上 8080 端口（识别预览）和 8099 端口（状态检查）没有被其他程序占用。8080 被占用时，可以在表单里换一个预览页端口。

### 部署完成

部署最后一步会等识别服务就绪，日志显示部署成功即表示服务已在运行。在浏览器打开 `http://<主机IP>:8080/preview`（端口按表单里填的预览页端口）（本机部署时主机 IP 为 127.0.0.1），能看到实时画面；也可以在步骤 2 直接打开。

### 部署目标 {#jetson_remote type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_plate.yaml default=true}

从这台电脑通过网络部署到 reComputer J30（Jetson Orin Nano，JetPack 6.2）。

### 接线

1. Jetson 接上电源和网线，与这台电脑、摄像头在同一局域网
2. 填写 Jetson 的 IP、SSH 用户名和密码
3. 填写摄像头 RTSP 地址和 MQTT 服务器地址，站点编号、摄像头编号可保持默认
4. 点击部署；部署会先检查模组和 JetPack 版本，再下载识别模型并启动服务

### 故障排除

| 现象 | 处理 |
|------|------|
| 提示模组或 JetPack 版本不匹配 | 只支持 reComputer J30 / J40（Jetson Orin Nano / Orin NX）+ JetPack 6.2；其他 Jetson 模组请改用 RK3588 或 RK3576 主机 |
| 提示缺少 NVIDIA 容器运行时 | 在 Jetson 上运行 `sudo nvidia-ctk runtime configure --runtime=docker && sudo systemctl restart docker` 后重新部署 |
| 部署最后一步等待服务就绪超时 | 8099 端口可能被占用：把「状态端口」改成一个空闲端口（如 18099）后重新部署 |
| 摄像头没有画面 | 先用 VLC 打开 RTSP 地址；地址路径或用户名密码写错最常见 |
| 下载识别模型失败 | 确认 Jetson 能访问互联网后重新部署 |

### 部署目标 {#jetson_local type=local device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_plate.yaml}

直接在这台 reComputer J30（Jetson Orin Nano，JetPack 6.2）上部署。

### 接线

1. Jetson 接上网线，与摄像头在同一局域网
2. 填写摄像头 RTSP 地址和 MQTT 服务器地址
3. 点击部署

### 故障排除

| 现象 | 处理 |
|------|------|
| 提示模组或 JetPack 版本不匹配 | 只支持 reComputer J30 / J40（Jetson Orin Nano / Orin NX）+ JetPack 6.2 |
| 部署最后一步等待服务就绪超时 | 把「状态端口」改成一个空闲端口后重新部署 |
| 摄像头没有画面 | 先用 VLC 打开 RTSP 地址，检查路径和用户名密码 |

### 部署目标 {#j40_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_plate.yaml}

从这台电脑通过网络部署到 reComputer J40（Jetson Orin NX，JetPack 6.2）。

### 部署目标 {#j40_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_plate.yaml}

直接在这台 reComputer J40（Jetson Orin NX，JetPack 6.2）上部署。

### 部署目标 {#rk3588_remote type=remote device=recomputer_rk3588 device_name="RK3588" config=devices/rk3588_plate.yaml}

从这台电脑通过网络部署到 reComputer RK3588 系列，需要至少 2 GB 可用磁盘。

### 接线

1. RK3588 接上电源和网线，与这台电脑、摄像头在同一局域网
2. 填写 RK3588 的 IP、SSH 用户名和密码
3. 填写摄像头 RTSP 地址和 MQTT 服务器地址，站点编号、摄像头编号可保持默认
4. 点击部署；部署会先检查板载 AI 与视频解码组件，再下载识别模型并启动服务

### 故障排除

| 现象 | 处理 |
|------|------|
| 部署第一步提示缺少组件 | 使用 reComputer 出厂系统；自装系统需先安装 rknpu2 运行库、Rockchip MPP / RGA、`gstreamer1.0-plugins-bad` 和 `gstreamer1.0-rockchip` |
| 服务起不来，8080 或 8099 端口被占用 | 在表单里换一个空闲的预览页端口，或停掉占用这两个端口的程序，然后重新部署 |
| 摄像头没有画面 | 先用 VLC 打开 RTSP 地址；地址路径或用户名密码写错最常见 |
| 下载识别模型失败 | 确认设备能访问互联网后重新部署 |

### 部署目标 {#rk3588_local type=local device=recomputer_rk3588 device_name="RK3588" config=devices/rk3588_plate.yaml}

直接在这台 reComputer RK3588 系列上部署，需要至少 2 GB 可用磁盘。

### 接线

1. RK3588 接上网线，与摄像头在同一局域网
2. 填写摄像头 RTSP 地址和 MQTT 服务器地址
3. 点击部署

### 故障排除

| 现象 | 处理 |
|------|------|
| 部署第一步提示缺少组件 | 使用 reComputer 出厂系统，或先安装提示中列出的软件包 |
| 服务起不来，8080 或 8099 端口被占用 | 在表单里换一个空闲的预览页端口，或停掉占用这两个端口的程序，然后重新部署 |
| 摄像头没有画面 | 先用 VLC 打开 RTSP 地址，检查路径和用户名密码 |

### 部署目标 {#rk3576_remote type=remote device=recomputer_rk3576 device_name="RK3576" config=devices/rk3576_plate.yaml}

从这台电脑通过网络部署到 reComputer RK3576 系列，需要至少 2 GB 可用磁盘。

### 接线

1. RK3576 接上电源和网线，与这台电脑、摄像头在同一局域网
2. 填写 RK3576 的 IP、SSH 用户名和密码
3. 填写摄像头 RTSP 地址和 MQTT 服务器地址，站点编号、摄像头编号可保持默认
4. 点击部署；部署会先检查板载 AI 与视频解码组件，再下载识别模型并启动服务

### 故障排除

| 现象 | 处理 |
|------|------|
| 部署第一步提示缺少组件 | 使用 reComputer 出厂系统；自装系统需先安装 rknpu2 运行库、Rockchip MPP / RGA、`gstreamer1.0-plugins-bad` 和 `gstreamer1.0-rockchip` |
| 服务起不来，8080 或 8099 端口被占用 | 在表单里换一个空闲的预览页端口，或停掉占用这两个端口的程序，然后重新部署 |
| 摄像头没有画面 | 先用 VLC 打开 RTSP 地址；地址路径或用户名密码写错最常见 |
| 下载识别模型失败 | 确认设备能访问互联网后重新部署 |

### 部署目标 {#rk3576_local type=local device=recomputer_rk3576 device_name="RK3576" config=devices/rk3576_plate.yaml}

直接在这台 reComputer RK3576 系列上部署，需要至少 2 GB 可用磁盘。

### 接线

1. RK3576 接上网线，与摄像头在同一局域网
2. 填写摄像头 RTSP 地址和 MQTT 服务器地址
3. 点击部署

### 故障排除

| 现象 | 处理 |
|------|------|
| 部署第一步提示缺少组件 | 使用 reComputer 出厂系统，或先安装提示中列出的软件包 |
| 服务起不来，8080 或 8099 端口被占用 | 在表单里换一个空闲的预览页端口，或停掉占用这两个端口的程序，然后重新部署 |
| 摄像头没有画面 | 先用 VLC 打开 RTSP 地址，检查路径和用户名密码 |

---

## 步骤 2: 查看识别结果 {#view_host type=web_dashboard required=false config=devices/dashboard.yaml}

打开实时预览，确认摄像头画面和车牌识别都正常。

### 接线

1. 确认识别主机 IP（默认带入步骤 1 部署的主机）
2. 打开预览页面，确认能看到摄像头实时画面
3. 让一辆车开到车道上，或把车牌照片举到摄像头前，画面上应出现车牌框，旁边列出识别出的车牌号

### 部署完成

识别主机已经在读取出入口画面。

#### 快速验证

1. 一辆车开过车道，预览页面列出它的车牌号
2. 用 MQTT 客户端订阅 `<站点编号>/parking/#`，每辆车收到一条车牌记录，记录里带车牌号、可信度和截图链接
3. 要自动抬杆时，继续完成步骤 3 和步骤 4

### 故障排查

| 现象 | 处理 |
|------|------|
| 页面打不开 | 部署完成后等 30 秒再刷新；确认 IP 填的是识别主机 |
| 有画面但没有车牌框 | 车牌要出现在画面中下部（左右各留约 20%，上方约 30% 不识别）；调整摄像头角度 |
| 车牌框出现了但没有识别结果 | 同一辆车需要连续几帧读到一致的车牌才会上报；车速过快或车牌太小时把摄像头拉近 |

---

## 步骤 3: 安装道闸控制器（可选） {#gate_host type=script required=false config=devices/gate_controller.yaml}

在道闸控制器（reComputer R1100 系列）上安装消息服务和开闸服务，用于比对白名单并控制道闸。

### 接线

1. 道闸控制器接上电源和网线，与识别主机在同一局域网，并能访问互联网
2. 填写道闸控制器的 IP、SSH 用户名和密码
3. 站点编号会自动带入步骤 1 的值；道闸编号用来在开闸记录里区分不同道闸
4. 道闸输出线名：接继电器的那一路数字输出在系统里的名称，查 reComputer R1100 系列 Wiki 的数字输出（DO）章节
5. 点击部署；完成后回到步骤 1，确认 MQTT 服务器地址填的是这台道闸控制器的 IP

### 故障排除

| 现象 | 处理 |
|------|------|
| SSH 连接失败 | 确认 IP、用户名、密码正确，用 ping 测试网络 |
| 提示道闸输出线名为空 | 按 Wiki 查到线名后填写再部署 |
| 安装消息服务失败 | 道闸控制器需要能访问互联网来下载软件包 |
| 识别主机连不上消息服务 | 确认两台设备在同一局域网，道闸控制器的 1883 端口没有被防火墙拦截 |

---

## 步骤 4: 道闸接线（可选） {#wire_host type=manual required=false config=devices/gate_wiring.yaml}

把道闸控制器的数字输出经中间继电器接到道闸的「开闸」端子，导入白名单并测试一次开闸。

### 接线

1. 查 reComputer R1100 系列 Wiki，确认数字输出的类型和额定电压电流，选择线圈电压匹配的导轨式中间继电器
2. 道闸控制器的 DO 输出接继电器线圈正极，DO 公共端 / GND 接线圈负极
3. 继电器常开（NO）触点接道闸控制器的「开闸」端子，公共（COM）触点接道闸的公共端子；不要接关闸端子，关闸由道闸自己的地感或雷达负责

### 部署完成

物理接线完成后，用下面的 API 上传白名单并验证道闸服务，再在车辆测试前确认继电器动作。

1. 准备白名单 CSV，第一行必须是 `plate,label,valid_from,valid_until`（日期使用 `YYYY-MM-DD` 格式，结束日期留空表示长期有效），例如：
   ```csv
   plate,label,valid_from,valid_until
   粤B12345,员工车辆,2026-01-01,2026-12-31
   ABC1234,配送车辆,2026-01-01,
   ```
   然后上传：`curl -X PUT --data-binary @whitelist.csv http://<道闸控制器IP>:8081/whitelist`
2. 触发一次测试开闸：`curl -X POST http://<道闸控制器IP>:8081/gate/test`，继电器应吸合约 0.5 秒
3. 先用万用表或继电器指示灯确认动作正常，再让车辆开到道闸前实测

### 故障排查

| 现象 | 处理 |
|------|------|
| 上传白名单返回 400 | 返回内容会指出出错的行号；检查表头和该行格式 |
| 测试开闸时继电器不动作 | 检查 DO 接线和继电器线圈电压；确认步骤 3 填的道闸输出线名正确 |
| 继电器动作但道闸不抬杆 | 确认接的是常开（NO）触点和道闸的「开闸」端子 |
| 白名单车辆到了不抬杆 | 车牌按完全一致比对：检查白名单里的车牌号、有效期；同一车牌短时间内重复到达会被忽略 |
