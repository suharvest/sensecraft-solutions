## 套餐: 机械臂遥操与动作演示 {#default}

在 Linux 主机上部署轻量级网页遥操与动作演示控制台，接好电源与 USB 即可完成 reBot B601-DM 的示教录制、内置动作回放与展台巡展。

| 设备 | 用途 |
|---|---|
| reBot B601-DM | 七轴从动机械臂（24 V 直流供电 + USB-CAN），执行内置与自录动作 |
| Star Arm 102 / reBot Arm 102 | 物理主臂（CH340 USB），用于手把手实时遥操与动作录制 |
| Linux 主机（reComputer J40 / reComputer RK3588 或通用 Linux） | 运行单容器控制台服务并提供局域网浏览器访问 |

## 步骤 1: 部署遥操服务 {#teleop_service type=docker_deploy required=true config=devices/teleop_service.yaml}

在目标 Linux 主机上启动单容器控制台，默认通过 5000 端口提供网页界面与本地接口。

### 前置条件

- 目标 Linux 主机已安装 Docker 与 Docker Compose v2，可用磁盘空间不少于 2 GB。
- 首次部署需保持网络连接，以拉取预构建容器镜像。
- 准备好目标主机的 SSH 登录信息（reComputer 主机默认用户名通常为 `recomputer` 或 `seeed`）。

### 接线

1. 清理机械臂工作半径内的杂物，为 reBot B601-DM 接通带独立物理急停开关的 24 V 直流电源。
2. 将从臂的 USB-CAN 数据线接入 Linux 主机。
3. 为 Star Arm 102 主臂通电并插上 USB 数据线，用于现场实时遥操与动作录制。

> 若仅临时演示内置或已有动作，拔掉主臂后从臂仍可独立安全回放，随时插回即自动识别上线。

### 部署目标 {#local type=local config=devices/teleop_service.yaml}

直接部署到当前 Linux 主机。

### 部署目标 {#edge_host type=remote device_name="Linux 主机" config=devices/teleop_service.yaml default=true}

通过 SSH 远程部署到目标 Linux 主机。

### 故障排查

| 现象 | 处理建议 |
|---|---|
| 页面持续显示等待从臂上线 | 确认机械臂 24 V 电源开关已打开且 USB 线插紧；仅接 USB 未通主电时不会上线。 |
| 插上 Star Arm 102 后遥操按钮仍不可点击 | 等待 2 秒自动探测完成，或执行 `cd ~/rebot-teleop-interact && docker compose logs` 确认主机已识别主臂串口。 |
| 5000 端口已被占用 | 在步骤 1 配置项中将「Web 控制台端口」改为其他空闲端口（如 `5050`）后重新部署。 |

## 步骤 2: 打开操作台 {#verify_workbench type=web_dashboard verify=true required=true config=devices/verify_workbench.yaml}

在浏览器中打开控制台，确认机械臂进入待机就绪并完成一次快速验证。

### 检查内容

1. 顶部状态栏显示「待机就绪」，「从臂」指示灯亮绿。
2. 关节遥测实时显示 7 个关节角度，可自由切换角度（`°`）与弧度（`rad`）。
3. 确认清场后试播一条内置安全动作（如 `wave` 或 `nod`）；若已接 Star Arm 102，可按 `R` 录一段短动作并用空格结束试播。
4. 点击右上角「设备与设置」，确认开机自动巡展、慢速回零卸力与硬件串口让权功能正常。

### 故障排查

| 现象 | 处理建议 |
|---|---|
| 浏览器无法打开页面 | 在主机运行 `docker ps` 确认 `rebot-teleop-interact` 处于运行状态，并检查防火墙是否放行 5000 端口。 |
| 机械臂停在急停锁定状态 | 先确认机械臂周围无碰撞与遮挡，再在页面点击确认安全即可回到待机。 |
| 其他程序提示串口被占用 | 打开右上角「设备与设置」，点击「让出硬件串口」移交连接，使用结束后再点击收回。 |

### 部署完成

控制台已准备就绪。现在可以直接回放内置动作、接入 Star Arm 102 录制新动作，或开启开机自动巡展。

#### 常用快捷键

