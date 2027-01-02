## 套餐: IP 摄像头 + 边缘 AI 主机 {#ip_camera_box}

在连接 RTSP 摄像头的边缘 AI 主机（`reComputer RK3576`、`reComputer RK3588` 或 `reComputer J40`）上部署两阶段暴力打斗检测。

| 设备 | 用途 |
|---|---|
| reComputer RK3576 / RK3588 | 运行两阶段 RKNN FP16 NPU 推理、MQTT 发布与 SenseCraft Web 面板 |
| reComputer J40（Jetson Orin NX） | 运行两阶段 TensorRT FP16 推理、MQTT 发布与 SenseCraft Web 面板 |
| IP 摄像头 | 现有 RTSP 监控或公交车厢摄像头，提供视频流输入 |

**重要提示**：只适合演示。正常画面会误报，多数打斗报不出来，一次告警可能持续几十秒。不要用它触发动作。本方案不是人身安全认证产品。随附模型仅供评估，不能商用（训练数据 CC BY-NC 4.0 与 RWF-2000；检测器 YOLO11n 为 AGPL-3.0）；商用可基于你的现场数据重新训练，联系我们。

## 步骤 1: 部署暴力检测服务栈 {#deploy_host type=docker_deploy required=true config=devices/rk3576_violence.yaml}

选择与你的边缘 AI 主机和部署位置一致的目标。

### 前置条件

- 目标主机已安装 Docker 与 `docker compose`。
- **RK3576 / RK3588**：宿主 `/usr/lib/librknnrt.so`（`2.3.2`）与内核 NPU 驱动匹配，可正常只读挂载。
- **reComputer J40**：主机已安装 JetPack 6.x、NVIDIA 容器运行时与 `trtexec`。

### 部署完成

#### 快速验证

1. 浏览器打开 `http://<host>:8081/?lang=zh` 查看 SenseCraft 实时监控面板。精简镜像（`0.1.0-ippfix-nosamples`）不含内置演示视频：若部署时留空 `RTSP_URL`，服务会以等待模式正常启动，在 Web 面板中填入摄像头 RTSP 地址后即开始推理。
2. 订阅 MQTT `1883` 端口 `vision/violence/#`，确认收到 `violence.alert/1` 载荷。

#### 下一步

- 在 Web 面板中配置或修改摄像头 `RTSP_URL`（持久化保存在 `./data` 目录），并按实际机位微调 `config.yaml` 中的 `max_dist_pct` 与 `min_fight_confidence`。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 找不到 `librknnrt.so` 或版本不匹配（RK3576 / RK3588） | 核对宿主内核 NPU 驱动与 `/usr/lib/librknnrt.so`（`2.3.2`）挂载路径 |
| 部署失败，`mosquitto` 反复重启：端口 `1883` 已被占用 | 本方案固定使用 `1883` 端口。运行 `sudo ss -ltnp "sport = :1883"` 查看是哪个程序在用。不需要它就先停掉，再重新部署；需要保留它，就把本方案部署到另一台设备。 |
| 容器内报 CUDA error 999（Jetson） | 检查 `NVIDIA_VISIBLE_DEVICES=all` 与 `runtime: nvidia` 配置 |

### 部署目标 {#rk3576_remote type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_violence.yaml default=true}

通过 SSH 部署到远程 reComputer RK3576 主机。

### 部署目标 {#rk3576_local type=local device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_violence.yaml}

直接在当前 reComputer RK3576 主机上部署。

### 部署目标 {#rk3588_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_violence.yaml}

通过 SSH 部署到远程 reComputer RK3588 主机。

### 部署目标 {#rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_violence.yaml}

直接在当前 reComputer RK3588 主机上部署。

### 部署目标 {#jetson_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_violence.yaml}

通过 SSH 部署到远程 reComputer J40（Jetson Orin NX）主机。

### 部署目标 {#jetson_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_violence.yaml}

直接在当前 reComputer J40（Jetson Orin NX）主机上部署。

## 步骤 2: 在 SenseCraft 监控面板验证 {#verify_web type=web_dashboard required=true config=devices/verify_web.yaml}

打开 SenseCraft 监控面板确认人员检测框与 8 帧冲突概率。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 监控面板无法打开 | 运行 `docker ps` 确认容器处于运行状态，并检查宿主机防火墙已放行 `8081` 端口。 |
| 画面无检测框或无告警 | 查看容器日志确认 RTSP 视频流地址可达且 RKNN / TensorRT 模型加载成功。 |
