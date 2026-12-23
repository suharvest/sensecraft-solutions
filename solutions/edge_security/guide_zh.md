## 套餐: 单机部署（一体化） {#single_box}

一台边缘 AI 主机运行全部服务：MQTT broker、告警工作台与人体检测器，支持 Jetson Orin（`reComputer J40` / `J30`，TensorRT + NVDEC 硬解）、Rockchip（`reComputer RK3588` / `reComputer RK3576`，RKNN NPU + MPP 硬解）或带 Hailo-8 的 `reComputer R2000`（Hailo-8 NPU + CPU 解码），不需要第二台机器。

- **摄像头：** 一路 **H.264** RTSP 摄像头（检测管线不支持 H.265 / Ultra 265，请先在摄像头端切换为 H.264 编码，并用 VLC 测通地址）。
  - 常见 RTSP 地址格式：**海康威视** `rtsp://user:pass@<ip>:554/Streaming/Channels/101`（子码流 `/102`）、**大华** `rtsp://user:pass@<ip>:554/cam/realmonitor?channel=1&subtype=0`（子码流 `subtype=1`）、**宇视（Uniview）** `rtsp://user:pass@<ip>:554/media/video1`（子码流 `/media/video2`；NVR `/unicast/c<ch>/s0/live` 或 `s1/live`）。
- **首次部署：** Jetson Orin 会在设备上构建 TensorRT 引擎（约五到六分钟，只构建一次）；RK3588、RK3576 与 Hailo-8 直接使用预编译模型。

## 步骤 1: 部署安防服务栈 {#deploy_edge_security_single_box type=docker_deploy required=true config=devices/jetson_hub_stack.yaml}

选择你的硬件平台与部署方式（远程 SSH 或本机），填入摄像头 RTSP 地址（远程部署另填 SSH 凭据），在设备上启动三个容器（`mosquitto`、`hub`、`detector`）。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/edge-security/#现场怎么部署)。

- 目标设备 `8090`（工作台）、`1883`（broker）、`8099`（摄像头预览）端口空闲。
- **reComputer J40 / J30（Jetson Orin）：** JetPack 6.x（自带 TensorRT），Docker 已注册 nvidia 容器运行时（`sudo apt-get install -y nvidia-container-toolkit && sudo nvidia-ctk runtime configure --runtime=docker && sudo systemctl restart docker`），约 6 GB 可用磁盘。
- **reComputer RK3588 / reComputer RK3576：** 已安装 `rknpu2` 运行时（`/usr/lib/librknnrt.so`，模型按 2.3.2 构建）、系统 `python3` 可导入 `rknn_toolkit_lite2`、存在 `/dev/mpp_service` 硬解节点，约 6 GB 可用磁盘。
- **reComputer R2000（Hailo-8）：** 已加载 Hailo PCIe 驱动（`/dev/hailo0`）、安装同版本 `hailort`（`/usr/lib/libhailort.so`）且家目录下有对应 `hailort-*-cp311-*_aarch64.whl`，加速器未被其他进程占用，约 4 GB 可用磁盘。

### 检查内容

- Jetson 首次部署需等引擎构建打印 `Engine written:`，中途不要打断。
- 部署输出会确认 hub 健康检查返回；请通过经认证的 SSH 会话直接从 hub 容器读取首次启动生成的随机 `admin` 密码（`docker exec <hub 容器> cat /data/initial-password.txt`）。
- Jetson、RK3588 与 RK3576 显示 `"decode": "hw"`；Hailo-8 显示 `"decode": "sw"`（属正常，该板无 H.264 硬解）。

### 故障排查