| 按键 | 功能 |
|---|---|
| `Esc` | 随时触发急停并原地锁停机械臂 |
| `Space` | 停止当前播放，或停止并保存当前录制 |
| `R` | 开始或停止录制动作（需接入 Star Arm 102 主臂） |
| `T` | 开启或退出主从实时遥操（需接入 Star Arm 102 主臂） |

## 套餐: 语音控制机械臂（reSpeaker） {#voice_respeaker}

搭配 reSpeaker XVF3800 或 reSpeaker Flex 麦克风阵列，在同一台边缘主机上部署机械臂控制台、全本地流式语音服务与展厅语音调度，实现中英文口令控臂与随时喊停。

| 设备 | 用途 |
|---|---|
| reBot B601-DM | 七轴从动机械臂，执行内置与自录动作 |
| Star Arm 102 / reBot Arm 102 | 物理主臂，用于手把手示教与录制自定义动作 |
| reSpeaker XVF3800 或 reSpeaker Flex + 音箱 | 硬件回声消除远场麦克风阵列与语音播报音箱 |
| reComputer J40（16 GB，JetPack 6.2）或 reComputer RK3588（16 GB） | 单机运行机械臂控制台、本地语音识别合成与调度服务 |

## 步骤 1: 部署语音与机械臂服务栈 {#deploy_voice_respeaker type=docker_deploy required=true config=devices/voice_respeaker_j40.yaml}

在 reComputer J40 或 reComputer RK3588 上启动机械臂控制台、本地语音引擎与语音调度服务。

### 前置条件

- 已安装 Docker 与 Docker Compose v2，纯动作模式预留至少 10 GB 可用磁盘（首次启动需下载约 3–4 GB 本地语音模型，预计耗时 10–15 分钟）；若启用 J40 可选**本地 AI 对话（`local-llm`，`:8622` 运行 `Qwen3.5-4B`）**，请预留至少 20 GB 可用磁盘，首次拉取引擎约需等待最长 15 分钟（`mem_limit: 6g`，实测与语音、调度及机械臂全栈并跑时整机仍余约 2.9 GiB 内存）。
- **reComputer J40**：系统须为 **JetPack 6.2（L4T R36）** 并已安装 `nvidia-container-toolkit`。
- **reComputer RK3588**：须为 16 GB 内存版本并已加载 RKNN NPU 驱动（`/dev/rknpu`）。
- 中国大陆网络环境保持默认 `HF_ENDPOINT=https://hf-mirror.com`；海外环境可改为 `https://huggingface.co`。
- `REBOT_ADMIN_TOKEN` 保持留空即可：首次打开机械臂控制台（`:5000`）时直接在网页设置管理员密码；`OVS_CONTROL_API_KEY` 保持留空时，语音控制台（`:18000`）**默认免密直进局域网后台**（仅在填写密钥后对 `:18000` 写入接口启用 Bearer 鉴权）。单机合装开箱即连，展厅或跨机部署可在网页内随时轮换或重新配对。

### 接线

1. 在 reBot B601-DM 的 24 V 电源回路串联触手可及的独立物理急停开关，并清空机械臂活动范围。
2. 将 reBot B601-DM 的 USB-CAN 线接入边缘主机（建议使用 `/dev/serial/by-id/...` 固定串口）。
3. 将 reSpeaker XVF3800 或 reSpeaker Flex 及音箱接入同一主机（音箱优先接在 reSpeaker 的 3.5 mm 音频口，便于硬件回声消除获取参考信号）。
4. 将 Star Arm 102 主臂通电并接入主机 USB（录制新动作时在配置中将「Star Arm 102 主臂接入模式」切为自动识别，正式面向观众展出时可切回关闭以防误碰）。

### 部署目标 {#voice_respeaker_j40_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/voice_respeaker_j40.yaml default=true}

通过 SSH 部署到运行 JetPack 6.2 的 reComputer J40。

### 部署目标 {#voice_respeaker_j40_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/voice_respeaker_j40.yaml}

直接部署到当前运行 JetPack 6.2 的 reComputer J40。

### 部署目标 {#voice_respeaker_rk3588_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/voice_respeaker_rk3588.yaml}

通过 SSH 部署到 reComputer RK3588（16 GB，RKNN NPU 加速）。

### 部署目标 {#voice_respeaker_rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/voice_respeaker_rk3588.yaml}

直接部署到当前 reComputer RK3588（16 GB）。

