## 套餐: 摄像头 + 边缘 AI 主机 {#ip_camera_box}

检测、缺件比对、尺寸测量、Modbus TCP 与 MQTT 都跑在一台边缘 AI 主机（运行 TensorRT 的 `reComputer J30` / `reComputer J40`、运行预编译 INT8 RKNN 的 `reComputer RK3588` / `reComputer RK3576`，或运行预编译 INT8 HEF 的 `reComputer R2000` Hailo-8）上。Jetson 与 Hailo 目标支持 RTSP / ONVIF 摄像头、USB 摄像头（需透传设备）或录制文件；RK3588 / RK3576 目标支持 RTSP / RTSPS 摄像头或放在 `data/` 下的录制文件（`/data/<文件名>`）。

- **模型：** 随包模型训练在 DeepPCB（裸板铜箔缺陷数据集）上，只用于跑通链路；真实工位需要用自己的图像重训。
- **已知限制：** 期望件 ROI 是画面坐标，摄像头移动后模板失效；零件倾斜或标定物与被测面不共面会让测量偏差；所有摄像头共享一份 Modbus 寄存器，逐路结果只能从 MQTT 取。
- **网络：** 摄像头对质检主机可达，PLC 能访问主机的 502 端口。RK3588 / RK3576 随包 Mosquitto 默认仅绑定 `127.0.0.1:1883` 用于本机联调；需要远程 MES 订阅时，请把 `config/config.json` 的 `mqtt.host` 指向带认证的外部 broker。

> ⚠️ **接 PLC 前：** 断流或断网后，合格信号可能不会清除，不要只凭它放行。先按步骤 3 的「接 PLC 前必读」加保护并做断网测试。

## 步骤 1: 部署质检运行时 {#deploy_assembly type=docker_deploy required=true config=devices/jetson_assembly.yaml}

下载或校验模型、准备运行时（Jetson 首次部署在设备上构建 TensorRT engine 约需五分钟；RK3588/RK3576 暂存宿主 `rknnlite` 并校验预编译 RKNN 模型；Hailo-8 检查运行环境并下载预编译 HEF），然后启动运行时与 MQTT broker。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/edge-assembly-inspection/#现场怎么部署)。

- 设备端口 1883、502、8080 空闲。
- RTSP 地址已用 VLC 测试过。

### 故障排查

