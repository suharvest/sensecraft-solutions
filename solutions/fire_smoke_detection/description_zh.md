## 这个方案做什么

接入局域网 RTSP 监控摄像头（或本地 MP4 测试流），在边缘主机上通过静态 640×640 YOLO11n 模型实时检测 `smoke`（烟雾）与 `fire`（明火），经滑窗防抖后以 1 Hz 频率通过 MQTT 发布 `fire_smoke.alert/1` 载荷，并提供 SenseCraft 风格 Web 监控面板。

## 你会得到什么

- **跨加速器一致输出**：RK3576、RK3588 与 Jetson Orin NX 共用同一套 `fire_smoke_core` 防抖与载荷逻辑。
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

## 输出接口

| 接口 | 地址 / Topic | 契约 |
|---|---|---|
| MQTT | `vision/fire-smoke/<device_id>/<stream_id>` | `fire_smoke.alert/1`（1 Hz 批量） |
| Web UI | `http://<host>:8082/` | SenseCraft Web 监控面板（中/英） |

## 套餐选型说明

- **RK3576 / RK3588**：适合瑞芯微 NPU 边缘盒子（从宿主挂载 `librknnrt.so`）。
- **Jetson Orin NX**：适合 NVIDIA Jetson 主机，直接在设备端构建 TensorRT FP16 引擎运行。

## 使用边界

- 请保持摄像头机位稳定；极端逆光或强车灯直射场景可适当调高 `conf_threshold` 或 `min_hits`。

## 许可说明

- 训练数据源自 `Stevebirth/fire-ulm-dfire`（原 `gaia-solutions-on-demand/DFireDataset`，`CC0-1.0`，含第三方原始图片版权免责声明）。
