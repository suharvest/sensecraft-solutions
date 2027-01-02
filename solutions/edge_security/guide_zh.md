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
- 部署输出会确认 hub 健康检查返回，并给出读取初始 `admin` 密码的命令。日志里不显示密码本身。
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
2. 读取初始密码。部署在本机：在终端运行 `docker exec <hub 容器> cat /data/initial-password.txt`。通过 SSH 部署：在自己的电脑上运行 `ssh <用户名>@<设备IP> docker exec <hub 容器> cat /data/initial-password.txt`（macOS、Linux 或 Windows PowerShell 都可以）。部署日志里有完整命令；容器名为 `edge_security-hub-1`、`edge_security_rk3588-hub-1`、`edge_security_rk3576-hub-1` 或 `edge_security_hailo-hub-1`。第一行是用户名 `admin`，第二行是密码。首次登录需修改密码。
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
| 登录时密码不对 | 用「首次登录」第 2 步的命令重新读取初始密码。修改密码后，初始密码不再有效。 |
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
2. 读取初始密码。Hub 在本机：在终端运行 `docker exec edge_security_hub-hub-1 cat /data/initial-password.txt`。Hub 通过 SSH 部署：在自己的电脑上运行 `ssh <用户名>@<Hub 的 IP> docker exec edge_security_hub-hub-1 cat /data/initial-password.txt`（macOS、Linux 或 Windows PowerShell 都可以）。第一行是用户名 `admin`，第二行是密码。登录后按提示修改密码。
3. 检测器接入之前**设备**页为空。

#### 接入检测器

在每台检测设备上编辑 compose 文件旁边的 `config/detector.yaml`，把 `mqtt_host` 改成这台机器的地址，再执行 `docker compose -p <项目名> restart detector`。项目名：Jetson 为 `edge_security`，RK3588 为 `edge_security_rk3588`，RK3576 为 `edge_security_rk3576`，Hailo 为 `edge_security_hailo`。

#### 数据存放位置

告警数据库、快照和规则配置都在 compose 文件旁边的 `data/` 目录，备份这个目录。

#### 接入 AI 摄像头节点

Jetson、RK3588 与 Hailo 检测器已与共享 Hub 联调通过；RK3576 复用同一 MQTT 契约与单机检测器配置。如需将一体化 AI 摄像头通过 MQTT（`esk_hub_v1`）直接接入本 Hub，请使用下方的**AI 摄像头节点（接入共享 Hub）**套餐（预发布目标，端到端实机验证进行中）。

### 故障排查

| 现象 | 处理 |
|------|------|
| 检测器在线离线来回跳 | 每台检测器使用不同的名字。 |
| 告警没有缩略图 | 检测器没有响应快照请求，告警仍会记录。查看检测器日志。 |
| 各站点设备时间不一致 | 无需处理，规则判定和排序使用 hub 的时钟。 |

