## 套餐: IP 摄像头 + 边缘 AI 主机 {#ip_camera_box}

边缘 AI 主机（运行 TensorRT FP16 的 `reComputer J40` / `reComputer J30`、运行预编译 YOLOX-Tiny INT8 RKNN 的 `reComputer RK3588` / `reComputer RK3576`，或运行预编译 INT8 HEF 的 `reComputer R2000` Hailo-8）拉取摄像头的 RTSP 流做表面缺陷检测，判定输出到 Modbus TCP 与 MQTT，PLC 可选接入。

- **摄像头：** 任意对着钢带或工件取景的 RTSP 摄像头，准备好带用户名密码的 RTSP 地址并先用 VLC 测过。
- **随附模型仅供验证：** 本步骤默认安装的模型用 NEU-DET 训练，该数据集未查到正式许可。可用来验证相机、PLC 和 MQTT 链路；商用前需换成用自有产线图像训练的模型（需要定制训练可联系我们）。crazing 类精度在六类中最低，调阈值无法改善；帧级误报须用自己的产线图像测。
- **网络：** PLC 能访问设备的 502（Modbus）端口。RK3588 / RK3576 随包 Mosquitto 默认仅绑定 `127.0.0.1:1883` 用于本机联调；需要远程 MES 订阅时，请把 `config/config.json` 的 `mqtt.host` 指向带认证的外部 broker。

> ⚠️ **接 PLC 前：** 0.2.3 之前的版本在断流或断网后，合格信号可能不会清除，坏画面也可能被判为合格，请先升级。镜头被挡时，只要画面上叠加了时间或文字，仍会判为合格，请在摄像头上关掉叠加。先按步骤 2 的「接 PLC 前必读」加保护并做断网测试。

## 步骤 1: 部署表面质检 {#deploy_inspection type=docker_deploy required=true config=devices/jetson_inspection.yaml}

将检测器部署到你的边缘 AI 主机。Jetson Orin 首次部署需在设备上构建 TensorRT engine，预留约 10 分钟；Rockchip RK3588/RK3576 与 reComputer R2000（Hailo-8）直接校验预编译模型，无需设备上构建。

### 前置条件

1. **Jetson（reComputer J40 / J30）：** 部署时从 CDN 下载所选检测器的 ONNX（默认 `yolox_tiny_neu6.onnx`）并校验 sha256（离线设备可预先放到 `~/edge-inspection-surface/jetson_inspection/models/`）。判定阈值默认 `0.35`（按 `yolox` 标定，切换 `dfine`/`rtdetrv2` 后需按产线图像微调）。
2. **Rockchip NPU（reComputer RK3588 / RK3576）：** 通过固定 digest 的共享运行镜像 `sensecraft-missionpack.seeed.cn/solution/edge-inspection-rknn:0.2.3`（`INSPECTION_MODE=surface`，可通过 `INSPECTION_RKNN_IMAGE` 覆盖）运行默认 `yolox_tiny_neu6` INT8 RKNN 模型。请先安装 Rockchip `rknpu2`（2.3.x）与系统 `python3` 下的 `rknn_toolkit_lite2`。部署时自动拉取共享镜像，并从 Seeed CDN 下载对应板卡模型（`yolox_tiny_neu6.rk3588.int8.calib64.normal.rknn`，sha256 `a71ac7802f789e706e7ab4db2994fdb87c6e1570c5bb0c8c30242370ef0a18e4`；或 `yolox_tiny_neu6.rk3576.int8.calib64.normal.rknn`，sha256 `5cb9f4b39457298ca65ff819696c43a845b4b44c6899ca8f3f231f0d92499978`）——离线设备可预先放到本地 `assets/rk/models/` 或 SSH 路径 `/home/<用户名>/edge-inspection-surface-rk<soc>/rk<soc>_inspection/models/`，或通过可选参数 `model_url` 指定内网镜像地址。
3. **Hailo-8（reComputer R2000）：** 部署时从 CDN 下载预编译 HEF（默认 `yolox_tiny_neu6_o1.hef`，仅支持 `yolox`；离线设备可预先放到 `~/edge-inspection-surface/hailo_inspection/models/`）。部署前先配置驱动参数 `echo 'options hailo_pci force_desc_page_size=4096' | sudo tee /etc/modprobe.d/hailo.conf` 并重启。

