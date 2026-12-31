## 套餐: ARM64 Linux 主机 + 语音主机（J40、RK3588 + RK1828 或 J30） {#rpi_jetson}

ARM64 Linux 主机运行 Home Assistant，语音主机负责听懂语音、生成回复语音；开关设备之外的问题交给大模型回答，两台设备在同一局域网内配合工作。

| 设备 | 用途 |
|------|------|
| ARM64 Linux 主机（64 位系统，8GB 内存） | 运行 Home Assistant |
| 语音主机（下表任选一台） | 本地语音识别和语音合成 |
| Home Assistant Connect ZBT-2 | 接入 Zigbee 设备 |
| Home Assistant Voice 预览版 | 房间里的语音终端 |

| 语音主机 | 回答设备控制之外的问题 |
|------|------|
| reComputer J40（Jetson Orin NX 16GB） | 本机运行的大模型 |
| reComputer RK3588（16GB）+ RK1828 加速卡 | 加速卡上运行的大模型 |
| reComputer J30（Jetson Orin Nano 8GB） | 你填写的云端大模型服务 |

**部署完成后你可以：**
- 用中文或英文语音控制灯光等设备，说完到识别出文字中位数 0.12 秒
- 问「今天适合开窗吗」这类问题，由大模型回答；开关设备的指令仍由 Home Assistant 在本地执行
- 把 Zigbee 传感器和开关接入 Home Assistant
- 在 iPhone 的「家庭」App 和 Siri 里控制同一批设备

**前提条件：** 两台设备在同一局域网 · 语音主机首次启动需联网下载模型 · 选用云端大模型时，需要一个兼容 OpenAI 接口的大模型服务地址、模型名称和服务密钥

## 步骤 1: 部署 Home Assistant {#rpi_deploy type=docker_deploy required=true config=devices/ha_rpi.yaml}

在 ARM64 Linux 主机上安装 Home Assistant。

### 前置条件

- 主机运行 64 位 Linux 系统，至少 8 GB 可用磁盘
- ZBT-2 可以稍后再接：「ZBT-2 设备路径」先留空，接上 ZBT-2 后填写路径再部署一次

### 接线

1. 把 ARM64 Linux 主机接入局域网并开机
2. 把 ZBT-2 插到主机的 USB 口；在主机上执行 `ls /dev/serial/by-id/`，把列出的路径填到「ZBT-2 设备路径」
3. 默认端口为 8123；主机上已有其他程序占用 8123 时，填写另一个端口
4. 点击部署

### 部署完成

1. 在浏览器打开 **http://\<主机 IP\>:8123**（改过端口时换成你填的端口）；首次启动需要等待片刻
2. 按页面提示创建管理员账号

### 故障排查

| 问题 | 解决方法 |
|------|----------|
| 提示端口已被占用 | 在「Home Assistant 端口」填写另一个端口后重新部署 |
| 改了端口但 Home Assistant 仍用原来的端口 | 已安装过的 Home Assistant 保留首次安装时的端口，部署时填写的端口对它不再生效；继续用原来的端口访问 |
| 用本方案早期版本装过 Home Assistant，重新部署后变成全新的空配置 | 早期版本把配置存放在 `/opt/ha-whole-home/ha-config`，现在改为 `~/ha-whole-home/ha-config`，旧配置不会自动迁移。在主机上执行 `docker stop $(docker ps -q --filter label=com.docker.compose.project=ha_whole_home_rpi)`，再执行 `mkdir -p ~/ha-whole-home && sudo cp -a /opt/ha-whole-home/ha-config/. ~/ha-whole-home/ha-config/`，然后重新部署 |
| 页面打不开 | 等待几分钟后刷新；确认浏览器所在电脑和主机在同一局域网 |
| Home Assistant 里看不到 ZBT-2 | 确认「ZBT-2 设备路径」填的是 `/dev/serial/by-id/` 下的完整路径，重新部署 |
| 连接主机失败 | 检查 IP 地址、用户名和密码，确认主机已开机并接入局域网 |

### 部署目标: 本机部署 {#rpi_local type=local device=external_raspberry_pi_5 device_name="ARM64 Linux 主机（64 位系统，8GB 内存）" config=devices/ha_rpi.yaml}

在当前这台 ARM64 Linux 主机上安装。

### 部署目标: 远程部署 {#rpi_remote type=remote device=external_raspberry_pi_5 device_name="ARM64 Linux 主机（64 位系统，8GB 内存）" config=devices/ha_rpi.yaml default=true}

通过网络连接 ARM64 Linux 主机安装，需要它的 IP 地址、用户名和密码。

---

---

## 步骤 2: 部署语音主机 {#jetson_deploy type=docker_deploy required=true config=devices/jetson_voice.yaml}

在语音主机上安装语音识别和语音合成服务，供 Home Assistant 调用。reComputer J40 和带 RK1828 加速卡的 RK3588 同时安装本地大模型；其他语音主机使用你填写的云端大模型服务。

### 前置条件

