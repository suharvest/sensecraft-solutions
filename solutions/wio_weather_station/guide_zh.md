## 套餐: Wio Terminal 气象站套件 {#default}

在 **Wio Terminal** 上一键部署桌面气象站套件，搭配 **Grove BMP280**（气压）与 **Grove DHT11**（温湿度）传感器。烧录完成后，即使处于脱网状态，设备也可独立驱动 2.4 寸暗色 LCD 仪表盘（五向摇杆 4 屏切换），并可选通过 Wi-Fi MQTT 接入 Home Assistant，也可对接 SenseCAP 气象云平台。需要在户外测量风和雨时，请改用 **SenseCAP ONE S700 户外气象站** 套餐。

| 设备 | 作用 |
|---|---|
| Wio Terminal | 桌面气象站主控：采集传感器数据、驱动 2.4 寸暗色 LCD 仪表盘、发送可选 Wi-Fi MQTT 遥测 |
| Grove BMP280 与 Grove DHT11 | 大气气压、温度与湿度传感器，分别接入 Wio Terminal 左侧（I2C）与右侧（D0/A0）Grove 接口 |
| SenseCAP 气象平台（可选） | 云端参考平台：可选用于上报遥测 |

**你会得到：**
- 完全自包含独立运行的 Wio Terminal 2.4 寸 TFT LCD 现代暗色极客风格实时仪表盘（五向摇杆左右切页）
- 可选接入 Home Assistant 的自动发现实体：温度、湿度、气压、光照度、环境噪声声压级与 Wi-Fi 信号强度
- 可自定义配置的采样与刷新周期，以及机身物理按键强制刷新与广播控制
- 开箱即用的 Lovelace YAML 仪表盘与 AI Agent 定制提示词模板，实现极速界面搭建
- 可选接入 SenseCAP 气象云平台

## 步骤 1: 烧录 Wio Terminal 气象站固件 {#flash_firmware type=wio_terminal_usb required=true config=devices/wio_terminal_deploy.yaml}

通过 USB CDC 串口将气象站固件烧录至 Wio Terminal。

### 前置条件

1. 使用 USB Type-C 数据线将 Wio Terminal 连接至计算机。
2. 准备好 2.4 GHz Wi-Fi 名称、密码以及 MQTT Broker IP 用于填写步骤 1 的烧录表单（这三项为首次烧录必填项；若仅需离线使用 LCD 仪表盘、暂不接入 Home Assistant，可填入占位值或保留默认 Broker IP `192.168.31.1`）。
3. 若需启用步骤 2–4 的 Home Assistant 看板，确保局域网内 Mosquitto MQTT Broker 网络可达。
4. 若烧录工具未自动识别，可连续向下拉动两次 Wio Terminal 电源开关进入 Bootloader 模式（蓝色指示灯呼吸闪烁）。

### 接线

1. 使用 4-pin Grove 连接线将 Grove BMP280 气压传感器连接至 Wio Terminal **左侧 Grove 接口（I2C）**。
2. 使用 4-pin Grove 连接线将 Grove DHT11 温湿度传感器连接至 Wio Terminal **右侧 Grove 接口（D0/A0）**。
3. 光照与环境噪音监测默认使用 Wio Terminal 机身板载传感器，无需额外飞线。
4. 使用 Grove Beginner Kit 模块时切勿为底板 Micro-USB 供电，避免双电源倒灌。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 找不到串口设备 | 检查 USB 线是否具备数据传输能力；连续向下拉动电源开关两次强制进入 Bootloader 模式 |
| 烧录超时或写入失败 | 确保没有 Arduino IDE 串口监视器或其他终端程序占用串口通道 |
| Wi-Fi 连不上 | 本方案固件配置面向 2.4 GHz Wi-Fi（虽然 RTL8720DN 硬件芯片本身支持双频）；请连接 2.4 GHz 频段 SSID 并核对密码是否正确 |
| 传感器数值异常 | 检查 Grove 接线是否插紧；确认 BMP280 接左侧 I2C 口、DHT11 接右侧 D0 口 |

---

## 步骤 2: 配置 Home Assistant 智能网关与气象看板 {#ha_setup type=ha_integration required=false config=devices/ha_setup.yaml}

