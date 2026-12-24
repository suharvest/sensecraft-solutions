## 这个方案做什么

插上 **reCamera 2002** 即可在浏览器里升级控制台，并在云端目录的 **13 款 SG2002 应用** 间一键切换——重点面向 4 款开箱即用的入门与工具应用（`yolo-detector`、`qrcode-reader`、`fitness-trainer`、`weather-classifier`）；也可接入 **reCamera Pro**，通过其内置应用中心激活 `yolo-detector`。所有 AI 推理均在摄像头本地完成、无需上传云端视频，检测结果可通过 MQTT 发布并由 Home Assistant 自动发现实体。

## 核心价值

| 价值 | 说明 |
|------|------|
| 13 款应用统一画廊（reCamera 2002） | 在浏览器里一键安装与切换应用（云端 `catalog.json` 由 `devices/apps/*.yaml` 自动生成）。由电脑代下安装包与模型，摄像头本身无需联网 |
| 开箱即用的基础视觉体验 | 几分钟内即可体验 COCO 80 类检测（`yolo-detector`）、纯 CPU 批量二维码解码（`qrcode-reader`）、健身计数（`fitness-trainer`）与 5 类天气识别演示（`weather-classifier`） |
| 免胶水代码接入 Home Assistant | 摄像头自动发布 MQTT Discovery 配置，实体自动生成，切换应用后自动更新 |
| 默认本地隐私闭环 | AI 推理全部在摄像头本地完成，视频流与检测结果留在局域网内 |
| 兼容现有监控生态 | 支持标准 RTSP 播放，reCamera 2002 另提供 ONVIF 自动发现接入 NVR / VMS |

## 适用场景与 13 款应用目录

reCamera 云端目录（`devices/apps/*.yaml` 真源）共包含 **13 款 SG2002 可安装应用**：其中 **4 款入门与通用工具应用** 留在本画廊作为主入口，另外 **9 款垂直行业应用** 已各自具备独立完整的端到端方案（含专用看板、多平台选项或完整验证流程）。

### 入门与通用工具应用（留在本画廊）

| App ID | 应用名称 | 功能说明 | 硬件支持 |
|--------|----------|----------|----------|
| `yolo-detector` | 通用目标检测 | COCO 80 类常见物体检测（人、车等），支持切换 YOLO11n / v26n / v8n | reCamera 2002 与 reCamera Pro |
| `qrcode-reader` | 二维码识别 | 纯 CPU（`quirc`）一次解码画面内全部二维码，无需 AI 模型与扫码枪 | reCamera 2002 |
| `fitness-trainer` | 健身教练 | 深蹲、俯卧撑、哑铃弯举动作计数与基础姿态提示 | reCamera 2002 |
| `weather-classifier` | 天气识别 | 5 类画面天气分类演示（晴 / 多云 / 雾 / 雨 / 雪） | 仅 reCamera 2002 |

### 独立垂直行业方案（同步保留于 13 款云端目录）

如需完整行业落地流程、多设备算力选项或业务看板，请直接前往对应独立方案：

| App ID | 应用名称 | 对应独立方案 | 硬件支持 |
|--------|----------|--------------|----------|
| `ppocr-reader` | OCR 文字识别 | `recamera_ocr_reader` | reCamera 2002 与 reCamera Pro（`ppocr-reader`） |
| `facemesh-reader` | 困倦检测 | `recamera_drowsiness_detection` | reCamera 2002 |
| `face-analysis` | 人脸分析 | `recamera_face_analysis` | reCamera 2002 |
| `fall-detection` | 跌倒检测 | `fall_detection` | reCamera 2002、reCamera Pro（`fall-detection`）及边缘算力盒 |
| `retail-vision` | 零售人流分析 | `recamera_heatmap_grafana` | reCamera 2002、reCamera Pro（`retail-vision`）及边缘算力盒 |
| `crayfish-behavior` | 水产螯虾行为识别 | `crayfish_behavior_recognition` | reCamera 2002 与 reCamera Pro |
| `rehab-posture-analysis` | 康复姿态动作分析 | `rehab_posture_analysis` | reCamera 2002 与 reCamera Pro |
| `depth-estimation` | 单目深度估计 | `recamera_depth_estimation` | reCamera 2002 |
| `rebot-teleop` | reBot 机械臂遥控与视觉 | `rebot_agent_arm` | reCamera 2002 + B4 CAN 底板 |

> **reCamera Pro 应用中心说明：** 13 款云端画廊目录（`catalog.json`）面向 **reCamera 2002（SG2002）**。**reCamera Pro（RV1126B）** 通过设备内置应用中心管理应用：在这 13 款目录应用中，有 6 款具备 reCamera Pro 侧配置——`yolo-detector`（本画廊激活）、`ppocr-reader`（`recamera_ocr_reader`）、`fall-detection`（`fall_detection`）、`retail-vision`（`recamera_heatmap_grafana`）、`crayfish-fight`（对应 SG2002 的 `crayfish-behavior`，位于 `crayfish_behavior_recognition`）与 `rehab-posture-analysis`（`rehab_posture_analysis`）。

## 使用要求

### 网络

- 摄像头与运行 Home Assistant 的主机（如启用）需处于同一局域网
- 首次配置支持 USB 直连（地址 `192.168.42.1`）
- 运行部署的电脑需要联网替摄像头下载安装包与模型，摄像头本身无需外网

### 启用可选 Home Assistant 步骤时

- 运行 Home Assistant 的主机需安装 Docker（如 4 GB 内存 / 16–32 GB eMMC 的 reComputer R1100 或本地电脑），且 `8123`、`1883` 端口空闲
- 若已有 Home Assistant 与 MQTT broker，可直接跳过步骤 4

### 隐私

- 所有 AI 推理均在摄像头本地完成
- 视频流与检测数据仅留在局域网内