- 可用磁盘：reComputer J40 至少 40 GB，J30 至少 20 GB，RK3588 + RK1828 至少 16 GB，RK3588 和 RK3576 至少 10 GB
- 首次启动需联网下载模型，下载完成前服务不可用
- RK3588 + RK1828：加速卡已接好供电，驱动和固件已安装（系统里能看到 `/dev/pcie-rkep-*` 设备），且卡上没有运行其他大模型
- 云端大模型：准备兼容 OpenAI 接口的服务地址（例如 `https://api.deepseek.com`）、模型名称和服务密钥；服务密钥只在步骤 3 的 Home Assistant 里填写
- 本地大模型（J40、RK3588 + RK1828）：准备 Home Assistant 主机的 IP 地址，本地大模型只接受这台主机和语音主机本机的连接

### 接线

1. 把语音主机接入与 Home Assistant 主机相同的局域网并开机
2. 端口保持默认即可：语音转文字 10300、文字转语音 10200、语音服务 8623，本地大模型 8000（J40）或 1828（RK1828）；其中某个端口已被占用时再修改
3. 本地大模型：填写 Home Assistant 主机的 IP 地址；云端大模型：填写大模型服务地址，部署时会先检查语音主机能否访问它
4. 记下语音主机的 IP 地址和端口，步骤 3 会用到
5. 点击部署

### 故障排查

| 问题 | 解决方法 |
|------|----------|
| 提示磁盘空间不足 | 按前置条件清理出足够的可用空间后重新部署 |
| 提示端口已被占用 | 换一个未被占用的端口后重新部署，各端口不能相同 |
| 部署后很久没有就绪 | 首次启动要先下载模型，耗时取决于网速；确认语音主机能访问互联网 |
| 提示缺少 NVIDIA 容器运行环境 | 确认 reComputer J40 / J30 刷的是完整的 JetPack 系统（含 NVIDIA 容器运行环境）后重试 |
| 提示找不到 RK1828 加速卡 | 检查加速卡供电、驱动和固件；没有加速卡时改选「RK3588（云端大模型）」 |
| 提示无法访问大模型服务 | 核对服务地址，确认语音主机能访问互联网 |
| 提示服务地址不是兼容 OpenAI 的接口 | 填服务商文档里「兼容 OpenAI」的地址 |
| 提示缺少 curl | 在语音主机上安装 curl 后重新部署 |
| 提示缺少 iptables | 在语音主机上安装 iptables 后重新部署；本地大模型靠它只对 Home Assistant 主机开放 |
| 语音主机或 Docker 重启后本地大模型没有启动 | 本地大模型要等访问限制生效后才启动（语音主机或 Docker 重启时会自动重新应用）；在语音主机上执行 `sudo systemctl status ha-whole-home-llm` 查看原因，排除后执行 `sudo systemctl restart ha-whole-home-llm` |
| 连接设备失败 | 检查 IP 地址、用户名和密码，确认设备已开机并接入局域网 |

### 部署目标: 本机部署 {#jetson_local type=local device=recomputer_j40 device_name="reComputer J40（Jetson Orin NX 16GB）" config=devices/jetson_voice.yaml}

在当前这台 reComputer J40 上安装，大模型在本机运行。

### 部署目标: 远程部署 {#jetson_remote type=remote device=recomputer_j40 device_name="reComputer J40（Jetson Orin NX 16GB）" config=devices/jetson_voice.yaml default=true}

通过网络连接 reComputer J40 安装，大模型在本机运行；需要它的 IP 地址、用户名和密码。

### 部署目标: RK3588 + RK1828（本地大模型） {#rk3588_rk1828_local type=local device=recomputer_rk3588 device_name="reComputer RK3588（16GB）+ RK1828" config=devices/rk3588_rk1828_voice.yaml}

在当前这台装有 RK1828 加速卡的 reComputer RK3588 上安装，大模型在加速卡上运行。

### 部署目标: RK3588 + RK1828（本地大模型） {#rk3588_rk1828_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588（16GB）+ RK1828" config=devices/rk3588_rk1828_voice.yaml}

通过网络连接装有 RK1828 加速卡的 reComputer RK3588 安装，大模型在加速卡上运行；需要它的 IP 地址、用户名和密码。

### 部署目标: J30（云端大模型） {#j30_local type=local device=recomputer_j30 device_name="reComputer J30（Jetson Orin Nano 8GB）" config=devices/jetson_nano_voice.yaml}

在当前这台 reComputer J30 上安装，设备控制之外的问题由你填写的云端大模型回答。

### 部署目标: J30（云端大模型） {#j30_remote type=remote device=recomputer_j30 device_name="reComputer J30（Jetson Orin Nano 8GB）" config=devices/jetson_nano_voice.yaml}

通过网络连接 reComputer J30 安装，设备控制之外的问题由你填写的云端大模型回答。

语音服务启动时需要超过 2.5 GB 可用内存，J30 上不要同时运行其他 AI 服务。

---

## 步骤 3: 接入本地语音并验证 {#rpi_verify type=web_dashboard required=true config=devices/verify_ha.yaml}

在 Home Assistant 里添加语音服务和大模型对话，然后测试。

### 部署完成

