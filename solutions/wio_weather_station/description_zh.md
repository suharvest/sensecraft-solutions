# 小型气象站与环境监测方案

## 方案概述

**Wio Terminal 气象站套件**套餐部署一套自包含的桌面气象站，搭配 **Grove BMP280**（气压与温度）、**Grove DHT11**（温湿度）传感器以及 Wio Terminal 板载光敏与环境噪声传感器。烧录完成后，内置 2.4 寸 LCD 暗色仪表盘即可脱网独立运行，同时支持按需通过 2.4 GHz Wi-Fi MQTT 接入 Home Assistant（自动生成 `/wio-weather` 看板）与 SenseCAP 气象云平台。*（注：步骤 1 烧录表单必填 Wi-Fi 与 MQTT Broker 字段；若暂未搭建 MQTT Broker，可在烧录时填写占位值。）*

**SenseCAP ONE S700 户外气象站**套餐面向户外场景，指导你完成 7 合 1 传感器 **SenseCAP ONE S700** 的接线与安装，再通过 **Sensor Hub 4G** 上传 SenseCAP 平台，或由自有 Modbus-RTU 主站读取。这些步骤需手动完成。

### 系统架构

```
+-------------------------------------------------------------+
|                 桌面套件与户外 S700 气象站                    |
+-------------------------------------------------------------+
  [套餐：Wio Terminal 套件]                  [套餐：S700 户外站]
  Wio Terminal 气象套件                      SenseCAP ONE S700 (7合1)
  (ATSAMD51 + Grove BMP280 & DHT11)         + Sensor Hub 4G 记录仪
         |                                         |
  (脱网独立运行)         (Wi-Fi MQTT)       (RS485 Modbus-RTU + 4G)
         |                    |                    |
         v                    v                    |
  [2.4寸 LCD 暗色仪表盘] [Home Assistant]           |
  [4屏五向摇杆交互]      [/wio-weather 看板]        |
                              |                    |
                              +---------+----------+
                                        |
                                        v (可选云端接入)
             +---------------------------------------+
             | SenseCAP 气象云平台 (SenseCAP Portal) |
             | - 气象要素实时大屏与 24 小时动态走势  |
             | - 突风、强降雨、极端温湿度阈值联动告警|
             | - 标准 Open API、Webhook 与 MQTT 订阅 |
             +---------------------------------------+
```

## 核心价值与对比

| 核心维度 | Wio Terminal 气象站套件 | SenseCAP ONE S700 户外气象站 |
|---|---|---|
| 适用场景 | 实验室工位、教室、办公室桌面监测与原型验证 | 户外野外全天候连续运行（农业、光伏、园区） |
| 传感形态 | 模块化 Grove 外挂（BMP280 + DHT11 + 板载声光） | 固态一体化集成（无运动机械部件，IP66 耐候） |
| 感知要素 | 5 要素监测（温度、湿度、气压、光照、环境声级） | 7 要素集成（风速风向、雨量、气压、温湿度、光照） |
| 通信链路 | 5V USB 独立脱网运行 / 2.4 GHz Wi-Fi 局域网 | RS485 Modbus-RTU；搭配 Sensor Hub 4G 时经 4G 上传 |
| 离线保障 | 端侧 2.4 寸 TFT LCD 屏幕脱网独立闭环刷新 | 断网时 Sensor Hub 4G 缓存至少 1 万条读数，恢复后补传 |
| 业务系统 | 可选接入 Home Assistant 局域网或云端 API | 直连 SenseCAP PaaS / 企业 SCADA / 自动排涝喷淋 |

## 典型场景

| 场景 | 怎么用 |
|---|---|
| 实验室与方案商前期评估 | 数分钟内烧录 Wio Terminal 套件，快速跑通环境遥测、MQTT 接入与告警规则原型 |
| 办公与教学桌面环境监测 | 离线在 2.4 寸 LCD 或局域网 Home Assistant 查看温湿度、气压、光照与噪声 |
| 智慧农业与光伏电站 | 在户外安装 SenseCAP ONE S700，在 SenseCAP 平台或自有系统中查看风、雨、光照和温度 |

## 套餐选择与使用须知

1. **Wio Terminal 气象站套件**：适合室内使用。在步骤 1 烧录 Wio Terminal 固件（烧录表单必填 Wi-Fi 与 MQTT Broker 参数，烧录后即使离线 LCD 仪表盘仍可独立运行），随后按需一键配置 Home Assistant 与 `/wio-weather` 看板（步骤 2）并验证实时数据（步骤 4）。
2. **SenseCAP ONE S700 户外气象站**：适合户外使用，无需 Wio Terminal 或 Home Assistant。需自备立杆和安装件；4G 套装还需已开通流量的 Micro SIM 卡。只买了 S700 的，需自备 12–24V 直流电源和 Modbus-RTU 主站。