### 故障排查

| 现象 | 处理 |
|-------|----------|
| engine 构建报 `Static model does not take explicit shapes`（Jetson） | 用上游 `build_engine.sh` 手工构建时设 `TRT_STATIC_SHAPE=true` |
| engine 构建失败或中途停下（Jetson） | 确认 `/usr/src/tensorrt/bin/trtexec` 存在、磁盘有 10 GB 可用；删掉残留的 `.part` 文件后重试 |
| 容器里 `numpy.core.multiarray` 或 `cv2` 导入失败（Jetson） | 只挂载宿主的 `/usr/lib/python3.10/dist-packages/tensorrt`，不要挂整个 `dist-packages` |
| 部署停在 `libhailort.so.4.21.0 not found` 或 `force_desc_page_size`（Hailo） | 安装 HailoRT 4.21.x（`apt-mark hold hailort hailort-pcie-driver`），按前置条件第 3 条加 modprobe 参数并重启 |
| `librknnrt.so not found` 或 `rknnlite is not importable`（RK3588 / RK3576） | 安装 Rockchip `rknpu2` 运行时（2.3.x）并在系统 `python3` 下安装 `rknn_toolkit_lite2` 后重试 |
| 缺少 RKNN 模型或 `edge-inspection-rknn` 镜像（RK3588 / RK3576） | 确认设备可访问 `sensecraft-statics.seeed.cc` 与 `sensecraft-missionpack.seeed.cn`（离线设备按步骤 2 的「离线设备」加载镜像；并将与 sha256 匹配的板卡 `.rknn` 放到本地 `assets/rk/models/` 或 SSH 路径 `/home/<用户名>/edge-inspection-surface-rk<soc>/rk<soc>_inspection/models/`，或填写 `model_url`） |
| 容器因 `_pyhailort` 导入错误退出（Hailo） | 宿主系统须为 Pi OS bookworm（Python 3.11）；宿主是 3.13 时用 `--build-arg RUNTIME_IMAGE=...trixie-slim` 重建镜像 |
| 日志出现 `AssembleError` 或召回偏低（Hailo） | 核对 `yolox_tiny_neu6_o1.hef` 的 sha256 与 `assets/models/hef_o1.manifest.json` 一致 |
| `docker compose` 读 `._docker-compose.yml` 报错 | 在 compose 目录执行 `find . -name '._*' -delete` |
| 相机没有画面 | 用 VLC 测 RTSP 地址，检查路径和用户名密码 |
| ONNX / HEF 的 sha256 对不上 | 删掉文件，重新部署或重新拷贝正确的模型文件 |
| 部署连不上 SSH | 确认 SSH 可达、用户名正确（常用 `recomputer`、`nvidia`、`ubuntu` 或 `pi`） |

### 部署目标 {#jetson_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_inspection.yaml default=true}

通过 SSH 部署到 reComputer J40（Jetson Orin NX 16GB）。设备须为 JetPack 6.x 且 NVIDIA container runtime 可用，至少 10 GB 可用磁盘。

### 部署目标 {#jetson_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_inspection.yaml}

直接部署到当前这台 reComputer J40（Jetson Orin NX 16GB）。须为 JetPack 6.x 且 NVIDIA container runtime 可用，至少 10 GB 可用磁盘。

### 部署目标 {#j30_remote type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_inspection.yaml}

通过 SSH 部署到 reComputer J30（Jetson Orin Nano 8GB）。设备须为 JetPack 6.x 且 NVIDIA container runtime 可用，至少 10 GB 可用磁盘。

### 部署目标 {#j30_local type=local device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_inspection.yaml}

直接部署到当前这台 reComputer J30（Jetson Orin Nano 8GB）。须为 JetPack 6.x 且 NVIDIA container runtime 可用，至少 10 GB 可用磁盘。

### 部署目标 {#rk3588_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_inspection.yaml}