1. 打开 Home Assistant，进入 **设置 → 设备与服务 → 添加集成**，搜索 **Wyoming Protocol**；主机填语音主机的 IP 地址，端口填步骤 2 的语音转文字端口（默认 10300）
2. 再添加一个 **Wyoming Protocol** 集成，主机相同，端口填文字转语音端口（默认 10200）
3. 再添加一个 **LiteLLM** 集成：
   - reComputer J40 或 RK3588 + RK1828：服务地址填 `http://<语音主机 IP>:<本地大模型端口>`（默认 8000 或 1828），密钥留空
   - 其他语音主机：服务地址填步骤 2 填写的大模型服务地址，密钥填大模型服务商提供的服务密钥
4. 在 LiteLLM 集成里添加对话代理：模型选步骤 2 的模型名称（本地大模型只列出一项），「控制 Home Assistant」不勾选；「指令」改为下面这段，保存：

   ```
   你是家里的语音助手，用简短的中文口语回答。你不能控制家里的设备，也看不到设备状态。用户要你开关或调节设备时，不要说已经完成，请对方用设备的准确名称再说一次。
   ```
5. 进入 **设置 → 语音助手**，打开语音助手，语言选中文或英文；「对话代理」选刚添加的 LiteLLM 对话代理，并打开「优先在本地处理命令」；「语音转文字」和「文字转语音」分别选刚添加的两个 Wyoming 服务，保存
6. 点右上角的对话按钮，说或输入「打开客厅灯」，对应的灯被打开并收到回复；再问「今天适合开窗吗」，收到大模型的回答


Home Assistant 和本地语音服务已就绪。

### 初始设置

1. **接入 Zigbee 设备**：进入 **设置 → 设备与服务 → 添加集成**，选择 **Zigbee Home Automation**，串口选 ZBT-2；之后在该集成里点「添加设备」，并让 Zigbee 设备进入配对模式
2. **接入苹果「家庭」**：Home Assistant 的通知里会出现 HomeKit Bridge 的配对二维码，用 iPhone 的「家庭」App 扫码添加
3. **接入语音终端**：按 Home Assistant Voice 预览版的说明连上 Wi-Fi 并加入 Home Assistant，在它的设备页把语音助手选为步骤 3 配置的那一个

### 快速验证

- 对语音终端说「打开客厅灯」，灯被打开并听到回复
- 在 iPhone 的「家庭」App 里能看到并控制同一批设备
- Zigbee 传感器的读数在 Home Assistant 里刷新

### 故障排查

| 问题 | 解决方法 |
|------|----------|
| 添加集成时提示无法连接 | 确认步骤 2 已就绪、IP 和端口填写正确，Home Assistant 主机能访问语音主机 |
| 添加 LiteLLM 时提示无法连接或密钥无效 | 本地大模型：等步骤 2 就绪后重试，确认步骤 2 填的 Home Assistant 主机 IP 正确（换了 IP 要重新部署步骤 2）；云端大模型：核对服务地址和密钥，确认 Home Assistant 主机能访问互联网 |
| 开关设备的指令交给了大模型回答 | 在语音助手里打开「优先在本地处理命令」 |
| 开灯指令没执行，大模型却说已经打开 | 设备名称没被识别对，指令转给了大模型；按第 4 步改「指令」，大模型会请你用准确名称重说 |
| 问其他问题时只回复听不懂 | 语音助手的「对话代理」改选 LiteLLM 对话代理 |
| 语音助手里选不到语音服务 | 确认两个 Wyoming Protocol 集成都已添加成功 |
| 重新部署步骤 2 时改了端口，语音不再工作 | 删除这两个 Wyoming Protocol 集成，用新端口重新添加 |
| 指令被识别但设备没反应 | 确认指令里的名称与 Home Assistant 里设备或区域的名称一致 |

---

## 套餐: ARM64 Linux 主机 + RK3588 / RK3576 语音主机（云端大模型） {#rpi_rk_cloud}

ARM64 Linux 主机运行 Home Assistant，语音主机负责听懂语音、生成回复语音；开关设备之外的问题交给大模型回答，两台设备在同一局域网内配合工作。

| 设备 | 用途 |
|------|------|
| ARM64 Linux 主机（64 位系统，8GB 内存） | 运行 Home Assistant |
| 语音主机（下表任选一台） | 本地语音识别和语音合成 |
| Home Assistant Connect ZBT-2 | 接入 Zigbee 设备 |
| Home Assistant Voice 预览版 | 房间里的语音终端 |

| 语音主机 | 回答设备控制之外的问题 |
|------|------|
| reComputer RK3588（不带 RK1828 加速卡） | 你填写的云端大模型服务 |
| reComputer RK3576（8GB） | 你填写的云端大模型服务 |

**部署完成后你可以：**
- 用中文或英文语音控制灯光等设备，说完到识别出文字中位数 0.12 秒
- 问「今天适合开窗吗」这类问题，由大模型回答；开关设备的指令仍由 Home Assistant 在本地执行
- 把 Zigbee 传感器和开关接入 Home Assistant
- 在 iPhone 的「家庭」App 和 Siri 里控制同一批设备

