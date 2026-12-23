## 套餐: Wio Terminal 气象站套件 {#default}

在 **Wio Terminal** 上一键部署桌面气象站套件，搭配 **Grove BMP280**（气压）与 **Grove DHT11**（温湿度）传感器。烧录完成后，即使处于脱网状态，设备也可独立驱动 2.4 寸暗色 LCD 仪表盘（五向摇杆 4 屏切换），并可选通过 Wi-Fi MQTT 接入 Home Assistant，以及作为可选参考对接 SenseCAP 气象云平台或后续升级至户外 SenseCAP ONE S700 工业气象站。

| 设备 | 作用 |
|---|---|
| Wio Terminal | 桌面气象站主控：采集传感器数据、驱动 2.4 寸暗色 LCD 仪表盘、发送可选 Wi-Fi MQTT 遥测 |
| Grove BMP280 与 Grove DHT11 | 大气气压、温度与湿度传感器，分别接入 Wio Terminal 左侧（I2C）与右侧（D0/A0）Grove 接口 |
| SenseCAP 气象平台（可选） | 云端参考平台：可选用于上报遥测，或后续平滑升级接入户外 SenseCAP ONE S700 工业气象站 |

**你会得到：**
- 完全自包含独立运行的 Wio Terminal 2.4 寸 TFT LCD 现代暗色极客风格实时仪表盘（五向摇杆左右切页）
- 可选接入 Home Assistant 的自动发现实体：温度、湿度、气压、光照度、环境噪声声压级与 Wi-Fi 信号强度
- 可自定义配置的采样与刷新周期，以及机身物理按键强制刷新与广播控制
- 开箱即用的 Lovelace YAML 仪表盘与 AI Agent 定制提示词模板，实现极速界面搭建
- 对接 SenseCAP 气象云平台的上报与管理链路，以及升级至 SenseCAP ONE 工业气象站的标准演进方案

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

本可选参考步骤并非运行 Wio Terminal 套件所必需。如需云端归档，或计划后续升级至户外工业级 **SenseCAP ONE S700 / S1000** + **Sensor Hub 4G** 气象站，可在此体验 **SenseCAP Portal**。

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

