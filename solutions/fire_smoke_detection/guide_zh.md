## 套餐: IP 摄像头 + 边缘 AI 主机 {#ip_camera_box}

在连接 RTSP 摄像头的边缘 AI 主机（`reComputer RK3576`、`reComputer RK3588`、`reComputer J40` 或 `reComputer J30`）上部署明火与烟雾检测方案。

| 设备 | 用途 |
|---|---|
| reComputer RK3576 / RK3588 | 运行 RKNN FP16 NPU 推理、滑窗防抖、MQTT 发布与 SenseCraft Web 面板 |
| reComputer J40 / J30（Jetson Orin NX / Orin Nano） | 运行 TensorRT FP16 推理、滑窗防抖、MQTT 发布与 SenseCraft Web 面板 |
| IP 摄像头 | 现有户外或园区 RTSP 监控摄像头，提供视频流输入 |

**重要提示**：本可部署方案不是认证消防报警或人身安全设备。

## 步骤 1: 部署明火烟雾检测服务栈 {#deploy_host type=docker_deploy required=true config=devices/rk3576_fire_smoke.yaml}

选择与你的边缘 AI 主机和部署位置一致的目标。

### 前置条件

- 目标主机已安装 Docker 与 `docker compose` v2。
- **宿主机端口与安全边界**：Compose 使用 `network_mode: host`，请确保宿主机 `8082`（Web 监控面板）与 `1883`（本地 Mosquitto）端口未被占用（若宿主机已有 Mosquitto 请先停用）。内置 `mosquitto.conf` 默认 `allow_anonymous true` 仅适用于 PoC，生产环境请改为回环监听或启用鉴权 ACL/TLS。
- **SSH 用户名**：表单默认 `recomputer`，若出厂系统镜像使用 `nvidia` 或其他用户名请按实际填写。
- **RTSP 摄像头码流**：接入真实摄像头（尤其是默认 Ultra 265 / H.265 的宇视摄像头）时，建议在摄像头管理页切为 **H.264** 并先用 VLC 测通。
- **reComputer RK3576 / RK3588**：宿主 `/usr/lib/librknnrt.so`（`2.3.2`）与内核 NPU 驱动匹配，可正常只读挂载；RK3588 请确保 `./models` 目录仅保留对应的 `.rknn` 模型文件。
- **reComputer J40 / J30**：主机已安装 JetPack 6.x（L4T R36.x）、NVIDIA 容器运行时（`runtime: nvidia`）、宿主 CUDA（`/usr/local/cuda`，含 `libcudla-12-6` 提供的 `libcudart.so.12` 与 `libcudla.so.1`）、TensorRT 10.3 动态库（`libnvinfer10`：`libnvinfer.so.10`、`libnvinfer_plugin.so.10`、`libnvonnxparser.so.10`）及 Python 绑定（`python3-libnvinfer`，位于 `/usr/lib/python3.10/dist-packages/tensorrt`）。首次启动会在进程内自动将 `.onnx` 编译为 FP16 `fire_smoke_yolo11n.engine`，需等待约 **3 分钟**请勿中断（reComputer J40 实测首启 174 s，后续重启复用缓存引擎约 12 s）。

### 部署完成

#### 快速验证

1. **选择视频输入路径（`rtsp_url`）**：
   - **留空演示模式**：部署表单将 `rtsp_url` 留空，容器自动回退循环播放内置演示视频（`fire_smoke_alert.mp4` 与 `normal_scene.mp4`）。
   - **真实 RTSP 模式**：在部署表单填写 `rtsp_url`，或启动后在 Web 面板运行时设置（`POST /api/rtsp`），配置将通过 `./data:/app/data` 持久化保存至 `./data/rtsp_source.json`，重启容器不丢失。
2. 浏览器打开 `http://<host>:8082/?lang=zh` 查看 SenseCraft 实时监控面板。
3. 订阅 MQTT `1883` 端口 `vision/fire-smoke/#`，确认每秒收到 `fire_smoke.alert/1` 载荷。

#### 下一步