**前提条件：** 两台设备在同一局域网 · 语音主机首次启动需联网下载模型 · 一个兼容 OpenAI 接口的大模型服务地址、模型名称和服务密钥

## 步骤 1: 部署 Home Assistant {#rk_ha_deploy type=docker_deploy required=true config=devices/ha_rpi.yaml}

在 ARM64 Linux 主机上安装 Home Assistant。

### 前置条件

- 主机运行 64 位 Linux 系统，至少 8 GB 可用磁盘
- ZBT-2 可以稍后再接：「ZBT-2 设备路径」先留空，接上 ZBT-2 后填写路径再部署一次

### 接线

1. 把 ARM64 Linux 主机接入局域网并开机
2. 把 ZBT-2 插到主机的 USB 口；在主机上执行 `ls /dev/serial/by-id/`，把列出的路径填到「ZBT-2 设备路径」
3. 默认端口为 8123；主机上已有其他程序占用 8123 时，填写另一个端口
4. 点击部署

### 部署完成

1. 在浏览器打开 **http://\<主机 IP\>:8123**（改过端口时换成你填的端口）；首次启动需要等待片刻
2. 按页面提示创建管理员账号

### 故障排查

| 问题 | 解决方法 |
|------|----------|
| 提示端口已被占用 | 在「Home Assistant 端口」填写另一个端口后重新部署 |
| 改了端口但 Home Assistant 仍用原来的端口 | 已安装过的 Home Assistant 保留首次安装时的端口，部署时填写的端口对它不再生效；继续用原来的端口访问 |
| 用本方案早期版本装过 Home Assistant，重新部署后变成全新的空配置 | 早期版本把配置存放在 `/opt/ha-whole-home/ha-config`，现在改为 `~/ha-whole-home/ha-config`，旧配置不会自动迁移。在主机上执行 `docker stop $(docker ps -q --filter label=com.docker.compose.project=ha_whole_home_rpi)`，再执行 `mkdir -p ~/ha-whole-home && sudo cp -a /opt/ha-whole-home/ha-config/. ~/ha-whole-home/ha-config/`，然后重新部署 |
| 页面打不开 | 等待几分钟后刷新；确认浏览器所在电脑和主机在同一局域网 |
| Home Assistant 里看不到 ZBT-2 | 确认「ZBT-2 设备路径」填的是 `/dev/serial/by-id/` 下的完整路径，重新部署 |
| 连接主机失败 | 检查 IP 地址、用户名和密码，确认主机已开机并接入局域网 |

### 部署目标: 本机部署 {#rk_ha_local type=local device=external_raspberry_pi_5 device_name="ARM64 Linux 主机（64 位系统，8GB 内存）" config=devices/ha_rpi.yaml}

在当前这台 ARM64 Linux 主机上安装。

### 部署目标: 远程部署 {#rk_ha_remote type=remote device=external_raspberry_pi_5 device_name="ARM64 Linux 主机（64 位系统，8GB 内存）" config=devices/ha_rpi.yaml default=true}

通过网络连接 ARM64 Linux 主机安装，需要它的 IP 地址、用户名和密码。

---

---

## 步骤 2: 部署语音主机 {#rk_voice_deploy type=docker_deploy required=true config=devices/rk3588_voice.yaml}

在 RK3588 或 RK3576 语音主机上安装语音识别和语音合成服务，供 Home Assistant 调用；设备控制之外的问题由你填写的云端大模型服务回答。

### 前置条件

- 可用磁盘：reComputer RK3588 或 reComputer RK3576 至少预留 10 GB
- 首次启动需联网下载模型，下载完成前服务不可用
- 云端大模型：准备兼容 OpenAI 接口的服务地址（例如 `https://api.deepseek.com`）、模型名称和服务密钥；服务密钥不在这里填写，在步骤 3 填写

### 接线

1. 把语音主机接入与 Home Assistant 主机相同的局域网并开机
2. 端口保持默认即可：语音转文字 10300、文字转语音 10200、语音服务 8623；其中某个端口已被占用时再修改
3. 填写云端大模型服务地址，部署时会先检查语音主机能否访问它
4. 步骤 3 会自动带入本步骤的语音主机 IP 地址和端口
5. 点击部署

### 故障排查

| 问题 | 解决方法 |
|------|----------|
| 提示磁盘空间不足 | 清理出至少 10 GB 可用空间后重新部署 |
| 提示端口已被占用 | 换一个未被占用的端口后重新部署，各端口不能相同 |
| 部署后很久没有就绪 | 首次启动要先下载模型，耗时取决于网速；确认语音主机能访问互联网 |
| 提示无法访问大模型服务 | 核对服务地址，确认语音主机能访问互联网 |
| 提示服务地址不是兼容 OpenAI 的接口 | 填服务商文档里「兼容 OpenAI」的地址 |
| 提示缺少 curl | 在语音主机上安装 curl 后重新部署 |
| 连接设备失败 | 检查 IP 地址、用户名和密码，确认设备已开机并接入局域网 |

### 部署目标: RK3588（云端大模型，本机） {#rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_voice.yaml}