### 故障排查

| 现象 | 处理建议 |
|---|---|
| 首次启动语音服务长时间等待就绪 | 首次运行需下载约 3–4 GB 本地模型，可执行 `cd ~/rebot-teleop-interact-voice && docker compose logs -f speech` 查看下载进度。 |
| 喊唤醒词或口令没有反应 | 在主机运行 `arecord -l` 确认声卡名称，填入「麦克风声卡名称」与「扬声器声卡名称」后重新部署，或执行 `cd ~/rebot-teleop-interact-voice && docker compose up -d director`。 |
| reComputer J40 报 NVIDIA 运行时错误 | 运行 `head -n 1 /etc/nv_tegra_release` 确认系统为 `R36`（JetPack 6.2），并确认已安装 `nvidia-container-toolkit`。 |
| reComputer J40 启动容器报 `iptables -t raw: Table does not exist` | Ubuntu 22.04 若安装了 `docker.io` 28+/29.x，因 Jetson L4T 5.15 内核缺少 `iptable_raw` 模块会导致桥接网络创建失败。请为 `docker.service` 配置 systemd drop-in 添加 `Environment="DOCKER_INSECURE_NO_IPTABLES_RAW=1"`，再执行 `sudo systemctl daemon-reload && sudo systemctl restart docker`。 |
| reComputer RK3588 报 NPU 设备缺失 | 确认宿主机存在 `/dev/rknpu` 设备节点后再启动服务栈。 |

## 步骤 2: 验证控制台与语音控臂 {#verify_voice_respeaker type=web_dashboard verify=true required=true config=devices/verify_voice_respeaker.yaml}

首次打开 `:5000` 设置机械臂管理员密码，进入默认免密的 `:18000` 语音控制台，确认内置动作就绪并测试语音控臂。

### 检查内容

1. 打开 `http://<device-ip>:5000` 首次在网页设置机械臂管理员密码，确认机械臂「待机就绪」且已加载 5 条内置动作（`wave`、`nod`、`dance`、`clap`、`lift`）。
2. 打开 `http://<device-ip>:18000`（默认免密直进），确认浅/深主题、中英切换、唤醒词胶囊编辑、扬声器音量与声卡热切、三档环境降噪（安静/标准/嘈杂）、XVF3800 DOA 锁向及可选 **AI 对话**热配卡片；若启用了 J40 `local-llm`，请先在主机确认 `curl -fsS http://127.0.0.1:8622/health` 返回正常后再测试对话。
3. 清场并守在物理急停旁，说 **`Hello robot`**（或 **`你好小智`**）后说 **`打个招呼`**，在 `:18000` 实时查看唤醒、ASR 原文、路由与触发状态，并测试 **`跳个舞`** 途中喊 **`停`** 立即锁停。

### 故障排查

| 现象 | 处理建议 |
|---|---|
| 语音已识别但机械臂不执行 | 检查该动作在网页中填写的开场白是否误包含了触发词或停止词（系统会防自触发拦截），修正后等待 10 秒自动同步。 |
| 需要在现场新增语音动作 | 将「Star Arm 102 主臂接入模式」切为自动识别，录完动作并填写唯一 `key` 与中英口令，展出前再切回关闭。 |
| 忘记 `:5000` 管理员密码（或更换 `:18000` 访问密钥） | `:5000` 可一键热重置（无需重启容器）：`docker exec rebot-teleop-interact python -m backend.auth_cli reset`，刷新 `:5000` 即可重新设密。`:18000` 无本地浏览器密码；若启用了可选 `OVS_CONTROL_API_KEY`，在部署配置或 `.env` 中修改后执行 `docker compose up -d director` 即可。 |
| 独立部署或跨机重新配对机械臂 | 在 `:5000` 打开「外部接入」生成接入码，粘贴到 `:18000`「机械臂配对」点击测试并保存即可，全程免命令行。 |

### 部署完成

reBot B601-DM 语音控臂演示已就绪。观众互动期间请始终保持独立 24 V 物理急停触手可及。

#### 内置安全语音口令

