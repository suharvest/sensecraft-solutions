## 套餐: 机械臂遥操与动作演示 {#default}

在 Linux 主机上部署网页遥操与动作演示控制台。接好电源与 USB 后，打开浏览器即可完成 reBot B601-DM 机械臂的示教录制、串联回放与展台巡展。

| 设备 | 用途 |
|---|---|
| reBot B601-DM | 从动机械臂，通电并接入 USB 后即可播放和循环动作 |
| reBot Arm 102 / PiPER Mate（可选） | 物理主臂，接入后解锁手把手实时遥操与动作录制 |
| Linux 主机（reComputer J40 / J30 / RK3588 / RK3576 / R11 或通用 Linux） | 运行控制台服务并提供局域网浏览器访问 |

## 步骤 1: 部署遥操服务 {#teleop_service type=docker_deploy required=true config=devices/teleop_service.yaml}

在目标 Linux 主机上启动控制台容器，默认使用 5000 端口提供网页界面与本地接口。

### 前置条件

- 目标 Linux 主机已安装 Docker，可用磁盘空间不少于 2 GB。
- 首次部署需保持网络连接，以拉取镜像并完成服务构建。

### 接线

1. 清理机械臂工作半径内的杂物，给 reBot B601-DM 接通 24 V 直流电源。
2. 将从臂的 USB 数据线接入 Linux 主机。
3. 如需现场实时遥操或录制新动作，再给 reBot Arm 102 / PiPER Mate 主臂通电并插上 USB 数据线。

> 仅播放已有动作时无需连接主臂，后续随时插上主臂即可自动识别上线。

### 部署目标 {#local type=local config=devices/teleop_service.yaml}

### 部署目标 {#edge_host type=remote device_name="Linux 主机" config=devices/teleop_service.yaml default=true}

### 故障排查

| 现象 | 处理建议 |
|---|---|
| 页面持续显示等待从臂上线 | 确认机械臂 24 V 电源开关已打开且 USB 线插紧；仅接 USB 未通主电时不会上线。 |
| 插上主臂后遥操按钮仍不可点击 | 等待 2 秒自动探测完成，或执行 `docker logs rebot-teleop-interact` 确认主机已识别主臂串口。 |
| 5000 端口已被占用 | 在步骤 1 配置项中将「Web 控制台端口」改为其他空闲端口（如 `5050`）后重新部署。 |

## 步骤 2: 打开操作台 {#verify_workbench type=web_dashboard verify=true required=true config=devices/verify_workbench.yaml}

在浏览器中打开控制台，确认机械臂进入「待机就绪」状态并完成一次快速验证。

### 检查内容

1. 顶部状态栏显示「待机就绪」，「从臂」指示灯亮绿。
2. 左侧「关节遥测」实时显示 7 个关节角度，可自由切换角度（`°`）与弧度（`rad`）。
3. 若已接入主臂，按 `R` 录制一段短动作并用空格结束，在顶部快审条点击试播确认动作回放正常。
4. 点击右上角「设备与设置」，确认可配置开机自动巡展、一键慢速回零并卸力或让出硬件串口。

### 故障排查

| 现象 | 处理建议 |
|---|---|
| 浏览器无法打开页面 | 在主机运行 `docker ps` 确认 `rebot-teleop-interact` 处于运行状态，并检查防火墙是否放行 5000 端口。 |
| 机械臂停在急停锁定状态 | 先确认机械臂周围无碰撞与遮挡，再在页面点击确认安全即可回到待机。 |
| 其他程序提示串口被占用 | 打开右上角「设备与设置」，点击「让出硬件串口」移交连接，使用结束后再点击收回。 |

### 部署完成

控制台已准备就绪。现在可以直接录制新动作、勾选多段动作串联循环，或开启开机自动巡展用于展台演示。

#### 常用快捷键

| 按键 | 功能 |
|---|---|
| `Esc` | 随时触发急停并原地锁停机械臂 |
| `Space` | 停止当前播放，或停止并保存当前录制 |
| `R` | 开始或停止录制动作（需接入主臂） |
| `T` | 开启或退出主从实时遥操（需接入主臂） |

#### 本地接口示例

同一局域网内的其他程序可直接查询实时状态、读取动作库或请求释放硬件连接：

```bash
curl http://<host>:5000/api/state
curl http://<host>:5000/api/actions
curl -X POST http://<host>:5000/api/hardware/release
```

#### 相关链接

- 项目仓库与进阶配置说明：[rebot-teleop-interact](https://github.com/Love4yzp/rebot-teleop-interact)