在当前这台不带加速卡的 reComputer RK3588 上安装，设备控制之外的问题由你填写的云端大模型回答。

### 部署目标: RK3588（云端大模型） {#rk3588_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_voice.yaml default=true}

通过网络连接不带加速卡的 reComputer RK3588 安装，设备控制之外的问题由你填写的云端大模型回答。

### 部署目标: RK3576（云端大模型，本机） {#rk3576_local type=local device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_voice.yaml}

在当前这台 reComputer RK3576 上安装，设备控制之外的问题由你填写的云端大模型回答。

### 部署目标: RK3576（云端大模型） {#rk3576_remote type=remote device=recomputer_rk3576 device_name="reComputer RK3576（8GB）" config=devices/rk3576_voice.yaml}

通过网络连接 reComputer RK3576 安装，设备控制之外的问题由你填写的云端大模型回答。

---

## 步骤 3: 把语音主机接入 Home Assistant {#rk_ha_connect type=ha_integration required=true config=devices/ha_connect_cloud.yaml}

把步骤 2 的语音服务和大模型添加到 Home Assistant，并设置好语音助手。核对连接参数，选择助手语言后点击部署即可。本步骤不在设备上安装任何东西。

### 前置条件

- 步骤 1 和步骤 2 已部署，并已创建 Home Assistant 管理员账号
- 想在本步骤一次配置完成：准备大模型服务商提供的服务密钥和模型名称

### 故障排查

| 问题 | 解决方法 |
|------|----------|
| 提示用户名或密码错误 | 填写步骤 1 之后创建的 Home Assistant 管理员账号 |
| 无法连接 Home Assistant | 核对 IP 地址和端口，确认 Home Assistant 已启动完成 |
| 提示该地址和端口没有服务响应 | 确认步骤 2 已就绪，语音主机 IP 地址和端口填写正确 |
| 提示服务拒绝了服务密钥 | 核对服务密钥和大模型服务地址，确认 Home Assistant 主机能访问互联网 |
| 提示检查模型名称 | 填写大模型服务商提供的模型名称，例如 `deepseek-flash` |
| 提示语音服务不支持该语言 | 改选另一种语言 |

---

## 步骤 4: 验证 {#rk_verify type=web_dashboard required=true config=devices/verify_ha.yaml}

在 Home Assistant 里测试语音助手。

### 部署完成

**仅当步骤 3 的服务密钥留空时**，先在 Home Assistant 里添加大模型：

1. 进入 **设置 → 设备与服务 → 添加集成**，添加 **LiteLLM** 集成：服务地址填步骤 2 填写的大模型服务地址，密钥填大模型服务商提供的服务密钥
2. 在 LiteLLM 集成里添加对话代理：选择你的模型，「控制 Home Assistant」不勾选；「指令」改为下面这段，保存：

   ```
   你是家里的语音助手，用简短的中文口语回答。你不能控制家里的设备，也看不到设备状态。用户要你开关或调节设备时，不要说已经完成，请对方用设备的准确名称再说一次。
   ```
3. 进入 **设置 → 语音助手**，打开「Home Voice」，「对话代理」选刚添加的 LiteLLM 对话代理，保存

**测试：**

1. 打开 Home Assistant，点右上角的对话按钮，说或输入「打开客厅灯」，对应的灯被打开并收到回复
2. 再问「今天适合开窗吗」，收到大模型的回答

Home Assistant 和本地语音服务已就绪。

### 初始设置

1. **接入 Zigbee 设备**：进入 **设置 → 设备与服务 → 添加集成**，选择 **Zigbee Home Automation**，串口选 ZBT-2；之后在该集成里点「添加设备」，并让 Zigbee 设备进入配对模式
2. **接入苹果「家庭」**：Home Assistant 的通知里会出现 HomeKit Bridge 的配对二维码，用 iPhone 的「家庭」App 扫码添加
3. **接入语音终端**：按 Home Assistant Voice 预览版的说明连上 Wi-Fi 并加入 Home Assistant，在它的设备页选择语音助手（自动接入 Home Assistant 时选「Home Voice」）

### 快速验证

- 对语音终端说「打开客厅灯」，灯被打开并听到回复
- 在 iPhone 的「家庭」App 里能看到并控制同一批设备
- Zigbee 传感器的读数在 Home Assistant 里刷新

### 故障排查

| 问题 | 解决方法 |
|------|----------|
| 添加 LiteLLM 时提示无法连接或密钥无效 | 核对服务地址和密钥，确认 Home Assistant 主机能访问互联网 |
| 开关设备的指令交给了大模型回答 | 在语音助手里打开「优先在本地处理命令」 |
| 开灯指令没执行，大模型却说已经打开 | 设备名称没被识别对，指令转给了大模型；按上面的内容改对话代理的「指令」，大模型会请你用准确名称重说 |
| 问其他问题时只回复听不懂 | 步骤 3 的服务密钥留空了：按上面的步骤添加大模型，或填上服务密钥重新部署步骤 3 |
| 重新部署步骤 2 时改了端口，语音不再工作 | 用新端口重新部署步骤 3 |
| 指令被识别但设备没反应 | 确认指令里的名称与 Home Assistant 里设备或区域的名称一致 |