### 后续步骤
- [查看完整工程 Wiki 与二次开发指南](https://wiki.seeedstudio.com/cn/solutions/edge-security/)

## 套餐: AI 摄像头节点（接入共享 Hub） {#ai_camera}

将 **reCamera Pro**（`vision-generic`，RV1126B NPU）或 **reCamera 2002**（`vision-edge`，SG2002 TPU）部署为端侧人体检测节点，按标准 `esk_hub_v1`（`sensecraft.detection/1`）契约直连已有**共享 Hub** 的 MQTT broker。

- **需要先有共享 Hub：** 请先在隔离的摄像头/管理 VLAN 内的常开主机上部署「共享 Hub」套餐。
- **为共享 Hub 开启 MQTT 鉴权（向更广网络暴露 1883 端口前推荐完成全部 5 步）：**
  1. 在共享 Hub 主机的 compose 目录下交互式创建 `./config/passwd` 并写入 Hub 账号（勿使用 `-b` 在命令行暴露明文密码）：`docker run --rm -it -v "$PWD/config:/mosquitto/config" eclipse-mosquitto:2 mosquitto_passwd -c /mosquitto/config/passwd hub-svc`。
  2. 为每台摄像头追加独立账号（**不要加 `-c`**，否则会覆盖已有账号）：`docker run --rm -it -v "$PWD/config:/mosquitto/config" eclipse-mosquitto:2 mosquitto_passwd /mosquitto/config/passwd recamera-01`。
  3. 在 `docker-compose.yml` 的 `mosquitto.volumes` 中挂载 `./config/passwd:/mosquitto/config/passwd:ro`，并在 `config/mosquitto.conf` 中设置 `allow_anonymous false` 与 `password_file /mosquitto/config/passwd`。
  4. 在 `docker-compose.yml` 的 `hub.environment` 中添加与 `hub-svc` 匹配的 `MQTT_USERNAME` 与 `MQTT_PASSWORD`，确保 Hub 订阅端自身重启后也能正常鉴权接入。
  5. 执行 `docker compose up -d` 重启服务，确认 `curl -fsS http://127.0.0.1:8090/api/health` 返回 `"mqtt_connected": true`（仅 `"ok": true` 不代表 broker 鉴权已通），随后再接入各摄像头节点。
- **验证状态：** 预发布目标，正式投运前请在共享 Hub 工作台上实测确认摄像头在线、检测帧率与告警链路正常。

## 步骤 1: 部署 AI 摄像头安防节点 {#deploy_edge_security_ai_camera type=recamera_pro_app required=true config=devices/recamera_pro_security.yaml}

选择与你摄像头型号一致的模式（**reCamera Pro** 走 HTTPS 应用中心，**reCamera 2002** 走 SSH `.deb` 安装），并填写**共享 Hub** 的 MQTT 服务器地址。

### 故障排查

| 现象 | 处理 |
|------|------|
| 表单字段与摄像头不匹配 | 请在下方切换与设备一致的模式（**reCamera Pro** 对应应用中心 HTTPS，**reCamera 2002** 对应 SSH）。 |
| Hub 设备页看不到摄像头 | 确认 `mqtt_host` 指向共享 Hub 局域网 IP、摄像头网段可访问 `1883` 端口，且 Hub 与各摄像头均使用各自对应的有效 broker 账号鉴权接入。 |
| 同一设备在线离线反复跳动 | 为每台摄像头节点设置互不重复的 `device_name`。 |

### 模式: reCamera Pro {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/recamera_pro_security.yaml default=true}

通过 HTTPS 443 端口配置并激活设备已预装的 `vision-generic`（`0.1.0`）的 `esk_hub_v1` 模式，开启跟踪、固定 `classes_filter: "0"`（仅人体类别）并使用目录默认提供的 `yolov8n_zoo_int8.rv1126b.rknn` 模型。

### 前置条件

1. 先在 reCamera Pro 应用中心预装 `vision-generic`（`0.1.0`，归档参考地址 `https://sensecraft-statics.seeed.cc/solution-app/recamera_pro/packages/vision-generic-0.1.0-arm64.tar.gz`，SHA-256 `d6d402571872c6dd7102dbc69dad84d75ae09c7f7272e09b92c357c039779041`）；其目录默认提供的人体模型 `yolov8n_zoo_int8.rv1126b.rknn`（SHA-256 `bb14763094ff06e9f39246eb330da8ae42fb28d1302e2a9d819cf2af2420107a`）已声明类别 `0: person`。
2. 确认摄像头可访问共享 Hub 的 `1883` 端口；若启用 MQTT 凭据，请同时填写 `mqtt_username` 与 `mqtt_password`，且两者均须包含至少一个 ASCII 字母或非数字符号。
3. 预览代理说明：由于共享 Hub 暂不支持向带 Bearer 鉴权的摄像头预览端口附加凭据，reCamera Pro 默认保持 `preview_port: 0` 关闭；告警快照（经 MQTT `cmd/snapshot`）与本机 `https://<camera-ip>/` 实时 OSD 均正常工作。

### 故障排查

| 现象 | 处理 |
|------|------|
| 提示 `'vision-generic' is not installed` | 请先在 reCamera Pro 应用中心安装 `vision-generic`，随后重试步骤 1。 |
| 443 端口登录被拒 | 检查摄像头 IP 与 `admin` Web 控制台密码。 |

### 模式: reCamera 2002 {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/recamera_2002_security.yaml}

预检输入参数与设备前置条件，通过 SSH 安装 `vision-edge_0.1.0_riscv64.deb` 与 `yolo8n_cv181x_int8.cvimodel`，原子写入 `/userdata/local/apps/vision-edge.config.json`（`vb.config/1`、`esk_hub_v1`、开启跟踪并仅过滤 `0: person`），交由引擎 `auto_start: true` 统一启动并注册开机自启，默认关闭无鉴权局域网调试视频流（`STREAM_MODE=none`、`DEBUG_ENABLED=0`）。

### 前置条件

1. 将 reCamera 2002 接入与共享 Hub 互通的局域网/VLAN（初次配置也可先通过 USB `192.168.42.1` 连接）。
2. 准备好 SSH 用户 `recamera`、设备密码以及共享 Hub 的局域网 IP（`mqtt_host`）。
3. 鉴权 MQTT 服务器（可选）：为避免密码出现在远程命令行参数中或在部署前覆盖线上密码，填写 `mqtt_username` 前请先在交互式 SSH TTY 上强制关闭回显读取输入（失败即中止、退出或中断时恢复终端设置，并显式拒绝符号链接祖先）创建严格 `0600` 候选文件：`sudo sh -c 'set -eu; tmp=""; saved=$(stty -g); trap '\''stty "$saved" 2>/dev/null || true; rm -f "${tmp:-}"'\'' EXIT; trap '\''exit 129'\'' HUP; trap '\''exit 130'\'' INT; trap '\''exit 143'\'' TERM; for d in /userdata /userdata/local /userdata/local/apps; do [ ! -L "$d" ] || exit 1; if [ -e "$d" ]; then [ -d "$d" ] || exit 1; else mkdir "$d"; chmod 755 "$d"; fi; done; dst=/userdata/local/apps/vision-edge.mqtt.password.new; [ ! -L "$dst" ] && [ ! -d "$dst" ] || exit 1; tmp=$(umask 077 && mktemp /userdata/local/apps/.ve_pw_stage.XXXXXX); stty -echo; IFS= read -r pw; stty "$saved"; printf "\n"; printf "%s" "$pw" > "$tmp"; chmod 600 "$tmp"; mv -f "$tmp" "$dst"; tmp=""'`（输入密码后回车）。
4. 可选 Hub 规则编辑器预览底图：将 `preview_advertise_host` 设为摄像头局域网 IP（建议在摄像头 VLAN 内使用），即可让共享 Hub 代理 `8099` 端口的 `/preview/<stream_id>.jpg`；留空则保持 HTTP 预览仅监听 `127.0.0.1`。无鉴权 WebSocket `8001` 端口由 `debug_stream` 独立控制（默认 `disabled` 关闭）。

### 故障排查

| 现象 | 处理 |
|------|------|
| `K92vision-edge` 启动失败 | 通过 SSH 查看 `/var/log/vision-edge.log`，检查 `vision-edge.config.json`、`mqtt_host` 与模型 SHA-256（`c7d634f568fee4d7c2a6396fa4babeb2b1174980a9ef806cd3436f3793eaf8d0`）。 |
| 规则编辑器没有底图 | 将 `preview_advertise_host` 设为摄像头局域网 IP，并确认 Hub 可访问摄像头的 `8099` 端口。 |

## 步骤 2: 在共享 Hub 工作台验证摄像头接入 {#dashboard_edge_security_ai_camera type=web_dashboard required=true config=devices/ai_camera_dashboard.yaml}

打开共享 Hub 告警工作台，确认 AI 摄像头已上线、绘制规则并验证首条告警。

- **桌面端 App：** 自动从步骤 1 的 `mqtt_host` 继承 `hub_host`。
- **无头 CLI：** 请在 `--params` 的 `device_connections.dashboard_edge_security_ai_camera` 中显式传入 `hub_host`（勿填入摄像头自身 SSH IP）：`{"device_connections": {"dashboard_edge_security_ai_camera": {"hub_host": "<shared-hub-host>"}}}`。

### 部署完成

1. 打开 `http://<hub-host>:8090` 登录共享 Hub 工作台。
2. 在**设备**页确认该摄像头（`device_name`）在线并持续上报 `sensecraft.detection/1` 帧数据。
3. 在**规则**页绘制禁区或越线并走入视野，确认**工作台**页收到告警。

### 故障排查

| 现象 | 处理 |
|------|------|
| 设备页显示摄像头离线 | 检查摄像头到 `<hub-host>:1883` 的网络连通性与 broker 鉴权凭据。 |
| 告警缺少快照缩略图 | 确认摄像头能正常响应 MQTT `cmd/snapshot` 请求且负载未饱和。 |
