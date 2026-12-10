# 部署 SO-ARM 螺丝检测

## 套餐: Jetson 边缘部署 {#jetson_edge}

检测站运行在 reComputer J40 系列设备上（工业形态、Orin NX 16GB 模组），系统须为 Ubuntu 22.04、L4T 36.4.3 与 5.15.148-tegra 内核。需已安装 Docker Compose v2 与 NVIDIA 容器运行时，运行 Docker 的用户应可免 `sudo` 使用 Docker。镜像与检测数据卷至少预留 22GB 空间。

本版本为内部候选版本：公开镜像名已预留但尚未推送，部署时需要检测站上已有对应镜像。

本次部署使用独立的 Compose 项目，不会改动设备上任何其他服务栈、容器或端口。

## 步骤 1: 部署检测站 {#jetson_station type=docker_deploy required=true config=devices/jetson.yaml}

可通过 SSH 或 Jetson 本机的 Docker 来部署。GPU 模型初始化后，可以打开操作看板。

### 部署目标 {#jetson_remote type=remote device=jetson device_name="Jetson Orin" config=devices/jetson.yaml default=true}

填写检测站地址、SSH 用户及密码或密钥，选择空闲的操作看板端口（默认 18849），然后开始部署。本步骤只检查前置条件，缺少时会给出明确提示并停止，不会在检测站上安装任何东西。

### 部署目标 {#jetson_local type=local device=jetson device_name="Jetson Orin" config=devices/jetson.yaml}

在 Jetson 本机打开 SenseCraft 时选择此目标，通过本机 Docker 部署。设置页直接打开 `http://127.0.0.1:18850/`。

### 前置条件

- Ubuntu 22.04 ARM64、L4T 36.4.3 与 `5.15.148-tegra` 内核。
- 已注册 NVIDIA 容器运行时的 Docker，以及 Docker Compose v2。
- 可运行 Docker 的 SSH 账号。

### 接线

1. 将检测站接通电源并接入局域网。
2. 将对准工位的摄像头接入同一局域网，检测站通过 RTSP 访问它。
3. 如需在其他机器上打开看板，请在局域网防火墙放行操作看板端口（默认 18849 TCP）。
4. 设置页仅发布在检测站的 `127.0.0.1:18850`，需通过 SSH 隧道访问，不会暴露到局域网。

### 部署完成

引擎会上传 Compose 文件，并以独立项目名启动唯一的 `station` 服务。容器内部仍保持 18848 的检测语义与 18850 的设置页端口，只有宿主机上发布的端口可配置。

容器加载定位与分类两套冻结的 FP32 TensorRT 引擎，并核对分类模型绑定后才报告健康。模型加载失败时，请查看部署日志。

尚未接入摄像头不算部署失败。检测站会启动并显示以下状态之一：

| 检测站状态 | 含义 |
|---|---|
| 摄像头未配置 | 尚未配置任何 RTSP 视频源 |
| 摄像头离线 | 已配置视频源，但没有新的画面帧 |
| 等待空台标定 | 画面已到达，仍需采集空台快照 |
| 运行中 | 标定已保存，且正在对新的画面帧做检测 |

### 故障排查

| 问题 | 处理方法 |
|------|----------|
| 找不到 `docker compose` | 在检测站上安装 Compose v2 插件后重新部署 |
| 缺少 NVIDIA 运行时 | 在检测站上为 Docker 注册 NVIDIA 容器运行时并重启 Docker 后重新部署 |
| 检测站一直未就绪 | 用 `docker compose -p soarm_screw_inspection logs --tail 80 station` 查看预检输出 |
| 端口被占用 | 在本步骤修改操作看板端口后重新部署 |
| 切换服务后部署失败 | 本次部署使用独立 Compose 项目，原有容器不受影响；可用 `docker compose -p soarm_screw_inspection down` 停止后重试 |

## 步骤 2: 打开操作看板 {#verify_dashboard type=web_dashboard required=true config=devices/dashboard.yaml}

在检测站上打开操作看板。地址自动带入步骤 1 的主机与端口（默认 18849），确认页面可访问并显示检测站状态。

### 部署完成

1. 打开部署完成页显示的检测站地址。看板会显示检测站状态、最新判定与复核队列。
2. 在检测站本机设置页配置摄像头。在你的电脑上执行 `ssh -L 18850:127.0.0.1:18850 <用户名>@<检测站IP>`，再打开 `http://127.0.0.1:18850/`。
3. 在设置页填写 RTSP 地址并保存。凭据以 `0600` 权限保存在检测站上，不会出现在 URL、查询串、日志、Compose 环境变量或任何回读结果中。
4. 清空工位后，在同一页面采集空台快照。默认裁剪流程保持发布版本的原始变换与尺寸。
5. 只有在画面帧新鲜且标定已保存时，看板才会进入运行中状态。

设置页只接受同源请求与检测站本机请求，并且它是唯一可以接受或重新配置 RTSP 视频源与空台快照的入口。

当检测站处于画面过期、离线或未配置状态时，确认或放行判定会被拒绝；看板会明确指出是哪一种状态，而不是接受该操作。

### 故障排查

| 问题 | 处理方法 |
|------|----------|
| 页面无法打开 | 等待步骤 1 完成后刷新；确认浏览器可直接访问检测站看板端口 |
| 设置页无法打开 | 设置页只绑定检测站回环接口，请通过 SSH 隧道访问 |
| 摄像头离线 | 在设置页重新测试 RTSP 地址；检测站会自动重连，并且不会提供过期画面 |
| 等待空台标定 | 清空工位后，在设置页采集空台快照 |
| 确认或放行被拒绝 | 检测站处于画面过期、离线或未配置状态，请先处理看板上显示的状态 |

#### 发布状态

内部候选版已在 Jetson 用 H.265 回放完成隔离验收。模型及必要参考素材获得公开分发授权后，即可推送 Docker Hub。现阶段可用交付的镜像归档离线安装。

如需测试私有或本地候选镜像，可用 `SOARM_IMAGE` 覆盖镜像名；当镜像已存在于检测站上时，用 `--pull never` 启动：

```bash
SOARM_IMAGE=soarm-screw-inspection:0.1.0-rc1-r36.4.3 \
  docker compose -p soarm_screw_inspection -f docker-compose.yml up -d --pull never
```

#### 参考文档

- [Jetson 工业螺丝检测](https://wiki.seeedstudio.com/jetson/industrial-screw-inspection/)