---

## 套餐: RK3588 单机合并版（云端大模型） {#rk3588_allinone}

在同一台 reComputer RK3588（16GB）上合并运行 Home Assistant、本地语音识别与本地语音合成，设备控制之外的问题交给云端兼容 OpenAI 接口的大模型回答。所有服务同机运行，步骤 2 直接通过 `127.0.0.1` 自动对接本地 Wyoming 语音服务，无需填写跨机 IP。

> **硬件选型说明：** 本单机合并套餐要求使用 **reComputer RK3588（16GB 内存）**。**本单机套餐不支持在 reComputer RK3576（8GB）上单机合并运行** Home Assistant 与本地语音栈——8GB 内存余量不足、W4A16 量化存在冷启动耗时与识别漂移，且长时间 USB 录音存在板载集线器锁死隐患；使用 RK3576（8GB）请选用上方分机套餐。

| 设备 | 用途 | 必需 |
|------|------|------|
| reComputer RK3588（16GB） | 单机同时运行 Home Assistant 与本地语音服务 | 必选 |
| reSpeaker XVF3800 44mm 四麦阵列（有线 USB 版 `100020767` 或无线 XIAO ESP32-S3 Plus 版 `100065276`）+ 5W 扬声器扩展底座（`100052499`），或 Home Assistant Voice 预览版 | 负责本地唤醒、拾音与语音播报 | 必选 |
| Home Assistant Connect ZBT-2 | 可选 USB Zigbee 协调器（可留空，后续按需加装） | 可选 |

**部署完成后你可以：**
- 一台 reComputer RK3588（16GB）跑齐 Home Assistant（`8123`）、OpenVoiceStream（`8623`）与 Wyoming STT/TTS（`10300`/`10200`），端口天然错开
- 按需选择有线 USB 版 reSpeaker XVF3800 44mm（自动拉起 `wyoming-satellite` + `openWakeWord`，内置 48 kHz ALSA 重采样与 85% 音量 udev 规则）或无线 Wi-Fi 版 reSpeaker XVF3800 44mm + XIAO ESP32-S3 Plus（ESPHome `micro_wake_word` 无线卫星）
- 步骤 2 自动通过本机 `127.0.0.1` 完成 Wyoming + LiteLLM +「Home Voice」语音管道对接

**前提条件：** reComputer RK3588（16GB）且至少预留 18 GB 可用磁盘 · 首次启动需联网下载语音模型 · 一个兼容 OpenAI 接口的云端大模型服务地址、模型名称和服务密钥 · 无线 ESPHome 卫星需与主机处于同一 2.4 GHz 局域网

## 步骤 1: 单机部署 Home Assistant 与本地语音 {#rk3588_allinone_deploy type=docker_deploy required=true config=devices/rk3588_allinone.yaml}

在 reComputer RK3588（16GB）上一次性安装 Home Assistant、OpenVoiceStream 与 Wyoming 适配服务，并按所选模式拉起对应语音终端容器。

### 前置条件

- reComputer RK3588（16GB 内存），64 位 Linux 系统与 Docker 环境，至少 18 GB 可用磁盘
- 首次启动需联网下载语音模型到持久化卷（`OVS_AUTO_DOWNLOAD_ARTIFACTS=1`），下载完成前语音服务不可用。其中 `Qwen3-ASR` 为 **Apache-2.0** 协议；第三方 Matcha TTS 权重（`matcha-icefall-zh-en`）不随镜像或硬件预装，由用户设备首次启动时直接从第三方 Hugging Face / 镜像源在线拉取（遵循上游模型与语料条款）。商业交付如需替换为自训商用 Matcha 音色（`model-steps-3.onnx`），通过环境变量 `RK_TTS_MODELS_SOURCE`、`MATCHA_ONNX_PATH`、`SHERPA_TTS_MODEL_DIR` 与 `RK_ENSURE_MATCHA_RESOURCES=0`（或 `OVS_PROFILE`）即可零代码无缝替换
- 准备兼容 OpenAI 接口的云端大模型服务地址（例如 `https://api.deepseek.com`）；服务密钥仅在步骤 2 填写
- **有线 USB 模式（`usb-mic`）**：将 reSpeaker XVF3800 44mm（`100020767`）通过 USB 接入 RK3588，并将 5W 扬声器扩展底座（`100052499`）接入 JST 或 3.5 mm 音频口
- **无线 Wi-Fi 模式（`esphome`）**：确认 XVF3800 44mm 已刷入 Seeed 官方 48 kHz I2S 固件（`respeaker_44mm_i2s_c48k2ch_v1.0.0.bin`）并接好 5W 扬声器；如需自行编译烧录，备好接 XIAO USB-C 口的数据线
- **可选 ZBT-2**：暂不接入 Zigbee 时「ZBT-2 设备路径」留空即可，后续插上再重新部署即可生效

### 接线