| 动作键名 | 中文口令 | 英文口令 |
|---|---|---|
| `wave` | `打个招呼`、`打招呼`、`挥挥手` | `wave`、`say hello`、`wave hello` |
| `nod` | `点点头`、`鞠个躬`、`敬个礼` | `nod`、`take a bow` |
| `dance` | `跳个舞`、`跳舞`、`来段舞` | `dance`、`dance for me` |
| `clap` | `鼓个掌`、`拍拍手`、`庆祝一下` | `clap`、`applause`、`cheer up` |
| `lift` | `举高高`、`抬起来`、`伸个懒腰` | `lift up`、`stretch`、`reach up` |

## 套餐: 语音与 Reachy Mini 动作联动 {#voice_reachy}

将 reBot B601-DM 与有线 Reachy Mini Lite 联动部署：观众用中英文语音触发机械臂动作，同时 Reachy Mini 转头看向机械臂并在结束后回正。

| 设备 | 用途 |
|---|---|
| reBot B601-DM | 七轴从动机械臂，执行内置与自录表演动作 |
| Star Arm 102 / reBot Arm 102 | 物理主臂，用于手把手示教与录制自定义表演动作 |
| Reachy Mini Lite | 有线 USB 桌面互动机器人，自带 XVF3800 麦与喇叭并提供转头及天线呼应（无需另接独立 reSpeaker） |
| reComputer J40（16 GB，JetPack 6.2）或 reComputer RK3588（16 GB） | 单机运行机械臂控制台、语音引擎、Reachy 守护服务与展厅调度 |

## 步骤 1: 部署语音、机械臂与 Reachy Mini 服务栈 {#deploy_voice_reachy type=docker_deploy required=true config=devices/voice_reachy_j40.yaml}

在 reComputer J40 或 reComputer RK3588 上一键拉起机械臂控制台、本地语音、Reachy Mini 控制与展厅调度服务。

### 前置条件

- 已安装 Docker 与 Docker Compose v2，纯动作模式预留至少 10 GB 可用磁盘（首次启动需下载约 3–4 GB 本地语音模型，预计耗时 10–15 分钟）；若启用 J40 可选**本地 AI 对话（`local-llm`，`:8622` 运行 `Qwen3.5-4B`）**，请预留至少 20 GB 可用磁盘，首次拉取引擎最长约需 15 分钟（`mem_limit: 6g`）。
- **reComputer J40**：系统须为 **JetPack 6.2（L4T R36）** 并已安装 `nvidia-container-toolkit`。
- **reComputer RK3588**：须为 16 GB 内存版本并已加载 `/dev/rknpu`。
- 将 Reachy Mini Lite 摆放在 reBot B601-DM 运动包络安全距离外，并记录机械臂相对 Reachy 的水平角度（`ARM_AZIMUTH_DEG`，左侧为正，右侧为负）。
- 中国大陆网络环境保持默认 `HF_ENDPOINT=https://hf-mirror.com`，海外可改为 `https://huggingface.co`。
- `REBOT_ADMIN_TOKEN` 保持留空即可：首次打开 `:5000` 时直接在网页设置机械臂管理员密码；`OVS_CONTROL_API_KEY` 保持留空时，`:18000` 语音控制台**默认免密直进**（仅可选启用 Bearer 鉴权）。单机合装开箱即连，也可在网页内随时轮换配对码或跨机配对。

### 接线

1. 在 reBot B601-DM 的 24 V 供电回路串联触手可及的独立物理急停开关，并清空机械臂运动半径。
2. 将 reBot B601-DM 的 USB-CAN 线与有线 Reachy Mini Lite 的 USB 线接入主机，并记下各自稳定的 `/dev/serial/by-id/...` 路径以防串口冲突。
3. 直接使用 Reachy Mini Lite 内置的 XVF3800 麦克风与喇叭进行拾音与播报，无需额外连接独立 reSpeaker 或音箱。
4. 将 Star Arm 102 主臂通电并接入主机 USB（录制新动作时将「Star Arm 102 主臂接入模式」切为自动识别，面向观众展出时可切回关闭以防误碰）。

### 部署目标 {#voice_reachy_j40_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/voice_reachy_j40.yaml default=true}

通过 SSH 部署到运行 JetPack 6.2 的 reComputer J40。

### 部署目标 {#voice_reachy_j40_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/voice_reachy_j40.yaml}

直接部署到当前运行 JetPack 6.2 的 reComputer J40。

### 部署目标 {#voice_reachy_rk3588_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/voice_reachy_rk3588.yaml}

