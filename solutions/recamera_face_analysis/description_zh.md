## 这个方案能帮你做什么

在 **reCamera Pro**、**reCamera 2002** 或搭配 **reComputer J40 / J30 / RK3588 / RK3576** 边缘主机的现有 IP 摄像头上实时统计匿名人群属性，并默认对输出视频流中的人脸自动打码。reCamera Pro 与边缘 AI 主机运行商用合规两级神经网络级联——`YuNet-640`（人脸检测）与 `FairFace-R34`（年龄段、性别与族群估计）并支持端侧高斯打码；reCamera 2002 在 SG2002 TPU 上运行原生 C++ `face-analysis`（`yolov8n_face`、`fairface` 与 `enet_b0_8_best_afew`）——对外仅通过 MQTT 输出匿名结构化统计数据。

## 核心价值

| 价值 | 说明 |
|------|------|
| 默认开启端侧隐私打码 | 输出预览流或 RTSP 视频流前默认对检测到的人脸区域实时打码（`enable_blur=true`），降低下游监控屏或录像中露出清晰人脸的风险（注：打码依赖人脸检测结果，若因严重遮挡、强逆光或大侧角未能检出人脸，则对应帧不会被打码） |
| 匿名人群属性，不做身份识别 | 仅输出宏观人群属性标签，不建人脸底库、不做身份比对，也不向云端上传生物特征 |
| AI 摄像头与边缘主机双形态可选 | 既可在 reCamera Pro / reCamera 2002 单机运行，也可由 reComputer J40 / J30（TensorRT FP16）或 RK3588 / RK3576（RKNN FP16）接入现有 RTSP 摄像头 |
| 标准 MQTT 直连业务系统 | 通过 1883 端口实时推送匿名统计结果，便于对接数字标牌播控、门店 BI 看板或 Home Assistant |

## 适用场景

| 场景 | 怎么用 |
|------|--------|
| 数字标牌与互动广告屏（DOOH） | 本地统计观看人数与客群结构，评估广告内容吸引力 |
| 隐私合规门店与展会展台 | 在不留存清晰人脸影像的前提下，采集匿名到访人群画像 |
| 智能导览与交互一体机 | 监听本地 MQTT 属性事件，实时触发差异化页面内容或互动提示 |

## 使用须知

### 硬件与安装

- **支持设备：** reCamera Pro（应用中心 `face-analysis` 0.3.0，YuNet-640 + FairFace-R34 FP16）、reCamera 2002（原生 C++ `face-analysis` 0.6.4），或「IP 摄像头 + 边缘 AI 主机」（`reComputer J40 / J30` TensorRT FP16、`reComputer RK3588 / RK3576` RKNN FP16）。
- **reCamera 2002 的速度**（`face-analysis` 0.6.4）：画面里没有人时每秒 10 次结果，已到设定的推理上限。有一个人时，隐私打码开着（默认）约 5 次，关着约 6 次。在一台系统版本 0.2.2 的相机上实测；有一个人的数据是把录像输入应用测得的，不是真人站在镜头前。
- **安装位置：** 建议平视安装于屏幕侧边或通道口 1–3 米处，保证正面光线均匀。

### 隐私合规与能力边界

- **非门禁身份识别方案：** 本方案仅做匿名客群属性统计，不涉及人脸底库建档与开门权限核验；如需身份识别与活体门禁，请选用独立的 `unmanned_store_access` 方案。
- **合规与统计精度说明：** 人群属性模型受光照、遮挡与侧脸角度影响，适合作为宏观统计参考；在公共场所部署前，请确认符合当地隐私法规与现场告知要求。
- **局域网 MQTT 与 HTTP 说明：** reCamera 2002 部署表单仅提供 `mqtt_host` 与 `mqtt_port`（不含用户名/密码字段），且不改动本机 `/etc/mosquitto/mosquitto.conf`；reCamera Pro 留空 `mqtt_host` 时仅本地预览，填写后可转发至外部认证 broker；边缘 AI 主机随包 Mosquitto（`127.0.0.1:1883`）与只读调试页（`127.0.0.1:8080`）默认均仅绑定本机回环（远程调试请走 SSH 端口转发，仅在隔离 VLAN 内可按需修改 `.env` 中的 `HTTP_BIND_HOST`），接入远端系统时在 `config/config.json` 指定外部认证 broker。
- **属性模型署名：** 年龄、性别和种族估计使用 Kimmo Kärkkäinen 与 Jungseock Joo 的 FairFace（WACV 2021），并针对各设备做了格式转换。官方仓库只在数据部分标注 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，没有单独说明代码和权重的许可证。出处见 [NOTICE](https://github.com/Seeed-Solution/edge-face-runtime/blob/main/NOTICE)。

## 源码

边缘 AI 盒子：[edge-face-runtime](https://github.com/Seeed-Solution/edge-face-runtime) · reCamera Pro：[face-analysis](https://github.com/Seeed-Studio/recamera-pro-ext-api/tree/main/apps/face-analysis) · reCamera 2002：[face-analysis](https://github.com/suharvest/sscma-example-sg200x/tree/main/solutions/face-analysis)