1. 把 reComputer RK3588（16GB）接入局域网并开机
2. 接好语音终端：有线模式（`usb-mic`）将 USB 版 reSpeaker XVF3800 44mm 直插 RK3588；无线模式给带 XIAO ESP32-S3 Plus 的 44mm 卫星通电并连入同一 2.4 GHz 局域网
3. 如需接入 Zigbee，将 ZBT-2 插入 USB 口，在主机执行 `ls /dev/serial/by-id/` 后把路径填入「ZBT-2 设备路径」
4. 选择 **语音终端接入模式**（`usb-mic`、`esphome` 或仅核心栈），填写云端大模型服务地址，保持默认端口（`8123`、`8623`、`10300`、`10200`），点击部署

### 部署完成

1. 在浏览器打开 **http://\<RK3588 IP\>:8123**，按提示创建 Home Assistant 管理员账号
2. **有线 USB 模式（`usb-mic`）**：部署已自动安装 85% 播放音量 udev 规则（同时覆盖 `2886:0024` 与 `2886:001a`）并启动 `openwakeword`（`10400`）与 `wyoming-satellite`（`10700`，自动完成 48 kHz 到 16 kHz ALSA 重采样）
3. **无线 Wi-Fi 模式（`esphome`）**：部署已将 `respeaker-44mm-voice-assistant.yaml` 模板写入 `~/ha-whole-home/esphome/`，并启动 ESPHome 编译器 **http://\<RK3588 IP\>:6052**（如设备出厂已预烧录固件，可跳过编译）

### 故障排查

| 问题 | 解决方法 |
|------|----------|
| 提示 `INSUFFICIENT_RAM_FOR_ALLINONE` | 本单机套餐要求 16GB reComputer RK3588；8GB 主板（如 reComputer RK3576）请改用分机套餐 |
| 提示端口已被占用 | 修改被占用的 Home Assistant（`8123`）、语音（`8623`）、STT（`10300`）或 TTS（`10200`）端口，并确认 `10400`/`10700`（USB 模式）或 `6052`（ESPHome 模式）未被占用 |
| 有线 USB 麦克风无声或破音 | 在主机执行 `arecord -l` 确认识别到 `r44mm`（`2886:0024`）或 `Array`（`2886:001a`），用 `wpctl status` 检查无桌面进程独占音频口，并保持混音音量在 85% |
| 首次启动等待较久 | OpenVoiceStream 首次启动会下载语音模型，耗时取决于网速；查看容器日志并确认主机可访问互联网 |
| 连接 RK3588 失败 | 核对 IP 地址、SSH 用户名（默认 `recomputer`）和密码，确认设备已开机联网 |

### 部署目标 {#rk3588_allinone_local type=local device=recomputer_rk3588 device_name="reComputer RK3588（16GB）" config=devices/rk3588_allinone.yaml}

在当前这台 reComputer RK3588（16GB）本机合并安装 Home Assistant 与本地语音服务。

### 部署目标 {#rk3588_allinone_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588（16GB）" config=devices/rk3588_allinone.yaml default=true}

通过 SSH 连接 reComputer RK3588（16GB）合并安装 Home Assistant 与本地语音服务（默认用户名 `recomputer`）。

---

## 步骤 2: 把本机语音接入 Home Assistant {#rk3588_allinone_connect type=ha_integration required=true config=devices/ha_connect_allinone.yaml}

自动向本机 Home Assistant 注册 `127.0.0.1` 的 Wyoming 语音识别/合成服务、可选的有线 USB Wyoming Satellite（`127.0.0.1:10700`）与 LiteLLM 对话代理，并配置好「Home Voice」语音助手管道。

### 前置条件

- 步骤 1 已完成，并已在 `http://<RK3588 IP>:8123` 创建 Home Assistant 管理员账号
- 准备云端大模型服务密钥和模型名称（也可留空密钥，稍后在步骤 3 手动添加 LiteLLM）
- **有线 USB 模式（`usb-mic`）**：在「USB 语音卫星端口」填入 `10700` 自动注册本机卫星；无线 ESPHome 卫星或 Voice 预览版请留空

### 故障排查

| 问题 | 解决方法 |
|------|----------|
| 提示用户名或密码错误 | 填写步骤 1 完成后创建的 Home Assistant 管理员账号 |
| 无法连接 Home Assistant | 核对 RK3588 的 IP 地址与端口（`8123`），确认 Home Assistant 已启动完成 |
| 提示 `127.0.0.1` 上的 Wyoming 服务拒绝连接 | 确认 RK3588 上 `voice` 与 `wyoming-adapter` 容器运行正常；若填了 `10700`，确认步骤 1 选择了 `usb-mic` 模式 |
| 提示大模型密钥或模型名无效 | 核对服务密钥、兼容 OpenAI 的服务地址、模型名称，并确认 RK3588 可访问互联网 |

---

## 步骤 3: 配对语音终端并验证 {#rk3588_allinone_verify type=web_dashboard required=true config=devices/verify_ha_allinone.yaml}

完成有线或无线语音终端配对，并在 Home Assistant 中实测语音控制。

### 部署完成

**仅当步骤 2 的服务密钥留空时**，先在 Home Assistant 里手动添加大模型：