自动配置 Home Assistant：一键安装并启动 Mosquitto MQTT Broker 插件、添加 MQTT 集成条目、配置高温自动告警规则，并创建独立的 `/wio-weather` 现代暗色气象仪表盘。

### 前置条件

1. Home Assistant 处于运行状态，且局域网网络可达。
2. 拥有 Home Assistant 管理员账号与密码。
3. Wio Terminal 已完成烧录并接入相同网络环境。

### 自动化配置内容

1. **Mosquitto MQTT 代理**: 自动安装并启动官方 MQTT 插件。
2. **MQTT 基础集成**: 自动完成与 MQTT Broker 的 Config Flow 对接。
3. **自动化规则**: 当检测到环境气温超过 35°C 时自动发送通知。
4. **独立气象看板**: 自动创建 `/wio-weather` Lovelace 仪表盘，展示气温、湿度、气压、光照度、声压级及 Wi-Fi 信号强度等核心指标。

### 故障排查

| 现象 | 解决方案 |
|---|---|
| 登录认证失败 | 检查输入的 Home Assistant 管理员账号及密码是否正确 |
| 实体发现超时 | 轻按 Wio Terminal 顶部的按键 C，重新广播 MQTT 自动发现配置包 |
| 看板冲突拒绝写入 | 确保 Home Assistant 中不存在他方占用且未受 SenseCraft 托管的 `/wio-weather` 看板 |

---

## 步骤 3: 通过 AI Agent 定制看板样式（可选） {#customize_ha_dashboard type=manual required=false config=devices/customize_ha_dashboard.yaml}

步骤 2 已自动创建 `/wio-weather` 看板。如需自行美化卡片，可使用本可选步骤手动或借助 AI 助手（Claude、ChatGPT 或 Home Assistant Copilot）生成自定义 Lovelace YAML。

### 前置条件

1. Home Assistant 已就绪，且在 **开发者工具 -> 状态** 或 **配置 -> 设备与服务 -> MQTT** 中可查看到对应气象站实体。
2. 确认你的具体实体 ID（默认命名为 `sensor.wio_weather_station_*` 或带有 MAC 后缀如 `sensor.wio_weather_<mac>_*`）。
3. 拥有 Home Assistant 仪表盘的编辑修改权限。

### AI Agent 提示词模板 (Prompt)

复制以下提示词模板发送给你的 AI 助手，按需补充你的排版与配色偏好：

```text
请为我的 Wio Terminal 桌面气象站编写 Home Assistant Lovelace 手动卡片（Manual Card）纯 YAML（含 vertical-stack、horizontal-stack 与 24 小时 history-graph），实体清单如下：
- sensor.wio_weather_station_temperature（°C，仪表盘：18-26 绿，26-32 黄，>32 红）
- sensor.wio_weather_station_humidity（%，仪表盘：40-70% 舒适绿）
- sensor.wio_weather_station_pressure（hPa，量程 900-1100）
- sensor.wio_weather_station_illuminance（lx）
- sensor.wio_weather_station_ambient_noise（dBA，<55 静音，55-70 适中，>70 偏高）
- sensor.wio_weather_station_wifi_rssi（dBm）
请直接输出可粘贴到 Home Assistant 手动卡片编辑器的纯 YAML。
```

### 精简版 Lovelace 卡片 YAML 示例

你也可以直接复制以下精简版 Lovelace 手动卡片 YAML 快速应用：

```yaml
type: vertical-stack
title: Wio Terminal 气象环境监控站
cards:
  - type: horizontal-stack
    cards:
      - type: gauge
        entity: sensor.wio_weather_station_temperature
        name: 温度
        min: -10
        max: 50
        severity: { green: 18, yellow: 26, red: 32 }
      - type: gauge
        entity: sensor.wio_weather_station_humidity
        name: 相对湿度
        min: 0
        max: 100
        severity: { red: 20, green: 40, yellow: 70 }
  - type: entities
    title: 气压、光照、噪声与 Wi-Fi
    entities:
      - sensor.wio_weather_station_pressure
      - sensor.wio_weather_station_illuminance
      - sensor.wio_weather_station_ambient_noise
      - sensor.wio_weather_station_wifi_rssi
  - type: history-graph
    title: 24 小时环境走势
    hours_to_show: 24
    entities:
      - sensor.wio_weather_station_temperature
      - sensor.wio_weather_station_humidity
      - sensor.wio_weather_station_pressure
```