通过 SSH 部署到 reComputer RK3588（16 GB，RKNN NPU 加速）。

### 部署目标 {#voice_reachy_rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/voice_reachy_rk3588.yaml}

直接部署到当前 reComputer RK3588（16 GB）。

### 故障排查

| 现象 | 处理建议 |
|---|---|
| 提示 Reachy Mini 声卡被占用 | 确认宿主机没有其他进程或宿主机版 `reachy-mini-daemon` 占用 `Reachy Mini Audio`；本方案容器已默认以 `--no-media --no-nfc` 启动，将内置声卡让给语音调度服务。 |
| 机械臂与 Reachy Mini 抢占错串口 | 将「从臂串口路径」和「Reachy Mini 串口路径」均固定为 `/dev/serial/by-id/...` 路径后执行 `cd ~/rebot-teleop-interact-voice && docker compose up -d`。 |
| 机械臂运动时 Reachy 转头方向不对 | 调整「机械臂相对 Reachy 的方位角（度）」（左正右负）并执行 `cd ~/rebot-teleop-interact-voice && docker compose up -d director`。 |
| reComputer J40 启动容器报 `iptables -t raw: Table does not exist` | Ubuntu 22.04 若安装了 `docker.io` 28+/29.x，因 Jetson L4T 5.15 内核缺少 `iptable_raw` 模块会导致桥接网络创建失败。请为 `docker.service` 配置 systemd drop-in 添加 `Environment="DOCKER_INSECURE_NO_IPTABLES_RAW=1"`，再执行 `sudo systemctl daemon-reload && sudo systemctl restart docker`。 |

## 步骤 2: 验证控制台、语音与 Reachy Mini 联动 {#verify_voice_reachy type=web_dashboard verify=true required=true config=devices/verify_voice_reachy.yaml}

首次打开 `:5000` 设置机械臂管理员密码，进入默认免密的 `:18000` 语音控制台，并完成一次语音触发机械臂与 Reachy Mini 联动测试。

### 检查内容

1. 打开 `http://<device-ip>:5000`（首次设置机械臂管理员密码），确认机械臂「待机就绪」、已加载 5 条内置动作且核心容器均健康（`docker ps`：4 个容器；J40 启用 `local-llm` 时为 5 个）。
2. 打开 `http://<device-ip>:18000`（默认免密直进），确认主题/语言切换、唤醒词胶囊编辑、音量与声卡热切、三档环境降噪、XVF3800 DOA 锁向及可选 **AI 对话**热配卡片；若启用了 J40 `local-llm`，请先在主机确认 `curl -fsS http://127.0.0.1:8622/health` 返回正常后再测试对话。
3. 清场并守在物理急停旁，说 **`Hello robot`**（或 **`你好小智`**）后说 **`打个招呼`** 或 **`跳个舞`**，在 `:18000` 查看唤醒、ASR 与触发状态，确认 Reachy 同步转向并回正、喊 **`停`** 立即锁停。

### 故障排查

| 现象 | 处理建议 |
|---|---|
| 机械臂动了但 Reachy Mini 没反应 | 执行 `cd ~/rebot-teleop-interact-voice && docker compose logs reachy-daemon` 检查串口路径与电机使能状态。 |
| 新录动作无法用语音触发 | 确认开场白未包含任何触发词或停止词，保存后等待 10 秒自动同步生效。 |
| 忘记 `:5000` 管理员密码（或更换 `:18000` 访问密钥） | `:5000` 可一键热重置（无需重启容器）：`docker exec rebot-teleop-interact python -m backend.auth_cli reset`，刷新 `:5000` 即可重新设密。`:18000` 无本地浏览器密码；若启用了可选 `OVS_CONTROL_API_KEY`，在部署配置或 `.env` 中修改后执行 `docker compose up -d director` 即可。 |
| 独立部署或跨机重新配对机械臂 | 在 `:5000` 打开「外部接入」生成接入码，粘贴到 `:18000`「机械臂配对」点击测试并保存即可，全程免命令行。 |

### 部署完成

reBot B601-DM 与 Reachy Mini Lite 语音互动展台已准备就绪。日常可通过 5000 端口网页维护动作库与语音口令，现场展出请始终保留独立 24 V 物理急停开关。
