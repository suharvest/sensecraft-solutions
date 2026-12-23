## 套餐: 智能家居交互面板 {#smart_home_panel}

通过 USB 烧录智能家居交互面板并接入局域网 Home Assistant——可选 **reTerminal E1003**（护眼墨水屏）、**SenseCAP Indicator**（桌面方彩屏）或 **reTerminal D1001**（800×1280 旗舰高刷彩屏与 PocketJS）。

## 步骤 1: 安装面板程序 {#flash_panel type=esp32_usb required=true verify=true config=devices/e1003_usb.yaml}

在下方选择对应面板型号，通过 USB 连接电脑并在串口列表中选中设备，点击 **部署** 自动下载、烧录并校验出厂固件。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 串口列表未显示设备 | 请使用支持数据传输的 USB 线，点击 **刷新** 或手动输入串口；确认下方选择的模式与面板型号一致。 |
| 烧录失败或超时 | 关闭占用该串口的其他工具，确保 USB 供电稳定后重试（勿勾选全片擦除）。 |

### 模式: reTerminal E1003（墨水屏） {#e1003_usb device=reterminal_e_series device_name="reTerminal E1003" config=devices/e1003_usb.yaml default=true}

以 115200 波特率烧录 E1003 出厂固件（1,325,184 字节，SHA-256 `fc89d3b3a1091fb883e24a17b4572920fb9e6daeda7e445f81b029d10c9ac17c`，偏移量 `0x0`，不全片擦除并保留 NVS）。

**烧录完成后：**
1. **Wi-Fi**：连接面板上显示的 `reterminal-e1003-xxxxxx` 热点（无密码），浏览器打开 `192.168.4.1`，选择 2.4 GHz Wi-Fi。面板随后显示 IP 和 `HA WAITING`。
2. **Home Assistant**：执行步骤 3（`reTerminal E1003` 模式），或手动添加 **ESPHome** 集成，填面板 IP（端口 `6053`）。面板显示 `HA CONNECTED`，无需 API 密钥或额外权限。
3. **快捷操作**：8 秒内连点两次屏幕 Wi-Fi 区域可重配 Wi-Fi（配对信息保留；若 Home Assistant 没有重连，在 ESPHome 条目上用 **重新配置** 填新 IP）；单击绿色键整屏刷新（清残影），长按 3 秒重启。

### 前置条件

- 一台 reTerminal E1003 面板与一根支持数据传输的 USB 数据线（连接至 E1003 底板 USB-UART 口）。

### 故障排查

| 现象 | 处理方式 |
| --- | --- |
| 找不到设备串口 | 点击刷新；使用支持数据传输的 USB 线；退出占用串口的其它程序 |
| 写入失败 | 按提示信息处理后重试，切勿擦除 NVS |
| 一直停在 `HA WAITING` | 让 Home Assistant 与面板处于同一局域网，用屏幕上的 IP 手动添加 ESPHome |
| 灯不响应 | 确认自动化使用的是该蓝图，且三个实体都选自这台面板 |

### 模式: SenseCAP Indicator（桌面彩屏） {#indicator_usb device=sensecap_indicator device_name="SenseCAP Indicator" config=devices/indicator_usb.yaml}

连接 Indicator 的 USB-C 口，选择串口（列表中没有时手动填写），点击 **部署** 并保持连接直到校验完成。

**烧录完成后：**
1. 在设备屏幕（**Settings**）接入 2.4 GHz Wi-Fi，记下 Settings 中显示的 IP。
2. 执行步骤 3（`SenseCAP Indicator` 模式），或在 Home Assistant 中手动添加 **ESPHome** 集成并填写该 IP 与端口 `6053`（仅在可信局域网下可将密钥留空——未设密钥时连接为明文，同局域网内任何设备都可读取和控制面板；如需加密，可在串口控制台用 `native psk <base64>` 设置密钥并在 HA 填入同一密钥）。
3. 设备页会显示 12 个实体（温湿度、CO2、tVOC、6 个开关、2 个数值）；Home Assistant 不会自动生成仪表盘卡片，请按需自行添加。可选 MQTT 沿用 `indicator/sensor`、`indicator/switch/set`、`indicator/switch/state`（在 Settings -> MQTT broker 或串口 `setmqtt` 配置）。