- 在 Web 监控面板中设置或更新真实摄像头 `RTSP_URL`（持久化至 `./data/rtsp_source.json`），并按现场机位与多机 MQTT 主题需求调整 `config/config.yaml` 中的 `conf_threshold`、`min_hits` 或 `device_id`（修改后执行 `docker compose restart` 生效）。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 找不到 `librknnrt.so` 或版本不匹配（reComputer RK3576 / RK3588） | 检查宿主内核 NPU 驱动与 `/usr/lib/librknnrt.so`（`2.3.2`）只读挂载路径。 |
| `8082` 或 `1883` 端口被占用 | 执行 `ss -tulpn \| grep -E '8082\|1883'` 排查并停用冲突进程（如宿主机已有 Mosquitto 服务）。 |
| 容器连不上摄像头或 RTSP 解码失败 | 确认使用 `network_mode: host`，在宿主机同网段用 VLC 验证 RTSP 可达性，并将 Ultra 265 / H.265 码流切换为 **H.264**。 |
| 国内环境拉取 `eclipse-mosquitto:2.0` 被镜像源限流 | 部分第三方免费源（如 `docker.xuanyuan.me`）可能限流；建议使用 SenseCraft 部署工具部署（自动重写至 `docker.m.daocloud.io`）或在 `/etc/docker/daemon.json` 将 `https://docker.m.daocloud.io` 置于首位。 |
| 容器内报 CUDA error 999 或缺少 `libnvinfer.so.10` / `tensorrt`（Jetson） | 检查 `NVIDIA_VISIBLE_DEVICES=all`、`runtime: nvidia` 与宿主机 `libnvinfer10`、`python3-libnvinfer` 安装状态。 |
| Jetson 报 `libcudla.so.1` 空目录 / `Is a directory` | 历史错误 bind-mount 可能在宿主机残留无包归属空目录 `/usr/lib/aarch64-linux-gnu/nvidia/libcudla.so.1`（真实库位于 `/usr/local/cuda/targets/aarch64-linux/lib/`）。用 `ls -ld` 与 `dpkg -S` 确认后执行 `sudo rmdir /usr/lib/aarch64-linux-gnu/nvidia/libcudla.so.1` 清理。 |
| 更换 Jetson 机型或升级 JetPack 后 `.engine` 反序列化失败 | 删除 `./models/fire_smoke_yolo11n.engine` 并重启容器，触发从 `fire_smoke_yolo11n.onnx` 重新编译。 |

### 部署目标 {#rk3576_remote type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_fire_smoke.yaml default=true}

通过 SSH 部署到远程 reComputer RK3576 主机。

### 部署目标 {#rk3576_local type=local device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_fire_smoke.yaml}

直接在当前 reComputer RK3576 主机上部署。

### 部署目标 {#rk3588_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_fire_smoke.yaml}

通过 SSH 部署到远程 reComputer RK3588 主机。

### 部署目标 {#rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_fire_smoke.yaml}

直接在当前 reComputer RK3588 主机上部署。

### 部署目标 {#jetson_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_fire_smoke.yaml}

通过 SSH 部署到远程 reComputer J40（Jetson Orin NX）主机。

### 部署目标 {#jetson_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_fire_smoke.yaml}

直接在当前 reComputer J40（Jetson Orin NX）主机上部署。

### 部署目标 {#j30_remote type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_fire_smoke.yaml}

通过 SSH 部署到远程 reComputer J30（Jetson Orin Nano 8GB）主机。

### 部署目标 {#j30_local type=local device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_fire_smoke.yaml}

直接在当前 reComputer J30（Jetson Orin Nano 8GB）主机上部署。

## 步骤 2: 在 SenseCraft 监控面板验证 {#verify_web type=web_dashboard required=true config=devices/verify_web.yaml}

打开 SenseCraft 监控面板确认实时视频检测框与告警状态。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 监控面板无法打开 | 运行 `docker ps` 确认容器处于运行状态，并检查宿主机防火墙已放行 `8082` 端口。 |
| 画面无检测框或无告警 | 查看容器日志确认 RTSP 视频流地址可达且 RKNN / TensorRT 模型加载成功。 |

## 套餐: 边缘 AI 摄像头 {#ai_camera}

直接在 **reCamera Pro**（`vision-generic` 0.1.1，RV1126B NPU）或 **reCamera 2002**（`vision-edge`，SG2002 TPU）上运行明火烟雾检测与滑窗防抖（`vb.config/1` + `temporal_debounce` + `fire_smoke_v1`），无需外接边缘计算主机。