通过 SSH 部署到 reComputer RK3588（6 TOPS RKNN NPU）。设备须装有 Rockchip `rknpu2`（2.3.x）与 `rknn_toolkit_lite2`，至少 3 GB 可用磁盘。部署时自动拉取固定 digest 镜像 `sensecraft-missionpack.seeed.cn/solution/edge-inspection-rknn:0.2.3`，并从 Seeed CDN 下载 `yolox_tiny_neu6.rk3588.int8.calib64.normal.rknn`（sha256 `a71ac7802f789e706e7ab4db2994fdb87c6e1570c5bb0c8c30242370ef0a18e4`；或使用预先放在 `/home/<用户名>/edge-inspection-surface-rk3588/rk3588_inspection/models/` 的模型 / 自定义 `model_url`）。

### 部署目标 {#rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_inspection.yaml}

直接部署到当前这台 reComputer RK3588（6 TOPS RKNN NPU）。自动从 Seeed CDN 下载并校验 RKNN 模型（或直接使用预先放在 `assets/rk/models/` 的文件 / 自定义 `model_url`）；其余要求同远程部署。

### 部署目标 {#rk3576_remote type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_inspection.yaml}

通过 SSH 部署到 reComputer RK3576（6 TOPS RKNN NPU）。设备须装有 Rockchip `rknpu2`（2.3.x）与 `rknn_toolkit_lite2`，至少 3 GB 可用磁盘。部署时自动拉取固定 digest 镜像 `sensecraft-missionpack.seeed.cn/solution/edge-inspection-rknn:0.2.3`，并从 Seeed CDN 下载 `yolox_tiny_neu6.rk3576.int8.calib64.normal.rknn`（sha256 `5cb9f4b39457298ca65ff819696c43a845b4b44c6899ca8f3f231f0d92499978`；或使用预先放在 `/home/<用户名>/edge-inspection-surface-rk3576/rk3576_inspection/models/` 的模型 / 自定义 `model_url`）。

### 部署目标 {#rk3576_local type=local device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_inspection.yaml}

直接部署到当前这台 reComputer RK3576（6 TOPS RKNN NPU）。自动从 Seeed CDN 下载并校验 RKNN 模型（或直接使用预先放在 `assets/rk/models/` 的文件 / 自定义 `model_url`）；其余要求同远程部署。

### 部署目标 {#hailo_remote type=remote device=recomputer_r20_industrial device_name="reComputer R2000（Hailo-8）" config=devices/hailo_inspection.yaml}

通过 SSH 部署到带 Hailo-8 的 reComputer R2000。设备须装 HailoRT 4.21.x（执行 `apt-mark hold hailort hailort-pcie-driver` 锁定版本），至少 4 GB 可用磁盘。

### 部署目标 {#hailo_local type=local device=recomputer_r20_industrial device_name="reComputer R2000（Hailo-8）" config=devices/hailo_inspection.yaml}

直接部署到当前这台带 Hailo-8 的 reComputer R2000，装有 HailoRT 4.21.x（两个包均 hold），至少 4 GB 可用磁盘。

---

## 步骤 2: 查看实时检测画面 {#preview_inspection type=web_dashboard required=false config=devices/preview_inspection.yaml}

打开设备自带页面，查看实时画面上的检测框和健康计数。

### 部署完成

结果发到 MQTT 1883 端口的 `<设备名>/inspection/<流编号>/results`（RK3588 / RK3576 仅监听 `127.0.0.1:1883`），判定同时写到 Modbus TCP 502 端口你配置的从站号（默认 unit 1）的线圈 0 与 1。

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
3. 拔掉摄像头的网线。10 秒内两个线圈都应变为 0，PLC 停机或转人工。
4. 换上一件不合格品，再把线插回。线圈 1 不应变为 1，恢复后线圈 0 变为 1。
5. 恢复正常后，拔掉 PLC 与设备之间的网线。PLC 应按读取失败停机或转人工。
6. 全部通过后，再接回执行机构。

#### 从旧版升级

