## 套餐: 机械臂遥操与动作演示 {#default}

在 Linux 主机上部署网页遥操与动作回放工具，接好线就能控制 reBot B601-DM 录制、播放和循环演示动作。

| 设备 | 用途 |
|---|---|
| reBot B601-DM | 从动机械臂，接电和 USB 后即可播放动作 |
| reBot Arm 102 / PiPER Mate（可选） | 主臂，接上后可手把手遥操与录制新动作 |
| Linux 主机（reComputer J40 / J30 / RK3588 / RK3576 / R11 或通用 Linux） | 运行部署包并提供网页操作台 |

## 步骤 1: 部署遥操服务 {#teleop_service type=docker_deploy required=true config=devices/teleop_service.yaml}

在目标 Linux 主机上启动机械臂控制台服务，默认使用 5000 端口。

### 前置条件

- 目标 Linux 主机已安装 Docker，剩余磁盘空间不少于 2 GB。
- 首次部署需要联网下载依赖并完成构建。

### 接线

1. 给 reBot B601-DM 接通 24 V 电源，并清空机械臂周围的杂物。
2. 把机械臂的 USB 线插到 Linux 主机上。
3. 如需现场遥操或录制新动作，再给 reBot Arm 102 / PiPER Mate 主臂通电并插上 USB 线。

> 只播已有动作时可以不接主臂，后续随时插上主臂就会自动识别。

### 部署目标 {#local type=local config=devices/teleop_service.yaml}

### 部署目标 {#edge_host type=remote device_name="Linux 主机" config=devices/teleop_service.yaml default=true}

### 故障排查

| 现象 | 处理 |
|---|---|
| 页面一直显示「等待从臂」 | 检查 24 V 电源是否打开、USB 线是否插牢；只插 USB 不通电时不会上线。 |
| 插上主臂后遥操按钮还是灰的 | 等 2 秒刷新状态，或查看 `docker logs rebot-teleop-interact` 确认主机识别到主臂 USB。 |
| 5000 端口冲突 | 在步骤 1 把「Web 控制台端口」改成其他端口（如 `5050`）后重新部署。 |

## 步骤 2: 打开操作台 {#verify_workbench type=web_dashboard verify=true required=true config=devices/verify_workbench.yaml}

打开网页操作台，确认机械臂显示「待机就绪」，试着录一段或播一段动作。

### 检查内容

1. 顶部显示「待机就绪」，从臂状态灯亮绿。
2. 左侧 7 个关节显示实时角度，可以切换角度（`°`）和弧度（`rad`）。
3. 接了主臂的话，按 `R` 开始录制、手动带主臂动一下，按空格停止，在顶部快审条点「立即试播」验证回放。
4. 点右上角「设备与设置」可以设置开机自动巡展、一键回零卸力或释放 USB 连接。

### 故障排查

| 现象 | 处理 |
|---|---|
| 打不开网页 | 在主机运行 `docker ps` 确认 `rebot-teleop-interact` 正在运行，并检查 5000 端口是否放行。 |
| 机械臂突然锁在「急停已锁定」 | 确认周围没有碰撞或遮挡，点「确认安全，回到待机」即可恢复。 |
| 别的程序提示串口被占用 | 点右上角「设备与设置」，选择「让出硬件串口」，用完后再点收回。 |

### 部署完成

机械臂已经准备就绪，可以直接在网页里录制动作、勾选多个动作串联循环，或者设为开机自动演示。

#### 常用快捷键

- `Esc`：随时急停锁住机械臂
- `Space`：停止当前播放，或停止并保存当前录制
- `R`：开始 / 停止录制（需接主臂）
- `T`：开启 / 退出主从遥操（需接主臂）

#### 程序对接示例

局域网内其他程序可以直接查询状态或释放连接：

```bash
curl http://<host>:5000/api/state
curl http://<host>:5000/api/actions
curl -X POST http://<host>:5000/api/hardware/release
```

#### 相关链接

- 项目代码与详细参数说明：[rebot-teleop-interact](https://github.com/Love4yzp/rebot-teleop-interact)