### 前置条件

- 一台 SenseCAP Indicator（D1 / D1S / D1Pro / D1L）与一根支持数据传输的 USB-C 数据线。

### 故障排查

| 现象 | 处理方式 |
| --- | --- |
| 找不到设备串口 | 点击刷新或手动填写端口；使用支持数据传输的 USB 线 |
| Home Assistant 没有发现设备 | 手动添加 ESPHome，填 Indicator 的 IP 和端口 `6053`（自动发现依赖局域网 mDNS） |

### 模式: reTerminal D1001（旗舰高清彩屏） {#d1001_usb device=reterminal_d1001 device_name="reTerminal D1001" config=devices/d1001_usb.yaml}

以 460800 波特率将出厂 PocketJS 合体固件烧录至 reTerminal D1001 ESP32-P4（11,689,192 字节，SHA-256 `72e25050d1f1c0d0f02dbc11cc249ab93e3ff8a57ef176f681ce8fbf5085950d`，偏移量 `0x0`，DIO 80MHz 16MB 布局，保留 storage 分区）。

**烧录完成后：**
1. **开机与显示**：面板启动后进入 PocketJS 出厂 HA 控制面板（800×1280 物理屏 2x 渲染 400×640 视口，硬件支持横竖屏摆放）。
2. **Wi-Fi 接入**：在屏幕 **Settings** 中接入与 Home Assistant 同一局域网的 2.4 GHz Wi-Fi。
3. **Home Assistant 联动**：在 **Settings** 中直接填写 Home Assistant 局域网地址（如 `http://192.168.x.x:8123`）与长期访问令牌（Long-Lived Access Token，在 Home Assistant 左下角进入 **个人资料 → 安全 → 长期访问令牌 → 创建令牌** 获取）即可直连联动（无需 ESPHome，跳过步骤 3）。板载 RGB 指示灯、侧边按键与 RTC（PCF8563 SNTP）开箱即用。

### 前置条件

- 一台 reTerminal D1001（ESP32-P4 + ESP32-C6，800×1280 MIPI-DSI 屏）与一根支持数据传输的 USB-C 数据线。

### 故障排查

| 现象 | 处理方式 |
| --- | --- |
| 找不到设备串口 | 点击刷新；确认 USB-C 线具备数据通信功能；检查电脑是否已识别到 Espressif USB-JTAG/Serial 设备 |
| 烧录中断或校验失败 | 确认供电稳定，重试烧录；切勿勾选全片擦除，以保留底层分区与出厂存储配置 |
| 屏幕显示未连接 HA | 检查面板 Wi-Fi 连接状态，确保面板与 HA 主机在同一局域网并可相互访问，核对填写的主机 IP 与 Token |

---

## 步骤 2: 部署 Home Assistant（可选） {#deploy_ha type=docker_deploy required=false config=devices/ha_host.yaml}

在本地或远程 Docker 主机上部署 Home Assistant。如果该主机 8123 端口已运行 Home Assistant，本步骤将自动检测并跳过。

> **宿主平台限制**：Home Assistant 容器依赖 Linux 原生 host 网络（`network_mode: host`）实现 mDNS 与局域网设备自动发现。**本地安装仅支持 Linux 宿主环境**。在 macOS 或 Windows 环境下，Docker Desktop 无法提供原生 host 网络，请**取消勾选本步骤以跳过**，或选择 `ha_remote` 部署到局域网内的独立 Linux 主机（如树莓派、reComputer），也可直接复用局域网中已有的 Home Assistant 实例。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 8123 端口上已有 Home Assistant | 本步骤会检测到已运行的实例并跳过安装，直接进入下一步。 |
| 在 macOS 或 Windows 上本地安装失败 | 容器使用主机网络模式，Docker Desktop 不提供该模式。请选择远程部署目标（Raspberry Pi、reComputer 等 Linux 主机），或使用已有的 Home Assistant。 |

