## 套餐: 瑞芯微 RK3576 边缘盒子 {#rk3576_box}

在瑞芯微 RK3576 主机上部署基于 RKNN FP16 推理的明火与烟雾检测方案。

| 设备 | 用途 |
|---|---|
| reComputer RK3576 | 运行 RKNN NPU 推理、滑窗防抖、MQTT 发布与 SenseCraft Web 面板 |

**重要提示**：本参考设计不是认证消防报警或人身安全设备。

## 步骤 1: 在 RK3576 上部署 {#rk3576_deploy type=docker_deploy config=devices/rk3576_fire_smoke.yaml}


### Target: 本机部署 {#local type=local config=devices/rk3576_fire_smoke.yaml}

直接在当前主机部署。

### Target: 远程主机部署 {#remote type=remote config=devices/rk3576_fire_smoke.yaml}

通过 SSH 部署到远程边缘主机。
### 前置条件

- RK3576 主机已安装 Docker 与 `docker compose`。
- 宿主 `/usr/lib/librknnrt.so` 可正常只读挂载。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 找不到 `librknnrt.so` | 检查宿主 RKNN 运行时版本（`2.3.2`）与挂载路径 |
| 容器连不上摄像头 | 确认使用 `network_mode: host` 并测试 RTSP 地址可达性 |

### 部署完成

#### 快速验证

1. 浏览器打开 `http://<host>:8082/?lang=zh` 查看 SenseCraft 实时监控面板。
2. 订阅 MQTT `1883` 端口 `vision/fire-smoke/#`，确认每秒收到 `fire_smoke.alert/1` 载荷。

#### 下一步

- 按实际摄像头机位微调 `config.yaml` 中的 `conf_threshold` 与 `min_hits`。

## 步骤 2: 在 SenseCraft 监控面板验证 {#verify_rk3576 type=web_dashboard config=devices/verify_web.yaml}

打开 SenseCraft 监控面板确认实时视频检测框与告警状态。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 监控面板无法打开 | 运行 `docker ps` 确认容器处于运行状态，并检查宿主机防火墙已放行 `8082` 端口。 |
| 画面无检测框或无告警 | 查看容器日志确认 RTSP 视频流地址可达且 RKNN 模型加载成功。 |

---

## 套餐: 瑞芯微 RK3588 边缘盒子 {#rk3588_box}

在瑞芯微 RK3588 主机上部署基于 RKNN FP16 推理的明火与烟雾检测方案。

| 设备 | 用途 |
|---|---|
| reComputer RK3588 | 运行 RKNN NPU 推理、滑窗防抖、MQTT 发布与 SenseCraft Web 面板 |

**重要提示**：本参考设计不是认证消防报警或人身安全设备。

## 步骤 1: 在 RK3588 上部署 {#rk3588_deploy type=docker_deploy config=devices/rk3588_fire_smoke.yaml}


### Target: 本机部署 {#local type=local config=devices/rk3588_fire_smoke.yaml}

直接在当前主机部署。

### Target: 远程主机部署 {#remote type=remote config=devices/rk3588_fire_smoke.yaml}

通过 SSH 部署到远程边缘主机。
### 前置条件

- RK3588 主机已安装 Docker 与 `docker compose`。
- 宿主 `/usr/lib/librknnrt.so` 可正常只读挂载。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| `librknnrt.so` 版本不匹配 | 核对宿主内核 NPU 驱动与 `/usr/lib/librknnrt.so` 版本 |

### 部署完成

#### 快速验证

1. 浏览器打开 `http://<host>:8082/?lang=zh` 查看 SenseCraft 实时监控面板。

#### 下一步

- 在 `config.yaml` 中填入实际摄像头 RTSP 地址。

## 步骤 2: 在 SenseCraft 监控面板验证 {#verify_rk3588 type=web_dashboard config=devices/verify_web.yaml}

打开 SenseCraft 监控面板确认实时视频检测框与告警状态。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 监控面板无法打开 | 运行 `docker ps` 确认容器处于运行状态，并检查宿主机防火墙已放行 `8082` 端口。 |
| 画面无检测框或无告警 | 查看容器日志确认 RTSP 视频流地址可达且 RKNN 模型加载成功。 |

---

## 套餐: NVIDIA Jetson Orin NX {#jetson_box}

在 NVIDIA Jetson Orin NX 上部署基于 TensorRT FP16 推理的明火与烟雾检测方案。

| 设备 | 用途 |
|---|---|
| reComputer J40（Jetson Orin NX） | 运行 TensorRT FP16 推理、滑窗防抖、MQTT 发布与 SenseCraft Web 面板 |

**重要提示**：本参考设计不是认证消防报警或人身安全设备。

## 步骤 1: 在 Jetson Orin NX 上部署 {#jetson_deploy type=docker_deploy config=devices/jetson_fire_smoke.yaml}


### Target: 本机部署 {#local type=local config=devices/jetson_fire_smoke.yaml}

直接在当前主机部署。

### Target: 远程主机部署 {#remote type=remote config=devices/jetson_fire_smoke.yaml}

通过 SSH 部署到远程边缘主机。
### 前置条件

- 主机已安装 JetPack 6.x、NVIDIA 容器运行时与 `trtexec`。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 容器内报 CUDA error 999 | 检查 `NVIDIA_VISIBLE_DEVICES=all` 与 `runtime: nvidia` 配置 |

### 部署完成

#### 快速验证

1. 浏览器打开 `http://<host>:8082/?lang=zh` 查看 SenseCraft 实时监控面板。

#### 下一步

- 在 `config.yaml` 中填入实际摄像头 RTSP 地址。

## 步骤 2: 在 SenseCraft 监控面板验证 {#verify_jetson type=web_dashboard config=devices/verify_web.yaml}

打开 SenseCraft 监控面板确认实时视频检测框与告警状态。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 监控面板无法打开 | 运行 `docker ps` 确认容器处于运行状态，并检查宿主机防火墙已放行 `8082` 端口。 |
| 画面无检测框或无告警 | 查看容器日志确认 RTSP 视频流地址可达且 TensorRT 引擎加载成功。 |