1. 进入 **设置 → 设备与服务 → 添加集成**，添加 **LiteLLM**，填写大模型地址与服务密钥，添加对话代理并取消勾选「控制 Home Assistant」
2. 进入 **设置 → 语音助手 → Home Voice**，「对话代理」选刚添加的 LiteLLM 代理，打开「优先在本地处理命令」并保存

**测试语音管道：**

1. 打开 **http://\<RK3588 IP\>:8123**，点击右上角语音助手图标，说或输入「打开客厅灯」确认本地执行
2. 问「今天适合开窗吗」确认云端大模型正常回复

### 初始设置

1. **有线 USB 版 reSpeaker XVF3800 44mm（`100020767` + `100052499`）**：
   - 在 Home Assistant 进入 **设置 → 设备与服务 → Wyoming Protocol**，选中 `reSpeaker XVF3800` 卫星（`127.0.0.1:10700`）并将语音助手设为 **Home Voice**
   - 说出唤醒词 **「Okay Nabu」** 后下达指令，在现场核对唤醒灵敏度、播放回声消除及 5W 扬声器 85% 音量下的播报清晰度
2. **无线 Wi-Fi 版 reSpeaker XVF3800 44mm + XIAO ESP32-S3 Plus（`100065276` + `100052499`）**：
   - **路径 A — 出厂预烧录设备**：设备通电后按热点提示连入 2.4 GHz Wi-Fi
   - **路径 B — ESPHome 自行编译烧录**：打开 **http://\<RK3588 IP\>:6052**，编辑 `respeaker-44mm-voice-assistant.yaml`，替换 `YOUR_WIFI_SSID`、`YOUR_WIFI_PASSWORD`、`CHANGE_ME_BASE64_API_KEY`（可用 `openssl rand -base64 32` 生成）、`CHANGE_ME_OTA_PASSWORD` 与 `CHANGE_ME_AP_PASSWORD`，编译出厂固件并通过 XIAO 的 USB-C 口烧录（支持 ESPHome USB 或 [web.esphome.io](https://web.esphome.io/)）；如需刷入 48 kHz XMOS I2S 固件（`respeaker_44mm_i2s_c48k2ch_v1.0.0.bin`），按 [reSpeaker 44mm Home Assistant 指南](https://wiki.seeedstudio.com/respeaker_44mm_ha_ma/) 的 Safe Mode 步骤操作。在 ESPHome 日志中核对 `i2c` 扫描到 `0x2C` 与 `0x18`、`I2S_INPUT_PACKED` 为 `0` 且 `BLD_MSG` 含 `inthost-lr48`
   - **接入 Home Assistant（两种路径通用）**：进入 **设置 → 设备与服务 → 添加集成 → ESPHome**，选择发现的 `respeaker-44mm.local`（或填写设备 IP）并输入上面设置的 base64 加密密钥（如已配置），在设备页把语音助手设为 **Home Voice**；随后对着设备说 **「Okay Nabu」** 实测本地唤醒、识别与 5W 扬声器播报效果
3. **可选 Zigbee（ZBT-2）与苹果「家庭」**：接入 ZBT-2 后添加 **Zigbee Home Automation** 集成；在通知栏扫码 HomeKit Bridge 二维码即可同步至 iPhone「家庭」App

### 快速验证

- 对有线或无线 reSpeaker XVF3800 44mm 说「Okay Nabu，打开客厅灯」，确认本地执行并清晰播报回复
- 询问一个通用问题，确认云端大模型正常回答且不误报设备状态变更
- 在实际房间环境中实测唤醒距离与播报音量，确保扬声器音量控制在 85% 以内避免破音

### 故障排查

| 问题 | 解决方法 |
|------|----------|
| 无线 XVF3800 44mm 播报杂音或日志报 `I2S bus write failed` | 通过 Safe Mode 刷入 48 kHz I2S 固件（`respeaker_44mm_i2s_c48k2ch_v1.0.0.bin`），并在 Home Assistant 设备页点击 **Fix I2S input packing**（写入 `I2S_INPUT_PACKED = 0`） |
| 无线 XVF3800 44mm 连不上 Wi-Fi | 确认所连为 2.4 GHz Wi-Fi（XIAO ESP32-S3 Plus 不支持 5 GHz），且与 RK3588 同局域网并放行 mDNS |
| 有线 USB 麦克风唤醒无反应 | 查看 `openwakeword` 与 `wyoming-satellite` 容器日志，确认 `127.0.0.1:10700` 已加入 Wyoming Protocol，且 `arecord -l` 能看到 `r44mm` 或 `Array` |
| 无线卫星唤醒无反应 | 检查设备页「Microphone mute」开关未开启，且已成功连接 Home Assistant 的 ESPHome API |
| 高音量时扬声器破音 | 将音量控制在 85% 以内（LM48511 功放搭配 5W 扬声器扩展底座） |

### 后续步骤
- [查看完整工程 Wiki 与二次开发指南](https://wiki.seeedstudio.com/cn/solutions/home-assistant-local-voice/)
- [查看 reSpeaker XVF3800 44mm Home Assistant 固件指南](https://wiki.seeedstudio.com/respeaker_44mm_ha_ma/)
