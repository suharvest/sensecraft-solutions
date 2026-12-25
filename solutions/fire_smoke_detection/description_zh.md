## 这个方案做什么

接入局域网 RTSP 监控摄像头（或本地 MP4 测试流），实时检测烟雾与明火，经多帧防抖后通过 MQTT 发布 `fire_smoke.alert/1` 告警载荷，并提供 SenseCraft 风格 Web 监控面板。

## 你会得到什么

- **即插即用接入现有监控**：直接复用现有 RTSP 网络摄像头，端侧本地完成推理与告警。
- **夜间强光误报抑制**：基于 D-Fire 强负样本训练，并结合连续帧命中确认（默认 8 帧窗口命中 5 帧）。
- **SenseCraft Web 控制台**：内置中英双语画面叠加、4 项核心指标卡与归一化坐标明细表。

## 适合接到哪里

- 园区、仓储堆场与户外周界
- 交通枢纽、地下车库与隧道出入口

## 使用须知

> **重要提示**：本参考设计**不是认证消防报警或人身安全设备**，不可替代合规物理烟感/温感装置。

| 指标 | 数值 | 测试条件 | 来源 |
|---|---|---|---|
| 验证集 mAP@50（all） | 0.786 | D-Fire val（1,722 张，80 epochs，640×640） | 本次实测 |
| 验证集 Precision / Recall | 0.807 / 0.706 | D-Fire val（1,722 张，80 epochs） | 本次实测 |
| 三端同帧检测一致性（RK3576 / RK3588 / Orin NX） | 5 fire + 1 smoke | 同一张 D-Fire val 正样本（`smoke` 0.874 / 0.874 / 0.873） | 真机实测 |
| reComputer J40 运行时推理（`0.1.0-ippfix`） | 均值 9.9 ms（中位 9.35 ms，约 4.5 fps，面板上限 5 fps） | 1280×720 输入，TensorRT 10.3 FP16 640×640；首启编译 174 s，热重启 12 s | 真机实测 |
| reComputer RK3576 运行时推理（`0.1.0-ippfix`） | 均值 96.0 ms（中位 94.6 ms，约 3.0–3.1 fps） | 1280×720 输入，RKNN 2.3.2 FP16 640×640；冷启 5 s | 真机实测 |

## 输出接口

| 接口 | 适用套餐 | 地址 / Topic | 契约 |
|---|---|---|---|
| MQTT | `ip_camera_box` / `ai_camera`（摄像头可选） | `vision/fire-smoke/<device_id>/<stream_id>` | `fire_smoke.alert/1`（批量 JSON） |
| Web UI | `ip_camera_box` | `http://<host>:8082/` | SenseCraft Web 监控面板（中/英） |
| 摄像头本地 OSD | `ai_camera`（`reCamera Pro`） | `https://<camera-ip>/` | 机内应用中心状态与实时检测框叠加 |
| 健康检查 | `ai_camera`（`reCamera 2002`） | `http://127.0.0.1:8099/healthz` | 运行时 JSON 就绪状态（`status`、`frames`、`infer_failed`、`mqtt_connected`） |
| 本机回环抓图 | `ai_camera`（`reCamera 2002`） | `http://127.0.0.1:8099/snapshot.jpg` | 本机回环 JPEG 抓图（或 `/preview/<stream_id>.jpg`） |

## 套餐选型说明

- **IP 摄像头 + 边缘 AI 主机（`ip_camera_box`）**：
  - **reComputer RK3576 / RK3588**：适合瑞芯微 NPU 边缘盒子（从宿主只读挂载 `librknnrt.so` `2.3.2`）。`0.1.0-ippfix` 端到端链路（留空演示流、实时 RTSP、`./data` 持久化、Web 面板与 MQTT）已在 reComputer RK3576 实机验收。
  - **reComputer J40 / J30（Jetson Orin NX / Orin Nano）**：适合 NVIDIA Jetson 主机，通过 JetPack 6 只读 CUDA/TRT 挂载直接在设备端构建 TensorRT 10.3 FP16 引擎运行。`0.1.0-ippfix` 已在 reComputer J40 实机验收；reComputer J30 复用同一容器栈（已在 `solution.yaml` 标注 `verified: [hardware]`，JetPack 6.2 CUDA/TRT/cuDLA 包已核实与 J40 一致，J30 `0.1.0-ippfix` 吞吐数据待补充）。
- **边缘 AI 摄像头（`ai_camera`）**：
  - **reCamera Pro（`vision-generic` 0.1.1）**：通过应用中心在 RV1126B NPU 上直接运行 INT8 明火烟雾模型（`fire_smoke_yolo11n.rv1126b.int8.rknn`）与 `temporal_debounce` 防抖，按相同的 `fire_smoke.alert/1` MQTT 契约上报，无需外接计算主机（端到端实机验证待补充）。
  - **reCamera 2002（`vision-edge`）**：直接在摄像头端运行 INT8 明火烟雾模型与 `temporal_debounce` 防抖，按相同的 `fire_smoke.alert/1` MQTT 契约上报，无需外接计算主机（已在 `solution.yaml` 标注 `verified: [hardware]`）。

## 使用边界

- 请保持摄像头机位稳定；极端逆光或强车灯直射场景可适当调高 `conf_threshold` 或 `min_hits`。

## 许可说明

- 训练数据源自 `Stevebirth/fire-ulm-dfire`（原 `gaia-solutions-on-demand/DFireDataset`，`CC0-1.0`，含第三方原始图片版权免责声明）。