> 💡 **参数与深度排障：** 尺寸测量容差、产线光源工勘与 Modbus/MQTT 输出，详见 [工程 Wiki · 参数实测与已知退化](https://wiki.seeedstudio.com/cn/solutions/edge-assembly-inspection/#性能与实测数据)。

| 现象 | 处理 |
|-------|----------|
| `Image ... is not on this device` | 确认设备能访问 `sensecraft-missionpack.seeed.cn` 后重新部署 |
| engine 构建失败（Jetson） | 确认 `/usr/src/tensorrt/bin/trtexec` 存在、磁盘有 10 GB 可用；删掉上次中断留下的 `*.engine.part` 后重试 |
| `No /dev/hailo0` 或 `libhailort.so.4.21.0 not found`（Hailo） | 检查加速卡是否插好（`lspci`/`dmesg`），把驱动、库与绑定装成 HailoRT 4.21.x（`apt-mark hold hailort hailort-pcie-driver`），且宿主 Python 为 3.11（Pi OS bookworm） |
| `librknnrt.so not found` 或 `rknnlite is not importable`（RK3588 / RK3576） | 安装 Rockchip `rknpu2` 运行时（2.3.x）并在系统 `python3` 下安装 `rknn_toolkit_lite2` 后重试 |
| 缺少 RKNN 模型或 `edge-inspection-rknn` 镜像（RK3588 / RK3576） | 确认设备可访问 `sensecraft-statics.seeed.cc` 与 `sensecraft-missionpack.seeed.cn`（离线设备请预先加载 `sensecraft-missionpack.seeed.cn/solution/edge-inspection-rknn:0.1.0@sha256:b4f107009c07e2d8e116c5488499f6ef4a5806613442679030a21e09724e7e37` 或设置 `INSPECTION_RKNN_IMAGE`，并将 `yolox_tiny_deeppcb6.rk3588.int8.calib64.normal.rknn`（sha256 `7a3128e24d7cc04ae69d296d71ad7f3e8ee12acf72e87061c13477da68689e60`）或 `yolox_tiny_deeppcb6.rk3576.int8.calib64.normal.rknn`（sha256 `95f6e7a94d488f86dc1182596efffb02a3b55d9a6db5f01368da41acedf01170`）放到本地 `assets/rk/models/` 或 SSH 路径 `/home/<用户名>/edge-inspection-assembly-rk<soc>/rk<soc>_assembly/models/`，或填写自定义 `model_url`） |
| identify 正常但 `configure(hef)` 崩（Hailo） | 在 `/etc/modprobe.d/` 里给 `hailo_pci` 加 `force_desc_page_size=4096` 并重启 |
| ONNX / HEF 校验和不符 | 删掉模型文件，重新部署让它重新下载 |
| 摄像头没有画面 | 用 VLC 测 RTSP 地址，检查路径和用户名密码 |
| 容器每 30 秒左右重启一次 | 录制文件未开循环时播放到结尾会退出，属正常 |
| 部署连不上 | 确认 SSH 可达、用户名正确（常用 `recomputer`、`nvidia` 或 `pi`） |
| Modbus 502 端口被拒 | 主机上有别的 Modbus server 占用，或容器没起来，执行 `docker logs edge-inspection-assembly-app` 查看 |

### 部署目标 {#jetson_remote type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_assembly.yaml default=true}

通过 SSH 部署到 reComputer J30（Orin Nano 8GB）。设备须为 JetPack 6.x 并装有 TensorRT dev 包、Docker 已配 NVIDIA runtime，至少 10 GB 可用磁盘。

### 部署目标 {#jetson_local type=local device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_assembly.yaml}

直接部署到当前这台 reComputer J30（Orin Nano 8GB）。要求同远程部署：JetPack 6.x 并装有 TensorRT dev 包、Docker 已配 NVIDIA runtime，至少 10 GB 可用磁盘。

### 部署目标 {#j40_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_assembly.yaml}

通过 SSH 部署到 reComputer J40（Orin NX 16GB）。设备须为 JetPack 6.x 并装有 TensorRT dev 包、Docker 已配 NVIDIA runtime，至少 10 GB 可用磁盘。

### 部署目标 {#j40_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_assembly.yaml}

直接部署到当前这台 reComputer J40（Orin NX 16GB）。要求同远程部署：JetPack 6.x 并装有 TensorRT dev 包、Docker 已配 NVIDIA runtime，至少 10 GB 可用磁盘。

### 部署目标 {#rk3588_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_assembly.yaml}

通过 SSH 部署到 reComputer RK3588（6 TOPS RKNN NPU）。设备须装有 Rockchip `rknpu2`（2.3.x）与 `rknn_toolkit_lite2`，输入为 RTSP 或 `/data/<文件名>`，至少 3 GB 可用磁盘。部署时自动拉取固定 digest 镜像 `sensecraft-missionpack.seeed.cn/solution/edge-inspection-rknn:0.1.0@sha256:b4f107009c07e2d8e116c5488499f6ef4a5806613442679030a21e09724e7e37`，并从 Seeed CDN 下载 `yolox_tiny_deeppcb6.rk3588.int8.calib64.normal.rknn`（sha256 `7a3128e24d7cc04ae69d296d71ad7f3e8ee12acf72e87061c13477da68689e60`；离线设备可预先放到 `/home/<用户名>/edge-inspection-assembly-rk3588/rk3588_assembly/models/` 或通过 `model_url` / `INSPECTION_RKNN_IMAGE` 覆盖）。

### 部署目标 {#rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_assembly.yaml}

直接部署到当前这台 reComputer RK3588（6 TOPS RKNN NPU）。自动从 Seeed CDN 下载并校验 RKNN 模型（或直接使用预先放在 `assets/rk/models/` 的文件 / 自定义 `model_url`）；其余要求同远程部署。

### 部署目标 {#rk3576_remote type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_assembly.yaml}

通过 SSH 部署到 reComputer RK3576（6 TOPS RKNN NPU）。设备须装有 Rockchip `rknpu2`（2.3.x）与 `rknn_toolkit_lite2`，输入为 RTSP 或 `/data/<文件名>`，至少 3 GB 可用磁盘。部署时自动拉取固定 digest 镜像 `sensecraft-missionpack.seeed.cn/solution/edge-inspection-rknn:0.1.0@sha256:b4f107009c07e2d8e116c5488499f6ef4a5806613442679030a21e09724e7e37`，并从 Seeed CDN 下载 `yolox_tiny_deeppcb6.rk3576.int8.calib64.normal.rknn`（sha256 `95f6e7a94d488f86dc1182596efffb02a3b55d9a6db5f01368da41acedf01170`；离线设备可预先放到 `/home/<用户名>/edge-inspection-assembly-rk3576/rk3576_assembly/models/` 或通过 `model_url` / `INSPECTION_RKNN_IMAGE` 覆盖）。

### 部署目标 {#rk3576_local type=local device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_assembly.yaml}

直接部署到当前这台 reComputer RK3576（6 TOPS RKNN NPU）。自动从 Seeed CDN 下载并校验 RKNN 模型（或直接使用预先放在 `assets/rk/models/` 的文件 / 自定义 `model_url`）；其余要求同远程部署。

### 部署目标 {#hailo_remote type=remote device=recomputer_r20_industrial device_name="reComputer R2000（Hailo-8）" config=devices/hailo_assembly.yaml}

通过 SSH 部署到带 Hailo-8 的 reComputer R2000。设备须装有 HailoRT 4.21.x、`/dev/hailo0` 存在，至少 4 GB 可用磁盘。

### 部署目标 {#hailo_local type=local device=recomputer_r20_industrial device_name="reComputer R2000（Hailo-8）" config=devices/hailo_assembly.yaml}

直接部署到当前这台带 Hailo-8 的 reComputer R2000。要求同远程部署：HailoRT 4.21.x、`/dev/hailo0` 存在，至少 4 GB 可用磁盘。

## 步骤 2: 建立尺寸标定 {#calibrate_dimension type=manual required=false config=devices/calibrate_dimension.yaml}

可选，只在需要尺寸判定时做。跳过时尺寸段报 `uncalibrated`、Modbus HR 11 = 4，不影响缺件比对。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/edge-assembly-inspection/#现场怎么部署)。

- 一个与被测面**同平面**的标定物：ArUco 标记（示例为 `DICT_4X4_50`、id 7、宽 25 mm）或已知宽度的参考物。打印的标记用卡尺量一遍。
- 一件合格品，用来核对结果。
- 步骤 1 已完成。

### 故障排查

| 现象 | 处理 |
|-------|----------|
| `check_aruco.py` 非零退出 | 用 `opencv-contrib-python-headless` 重建镜像 |
| 报 `status: uncalibrated` | 检查 `calibration.roi` 是否框住标定物，`aruco_dict` 与 `aruco_id` 是否与打印的标记一致 |
| 报 `status: not_found` | 提高对比度，或把测量 ROI 画到正确的特征上 |
| 测量结果稳定偏差百分之几 | 让标定物与被测面共面，`ref_object_width_mm` 填卡尺实测宽度 |
| 名义尺寸的件全判 NG | 量一批合格品，把 `tolerance_mm` 设在它们的离散范围之上 |

## 步骤 3: 查看判定结果 {#preview_assembly type=web_dashboard required=false config=devices/preview_assembly.yaml}

打开 8080 端口面板，查看实时计数、最近事件和带检测框与缺件 ROI 的预览。

### 部署完成

工位每帧发一条 MQTT 事件，并持续更新 Modbus 寄存器与线圈。

#### ⚠️ 接 PLC 前必读：断流保护

现在的版本在视频断流或断网后，合格信号可能不会清除；恢复后，旧画面也可能被判为合格。**不要只凭合格信号放行。**

| 线圈 0（不合格） | 线圈 1（合格） | 含义 |
|---|---|---|
| 1 | 0 | 不合格 |
| 0 | 1 | 合格，但要先确认是新结果 |
| 0 | 0 | 没有结果，不能放行 |

在 PLC 程序里加上保护。出现下面任何一种情况，都按「没有结果」处理，停机或转人工：

- Modbus 读取失败或超时。
- 心跳（HR 6–7）停止变化。
- 超过 5 秒没有新结果。

**怎么判断有没有新结果：** 心跳只说明程序在运行，画面卡住时它仍会走。Modbus 里没有表示「新结果」的寄存器，要看下面两项之一：

- MQTT 主题 `<工位名>/inspection/<流编号>/results`：每处理一帧发一条消息。每路摄像头单独计时，5 秒内 `frame_id` 没有变化，就是没有新结果。设备重启后 `frame_id` 会从 0 重新开始，所以只判断「有没有变」，不判断「有没有变大」。
- `http://<设备IP>:8080/healthz` 里的 `frames_processed`：5 秒内没有增加，就是没有新结果。它是所有摄像头的合计，只适合接一路摄像头时用。

PLC 不能直接读这两项时，由网关或上位机判断后通知 PLC；做不到就不要自动放行。RK3588 / RK3576 自带的 MQTT 服务只能在本机访问，要从外部订阅须改用外部 broker。

**断网恢复后：** `frame_id` 变化只说明有新的判定，不保证画面是最新的。先保持人工模式，核对前几件的实物与判定一致，再由人工恢复自动放行。

**断网测试（接执行机构之前做）：**

1. 断开剔除、放行等执行机构，只保留 PLC 读取信号。
2. 放一件合格品，确认线圈 1 为 1，`frame_id` 或 `frames_processed` 在变化。
3. 拔掉摄像头的网线（USB 摄像头拔 USB 线），等待至少 1 分钟。PLC 应在约 5 秒后停机或转人工，即使线圈 1 仍为 1、心跳仍在走。
4. 换上一件不合格品，再把线插回。确认 PLC 没有自动恢复放行，并人工核对前几件。
5. 恢复正常后，拔掉 PLC 与设备之间的网线。PLC 应按读取失败停机或转人工。
6. 全部通过后，再接回执行机构。

#### 快速验证

1. 打开 `http://<设备IP>:8080/healthz`，`frames_processed` 在增长、`mqtt_rejected` 为 0。
2. 执行 `mosquitto_sub -h <设备IP> -t '<工位名>/inspection/#' -C 5`（RK3588 / RK3576 随包 Mosquitto 仅监听 `127.0.0.1:1883`，请在板卡本机或通过 SSH 隧道执行 `mosquitto_sub -h 127.0.0.1 -t '<工位名>/inspection/#' -C 5`），每条事件带 `assembly`、`dimension` 段和 `verdict_reasons`。
3. 从工装上拿走一个期望件：`missing_count` 上升，`verdict` 变成 `NG`。
4. 用 Modbus 客户端连 502 端口、unit 1：Coil 0（NG）与 Coil 1（OK）互斥，HR 8 等于缺件数。

#### 配置期望件清单

在 `config/config.json` 的 `sources[]` 下为每台摄像头单独配置 `assembly` 与 `dimension` 段：

- `assembly.expected[]`：一个装配位一条，填 `class`（模型类别之一）、`roi`（该摄像头画面下归一化的 `[x1, y1, x2, y2]`）、`min_count` 和 `label`（缺件时显示的名字）。
- `dimension`：挂在看得到标定物的那一路，`calibration` 框住标定物，`measurements[]` 每项填 ROI、名义尺寸与 `tolerance_mm`。
- `rules.ng_on_defect`、`ng_on_missing`、`ng_on_extra`、`ng_on_dimension` 分别控制哪些原因判 NG。

#### 读取输出

Modbus TCP，unit 1，端口 502：

| 寄存器 | 含义 |
|---|---|
| Coil 0 / Coil 1 | NG / OK，互斥 |
| HR 0 / HR 1 | 主缺陷类别 ID / 缺陷数 |
| HR 2–5 | 主缺陷框 cx、cy、w、h，归一化 ×10000 |
| HR 6–7 | 心跳，Unix 秒的 uint32 高 / 低字 |
| HR 8 / HR 9 | 缺件数 / 多余件数 |
| HR 10 | 主测量值，毫米 ×100（长边） |
| HR 11 | 公差判定码：0 ok / 1 undersize / 2 oversize / 3 not_found / 4 uncalibrated |

`HR 10 = 0` 时先读 HR 11。MQTT 主题为 `<工位名>/inspection/<流编号>/results`，`verdict = NG` 不一定意味着 `defect_count > 0`。

#### 下一步

- 把示例期望清单换成自己的装配位，并用自己的图像重训模型。
- 生产环境接远程 MES 时，部署后把 `config/config.json` 里的 `mqtt.host` 改为带认证的外部 broker（RK3588 / RK3576 再次部署会保留非回环 `mqtt` 配置，含 `host`、`port`、自定义 `topic`、认证与 TLS；使用仅绑定本机回环地址的随包 mosquitto 时主题由部署参数写入 `<工位名>/inspection/<流编号>/results`；Jetson 与 Hailo 的随包 broker 运行在宿主机网络上用于本地调试）。
- 加摄像头就往 `sources[]` 里追加。reComputer J30 系列（Orin Nano 8GB）在关闭 MQTT 与 Modbus 时最多稳定运行 8 路 × 10 fps，带完整 I/O 时按更少路数规划；Hailo-8 加路数前先测一路。

### 故障排查

| 现象 | 处理 |
|-------|----------|
| 面板打不开 | 检查主机防火墙是否放行 8080 端口 |
| 面板能开但预览是黑的 | 看 `/healthz` 里 `frames_processed` 是否在涨，再查容器日志里的摄像头地址 |
| 线圈与寄存器对不上 | 先读寄存器，把线圈当触发信号 |
| 一开线全是 NG | 期望清单还是随包示例，按工位重建 |
| 每条事件里 `dimension.enabled` 都是 false | 该路没有 `dimension` 段，查看标定摄像头那一路的事件 |

## 步骤 4: 用 SAM2 生成期望件清单与 ROI（可选） {#annotate_sam2 type=manual required=false config=devices/annotate_with_sam2.yaml}

可选。在 GPU 工作站上用上游半自动标注工具（`tools/annotation/`）从自己的图像生成 `assembly.expected[]` 模板和 ROI profile，不用手写 ROI。这一步不在质检设备上运行。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/edge-assembly-inspection/#现场怎么部署)。

- 一台装有上游 `edge-inspection-assembly` 仓库的 GPU 工作站（`--backend otsu` 不需要 GPU，效果较弱）。
- 自己的工位图像与一份 COCO 风格的类别表。

### 故障排查

| 现象 | 处理 |
|------|------|
| SAM2 后端起不来或很慢 | 确认工作站有 GPU，或改用 `--backend otsu` 重跑 |
| 设备上的运行时拒绝生成的模板 | 把这一步产出的 `assembly.expected[]` 模板与 ROI profile 一起重新拷过去并重新加载 |
| SAM2 提不出有用的框 | 类别表补上你的零件，先手工标几个类再重跑 |

## 套餐: reCamera Pro {#recamera_pro}

检测、OK/NG 判定、Modbus TCP 与 MQTT 全部跑在 reCamera Pro 上，不需要主机。

- **已知限制：** 本套餐只做缺陷检测，不做缺件比对与尺寸测量（需要的话选「摄像头 + 边缘 AI 主机」套餐）。相机同一时刻只运行一个应用中心应用，激活本应用会停掉正在运行的应用。
- **账号：** 相机 Web 控制台的管理员凭据。
- **网络：** PLC 能访问相机的 502 端口；需要 MQTT 时准备一个 broker 地址。

> ⚠️ **接 PLC 前：** 断流或断网后，合格信号可能不会清除，不要只凭它放行。先按步骤 1 的「接 PLC 前必读」加保护并做断网测试。

## 步骤 1: 在 reCamera Pro 上部署质检节点 {#deploy_recamera_pro_assembly type=recamera_pro_app required=true config=devices/recamera_pro_assembly.yaml}

先在相机 Web 控制台的应用中心安装 `inspection-assembly`，这一步套用设置并把它设为活动应用。`/userdata` 需要约 20 MB 空间。

填写设备名称；需要把判定发到 broker 时再填 broker 地址，留空时判定仍通过 Modbus TCP 输出。

### 接线

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/edge-assembly-inspection/#现场怎么部署)。

填了 broker 时，每处理一帧向 `inspection/<设备名称>/results` 发一条 JSON 记录（QoS 0），内含判定、缺陷数、检测框与推理耗时。

#### PLC 读到的内容

Modbus TCP 端口 502、从站 1：线圈 0 是 NG、线圈 1 是 OK，保持寄存器 0–11 为类别、缺陷数、主框、心跳，以及缺件与尺寸计数。

### 部署完成

#### ⚠️ 接 PLC 前必读：断流保护

现在的版本在视频断流或断网后，合格信号可能不会清除；恢复后，旧画面也可能被判为合格。**不要只凭合格信号放行。**

| 线圈 0（不合格） | 线圈 1（合格） | 含义 |
|---|---|---|
| 1 | 0 | 不合格 |
| 0 | 1 | 合格，但要先确认是新结果 |
| 0 | 0 | 没有结果，不能放行 |

在 PLC 程序里加上保护。出现下面任何一种情况，都按「没有结果」处理，停机或转人工：

- Modbus 读取失败或超时。
- 心跳（HR 6–7）停止变化。
- 超过 5 秒没有新结果。

**怎么判断有没有新结果：** 心跳只说明程序在运行，画面卡住时它仍会走。Modbus 里没有表示「新结果」的寄存器，要看 MQTT：

- 主题 `inspection/<设备名称>/results` 每处理一帧发一条消息。5 秒内 `frame_id` 没有变化，就是没有新结果。应用重启后 `frame_id` 会从 0 重新开始，所以只判断「有没有变」，不判断「有没有变大」。
- 需要在部署时填写 broker 地址。PLC 不能直接读 MQTT 时，由网关或上位机判断后通知 PLC。没有配置 broker 就无法判断有没有新结果，不要自动放行。

**断网恢复后：** `frame_id` 变化只说明有新的判定，不保证画面是最新的。先保持人工模式，核对前几件的实物与判定一致，再由人工恢复自动放行。

**断网测试（接执行机构之前做）：**

1. 断开剔除、放行等执行机构，只保留 PLC 读取信号。
2. 放一件合格品，确认线圈 1 为 1，`frame_id` 在变化。
3. 停掉 MQTT broker，相机与 PLC 保持连接。PLC 应在约 5 秒后停机或转人工，即使线圈 1 仍为 1、心跳仍在走。
4. 恢复 broker，再拔掉相机网线，等待至少 1 分钟。PLC 应按读取失败停机或转人工。
5. 换上一件不合格品，再把网线插回。确认 PLC 没有自动恢复放行，并人工核对前几件。
6. 全部通过后，再接回执行机构。

### 故障排查

| 现象 | 处理 |
|------|------|
| 应用中心里没有这个应用 | 先在应用中心安装 `inspection-assembly` |
| 激活后另一个应用停了 | 属正常，应用中心同一时刻只运行一个应用 |
| broker 上收不到事件，但面板显示在处理帧 | 检查 broker 地址和凭据，查看状态面板的 `mqtt.last_error` |
| Modbus 502 上什么都没有 | 确认本应用是活动应用，且相机上没有别的进程占用 502 |

## 步骤 2: 确认判定真的出了设备 {#verify_recamera_pro_assembly type=manual required=true verify=true config=devices/verify_recamera_pro_assembly.yaml}

从网络上读 Modbus TCP，确认判定已输出。

1. 把相机对准工位，让板子在画面里
2. 在网络上任意一台机器读端口 502、从站 1 的线圈 0/1 与保持寄存器 0–11
3. 一秒后再读一次

两次读之间 HR 6/7 的心跳递增，且线圈 0 与线圈 1 恰有一个为 1，即通过。画面里是缺陷板时线圈 0 为 1、HR 1 是缺陷数；合格板时线圈 1 为 1、HR 1 为 0。

### 故障排查

| 现象 | 处理 |
|------|------|
| 502 连接被拒 | 确认本应用是活动应用，且没有别的进程占用该端口 |
| 心跳不递增 | 应用从相机自带 `rkipc` 的 RTSP 子码流取图，确认 `rkipc` 在运行 |
| 两个线圈都读到 0 | 第一帧尚未处理完，再读一次 |

### 后续步骤
- [查看完整工程 Wiki 与二次开发指南](https://wiki.seeedstudio.com/cn/solutions/edge-assembly-inspection/)