> 💡 **参数与深度排障：** 多路接入容量、置信度阈值调优与判定时序，详见 [工程 Wiki · 参数实测与已知退化](https://wiki.seeedstudio.com/cn/solutions/edge-security/#性能与实测数据)。

| 现象 | 处理 |
|------|------|
| 部署停在「This preset is Jetson-only」或「nvidia container runtime is not registered」（Jetson） | 确认 JetPack 6.x 并安装配置 `nvidia-container-toolkit`，重启 Docker 后重新部署。 |
| 引擎构建失败或出现 `deserialize_cuda_engine returned None`（Jetson） | 检查可用磁盘（约 6 GB），删除 `models/yolov8n_fp16.orin.engine` 后重新部署。 |
| 部署停在 "rknnlite is not importable" 或解码器报错（RK3588 / RK3576） | 在系统 `python3` 下安装 `rknn_toolkit_lite2`，并安装 `gstreamer1.0-rockchip1` 与 `gstreamer1.0-plugins-bad` 后重新部署。 |
| RK3588 / RK3576 模型版本不匹配 | 执行 `strings /usr/lib/librknnrt.so \| grep 'librknnrt version'`；随镜像发布的模型按 2.3.2 构建。 |
| 部署停在「/dev/hailo0 is already held by」或 `HAILO_OUT_OF_PHYSICAL_DEVICES(74)`（Hailo） | 停掉占用 `/dev/hailo0` 的其他容器或进程后重新部署。 |
| 部署停在「No hailort cp311 wheel found」（Hailo） | 从 Hailo developer zone 下载与驱动同版本的 wheel 放到家目录下。 |
| 8090 无响应 | 执行 `docker compose logs hub`，通常是端口被占用。 |
| detector 容器反复重启 | 执行 `docker compose logs detector`，在同一台机器上用 VLC 验证 RTSP 地址。 |
| 工作台里看不到设备 | 等 30 秒，再确认 `config/detector.yaml` 里的 `mqtt_host` 是 `mosquitto`。 |

### 部署目标 {#jetson_hub_host type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_hub_stack.yaml default=true}

通过 SSH 部署到 reComputer J40（Jetson Orin NX 16GB，TensorRT + NVDEC）。

### 部署目标 {#jetson_hub_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_hub_stack.yaml}

直接部署到当前这台 reComputer J40（Jetson Orin NX 16GB，TensorRT + NVDEC）。

### 部署目标 {#j30_hub_host type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_hub_stack.yaml}

通过 SSH 部署到 reComputer J30（Jetson Orin Nano 8GB，TensorRT + NVDEC）。

### 部署目标 {#j30_hub_local type=local device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_hub_stack.yaml}

直接部署到当前这台 reComputer J30（Jetson Orin Nano 8GB，TensorRT + NVDEC）。

### 部署目标 {#rk3588_board type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_detector.yaml}

通过 SSH 部署到 reComputer RK3588（RKNN NPU + MPP 硬解）。

### 部署目标 {#rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_detector.yaml}

直接部署到当前这台 reComputer RK3588（RKNN NPU + MPP 硬解）。

### 部署目标 {#rk3576_board type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_detector.yaml}

通过 SSH 部署到 reComputer RK3576（RKNN NPU + MPP 硬解）。预发布目标（整机 RTSP 到告警端到端验收进行中），投运时请在目标板卡上确认容器链路正常。

### 部署目标 {#rk3576_local type=local device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_detector.yaml}

直接部署到当前这台 reComputer RK3576（RKNN NPU + MPP 硬解）。预发布目标（整机 RTSP 到告警端到端验收进行中），投运时请在目标板卡上确认容器链路正常。

### 部署目标 {#hailo_board type=remote device=recomputer_r20_industrial device_name="reComputer R2000（Hailo-8）" config=devices/hailo_detector.yaml}

通过 SSH 部署到带 Hailo-8 的 reComputer R2000（Hailo-8 NPU + CPU 解码）。

### 部署目标 {#hailo_local type=local device=recomputer_r20_industrial device_name="reComputer R2000（Hailo-8）" config=devices/hailo_detector.yaml}

直接部署到当前这台带 Hailo-8 的 reComputer R2000（Hailo-8 NPU + CPU 解码）。

## 步骤 2: 打开告警工作台 {#dashboard_edge_security_single_box type=web_dashboard required=true config=devices/single_box_dashboard.yaml}

登录、画一条边界，走过去看第一条告警。

### 部署完成

broker、hub 和检测器已在这台机器上运行。

#### 首次登录

1. 打开 `http://<机器地址>:8090`。
2. 用户名 `admin`，初始随机密码存放在 hub 容器的 `/data/initial-password.txt`（第二行为密码）。请通过经认证的 SSH 会话执行 `docker exec <hub 容器> cat /data/initial-password.txt`（容器名为 `edge_security-hub-1`、`edge_security_rk3588-hub-1`、`edge_security_rk3576-hub-1` 或 `edge_security_hailo-hub-1`）读取（RK3576 部署日志不打印明文凭据）。首次登录需修改密码。
3. 打开**设备**页：Jetson、RK3588 与 RK3576 应显示在线、解码为 `hw`；Hailo-8 显示解码为 `sw`（`fallback_active: false`），属正常。

#### 画第一条规则

1. 打开**规则**页，编辑器以检测器的实时画面为底图。
2. 画一个多边形作为禁区，或画一条线作为越线规则；越线可限定方向 `forward`、`backward` 或 `any`。
3. 区域可以设滞留时长，停留超时会另出一条滞留告警。
4. 保存后走进该区域，告警会在一秒内出现在**工作台**页，并附现场快照。

#### 视频墙

**工作台 → 视频墙。** 可选 1、2、4、6、9 格或「自动」，每格叠加检测框和该路的禁区、越线。按 `F` 全屏，`Esc` 退出。设备离线或流重连时，格子转灰并显示原因。

#### 不重启就改置信度

1、2、4 格布局下每格有置信度滑块，拖动后从下一帧生效，重启后保留。调低更灵敏、误报更多；调高更保守。界面提示结果未知时，到设备页刷新查看检测器上报的值。

#### 在浏览器里加一路摄像头

**视频墙 → 添加摄像头。** 选择检测器，粘贴 RTSP 地址并命名，按钮显示完成即该路已出图。加一路后在设备页查看检测器 CPU 占用，有余量再加下一路（Hailo-8 解码走 CPU，尤需注意）。格子上的垃圾桶图标可移除摄像头，已有告警保留。

#### 处理告警列表

每条告警可标记为已确认或误报，支持撤销、批量处理和导出 CSV。界面支持中英文。

#### 对外输出的内容

| 主题 | 内容 |
|---|---|
| `sensecraft/security/<device_id>/detections/<stream_id>` | 逐帧人体检测框，带跟踪编号 |
| `sensecraft/security/<device_id>/status` | 在线状态和解码方式 |
| `sensecraft/security/<device_id>/events/<stream_id>` | hub 判定的告警事件 |

本套餐的 1883 端口只允许本机访问。需要其他机器订阅时：把 compose 文件里 mosquitto 端口映射从 `127.0.0.1:1883:1883` 改成 `1883:1883`，同时在 `config/mosquitto.conf` 加 `password_file`、在 `config/detector.yaml` 配上对应凭据。不加密码直接开放端口，网络内任何设备都能发送伪造告警。

#### 多机汇聚扩展

需要多台检测板卡共用一份告警列表时，在一台常开机器上部署「共享 Hub」套餐，把各检测器 `config/detector.yaml` 里的 `mqtt_host` 改成那台机器的地址即可。

### 故障排查

| 现象 | 处理 |
|------|------|
| 登录时密码不对 | 通过经认证的 SSH 会话在板卡上读取 hub 容器内的 `/data/initial-password.txt`（`docker exec <hub 容器> cat /data/initial-password.txt`）。 |
| 规则编辑器只有灰底、没有画面 | 把 `config/detector.yaml` 里的 `preview_advertise_host` 改成机器的局域网地址，不要用 `127.0.0.1`。 |
| 告警没有快照缩略图 | 查看检测器日志；broker 重启过的话等 30 秒让检测器重连。 |
| 越线时不报警 | 在设备页确认检测速率正常，人被持续检测到。 |

## 套餐: 共享 Hub（可选扩展） {#hub_only}

只在已有多台检测设备、需要共用一份告警列表时使用。「单机部署」套餐已包含 hub，不需要本套餐。

本套餐在一台常开机器上运行 broker 和告警工作台，不带检测器。部署后把每台检测器 `config/detector.yaml` 里的 `mqtt_host` 从 `mosquitto` 改成这台机器的地址，并重启检测器。

## 步骤 1: 部署 Hub {#deploy_edge_security_hub_only type=docker_deploy required=true config=devices/hub_stack.yaml}

填入这台机器的地址，启动 broker 与 hub。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/edge-security/#现场怎么部署)。

- 一台常开的 arm64 或 x86_64 机器，装有 Docker。
- 8090 与 1883 端口空闲。
- 约 3 GB 可用磁盘，告警数据会随告警量增长。

### 检查内容

- 部署输出中能看到 hub 健康检查返回，首次启动时打印管理员登录信息。

### 故障排查

| 现象 | 处理 |
|------|------|
| 8090 无响应 | 执行 `docker compose logs hub`，通常是端口冲突。 |
| 检测器反复连上又掉线 | 一个 broker 只运行一个 hub。 |
| 最初几条告警之后不再出告警 | 查看 `/api/health` 里的 `handler_errors`，持续增长时查看 hub 日志。 |

### 部署目标 {#hub_host_machine type=remote device=generic_arm64_host device_name="通用 Docker 主机" config=devices/hub_stack.yaml default=true}

### 部署目标 {#hub_local type=local device=generic_arm64_host device_name="通用 Docker 主机" config=devices/hub_stack.yaml}

在运行 SenseCraft Solution 的本机上运行 Hub，不需要 SSH。其他板卡上的检测器通过 MQTT 接入。

## 步骤 2: 打开告警工作台 {#dashboard_edge_security_hub_only type=web_dashboard required=true config=devices/hub_dashboard.yaml}

登录并改密；检测器接入之前，设备列表是空的。

### 部署完成

hub 已运行，在 1883 端口等待检测器接入。

#### 首次登录

1. 打开 `http://<机器地址>:8090`。
2. 用户名 `admin`，密码是部署步骤打印的随机密码（也在 hub 容器的 `/data/initial-password.txt`），按提示修改密码。
3. 检测器接入之前**设备**页为空。

#### 接入检测器

在每台检测设备上编辑 compose 文件旁边的 `config/detector.yaml`，把 `mqtt_host` 改成这台机器的地址，再执行 `docker compose up -d detector`。

#### 数据存放位置

告警数据库、快照和规则配置都在 compose 文件旁边的 `data/` 目录，备份这个目录。

#### 预留扩展

Jetson、RK3588 与 Hailo 检测器已与共享 Hub 联调通过；RK3576 复用同一 MQTT 契约与单机检测器配置；reCamera 检测节点尚未提供。

### 故障排查

| 现象 | 处理 |
|------|------|
| 检测器在线离线来回跳 | 每台检测器使用不同的名字。 |
| 告警没有缩略图 | 检测器没有响应快照请求，告警仍会记录。查看检测器日志。 |
| 各站点设备时间不一致 | 无需处理，规则判定和排序使用 hub 的时钟。 |

### 后续步骤
- [查看完整工程 Wiki 与二次开发指南](https://wiki.seeedstudio.com/cn/solutions/edge-security/)