0.2.3 之前的版本都受影响，已发布的有：`edge-inspection-jetson:0.1.1-dev`、`edge-inspection-rpi-hailo:0.1.0-dev`、`edge-inspection-rknn:0.1.0`。断流后合格信号可能不清除，恢复后旧画面或坏画面可能判为合格。Jetson、Hailo-8、RK3588 和 RK3576 都要升级。

1. 让 PLC 停机或转人工。
2. 检查接收 MQTT 的程序：只有 `verdict` 为 `OK` 才算合格。0.2.3 在画面无效时会发 `PENDING`。
3. 如果设置过 `INSPECTION_IMAGE` 或 `INSPECTION_RKNN_IMAGE`，先删掉，否则还会用旧镜像。它可能在部署目录的 `.env` 文件里，也可能在系统环境变量里。
4. 重新部署本方案。
5. 打开 `http://<设备IP>:8080/healthz`，确认 `version` 是 `0.2.3`。
6. 打开 `http://<设备IP>:8080/` 的预览，确认画面范围和以前一样。摄像头在左边设置了裁剪时，0.2.3 可能多显示左边一条，程序不会提示。如果多出来的部分影响判定，先在摄像头上取消左边的裁剪，或调整镜头。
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
| Jetson | `INSPECTION_IMAGE` | `sensecraft-missionpack.seeed.cn/solution/edge-inspection-jetson:0.2.3` |
| Hailo-8 | `INSPECTION_IMAGE` | `sensecraft-missionpack.seeed.cn/solution/edge-inspection-rpi-hailo:0.2.3` |
| RK3588 / RK3576 | `INSPECTION_RKNN_IMAGE` | `sensecraft-missionpack.seeed.cn/solution/edge-inspection-rknn:0.2.3` |

部署目录在设备用户的主目录下：Hailo-8 是 `~/edge-inspection-surface/hailo_inspection`、Jetson 是 `~/edge-inspection-surface/jetson_inspection`、RK3576 是 `~/edge-inspection-surface-rk3576/rk3576_inspection`、RK3588 是 `~/edge-inspection-surface-rk3588/rk3588_inspection`。

以后升级时，重新准备离线包，加载新镜像，并改掉这一行。

#### 快速验证

1. 打开 `http://<设备 IP>:8080/`，MJPEG 预览在动。
2. 打开 `http://<设备 IP>:8080/healthz`：`frames_processed` 持续递增，`inference_time_ms` 在当前硬件档位下保持稳定（仅推理耗时：Hailo-8 约 9.4 ms / 106.75 FPS、RK3588 NPU 中位数约 23.77 ms、RK3576 NPU 中位数约 29.49 ms；Jetson / Hailo-8 公布的 9.3–11.6 ms 为取帧到线圈端到端 P50，RK 平台端到端耗时需上板另测），10 FPS 下 `frames_dropped` 为 0，`mqtt.rejected` 为 0。
3. 把一件有缺陷的样品放到相机前，出现带类别名与分数的检测框。
4. 在另一台机器执行 `mosquitto_sub -h <设备 IP> -t '<设备名>/inspection/#' -v`（RK3588 / RK3576 随包 broker 仅监听 `127.0.0.1:1883`，请在板卡本机执行 `mosquitto_sub -h 127.0.0.1 ...` 或经 SSH 隧道订阅；远程 MES 消费请在部署后把 `config/config.json` 的 `mqtt.host` 改为带认证的外部 broker——再次部署会保留非回环 `mqtt` 配置含 `host`、`port`、自定义 `topic`、认证与 TLS，使用随包 broker 时主题由部署参数写入 `<设备名>/inspection/<流编号>/results`）。

#### MQTT 消息

一帧一条。`verdict` 为 `OK`、`NG` 或 `PENDING`，**只有 `OK` 是合格**。`PENDING` 表示没有结果（例如画面无效），按没有检验处理，原因在 `pending_reason`。不能写成「不是 `NG` 就合格」。断流时不会发新消息，要自己判断超时。接多路时，`seconds_since_last_message` 要按每一路分别计：

```python
def is_good(event, seconds_since_last_message):
    return seconds_since_last_message <= 5 and event["verdict"] == "OK"
```