**重要提示**：本可部署方案不是认证消防报警或人身安全设备。reCamera Pro 端到端实机验证尚在进行中；reCamera 2002 已标注 `verified: [hardware]`。

## 步骤 1: 在 AI 摄像头上部署明火烟雾运行时 {#deploy_ai_camera type=recamera_pro_app required=true config=devices/recamera_pro_fire_smoke.yaml}

选择与你摄像头型号一致的模式（**reCamera Pro** 走 HTTPS 应用中心，**reCamera 2002** 走 SSH `.deb` 安装）。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 表单字段与摄像头不匹配 | 请在下方切换与设备一致的模式（**reCamera Pro** 对应应用中心 HTTPS，**reCamera 2002** 对应 SSH）。 |
| `min_hits` 参数校验失败 | 请确保满足 `1 <= min_hits <= window_size`（默认 `min_hits=5`、`window_size=8`）。 |

### 模式: reCamera Pro {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/recamera_pro_fire_smoke.yaml default=true}

通过 HTTPS 443 端口配置并激活设备已预装的 `vision-generic`（`0.1.1`）的 `fire_smoke_v1` 模式，开启 `temporal_debounce` 并加载其内置的 `fire_smoke_yolo11n.rv1126b.int8.rknn` 模型（`{"0": "smoke", "1": "fire"}`）。

### 前置条件

1. 先在 reCamera Pro 应用中心预装 `vision-generic`（`0.1.1`，归档参考地址 `https://sensecraft-statics.seeed.cc/solution-app/vision-generic/packages/vision-generic-0.1.1-arm64.tar.gz`，SHA-256 `73ebe6033859a5b9af2ac3e3b0f671dd7826cd758ede6d51e3ba9d57a5aba3a5`）；其内置明火烟雾模型 `fire_smoke_yolo11n.rv1126b.int8.rknn`（SHA-256 `64b1b194143e4cf4a424b9702eafe913e905ef82383fc1672424c049a036b294`）提供 `smoke` 与 `fire` 类别。
2. 准备好摄像头局域网 IP 及 `admin` Web 控制台密码（HTTPS 443 端口）。
3. 可选 MQTT 告警：填写 `mqtt_host` 后将向 `vision/fire-smoke/<device_id>/<stream_id>` 发布 `fire_smoke.alert/1`；若启用 broker 鉴权，请同时填写 `mqtt_username` 与 `mqtt_password`，且两者均须使用不含空白的可见 ASCII 并至少包含一个 `0-9`、`+`、`-`、`.`、`e`、`E` 以外的字符。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 提示 `'vision-generic' is not installed` | 请先在 reCamera Pro 应用中心安装 `vision-generic`（`0.1.1`），随后重试步骤 1。 |
| 激活时报模型或协议不匹配 | 确认设备已安装 `vision-generic` `0.1.1`（旧版 `0.1.0` 不含明火烟雾模型）。 |
| 443 端口登录被拒 | 检查摄像头 IP 与 `admin` Web 控制台密码。 |

### 模式: reCamera 2002 {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/recamera_2002_fire_smoke.yaml}

预检输入参数与设备前置条件，通过 SSH 安装 `vision-edge_0.1.0_riscv64.deb` 与 `fire_smoke_yolo11n_cv181x_int8.cvimodel`，原子写入 `/userdata/local/apps/vision-edge.config.json`（`vb.config/1`、`fire_smoke_v1`、`temporal_debounce`），交由引擎 `auto_start: true` 统一启动并注册开机自启，默认关闭无鉴权局域网调试视频流（`STREAM_MODE=none`、`DEBUG_ENABLED=0`）。

### 前置条件