### 部署完成

1. 进入 Home Assistant 目标仪表盘，点击右上角铅笔图标（**编辑仪表盘**）。
2. 点击右下角 **+ 添加卡片**，滑动到最下方选择 **手动**（YAML 编辑卡片）。
3. 将生成的或上方示例 YAML 代码粘贴到编辑器中，确认右侧实时预览无误后点击 **保存**。

### 故障排查

| 现象 | 处理 |
|---|---|
| 卡片提示“实体不可用”或“找不到实体” | 打开 Home Assistant **开发者工具 -> 状态**，确认实体 ID 名称；若实际实体带有设备 MAC 后缀，请在 YAML 中批量替换对应的 `sensor.wio_weather_station_*` 名称 |
| 仪表盘刻度区间与本地环境不符 | 直接编辑 Lovelace YAML 中的 `min`、`max` 和 `severity` 阈值，按季节或地域气候调整 |
| 历史曲线图显示空白 | 确认 Home Assistant 历史记录（recorder）已正常启用，传感器上报数分钟后即可绘制连续历史曲线 |

---

## 步骤 4: 在 Home Assistant 看板中验证数据 {#verify_ha type=web_dashboard required=false config=devices/verify_ha.yaml}

打开 Home Assistant 网页端，验证已部署的 `/wio-weather` 气象仪表盘、MQTT 自动发现与各传感器实时遥测数据。

### 验证要点

1. 从 Home Assistant 侧边栏打开 `/wio-weather` 看板，或直接访问 `http://<ha-host>:<ha-port>/wio-weather`。
2. 检查温湿度仪表盘是否随着数据上报实时更新。
3. 检查大气气压、环境噪声、环境光照与 Wi-Fi 信号强度卡片显示。
4. 确认 24 小时环境走势图正常绘制历史数据。

### 故障排查

| 现象 | 解决方案 |
|---|---|
| 看板卡片显示空白 | 确认 Wio Terminal 已连接 Wi-Fi 并持续发送 MQTT 数据包；轻按按键 C 重新广播自动发现配置 |
| 网页无法访问 | 检查 Home Assistant 服务运行状态与主机端口网络连通性 |

---

## 步骤 5: 接入 SenseCAP 平台与工业级升级参考（可选） {#connect_sensecap type=web_dashboard required=false config=devices/connect_sensecap.yaml}

本可选参考步骤并非运行 Wio Terminal 套件所必需。如需云端归档，可在此体验 **SenseCAP Portal**。要安装户外 S700，请按 **SenseCAP ONE S700 户外气象站** 套餐操作。

### 操作步骤