`defect_count` 为缺陷数，`detections[]` 为该帧所有检测框（`class_name`、`score`、归一化中心点宽高 `bbox`）。无缺陷时 `primary_class_id` 为 `-1`，对应的 Modbus 寄存器为 `0`。

#### 下一步

- 把 Modbus 线圈接到剔除或打标工位，然后做步骤 3。
- 把 MES 或历史库指向 MQTT 主题。
- 加相机前先压测（Orin NX 在不发 MQTT、不写 Modbus 时稳定运行 8 路；Hailo-8 以 `/healthz` 实测计数为准）。

### 故障排查

| 现象 | 处理 |
|-------|----------|
| 页面打不开 | 执行 `docker ps` 确认容器已起，并确认 8080 端口没有被占用 |
| 预览在动但从来不出框 | 先看 `/events` 里最近的判定，再确认画面里有缺陷或调低阈值 |
| `frames_dropped` 一直涨 | 调低配置的 FPS，或减少路数 |
| `mqtt.rejected` 非零 | 查看容器日志中的契约校验错误 |

---

## 步骤 3: 核对 Modbus 输出 {#plc_check type=manual required=false verify=true config=devices/plc_check.yaml}

确认 Modbus 主站读到的判定正确。只用 MQTT 的现场可以跳过。

### 前置条件

1. 一台同网段、能做 Modbus TCP 主站的机器。
2. 设备 IP 和部署时配置的从站号（默认 1）。

### 部署完成

寄存器表，502 端口上你配置的从站号（默认 unit 1）：

| 地址 | 含义 |
|---|---|
| Coil 0 | NG，与线圈 1 互斥 |
| Coil 1 | OK，与线圈 0 互斥 |
| HR 0 | 主缺陷类别 ID（本帧最高分的框）；OK 时为 0 |
| HR 1 | 缺陷数 |
| HR 2 | 主缺陷框 cx，归一化 x10000 |
| HR 3 | 主缺陷框 cy，归一化 x10000 |
| HR 4 | 主缺陷框 w，归一化 x10000 |
| HR 5 | 主缺陷框 h，归一化 x10000 |
| HR 6 | 心跳 Unix 秒，uint32 高字 |
| HR 7 | 心跳 Unix 秒，uint32 低字 |

#### 快速验证

1. 读端口 502、你配置的从站号（默认 unit 1）的线圈 0-1 与 HR 0-7，可用上游仓库的 `python evaluation/read_modbus.py --host <设备 IP> --port 502 --unit <从站号>`。
2. 让有缺陷的样品经过相机时连续采样，线圈对随之翻转。
3. 同一次采样里两个线圈不能同时为 1；读到 `(1,1)` 时停用并排查。
4. NG 帧上 HR 2-5 在 0-10000 内，与 MQTT 消息里的框一致；OK 帧上 HR 0-5 全为 0。
5. 没有新判定时 HR 6-7 仍在递增。

#### 下一步

- PLC 以线圈为触发信号，线圈翻转时寄存器已是该帧数据。
- 对心跳停更报警，用于发现程序停止；画面卡住时心跳仍会走，还要按步骤 2 的「接 PLC 前必读」判断有没有新结果。

### 故障排查

| 现象 | 处理 |
|-------|----------|
| 502 端口连接被拒 | 检查设备上 `config/config.json` 里的 `modbus.enabled`，并确认容器已起 |
| MQTT 有检测结果但寄存器全 0 | 核对从站号，或换一帧 NG 再读 |
| 框的位置对不上 | HR 2-5 是归一化 x10000 的中心点与宽高，除以 10000 再乘画面尺寸 |
| 接了多路相机却只有一组寄存器 | 线圈表示整个工位：任一路不合格，线圈 0 为 1，寄存器写不合格的那一路；所有路都有新的合格结果，线圈 1 才为 1。逐路结果从 MQTT 取 |

---

## 步骤 4: 启用无监督异常检测（可选） {#enable_anomaly type=manual required=false verify=true config=devices/enable_anomaly.yaml}

可选。在检测器旁运行 EfficientAD-S（只用无缺陷图训练；Hailo-8 上以 `accelerator: "cpu"` 运行），把与 OK 参考集不像的帧标出来，包括检测器没学过的缺陷类型。不参与判定。

