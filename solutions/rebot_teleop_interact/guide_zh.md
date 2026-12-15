## 套餐: 物理主从遥操与动作工作台 {#default}

在连接 **reBot B601-DM** 的 Linux 主机上一键部署待机优先遥操、动作录制、循环串联与串口让权工作台。

| 设备 | 用途 |
|---|---|
| reBot B601-DM | 七轴从动机械臂（6 臂关节 + 平行夹爪），经 USB-CAN 通信 |
| reBot Arm 102 / PiPER Mate（可选） | CH340 USB 串口物理主臂，用于实时主从遥操与示教录制 |
| Linux 主机（reComputer J40 / J30 / RK3588 / RK3576 / R11 或通用 Linux） | 运行 Docker 容器，对外提供网页控制台、REST API 与 10 Hz WebSocket 状态流 |

## 步骤 1: 部署遥操工作台服务 {#teleop_service type=docker_deploy required=true config=devices/teleop_service.yaml}

构建并启动 `rebot-teleop-interact` 容器，透传宿主机 USB 串口并在 5000 端口提供服务。

### 前置条件

- 目标 Linux 主机已安装 Docker 20+ 与 Docker Compose v2，且至少有 2 GB 可用磁盘空间。
- 首次部署需联网拉取基础镜像层并从 GitHub 构建前后端容器。
- 可在宿主机运行 `ls -l /dev/ttyUSB* /dev/ttyACM*` 确认串口字符设备主设备号（默认已放行 `166` CDC ACM、`188` CH340 与 `170` CH343）。

### 接线

1. 为 **reBot B601-DM** 从动机械臂接通 **24 V 直流电源**，确认工作半径内无人员与障碍物。
2. 将从动臂的 **USB-CAN 适配器**插入 Linux 主机 USB 接口（通常识别为 `/dev/ttyACM0` 或 `/dev/ttyCH343USB0`）。
3. *（可选）* 如需物理主从遥操或录制新动作，给 **reBot Arm 102 / PiPER Mate** 主臂通电并将其 CH340 USB 线接入主机（通常为 `/dev/ttyUSB0`）。

> 展台仅播放已有动作时无需连接主臂——服务支持纯从臂运行，也随时支持热插拔接入主臂。

### 部署目标 {#local type=local config=devices/teleop_service.yaml}

### 部署目标 {#edge_host type=remote device_name="Linux 主机" config=devices/teleop_service.yaml default=true}

### 故障排查

| 现象 | 解决办法 |
|---|---|
| 部署后页面一直停在「等待从臂」 | 确认机械臂 24 V 电机供电已打开且 USB-CAN 线插牢；仅 USB 供电时服务会主动保持离线以防假零点瞬移。 |
| 插上主臂后遥操按钮仍不可点 | 查看 `docker logs rebot-teleop-interact` 里的 CH340 只读握手日志，确认宿主机已放行主设备号 `188`。 |
| `5000` 端口被占用 | 在步骤 1 修改「Web 控制台端口」参数（例如改为 `5050`）后重新部署。 |

## 步骤 2: 打开遥操工作台 {#verify_workbench type=web_dashboard verify=true required=true config=devices/verify_workbench.yaml}

打开网页控制台，确认从臂自动进入「待机就绪」并刷新七轴实时读数，验证急停与动作回放。

### 检查内容

1. 顶部状态徽章显示 **待机就绪**，**从臂** 状态灯亮绿（接入主臂后 **主臂** 状态灯也会亮绿）。
2. 左侧关节遥测栏显示 `J1`–`J6` 与 `GRIP` 的实时角度（`°`），且可正常切换为弧度（`rad`）。
3. 点击右上角 **设备与设置**，确认可打开维护抽屉（回零卸力、电机复位、串口让权、开机自播排序与安全保护确认弹窗）。
4. 若已连接主臂，按快捷键 `R`（或点 **开始录制动作**）录一段短动作，按 `Space` 停止后在录后快审条测试 **立即试播** 或 **丢弃重录**。

### 故障排查

| 现象 | 解决办法 |
|---|---|
| 网页无法访问 | 在宿主机执行 `docker ps --filter name=rebot-teleop-interact` 确认容器健康运行，并检查 `5000` 端口防火墙放行。 |
| 运动中突然进入「急停已锁定」 | 触发了安全跳变或限位保护；查看报错提示并确认现场无遮挡后，点击 **确认安全，回到待机** 解锁。 |
| 外部程序提示串口被占用 | 打开右上角 **设备与设置** 点击 **让出硬件串口**，或在 `recordings/external_modes.json` 中配置外挂模式实现一键交接。 |

### 部署完成

你的 reBot B601-DM机械臂遥操与动作工作台现已就绪。

#### 常用键盘快捷键

- `Esc` —— 全局急停（任何运动或复位过程中立即锁停当前位姿）
- `Space` —— 停止当前回放，或停止并保存当前录制
- `R` —— 开始 / 停止录制动作（需双臂在线）
- `T` —— 开启 / 退出物理主从遥操（进入前自动平滑对齐）

#### 对接外部系统示例

同一局域网内的任意程序都可以直接读取实时状态、触发动作或申请串口让权：

```bash
# 读取当前模式、安全状态、循环圈数与七轴关节角
curl http://<host>:5000/api/state

# 获取已录制动作列表
curl http://<host>:5000/api/actions

# 安全让出串口（自动慢速回零、校验六轴到位、卸力并关闭 USB）
curl -X POST http://<host>:5000/api/hardware/release
```

#### 后续参考

- 开源仓库与外挂模式交接协议：[rebot-teleop-interact](https://github.com/Love4yzp/rebot-teleop-interact)
- 如需批量导入已有 LeRobot 录制动作，可运行仓库内置脚本 `scripts/import_lerobot_recordings.py`。