1. 点击下方 **打开 SenseCAP 平台** 按钮，访问 [SenseCAP Portal](https://sensecap.seeed.cc/) 并登录；
2. 进入 **Security -> Access API keys** 创建 API 访问密钥；
3. 在 Home Assistant 中通过 REST API / MQTT Forwarder 或 Node-RED 流，将 `sensor.wio_weather_station_*` 数据同步至 SenseCAP；
4. 在 SenseCAP Portal 查看实时指标、告警与设备在线状态。

### 故障排查

| 现象 | 解决方案 |
|---|---|
| SenseCAP API 鉴权失败 | 检查输入的 Access ID 与 Access Key 是否具备设备数据读写权限 |
| 无法在云端看到实时曲线 | 确认本地网络可访问外网 MQTT / HTTPS 端点，检查防火墙 8883/443 端口放行状态 |
| 工业升级选型建议 | 室外微气象监测推荐 SenseCAP ONE S700（7合1紧凑型）或 S1000（10合1全能型，含 PM2.5/PM10/CO2）。工业升级路径：将 S700（超声波风速风向、光学雨量）或 S1000（空气质量）添加至同一 SenseCAP 账户，原有看板与报表无需重新开发 |

## 套餐: SenseCAP ONE S700 户外气象站 {#s700_outdoor}

在户外安装 **SenseCAP ONE S700** 并读取 7 项气象数据。买的是 S700 + **Sensor Hub 4G** 套装，走步骤 2；只买了 S700、由自有 PLC、RTU 或网关读取，走步骤 3。全部步骤需手动完成。

| 设备 | 作用 |
|---|---|
| SenseCAP ONE S700 V2 | 测量气温、湿度、气压、光照、雨量、风速与风向，输出 RS485 Modbus-RTU |
| Sensor Hub 4G（4G 套装） | 给 S700 供电，经 RS485 读取数据，并通过 4G 上传 SenseCAP 平台 |
| 自备 PLC、RTU 或网关（仅传感器） | 作为 Modbus-RTU 主站读取 S700 |

**你会得到：**
- 在 SenseCAP 平台或自有 Modbus 系统中查看 S700 读数
- 一台竖直安装并对准真北的气象站，风向读数正确

**开始前准备：**
- **4G 套装请先询问 Seeed：** 仅直流供电版 Sensor Hub 没有电池，配置线与电源适配器共用一个接口，手册没有说明填写 APN 时如何供电。请先向 sensecap@seeed.cc 问清方法，再开始步骤 2。
- **需自备：** 立杆或安装平台，以及对应的安装件。安装件不随 S700 附带，需单独购买：[法兰支架](https://www.seeedstudio.com/SenseCAP-ONE-Mounting-Bracket-Flange-p-5657.html)或[横臂支架](https://www.seeedstudio.com/Weather-Station-Crossarm-Bracket-p-5890.html)。
- **4G 套装：** 已开通流量的 Micro SIM 卡及其 APN 信息、一台 Windows 或 macOS 电脑。
- **仅传感器：** 给 S700 供电的 12–24V 直流电源。
- **时间：** 页面上的预计耗时针对 Wio Terminal 套件，户外安装需要更长时间。

参数来自 [SenseCAP ONE 用户手册](https://files.seeedstudio.com/products/SenseCAP/SenseCAP_ONE/SenseCAP_ONE_V3_Compact_Weather_Station_User_Guide_V1.6.pdf)、[Sensor Hub 4G 用户手册](https://files.seeedstudio.com/products/114992170/Sensor%20Hub%204G%20Data%20Logger%20User%20Guide.pdf)与 [Sensor Hub 4G 产品目录](https://files.seeedstudio.com/products/114992170/SenseCAP%20SensorHub%20Catalog-v3.1%2020210702.pdf)。

## 步骤 1: 清点部件并给 S700 接线 {#s700_wiring type=manual required=true config=devices/s700_wiring.yaml}

先在桌面上完成，再上杆安装。接线结束前不要通电。

### 前置条件

1. 查看白色标签上的 SKU。S700 V2 为 `101991022`。S700-B 与 S700-C 的 Modbus 地址不同（60）。
2. 查看 3 米 M12 线缆的另一端：带防水航空插头的可直接插入 Sensor Hub 4G；裸线适合接 PLC 或网关。[S700 商品页](https://www.seeedstudio.com/SenseCAP-S700-7-in-1-Compact-Weather-Station-p-5651.html)写明默认为裸线，航空插头款为可选，因此购买 4G 套装时请说明需要航空插头款。

### 接线

1. 将 M12 线缆与 S700 底部的针脚对齐后插入，再顺时针拧紧。没对齐就用力插会弄弯针脚。
2. **Sensor Hub 4G：** 将航空插头上最宽的凹槽对准插座的平边，插入 1–4 号任一接口并拧紧。
3. **自有主站：** 按下表接 4 根线，其余每根线单独用胶带包好。

| S700 线色 | 信号 | Sensor Hub 航空插头针脚 |
|---|---|---|
| 红 | 电源 +（12–24V 直流） | 1（12V） |
| 棕 | 电源 - | 5（GND） |
| 白 | RS485 A | 3 |
| 蓝 | RS485 B | 4 |

绿线是可选的数据地。黄线是 SDI-12，本方案不使用。灰线（-）与粉线（+）给加热功能供电，需要单独的 24V 电源（建议 1A）。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 4G 套装的线缆是裸线，没有航空插头 | 联系 Seeed 获取带航空插头的线缆。自行焊接插头时，按上表的针脚对应 |
| 供电线需要超过 100 米 | 接自有主站时改用 24V / 2A 电源 |
| 传感器被冰雪覆盖 | 加热是独立电路，见 SenseCAP ONE 用户手册的加热部分 |

---

## 步骤 2: 通过 Sensor Hub 4G 上传数据 {#s700_sensor_hub type=manual required=false config=devices/s700_sensor_hub.yaml}

仅适用于 4G 套装。只买了 S700 的，请直接看步骤 3。

**如果还不清楚配置时怎么给 Sensor Hub 供电，请先停在这里。** 仅直流供电版没有电池，B6 接口要么接配置线，要么接电源适配器。请先向 sensecap@seeed.cc 问清方法，不要自行给配置线加接电源。

### 前置条件

1. 已开通流量的 Micro SIM 卡，以及运营商提供的 APN、用户名和密码。
2. 运营商使用的频段在 [Sensor Hub 4G 产品目录](https://files.seeedstudio.com/products/114992170/SenseCAP%20SensorHub%20Catalog-v3.1%2020210702.pdf)所列范围内。
3. 电脑已安装 [Sensor Hub 配置工具](https://github.com/Seeed-Solution/SenseCAP-Sensor-Hub-Configuration-Tool-NG/releases)和 USB 串口驱动。驱动下载链接见 [Sensor Hub 4G 用户手册](https://files.seeedstudio.com/products/114992170/Sensor%20Hub%204G%20Data%20Logger%20User%20Guide.pdf)第 4.2.2 节。
4. 12V / 2A 电源适配器。用户手册的装箱清单中包含一个，请以实物为准。

### 接线

1. 断电状态下拧下上盖的 6 颗螺丝，插入 Micro SIM 卡并锁好卡座。随后把螺丝重新拧紧，否则可能进水。
2. 保持断电，拧上天线。带电安装天线可能损坏天线电路。
3. 确认 S700 已插在 1–4 号任一接口上。

**配置并上电**

1. 在 [SenseCAP 平台](https://sensecap.seeed.cc/)注册账号。登录 SenseCraft App，选择 **Binding**，扫描 Sensor Hub 上的二维码完成绑定。
2. 将 USB 串口工具接到 B6 接口。在配置工具中选择串口，勾选启动后进入配置模式的选项，点击 **Connect**。
3. 按 Seeed 告知的方式给 Sensor Hub 供电，再按下电源开关（B5）。**General Settings** 亮起后点击进入，填写 APN 信息并设置 **Data Interval**（上传间隔）。点击 **Write** 写入，再点 **Read** 确认已保存。
4. 云平台保持默认的 SenseCAP。S700 不需要在 **Sensor Settings** 中添加，Sensor Hub 已内置对 SenseCAP 传感器的支持。
5. 关机，从 B6 拔下串口工具，换上电源适配器，再开机。启动最长约需 5 分钟。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| B6 只接串口工具时，指示灯不亮 | 仅直流供电版 Sensor Hub 没有电池，而 B6 同时也是供电口。请使用 sensecap@seeed.cc 告知的供电方式 |
| **General Settings** 一直是灰色 | 先选择串口并点击 **Connect**，再按电源开关 |
| 启动后连不上网络 | 检查 SIM 卡、天线与 APN。配置工具在工作模式下会显示信号强度和运行日志 |
| 日志提示找不到传感器 | 关机，检查插头后重新开机。传感器必须在上电前接好 |
| 停电时数据中断 | 仅直流供电版没有电池。断网时会缓存数据，断电时不会继续采集 |

---

## 步骤 3: 用自有主站读取 S700 {#s700_modbus type=manual required=false config=devices/s700_modbus.yaml}

适用于只买了 S700 的情况。使用 Sensor Hub 4G 的，跳过本步骤。

### 前置条件

1. 已按步骤 1 将 S700 接到自有主站，并备好 12–24V 直流电源。
2. 主站可作为 Modbus-RTU 主站读取输入寄存器。

### 接线

**串口参数**

| 参数 | 出厂值 |
|---|---|
| 协议 | RS485 Modbus-RTU |
| 串口格式 | 9600 bps，8 数据位，无校验，1 停止位 |
| 设备地址 | 20（十六进制 `14`） |
| 功能码 | `04`（读输入寄存器） |
| 数据类型 | 有符号 32 位整数，占两个寄存器，高位在前，读数除以 1000 |

**寄存器**

| 地址 | 测量项 | 除以 1000 后的单位 |
|---|---|---|
| `0x0000` | 气温 | °C |
| `0x0002` | 空气湿度 | %RH |
| `0x0004` | 气压 | Pa |
| `0x0006` | 光照强度 | Lux |
| `0x000C` | 平均风向 | ° |
| `0x0012` | 平均风速 | m/s |
| `0x0014` | 累计雨量 | mm |
| `0x0018` | 降雨强度 | mm/h |

完整寄存器表见 [SenseCAP ONE 用户手册](https://files.seeedstudio.com/products/SenseCAP/SenseCAP_ONE/SenseCAP_ONE_V3_Compact_Weather_Station_User_Guide_V1.6.pdf)第 4.1.2 节。

**首次读取**

1. 接通 12–24V 电源。
2. 从 `0x0000` 开始读取两个寄存器，请求报文为 `14 04 00 00 00 02 73 0E`。
3. 换算返回值。例如 `00 00 6E 8C` 为 28300，即 28.3 °C。
4. 在 PLC、RTU 或网关中添加其余寄存器。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 没有应答 | 先检查供电，再确认白线接 A、蓝线接 B |
| 仍然没有应答 | 地址可能被改过。打开 S700 底部的防水盖，接上 USB-C，用 [SenseCAP ONE 配置工具](https://github.com/Seeed-Solution/SenseCAP-One-Configuration-Tool/releases)读取地址，完成后拧紧防水盖 |
| 两台设备同时应答 | 给总线上的每台设备设置不同的地址 |
| 数值明显过大 | 每个测量项读两个寄存器，高位在前，再除以 1000 |

---

## 步骤 4: 户外安装 {#s700_mount type=manual required=true config=devices/s700_mount.yaml}

在桌面上看到数据后，再上杆安装。

### 前置条件

1. 开阔的安装点，避免墙体、树木和设备挡住传感器周围的风、雨和光照。
2. 立杆套筒或法兰盘。套筒套在立杆顶端，内宽 76 mm，请先测量立杆尺寸。

### 接线

**安装与朝向**

1. 断电。将线缆穿过套筒或法兰，接到 S700 上。
2. 将套筒或法兰插入 S700 并拧紧螺丝，再把套筒固定在立杆上，或把法兰固定在平台上。
3. 保持 S700 竖直，将**底座上的箭头对准真北**。手机指南针可能显示磁北，请切换为真北。
4. 拧紧所有螺丝，并拧好 S700 底部的 USB 防水盖。
5. **4G 套装：** 用附带的安装件和抱箍将 Sensor Hub 固定在立杆上。长期户外使用时，给裸露线缆加套管保护。
6. 重新通电。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 箭头无法朝北 | 用 [SenseCAP ONE 配置工具](https://github.com/Seeed-Solution/SenseCAP-One-Configuration-Tool/releases)开启电子罗盘 |
| 风向始终偏差固定角度 | 重新对准箭头 |
| 立杆与套筒尺寸不合 | 换用尺寸合适的立杆，或用法兰盘装在平台上 |

---

## 步骤 5: 确认数据正常 {#s700_verify type=manual required=true verify=true config=devices/s700_verify.yaml}

气象站上杆后，再检查一遍读数。

### 检查内容

1. **4G 套装：** 在 [SenseCAP 平台](https://sensecap.seeed.cc/)打开 **Table**，应按上传间隔出现新的 S700 读数。
2. **自有主站：** 多次读取步骤 3 中的寄存器，数值应在更新。
3. 将温度、湿度和气压与附近的仪表对比。
4. 用指南针和旗帜对比风向，正北为 0°。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| Sensor Hub 在线，但没有 S700 读数 | 断电，检查 1–4 号接口上的插头，再通电并等待 5 分钟 |
| Sensor Hub 离线 | 检查流量套餐和立杆处的信号。Sensor Hub 可缓存至少 1 万条读数，网络恢复后补传 |
| 风速一直为 0 | 在有风时检查，并清除顶部超声波探头周围的遮挡物 |
| 雨停后雨量没有归零 | 该值为累计雨量。查看当前降雨请用降雨强度 |

### 部署完成

读数按间隔更新且与现场情况相符，即安装完成。接下来可在 SenseCAP 平台或自有系统中设置告警。