### 部署目标 {#ha_local type=local device=generic_linux_host config=devices/ha_host.yaml}

在本地 Linux 机器上部署 Home Assistant（仅支持 Linux host 网络，macOS/Windows 环境请跳过）。

### 部署目标 {#ha_remote type=remote device=generic_linux_host config=devices/ha_host.yaml default=true}

通过局域网在远程 Linux 主机（如 Raspberry Pi、reComputer）上部署 Home Assistant。

---

## 步骤 3: 通过 ESPHome 将面板接入 Home Assistant（可选） {#connect_ha type=ha_integration required=false config=devices/ha_integration.yaml}

通过 Home Assistant 自动化 Config Flow API 将 **reTerminal E1003** 或 **SenseCAP Indicator** 注册为 ESPHome 设备。**如使用 reTerminal D1001，请跳过本步骤**，直接在屏幕 Settings 中填入 Home Assistant 地址与 Long-Lived Access Token。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| Home Assistant 登录失败 | 请确认本机可访问 Home Assistant 并使用管理员账号登录。 |
| 面板注册失败 | 确认下方所选模式与面板型号一致（**reTerminal E1003** 或 **SenseCAP Indicator**）且处于同一 2.4 GHz 局域网；**reTerminal D1001** 请直接跳过本步骤。 |

### 模式: reTerminal E1003 {#e1003_ha device=reterminal_e_series device_name="reTerminal E1003" config=devices/ha_integration.yaml default=true}

自动将已配网的 E1003 面板通过 ESPHome Config Flow API 接入 Home Assistant。

**接入 Home Assistant 后 —— 同步灯光控制：**
1. 在 Home Assistant 中[导入 E1003 灯光同步蓝图](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FLove4yzp%2Fesphome-reterminal-e1003-workspace%2Fblob%2Fmain%2Fha%2Fblueprints%2Fautomation%2Fe1003_light_sync.yaml)。
2. 基于该蓝图创建自动化，选择要控制的灯以及这台面板的 `Main light command`、`Main light state`、`Main light value`。
3. 在 Home Assistant 中切换一次灯光以同步屏幕状态。

### 前置条件

- E1003 已开机并与 Home Assistant 处于同一局域网（已连接 2.4 GHz Wi-Fi）。
- Home Assistant 正常运行且网络可达，具备管理员账号。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| Home Assistant 登录失败 | 请使用 Home Assistant 管理员账号，并确认本机能访问该实例。 |
| 找不到 E1003 面板 | 确认面板已连入同一局域网的 2.4 GHz Wi-Fi，或在 Home Assistant 中手动添加 ESPHome 集成并填写面板 IP（端口 `6053`）。 |

### 模式: SenseCAP Indicator {#indicator_ha device=sensecap_indicator device_name="SenseCAP Indicator" config=devices/indicator_ha_integration.yaml}

自动将 SenseCAP Indicator 作为 ESPHome 设备添加到 Home Assistant。

### 前置条件

- Indicator 已开机并与 Home Assistant 处于同一局域网（已连接 2.4 GHz Wi-Fi），并已从 Settings 记下其 IP。
- Home Assistant 正常运行且网络可达，具备管理员账号。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| Home Assistant 登录失败 | 请使用 Home Assistant 管理员账号，并确认本机能访问该实例。 |
| 找不到 Indicator | 确认 Indicator 在同一局域网且所填 IP 正确，或在 Home Assistant 中手动添加 ESPHome 集成并填写 Indicator 的 IP（端口 `6053`）。 |
