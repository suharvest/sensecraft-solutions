## 套餐: 摄像头 + 边缘 AI 主机 {#ip_camera_box}

完整质检版，在 `reComputer J30` / `reComputer J40`、`reComputer R2000`（Hailo-8）或 `reComputer RK3588` / `reComputer RK3576` 上运行缺陷检测、缺件比对、ArUco 尺寸测量、Modbus TCP 502、MQTT 与 HTTP 8080 面板。

- **合规与模型：** 开箱仅预置 DeepPCB 演示权重（不含 NEU-DET），真实产线通过 SenseCraft 上位机一键推送自有模型与 ROI（步骤 3）。
- **机位与网络：** 建模板前先固定相机，保持 502/1883/8080 端口空闲。

> ⚠️ **接 PLC 前：** 0.2.3 之前的版本在断流或断网后，合格信号可能不会清除，坏画面也可能被判为合格，请先升级。镜头被挡时，只要画面上叠加了时间或文字，仍会判为合格，请在摄像头上关掉叠加。先按步骤 3 的「接 PLC 前必读」加保护并做断网测试。

## 步骤 1: 部署质检运行时 {#deploy_assembly type=docker_deploy required=true config=devices/jetson_assembly.yaml}

下载或校验模型、准备运行时（Jetson 首次部署在设备上构建 TensorRT engine 约需五分钟；RK3588/RK3576 暂存宿主 `rknnlite` 并校验预编译 RKNN 模型；Hailo-8 检查运行环境并下载预编译 HEF），然后启动运行时与 MQTT broker。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/edge-assembly-inspection/#现场怎么部署)。

- 设备端口 1883、502、8080 空闲。
- 主质检相机地址（`source_uri`，RTSP 地址先用 VLC 测试通过）；需要尺寸测量时准备第二路相机地址（`dimension_source_uri`，画面同时包含被测件与共面 ArUco 标定物）。
- **各平台支持的视频输入：** Jetson（`reComputer J30 / J40`）与 Hailo-8（`reComputer R2000`）支持 RTSP/ONVIF 摄像头、USB 摄像头（需透传 `/dev/videoN`）或 `/data/<文件名>` 录制文件；`reComputer RK3588 / RK3576` 仅支持 RTSP/RTSPS 摄像头或放在 `data/` 下的录制文件（`/data/<文件名>`，不支持 USB 摄像头）。
- **reComputer J30 / J40：** JetPack 6.x 并装有 TensorRT dev 包（`/usr/src/tensorrt/bin/trtexec`）、Docker 已配 NVIDIA runtime，至少 10 GB 可用磁盘。
- **reComputer R2000（Hailo-8）：** Raspberry Pi OS bookworm（Python 3.11）、HailoRT 4.21.x 及其 Python 绑定（`apt-mark hold hailort hailort-pcie-driver`）、`/dev/hailo0` 存在、已为 `hailo_pci` 配置 `force_desc_page_size=4096`，至少 4 GB 可用磁盘。

### 故障排查

