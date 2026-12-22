## 套餐: 瑞芯微 RK3576 边缘盒子 {#rk3576_box}

在瑞芯微 RK3576 主机上部署两阶段暴力打斗检测。

| 设备 | 用途 |
|---|---|
| reComputer RK3576 | 运行两阶段 RKNN NPU 推理、MQTT 发布与 SenseCraft Web 面板 |

**重要提示**：本方案不是人身安全认证产品。模型许可：非商用（训练数据 CC BY-NC 4.0 与 RWF-2000；检测器 YOLO11n 为 AGPL-3.0）；商用可基于你的现场数据重新训练，联系我们。

## 步骤 1: 在 RK3576 上部署 {#rk3576_deploy type=docker_deploy config=devices/rk3576_violence.yaml}


### Target: 本机部署 {#local type=local config=devices/rk3576_violence.yaml}

直接在当前主机部署。

### Target: 远程主机部署 {#remote type=remote config=devices/rk3576_violence.yaml}

通过 SSH 部署到远程边缘主机。
### 前置条件

- RK3576 主机已安装 Docker 与 `docker compose`。
- 宿主 `/usr/lib/librknnrt.so` 可正常只读挂载。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 找不到 `librknnrt.so` | 检查宿主 RKNN 运行时（`2.3.2`）与挂载路径 |

### 部署完成

#### 快速验证

1. 浏览器打开 `http://<host>:8081/?lang=zh` 查看 SenseCraft 实时监控面板。
2. 订阅 MQTT `1883` 端口 `vision/violence/#`，确认收到 `violence.alert/1` 载荷。

#### 下一步

- 按实际机位微调 `config.yaml` 中的 `max_dist_pct` 与 `min_fight_confidence`。

## 步骤 2: 在 SenseCraft 监控面板验证 {#verify_rk3576 type=web_dashboard config=devices/verify_web.yaml}

打开 SenseCraft 监控面板确认人员检测框与 8 帧冲突概率。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 监控面板无法打开 | 运行 `docker ps` 确认容器处于运行状态，并检查宿主机防火墙已放行 `8081` 端口。 |
| 画面无检测框或无告警 | 查看容器日志确认 RTSP 视频流地址可达且 RKNN 模型加载成功。 |

---

## 套餐: 瑞芯微 RK3588 边缘盒子 {#rk3588_box}

在瑞芯微 RK3588 主机上部署两阶段暴力打斗检测。

| 设备 | 用途 |
|---|---|
| reComputer RK3588 | 运行两阶段 RKNN NPU 推理、MQTT 发布与 SenseCraft Web 面板 |

**重要提示**：本方案不是人身安全认证产品。模型许可：非商用（训练数据 CC BY-NC 4.0 与 RWF-2000；检测器 YOLO11n 为 AGPL-3.0）；商用可基于你的现场数据重新训练，联系我们。

## 步骤 1: 在 RK3588 上部署 {#rk3588_deploy type=docker_deploy config=devices/rk3588_violence.yaml}


### Target: 本机部署 {#local type=local config=devices/rk3588_violence.yaml}

直接在当前主机部署。

### Target: 远程主机部署 {#remote type=remote config=devices/rk3588_violence.yaml}

通过 SSH 部署到远程边缘主机。
### 前置条件

- RK3588 主机已安装 Docker 与 `docker compose`。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| `librknnrt.so` 版本不匹配 | 核对宿主内核 NPU 驱动与 `/usr/lib/librknnrt.so` 版本 |

### 部署完成

#### 快速验证

1. 浏览器打开 `http://<host>:8081/?lang=zh` 查看 SenseCraft 实时监控面板。

#### 下一步

- 在 `config.yaml` 中填入实际摄像头 RTSP 地址。

## 步骤 2: 在 SenseCraft 监控面板验证 {#verify_rk3588 type=web_dashboard config=devices/verify_web.yaml}

打开 SenseCraft 监控面板确认人员检测框与 8 帧冲突概率。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 监控面板无法打开 | 运行 `docker ps` 确认容器处于运行状态，并检查宿主机防火墙已放行 `8081` 端口。 |
| 画面无检测框或无告警 | 查看容器日志确认 RTSP 视频流地址可达且 RKNN 模型加载成功。 |

---

## 套餐: NVIDIA Jetson Orin NX {#jetson_box}

在 NVIDIA Jetson Orin NX 上部署两阶段暴力打斗检测。

| 设备 | 用途 |
|---|---|
| reComputer J40（Jetson Orin NX） | 运行两阶段 TensorRT FP16 推理、MQTT 发布与 SenseCraft Web 面板 |

**重要提示**：本方案不是人身安全认证产品。模型许可：非商用（训练数据 CC BY-NC 4.0 与 RWF-2000；检测器 YOLO11n 为 AGPL-3.0）；商用可基于你的现场数据重新训练，联系我们。

## 步骤 1: 在 Jetson Orin NX 上部署 {#jetson_deploy type=docker_deploy config=devices/jetson_violence.yaml}


### Target: 本机部署 {#local type=local config=devices/jetson_violence.yaml}

直接在当前主机部署。

### Target: 远程主机部署 {#remote type=remote config=devices/jetson_violence.yaml}

通过 SSH 部署到远程边缘主机。
### 前置条件

- 主机已安装 JetPack 6.x、NVIDIA 容器运行时与 `trtexec`。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 容器内报 CUDA error 999 | 检查 `NVIDIA_VISIBLE_DEVICES=all` 与 `runtime: nvidia` 配置 |

### 部署完成

#### 快速验证

1. 浏览器打开 `http://<host>:8081/?lang=zh` 查看 SenseCraft 实时监控面板。

#### 下一步

- 在 `config.yaml` 中填入实际摄像头 RTSP 地址。

## 步骤 2: 在 SenseCraft 监控面板验证 {#verify_jetson type=web_dashboard config=devices/verify_web.yaml}

打开 SenseCraft 监控面板确认人员检测框与 8 帧冲突概率。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 监控面板无法打开 | 运行 `docker ps` 确认容器处于运行状态，并检查宿主机防火墙已放行 `8081` 端口。 |
| 画面无检测框或无告警 | 查看容器日志确认 RTSP 视频流地址可达且 TensorRT 引擎加载成功。 |