### 前置条件

- 步骤 1 已完成，改配置并重启容器即可。
- EfficientAD-S 的 ONNX 已从 `https://sensecraft-statics.seeed.cc/solution-app/edge_inspection_surface/models/efficientad_s_pcb.onnx` 下载到设备上。
- 需要用 `anomaly_score` 做判断时，先用实际检测相机采集自己的 OK 样本标定 `anomaly.threshold`。

### 故障排查

| 现象 | 处理 |
|-------|----------|
| MQTT 事件里没有 `anomaly_score` | 确认 `anomaly.enabled: true` 已保存且容器已重启，查看容器日志里 `anomaly.path` 模型加载错误 |
| `anomaly_score` 对任何样品都接近同一个值 | 用自己相机的 OK 集重新标定 `anomaly.threshold` |
| 按单帧 `anomaly_score` 判异常结果不稳定 | 单帧分数接近随机，改用像素/区域级信号（`heatmap_ref` 加分数） |

### 后续步骤

- [查看完整工程 Wiki 与二次开发指南](https://wiki.seeedstudio.com/cn/solutions/edge-surface-defect-inspection/)

## 套餐: reCamera Pro {#recamera_pro}

相机检测表面缺陷，判断合格或不合格，通过 Modbus TCP 输出结果，也可以发到 MQTT，不需要外部主机。要做三件事：安装**工业质检**应用、选择模型、核对一次结果，全部在浏览器里完成。

- **相机：** reCamera Pro，固件 V1.3.4 或更高版本，准备好网页控制台的管理员账号。
- **模型：** **仅供评估。**步骤 2 下载的钢材模型用 NEU-DET 训练，该数据集未查到正式许可。可用来验证相机、PLC 和 MQTT 链路。商用请换成用自有产线图像训练的模型（需要定制训练可联系我们）。
- **网络：** PLC 能访问相机的 502 端口；需要 MQTT 时准备一个 broker 地址。
- **不包含：** 可选的 EfficientAD-S 异常检测。

## 步骤 1: 在 reCamera Pro 上部署质检节点 {#deploy_recamera_pro_inspection type=recamera_pro_app required=true config=devices/recamera_pro_inspection.yaml}

把设置写入**工业质检**应用（`inspection-assembly`）并启动它，启动前会先停掉其他正在运行的应用。填写设备名称；需要把结果发到 MQTT 时再填 broker 地址。

### 前置条件

1. 打开相机的网页控制台，进入**应用中心 → 应用商店**。
2. 安装**工业质检**，版本 0.1.8 或更高。已经装有旧版（当时叫“装配检测”）的，请更新。保留约 20 MB 可用空间。
3. 在 **OSD设置**里关掉画面上的时间和其他文字。有文字时，盖住镜头也可能判为合格。

### 部署完成

全新安装后还没有选模型，所以没有结果，两个线圈都为 0。请继续步骤 2。从旧版更新的，会继续使用原来的模型。

### 故障排查

| 现象 | 处理 |
|------|------|
| 提示 `inspection-assembly` 没有安装 | 在相机的应用商店里安装**工业质检**，再执行一次本步骤 |
| 另一个应用停了 | 属正常，本步骤会停掉其他应用 |
| 应用启动不了 | 打开应用卡片上的**详情**查看原因，可能是别的程序占用了 502 端口 |

## 步骤 2: 选择模型 {#choose_recamera_pro_model type=manual required=true}

在相机的网页控制台里添加钢材评估模型，再在应用里选用它。

### 前置条件

1. 下载两个文件：[yolox_tiny_neu6.rv1126b.int8.rknn](https://sensecraft-statics.seeed.cc/solution-app/edge_inspection_surface/models/yolox_tiny_neu6.rv1126b.int8.rknn) 和 [yolox_tiny_neu6.rv1126b.int8.json](https://sensecraft-statics.seeed.cc/solution-app/edge_inspection_surface/models/yolox_tiny_neu6.rv1126b.int8.json)。
2. 在应用卡片上依次点**工作流模型 → 上传模型 → 高级导入**。
3. **模型来源**选**导入 RKNN**，**工作流模型 ID** 填 `steel/1`。
4. **模型配置（model.json）**选 `.json` 文件，**模型文件**选 `.rknn` 文件，点**准备模型**，等列表里出现 `steel/1`。
5. 关闭窗口。打开**配置 → 运行时**，在**已上传的模型**里填 `steel/1` 并保存，应用会重启。

以后换成自己的模型时，用新的 ID 重复以上步骤。用 SenseCraft 桌面应用可以一步完成（设备管理 → 推送模型与配置）。

### 核对模型

点**查看结果**，约 10 秒后画面上显示 OK 或 NG，下方是模型名称和它能识别的类别。**每次换模型后请核对：**只要格式正确，应用就会运行，它分不清模型适不适合你的产品。重新执行步骤 1 会保留模型。

### 故障排查

| 现象 | 处理 |
|------|------|
| 画面上写着 `no model, see app card` | **已上传的模型**是空的，填写**工作流模型**列表里的 ID |
| 保存后应用启动失败 | ID 不在列表里，或模型文件损坏。清空**已上传的模型**并保存，点**重试**，再重新选择模型 |
| 画面上写着 `picture unusable` | 镜头被盖住，或表面太均匀，画面几乎没有明暗变化。请从侧面补光 |

## 步骤 3: 确认判定真的出了设备 {#verify_recamera_pro_inspection type=manual required=true verify=true config=devices/verify_recamera_pro_inspection.yaml}

从网络上读 Modbus TCP，确认结果已经输出。

1. 把一件已知有缺陷的工件放进画面。
2. 在网络上任意一台机器读端口 502、从站 1 的线圈 0–1 和保持寄存器 0–12，线圈 0 应为 1。
3. 换上一件合格的工件再读一次，线圈 1 应为 1。

### 接线

| 线圈 0（不合格） | 线圈 1（合格） | 含义 |
|---|---|---|
| 1 | 0 | 不合格 |
| 0 | 1 | 合格 |
| 0 | 0 | 没有有效结果，**不能放行** |

- HR 0–5 是主缺陷的类别、缺陷数和位置，HR 6–7 是心跳，HR 12 为 1 表示结果有效。
- 填了 broker 时，每判定一张画面，向 `inspection/<设备名称>/results` 发一条 JSON 消息（QoS 0）。`PENDING` 表示没有结果。

#### ⚠️ 接 PLC 前必读

- 只在线圈 1 为 1 时放行。读取失败和两个线圈都为 0，都按没有结果处理。
- 画面中断后，两个线圈在 5 秒后变为 0，个别情况最长约 10 秒，在此之前保持上一次的结果。心跳会一直走，不能说明画面是新的。
- **判为合格不代表画面里有工件。**空的传送带、镜头被挡住一部分、画面模糊时，都可能判为合格。工件是否到位要另外确认。
- 使用相机自己的画面。不要用外部摄像头控制放行，有些丢失的画面发现不了。
- 自动放行之前，用自己的合格品和不合格品测出漏检和误报。在 RV1126B 模拟器里，默认阈值 0.35 时，钢材模型把 520 张有缺陷的图中的 7 张判为合格。

**接执行机构之前先测试：** 断开剔除和放行输出，拔掉相机网线一分钟，确认 PLC 停机或转人工；插回网线后，人工核对前几件。

### 故障排查

| 现象 | 处理 |
|------|------|
| 502 连接被拒 | 在应用中心确认应用在运行，并且没有别的程序占用 502 |
| 两个线圈都是 0 | 打开**查看结果**，画面上写有原因，例如没有选择模型 |
| 已知的缺陷被判为合格 | 先确认用的是正确的模型，再在**配置 → 检测**里调低**缺陷冻结阈值**，并检查光照和对焦 |
| broker 收不到消息 | 在**配置 → MQTT** 里检查 broker 地址和账号 |

### 后续步骤

- [查看完整工程 Wiki 与二次开发指南](https://wiki.seeedstudio.com/cn/solutions/edge-surface-defect-inspection/)