> 💡 **参数与深度排障：** 尺寸测量容差、产线光源工勘与 Modbus/MQTT 输出，详见 [工程 Wiki · 参数实测与已知退化](https://wiki.seeedstudio.com/cn/solutions/edge-assembly-inspection/#性能与实测数据)。

| 现象 | 处理 |
|-------|----------|
| `Image ... is not on this device` | 确认设备能访问 `sensecraft-missionpack.seeed.cn` 后重新部署 |
| engine 构建失败（Jetson） | 确认 `/usr/src/tensorrt/bin/trtexec` 存在、磁盘有 10 GB 可用；删掉上次中断留下的 `*.engine.part` 后重试 |
| `No /dev/hailo0` 或 `libhailort.so.4.21.0 not found`（Hailo） | 检查加速卡是否插好（`lspci`/`dmesg`），把驱动、库与绑定装成 HailoRT 4.21.x（`apt-mark hold hailort hailort-pcie-driver`），且宿主 Python 为 3.11（Pi OS bookworm） |
| `librknnrt.so not found` 或 `rknnlite is not importable`（RK3588 / RK3576） | 安装 Rockchip `rknpu2` 运行时（2.3.x）并在系统 `python3` 下安装 `rknn_toolkit_lite2` 后重试 |
| 缺少 RKNN 模型或 `edge-inspection-rknn` 镜像（RK3588 / RK3576） | 确认设备可访问 `sensecraft-statics.seeed.cc` 与 `sensecraft-missionpack.seeed.cn`（离线设备按步骤 3 的「离线设备」加载镜像；并将 `yolox_tiny_deeppcb6.rk3588.int8.calib64.normal.rknn`（sha256 `7a3128e24d7cc04ae69d296d71ad7f3e8ee12acf72e87061c13477da68689e60`）或 `yolox_tiny_deeppcb6.rk3576.int8.calib64.normal.rknn`（sha256 `95f6e7a94d488f86dc1182596efffb02a3b55d9a6db5f01368da41acedf01170`）放到本地 `assets/rk/models/` 或 SSH 路径 `/home/<用户名>/edge-inspection-assembly-rk<soc>/rk<soc>_assembly/models/`，或填写自定义 `model_url`） |
| `libhailort.so.4 not found` 或 `Python binding ... was not found`（Hailo） | 运行镜像使用宿主机的 HailoRT 文件与 Python 3.11：请使用 Raspberry Pi OS bookworm 并安装 HailoRT 4.21 软件包（trixie 自带 Python 3.13） |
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

通过 SSH 部署到 reComputer RK3588（6 TOPS RKNN NPU）。设备须装有 Rockchip `rknpu2`（2.3.x）与 `rknn_toolkit_lite2`，输入为 RTSP 或 `/data/<文件名>`，至少 3 GB 可用磁盘。部署时自动拉取固定 digest 镜像 `sensecraft-missionpack.seeed.cn/solution/edge-inspection-rknn:0.2.3`，并从 Seeed CDN 下载 `yolox_tiny_deeppcb6.rk3588.int8.calib64.normal.rknn`（sha256 `7a3128e24d7cc04ae69d296d71ad7f3e8ee12acf72e87061c13477da68689e60`；离线设备可预先放到 `/home/<用户名>/edge-inspection-assembly-rk3588/rk3588_assembly/models/` 或通过 `model_url` / `INSPECTION_RKNN_IMAGE` 覆盖）。

### 部署目标 {#rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_assembly.yaml}

直接部署到当前这台 reComputer RK3588（6 TOPS RKNN NPU）。自动从 Seeed CDN 下载并校验 RKNN 模型（或直接使用预先放在 `assets/rk/models/` 的文件 / 自定义 `model_url`）；其余要求同远程部署。

### 部署目标 {#rk3576_remote type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_assembly.yaml}

通过 SSH 部署到 reComputer RK3576（6 TOPS RKNN NPU）。设备须装有 Rockchip `rknpu2`（2.3.x）与 `rknn_toolkit_lite2`，输入为 RTSP 或 `/data/<文件名>`，至少 3 GB 可用磁盘。部署时自动拉取固定 digest 镜像 `sensecraft-missionpack.seeed.cn/solution/edge-inspection-rknn:0.2.3`，并从 Seeed CDN 下载 `yolox_tiny_deeppcb6.rk3576.int8.calib64.normal.rknn`（sha256 `95f6e7a94d488f86dc1182596efffb02a3b55d9a6db5f01368da41acedf01170`；离线设备可预先放到 `/home/<用户名>/edge-inspection-assembly-rk3576/rk3576_assembly/models/` 或通过 `model_url` / `INSPECTION_RKNN_IMAGE` 覆盖）。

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
| `check_aruco.py` 非零退出 | 只有 Jetson 的镜像带这个脚本。Jetson 上失败时，用 `opencv-contrib-python-headless` 重建镜像 |
| 报 `status: uncalibrated` | 检查 `calibration.roi` 是否框住标定物，`aruco_dict` 与 `aruco_id` 是否与打印的标记一致 |
| 报 `status: not_found` | 提高对比度，或把测量 ROI 画到正确的特征上 |
| 测量结果稳定偏差百分之几 | 让标定物与被测面共面，`ref_object_width_mm` 填卡尺实测宽度 |
| 名义尺寸的件全判 NG | 量一批合格品，把 `tolerance_mm` 设在它们的离散范围之上 |

## 步骤 3: 查看判定结果 {#preview_assembly type=web_dashboard required=false config=devices/preview_assembly.yaml}

打开 8080 端口页面，查看带检测框与缺件 ROI 的实时预览。页面同时显示运行状态和最近的判定；原始数据在 `/healthz` 和 `/events`。

### 部署完成

工位每帧发一条 MQTT 事件，并持续更新 Modbus 寄存器与线圈。

#### ⚠️ 接 PLC 前必读：断流保护

视频断流、画面晚到或画面无效时，0.2.3 版会清除合格信号：超过 5 秒没有新结果，两个线圈都变为 0。旧版不会，请先按下面的「从旧版升级」更新。

| 线圈 0（不合格） | 线圈 1（合格） | 含义 |
|---|---|---|
| 1 | 0 | 不合格 |
| 0 | 1 | 合格 |
| 0 | 0 | 没有结果，不能放行 |

只看这两个线圈。不要用 HR 1（缺陷数）为 0 判断合格，断流时它也可能是 0。用视频文件测试时，文件放完后两个线圈也会变为 0。

程序退出或网线断开时，设备没法清除信号，PLC 里仍要加保护。出现下面任何一种情况，都停机或转人工：

- Modbus 读取失败或超时。
- 心跳（HR 6–7）停止变化。
- 两个线圈都是 0。

**摄像头设置：**

- 关键帧间隔（I 帧间隔）设为 1 到 2 秒。例如 10 帧/秒时设为 10 到 20。设得太长，刚连上时可能用到几秒前的旧画面。
- 关闭「智能编码」（H.264+、H.265+、Smart 等名称）和逐行刷新。
- **关闭画面上叠加的时间和文字。** 镜头被挡或黑屏时，只要画面上还有时间条，就仍会判为合格。
- 分辨率不超过 1920×1080，视频用 TCP 传输（默认就是）。
- 帧率不低于 1 帧/秒，否则一直没有结果。
- H.264 的档次选 Main 或 High，不要选 Baseline，否则可能反复重连。

H.264 和 H.265 都可以用。

**没检出缺陷不等于画面正常。** 全黑、全灰或一片空白的画面不会判合格，但模糊、没对准、没有工件或只挡住一部分时，仍可能判为合格。自动放行前，要另外确认工件到位、画面清晰。

**断网测试（接执行机构之前做）：**

1. 断开剔除、放行等执行机构，只保留 PLC 读取信号。
2. 放一件合格品，确认线圈 1 为 1。
3. 拔掉摄像头的网线（USB 摄像头拔 USB 线）。10 秒内两个线圈都应变为 0，PLC 停机或转人工。
4. 换上一件不合格品，再把线插回。线圈 1 不应变为 1，恢复后线圈 0 变为 1。
5. 恢复正常后，拔掉 PLC 与设备之间的网线。PLC 应按读取失败停机或转人工。
6. 全部通过后，再接回执行机构。

#### 从旧版升级

0.2.3 之前的版本都受影响，已发布的有：`edge-inspection-assembly-jetson:0.1.0-dev`、`edge-inspection-assembly-rpi-hailo` 的 `0.1.0-dev`、`0.2.0` 和 `0.2.1`、`edge-inspection-rknn:0.1.0`。断流后合格信号可能不清除，恢复后旧画面或坏画面可能判为合格。Jetson、Hailo-8、RK3588 和 RK3576 都要升级。

1. 让 PLC 停机或转人工。
2. 检查接收 MQTT 的程序：只有 `verdict` 为 `OK` 才算合格。0.2.3 在画面无效时会发 `PENDING`。
3. 如果设置过 `INSPECTION_IMAGE` 或 `INSPECTION_RKNN_IMAGE`，先删掉，否则还会用旧镜像。它可能在部署目录的 `.env` 文件里，也可能在系统环境变量里。
4. 重新部署本方案。
5. 打开 `http://<设备IP>:8080/healthz`，确认 `version` 是 `0.2.3`。
6. 打开 `http://<设备IP>:8080/` 的预览，确认检测区还对着原来的位置。摄像头在左边设置了裁剪时，0.2.3 可能多显示左边一条，检测区会偏，最多约 3%，程序不会提示。偏了就重新设置检测区。
7. 重做上面的断网测试，再恢复自动放行。

**重新部署会保留你的设置：** 手动加的摄像头、自己的模型和类别、判定规则、外部 broker 都不变，只更新部署页面上填的那一路摄像头和页面上的选项。部署前会把 `config/config.json` 备份到部署目录的 `config-backup/`，保留最近 5 份。备份里有摄像头密码，只有部署时用的账号能读。

遇到下面的情况，部署会在改动设备之前停下，并说明原因：

- `config.json` 损坏。提示里有备份的位置和恢复命令。
- 自己的模型文件不见了，或者模型的类别数和 `classes` 对不上。
- Jetson 和 Hailo-8 远程部署时，镜像下载失败。

**停下后，旧程序还在不在运行：**

- 从电脑远程部署，遇到上面这些情况：继续运行。
- 从电脑远程部署，但在之后的步骤失败（例如 RK3588 / RK3576 下载镜像失败，或流编号重复）：已经停止，不会自动恢复。
- 直接在设备上部署：一开始就已停止，不会自动恢复。

程序停止期间，PLC 会读取失败。排除问题后重新部署即可恢复。

接多路摄像头时，线圈的含义变了：旧版只表示最近判定的那一路，0.2.3 表示整个工位。任一路不合格，线圈 0 为 1；有一路断流，就不会给出合格。

需要退回旧版时，在部署目录的 `.env` 里把上面的变量设为旧镜像地址，重新部署，并改回旧版的 PLC 保护。

#### 离线设备

设备不能联网时，从一台电脑远程部署。只准备应用里的「离线包」还不够，镜像要另外加载一次：

1. 电脑联网时，在应用的「离线包」里准备这一步，选对设备型号，并填好与部署时相同的参数。
2. 在电脑上下载镜像并存成文件，镜像名见下表：

   ```bash
   docker pull --platform linux/arm64 <镜像名>
   docker save -o inspection.tar <镜像名>
   ```

3. 把 `inspection.tar` 复制到设备上，运行 `docker load -i inspection.tar`。
4. 在设备部署目录的 `.env` 文件里加一行 `<变量名>=<镜像名>`。没有这个目录和文件就先建好。
5. 在应用里部署。

| 设备 | 变量名 | 镜像名 |
|---|---|---|
| Jetson | `INSPECTION_IMAGE` | `sensecraft-missionpack.seeed.cn/solution/edge-inspection-assembly-jetson:0.2.3` |
| Hailo-8 | `INSPECTION_IMAGE` | `sensecraft-missionpack.seeed.cn/solution/edge-inspection-assembly-rpi-hailo:0.2.3` |
| RK3588 / RK3576 | `INSPECTION_RKNN_IMAGE` | `sensecraft-missionpack.seeed.cn/solution/edge-inspection-rknn:0.2.3` |

部署目录在设备用户的主目录下：Hailo-8 是 `~/edge-inspection-assembly-hailo/hailo_assembly`、Jetson 是 `~/edge-inspection-assembly/jetson_assembly`、RK3576 是 `~/edge-inspection-assembly-rk3576/rk3576_assembly`、RK3588 是 `~/edge-inspection-assembly-rk3588/rk3588_assembly`。

以后升级时，重新准备离线包，加载新镜像，并改掉这一行。

#### 快速验证

**A. 开箱链路验收（随包 DeepPCB 演示权重与示例模板）：**

1. 打开 `http://<设备IP>:8080/` 与 `http://<设备IP>:8080/healthz`：确认 MJPEG 预览正常加载并叠加缺件 ROI，`frames_processed` 在增长、`mqtt.rejected` 为 0（输入已知含缺陷的 DeepPCB 兼容裸板样本时会显示检测框；合格板或非裸板装配体无检测框属正常）。
2. 执行 `mosquitto_sub -h <设备IP> -t '<工位名>/inspection/#' -C 5`（RK3588 / RK3576 随包 Mosquitto 仅监听 `127.0.0.1:1883`，请在板卡本机或通过 SSH 隧道执行 `mosquitto_sub -h 127.0.0.1 -t '<工位名>/inspection/#' -C 5`）：确认每路流均正常发布包含 `verdict`、`verdict_reasons`、`assembly` 与 `dimension` 的事件。
3. 用 Modbus TCP 客户端连 502 端口、从站 1：确认 Coil 0（NG）与 Coil 1（OK）互斥且 HR 6/7 心跳递增。多路时线圈表示整个工位，寄存器只写其中一路（有不合格时写不合格的那一路），所以将 Modbus HR 8（`assembly.missing_count`）或 HR 10/11（测量值 mm ×100 / 公差判定码）与 MQTT 逐项比对时，请**仅启用单路输入**验证；多路并发时请按具体主题 `<工位名>/inspection/<流编号>/results` 单独验收各路 MQTT 事件。

**B. 真实产线缺件验收（按下方步骤替换为自有重训模型与 `assembly.expected[]` 模板后执行）：**

4. 模型类别是零件时，在完整 `config.json` 中把 `rules.ng_on_defect` 设为 `false`：随包默认值 `true` 会把检测到的每个零件都算作缺陷，合格件永远不会判 OK。仅启用装配质检单路（或按该路独立 MQTT 主题核对），在固定机位下放入合格装配体并确认所有期望槽位匹配（`missing_count = 0`）且 `verdict` 为 `OK`；拿走一个期望件后，确认 `missing_count` 上升、`verdict` 翻转为 `NG` 且 Modbus HR 8 等于 `missing_count`。

#### 替换模型与配置期望件清单 / ROI

**推荐方式——SenseCraft 上位机一键推送：**

优先使用 **SenseCraft 上位机** 一键推送自有产线重训模型（reComputer J30 / J40 用 `.engine`、reComputer R2000 Hailo-8 用 `.hef`；RK3588 / RK3576 请按下文手动替换模型），并同步下发 `assembly.expected[]` 期望件清单、ArUco 标定 ROI 与 `measurements[]` 尺寸公差。开箱仅预置 DeepPCB 裸板铜箔缺陷演示权重（详见 `LICENSES.md`），不含 NEU-DET 权重。

**高级回退——手动替换模型 / 配置与离线脚本：**

离线环境或脚本自动化场景下，可在当前部署目录手动替换模型并编辑 `config/config.json`：

- **各平台部署目录与 Compose 项目名：**
  - **reComputer J30 / J40：** 远程 SSH `~/edge-inspection-assembly/jetson_assembly`，本地 `assets/jetson`（或 `.`），项目名 `edge_inspection_assembly`。
  - **reComputer R2000（Hailo-8）：** 远程 SSH `~/edge-inspection-assembly-hailo/hailo_assembly`，本地 `assets/rpi-hailo`（或 `.`），项目名 `edge_inspection_assembly_hailo`。
  - **reComputer RK3588 / RK3576：** 远程 SSH `~/edge-inspection-assembly-rk3588/rk3588_assembly` 或 `~/edge-inspection-assembly-rk3576/rk3576_assembly`，本地 `assets/rk`（或 `.`），项目名 `edge_inspection_assembly_rk3588` 或 `edge_inspection_assembly_rk3576`。
- **手动替换模型：**
  - **reComputer J30 / J40：** 将自训 YOLOX `.onnx` 放入 `models/`，在 Jetson 上构建 FP16 TensorRT 引擎（`/usr/src/tensorrt/bin/trtexec --onnx=models/<模型名>.onnx --saveEngine=models/<模型名>.engine --fp16 --skipInference --builderOptimizationLevel=3`），并在 `config/config.json` 中更新 `model.path`（`/models/<模型名>.engine`）与 `classes[]`。
  - **reComputer R2000（Hailo-8）：** 将与 HailoRT 4.21.x 兼容的 INT8 `.hef`（DFC 3.31.x 编译）放入 `models/`，并在 `config/config.json` 中更新 `model.path`（`/models/<模型名>.hef`）与 `classes[]`。
  - **reComputer RK3588 / RK3576：** 将对应板卡 `.rknn` 放入 `models/`（部署页面上的 `model_url` 只用来换自带模型的下载地址，不能填自己的模型），并在 `config/config.json` 中更新 `model.path`（`/models/<模型名>.rknn`）与 `classes[]`。
- **期望件清单与尺寸配置：** 编辑 `config/config.json` 的 `sources[]`（或使用步骤 4 离线 SAM2 脚本生成 `assembly.expected[]`）：
  - `assembly.expected[]`：一个装配位一条，填 `class`（与 `classes[]` 一致）、`roi`（归一化 `[x1, y1, x2, y2]`）、`min_count` 与 `label`。
  - `dimension`：挂在看得到 ArUco 标定物的那一路，`calibration` 框住标定物，`measurements[]` 每项填 ROI、名义尺寸与 `tolerance_mm`。
  - `rules.ng_on_defect`、`ng_on_missing`、`ng_on_extra`、`ng_on_dimension` 分别控制哪些原因判 NG。只有模型类别是缺陷时才保留 `ng_on_defect` 为 `true`。
- **重载生效与复验：** 在上述对应部署目录执行 `docker compose -p <项目名> restart inspection`（分别对应 `edge_inspection_assembly`、`edge_inspection_assembly_hailo`、`edge_inspection_assembly_rk3588` 或 `edge_inspection_assembly_rk3576`；若同时修改了环境变量，请改用 `up -d --force-recreate inspection`），随后复查 `http://<设备IP>:8080/healthz` 与 `docker logs --tail 30 edge-inspection-assembly-app`，确认新模型成功加载且 `frames_processed` 持续递增。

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

`verdict` 为 `OK`、`NG` 或 `PENDING`，**只有 `OK` 是合格**。`PENDING` 表示没有结果（例如画面无效），按没有检验处理，原因在 `pending_reason`。不能写成「不是 `NG` 就合格」。断流时不会发新消息，要自己判断超时。接多路时，`seconds_since_last_message` 要按每一路分别计：

```python
def is_good(event, seconds_since_last_message):
    return seconds_since_last_message <= 5 and event["verdict"] == "OK"
```

#### 下一步

- 产线上线前，通过 SenseCraft 上位机一键推送（或上述手动回退方式）替换随包 DeepPCB 演示模型与示例期望清单。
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

## 步骤 4: 用 SAM2 生成期望件清单与 ROI（可选离线回退） {#annotate_sam2 type=manual required=false config=devices/annotate_with_sam2.yaml}

可选离线回退方案。常规配置优先使用步骤 3 的 SenseCraft 上位机一键推送；需在 GPU 工作站离线批量生成 `assembly.expected[]` 模板与 ROI profile 时使用本步骤（`tools/annotation/`）。本步骤不在质检设备上运行。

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

轻量工业缺陷检测单机版，直接跑在 reCamera Pro 机载 NPU 上（免主机），输出 Modbus TCP 502 与可选 MQTT。**不含缺件比对与 ArUco 尺寸测量**（这两项请选边缘 AI 主机完整版）。

- **交付与合规：** 签名 `inspection-assembly` 通过应用中心或出厂预装交付；开箱仅预置 DeepPCB 演示权重（不含 NEU-DET）。模型包含在应用内，随应用更新更换。

> ⚠️ **接 PLC 前：** 断流或断网后，合格信号可能不会清除，不要只凭它放行。使用 H.265 摄像头时，坏画面也可能被判为合格，请改用 H.264。先按步骤 1 的「接 PLC 前必读」加保护并做断网测试。

## 步骤 1: 在 reCamera Pro 上部署质检节点 {#deploy_recamera_pro_assembly type=recamera_pro_app required=true config=devices/recamera_pro_assembly.yaml}

配置并激活 reCamera Pro 上的签名 `inspection-assembly` 应用，启用 Modbus TCP 502 与可选外部 MQTT 上报。

### 前置条件

- **签名包交付：** 在相机 Web 控制台的**应用中心**安装签名的 `inspection-assembly` 应用包（0.1.4 或更高版本；或使用已出厂预装的整机）。`/userdata` 需保留约 20 MB 可用空间。模型包含在应用包内。
- **单应用互斥：** 应用中心同一时刻只运行一个应用，激活 `inspection-assembly` 会自动停止当前运行中的其他应用。
- **参数填写：** 填写 `device_name`（写入事件 payload 与主题 `inspection/<设备名称>/results`）；仅需 Modbus TCP 时 `mqtt_host` 留空，需向 MES 转发事件时填写外部 broker 地址。

### 接线

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/edge-assembly-inspection/#现场怎么部署)。

配置外部 broker 后，每处理一帧向 `inspection/<设备名称>/results` 发一条 JSON 记录（QoS 0），包含 OK/NG 判定、缺陷数、检测框与推理耗时。

#### PLC 读到的内容

Modbus TCP 端口 502、从站 1：线圈 0 为 NG、线圈 1 为 OK（互斥），保持寄存器 HR 0–7 依次为主缺陷类别、缺陷数、主缺陷框（`cx, cy, w, h` ×10000）与 Unix 秒心跳。HR 8–10 保持为 0，HR 11 为 4（未标定），因为 reCamera Pro 轻量单机版不含缺件比对与 ArUco 尺寸测量。

#### 更换模型

模型包含在签名的 `inspection-assembly` 应用内，为 DeepPCB 演示模型（详见 `LICENSES.md`）。要更换模型，请在相机**应用中心**安装包含新模型的应用版本。更新时应用会重启，检测会中断。

SenseCraft 上位机不能向 reCamera Pro 推送模型。要使用自有重训模型，请选「摄像头 + 边缘 AI 主机」套餐。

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

**相机设为 H.265 时，坏画面可能被判为合格。** `inspection-assembly` 0.1.6 实测：相机设为 H.265 时，750 帧里有 567 帧是坏的。更早的版本也按受影响处理。模型在坏画面上找不到缺陷，就会输出合格。接 PLC 前先改好相机的视频设置：

- 摄像头的视频编码改为 **H.264**，关闭「智能编码」（H.264+、H.265+、Smart 等名称）和逐行刷新。
- 关键帧间隔（I 帧间隔）设为 1 到 2 秒。例如 10 帧/秒时设为 10 到 20。
- 分辨率不超过 1920×1080。

**没检出缺陷不等于画面正常。** 改用 H.264 后，镜头被挡、画面全黑、模糊或没对准时，仍可能判为合格。自动放行前，要另外确认工件到位、画面清晰。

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
| 应用中心里没有 `inspection-assembly` | 先在相机 Web 控制台应用中心安装签名发布包（或确认设备为出厂预装版本） |
| 激活后另一个应用停了 | 属正常，应用中心同一时刻只运行一个应用 |
| broker 上收不到事件，但面板显示在处理帧 | 检查外部 broker 地址、凭据及相机状态面板中的 `mqtt.last_error` |
| Modbus 502 上什么都没有 | 确认 `inspection-assembly` 为当前活动应用，且相机上无其他进程占用 502 端口 |

## 步骤 2: 确认判定真的出了设备 {#verify_recamera_pro_assembly type=manual required=true verify=true config=devices/verify_recamera_pro_assembly.yaml}

确认 NG/OK 判定已通过 Modbus TCP 502 送出相机。

1. 让相机先后拍到一块缺陷板和一块合格板。
2. 在同网段任意机器上，每块板都读取 `<相机IP>:502`、从站 1 的线圈 0/1 与保持寄存器 HR 0–11，间隔 1 秒读两次。

**通过标准：** HR 6/7 心跳递增，缺陷板仅线圈 0（NG）为 1，合格板仅线圈 1（OK）为 1。逐项数值见下方；配置了外部 broker 时还需验收 MQTT。

### 接线

- **心跳：** 两次读取间 HR 6/7 递增。
- **线圈：** 线圈 0 与线圈 1 始终互斥。
- **缺陷板：** 线圈 0 = 1、线圈 1 = 0 且 HR 1 > 0。
- **合格板：** 线圈 0 = 0、线圈 1 = 1 且 HR 1 = 0。
- **预留寄存器：** 两块板上 HR 8–10 均为 0，HR 11 均为 4（未标定，单机缺陷版）。

#### MQTT 验收（配置了外部 broker 时）

分别在缺陷板与合格板上执行 `mosquitto_sub -h <brokerIP> -t 'inspection/<设备名称>/results' -C 5`，确认每处理一帧收到一条 JSON 记录：`verdict` 与线圈 0/1（NG/OK）一致、`defect_count` 与 HR 1 一致，且 payload 包含有效的 `detections` 与 `inference_time_ms`。

#### 应用更新后

应用更新可能带来新模型。请重做 Modbus 验收；使用 broker 时也重做 MQTT 验收。

### 故障排查

| 现象 | 处理 |
|------|------|
| 502 连接被拒 | 确认 `inspection-assembly` 为活动应用，且没有别的进程占用 502 端口 |
| 心跳不递增 | 应用从相机自带 `rkipc` 的 RTSP 子码流取图，确认 `rkipc` 正在运行 |
| 两个线圈都读到 0 | 第一帧尚未处理完，等待 1 秒后再读一次 |
| Modbus 正常但 MQTT 收不到消息 | 核对外部 broker 地址、端口、凭据以及相机到 broker 的网络连通性 |

### 后续步骤
- [查看完整工程 Wiki 与二次开发指南](https://wiki.seeedstudio.com/cn/solutions/edge-assembly-inspection/)