1. 通过 USB（默认 IP `192.168.42.1`）或局域网以太网/PoE 连接 reCamera 2002。
2. 准备好 SSH 用户 `recamera` 及设备密码。
3. 鉴权 MQTT 服务器（可选）：为避免密码出现在远程命令行参数中或在部署前覆盖线上密码，填写 `mqtt_username` 前请先在交互式 SSH TTY 上强制关闭回显读取输入（失败即中止、退出或中断时恢复终端设置，并显式拒绝符号链接祖先）创建严格 `0600` 候选文件：`sudo sh -c 'set -eu; tmp=""; saved=$(stty -g); trap '\''stty "$saved" 2>/dev/null || true; rm -f "${tmp:-}"'\'' EXIT; trap '\''exit 129'\'' HUP; trap '\''exit 130'\'' INT; trap '\''exit 143'\'' TERM; for d in /userdata /userdata/local /userdata/local/apps; do [ ! -L "$d" ] || exit 1; if [ -e "$d" ]; then [ -d "$d" ] || exit 1; else mkdir "$d"; chmod 755 "$d"; fi; done; dst=/userdata/local/apps/vision-edge.mqtt.password.new; [ ! -L "$dst" ] && [ ! -d "$dst" ] || exit 1; tmp=$(umask 077 && mktemp /userdata/local/apps/.ve_pw_stage.XXXXXX); stty -echo; IFS= read -r pw; stty "$saved"; printf "\n"; printf "%s" "$pw" > "$tmp"; chmod 600 "$tmp"; mv -f "$tmp" "$dst"; tmp=""'`（输入密码后回车）。
4. 可选视频流：如在隔离调试内网需要开放无鉴权 WebSocket 调试视频流（`ws://<camera-ip>:8001/`），可在表单中将 `debug_stream` 选为**仅限内网调试开启**；如需开启鉴权 RTSP（`rtsp://<camera-ip>:8554/live0`），请在 `0600` 权限的 `/etc/vision-edge.secrets` 中写入 `VE_RTSP_USER` 与 `VE_RTSP_PASS`，并将 `/etc/vision-edge.conf` 的 `STREAM_MODE` 改为 `both`。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| `K92vision-edge` / `S92vision-edge` 启动或 `/healthz` 就绪校验失败 | 通过 SSH 查看 `/var/log/vision-edge.log`，确认 `/userdata/local/apps/vision-edge.config.json`、模型 SHA-256（`5432481c4a6e7fb802899312b5a33e335725d873d684e91f1a9f24df95634a2b`）及 MQTT 服务器连通性。 |
| 摄像头被其他应用占用 | `K92vision-edge` 会向冲突 VPSS 进程发送温和的 `SIGTERM`；如仍被占用，请先停止旧应用或重启摄像头。 |

## 步骤 2: 验证摄像头状态与告警输出 {#verify_ai_camera type=video_stream required=true verify=true}

确认摄像头运行时处于活跃状态，并通过 MQTT 校验 `fire_smoke.alert/1` 告警载荷。

### 部署完成

- **reCamera Pro**：浏览器打开 `https://<camera-ip>/`，在应用中心确认 `vision-generic` 已激活并显示实时检测框，如配置了 MQTT 可进一步订阅校验告警。
- **reCamera 2002（SSH 登录摄像头）**：执行 `curl -fsS http://127.0.0.1:8099/healthz`，确认 JSON 返回 `"status": "ok"`、`"infer_failed": false`、`"frame_stale": false`、`"frames" > 0`，并在启用 MQTT 时返回 `"mqtt_connected": true`（HTTP 200 也可能包含 `"status": "degraded"`）；执行 `[ -x /etc/init.d/S92vision-edge ] && /etc/init.d/S92vision-edge status || /etc/init.d/K92vision-edge status` 确认进程在线，并可访问 `http://127.0.0.1:8099/snapshot.jpg`（或 `/preview/<stream_id>.jpg`）获取本机回环抓图。
- **MQTT 告警（双平台通用，推荐）**：执行 `mosquitto_sub -h <mqtt_host> -p <mqtt_port> -t 'vision/fire-smoke/<device_id>/<stream_id>' -v`（若 broker 开启鉴权，请通过 `0600` 权限的 Mosquitto 客户端选项文件传入凭据，勿在命令行使用 `-P` 暴露密码），确认收到该摄像头发布的 `fire_smoke.alert/1` 载荷。
- **可选局域网调试流（reCamera 2002）**：仅当步骤 1 显式启用 `debug_stream=ws_lan`（隔离调试网）时，可连接 `ws://<camera-ip>:8001/`（`/results` 为 JSON 结果）。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 未收到 MQTT 告警消息 | 确认步骤 1 已填写 `mqtt_host`，且摄像头所在网段可访问 `mqtt_port`（默认 `1883`）。 |
| 8001 端口连接被拒（reCamera 2002） | 默认关闭 8001 端口（`debug_stream=disabled`）；仅在需要临时内网调试时重新运行步骤 1 并显式启用 `debug_stream=ws_lan`。 |
