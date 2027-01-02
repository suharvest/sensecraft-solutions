> **随附模型仅供验证。** 可用来验证相机、PLC 和 MQTT 链路。模型用 NEU-DET（东北大学表面缺陷数据库）训练，该数据集未查到正式许可，署名见 gallery/ATTRIBUTION.md。商用前需换成用自有产线图像训练的模型；需要定制训练可联系我们。

## 这个方案做什么

固定相机对着钢带或工件，设备逐帧识别六类表面缺陷（crazing、inclusion、patches、pitted_surface、rolled-in_scale、scratches），把 OK/NG 判定通过 Modbus TCP 线圈交给产线（边缘 AI 主机套餐同步输出 MQTT，reCamera Pro 套餐支持可选外部 MQTT）。推理全程在设备本地完成，不上传云端；边缘 AI 主机可选的 HTTP 预览与抓图接口仅运行在厂区局域网内。

## 你会得到什么

- **PLC 直接可用的判定**：线圈 0 为 NG、线圈 1 为 OK，寄存器里带缺陷类别、数量和位置。
- **每帧一条 MQTT 结果**：判定、理由和全部检测框（边缘 AI 主机随包提供本地调试 broker；reCamera Pro 可选外接 broker）。
- **本地调试页（边缘 AI 主机套餐）**：带框实时画面、耗时与计数、最近判定。
- **一台主机多路相机（边缘 AI 主机套餐）**：Jetson Orin 在 10 FPS 下稳定 8 路。
- **可选异常检测（边缘 AI 主机套餐）**：只用无缺陷图训练，标出未学过的缺陷区域。

## 适合接到哪里

- 带钢与卷板表面检测，判定接到剔除或打标工位。
- PLC 驱动的老产线改造，只需对接 Modbus。
- 正式部署前录制产线数据，用于重新标注和定阈值。

## 实测效果

| 指标 | 效果 |
|---|---|
| 拍到画面到判定落在线圈 | **P50 9.298 ms / P99 9.549 ms**（reComputer J40 系列）；**P50 10.56 ms**（reComputer J30 系列） |
| 缺陷检出精度 mAP50 | **0.7577** |
| 阈值 0.35 下精确率 / 召回 | **0.7652 / 0.6969** |
| 分类别 mAP50 | scratches **0.9685**、pitted surface **0.9301**、crazing **0.3603** |
| 10 FPS 下单台主机路数 | **8 路** |
| reComputer R2000（Hailo-8） | **P50 11.61 ms / P99 16.63 ms**，mAP50 **0.7091** |
| reComputer R2000（Hailo-8）吞吐 | 硬件推理 **106.75 FPS**，全链路 **46.14 FPS** |

测试条件：NEU6 验证集 290 张，由验证图拼成的 640×640 / 10 FPS 视频输入。

## 检测器选型

| 模型 | 整帧漏检（290 帧） | CPU 时延 | Hailo-8 |
|---|---|---|---|
| YOLOX-Tiny（默认） | **7 帧** | 基准 | 支持 |
| D-FINE-S / RT-DETRv2-S | **0–1 帧** | 约 2–3 倍 | 不支持 |

在 「config/config.json」 的 「model.track」 里切换。

## 无监督异常检测（可选）

EfficientAD-S 只用无缺陷参考图训练，标出与参考图不像的区域，结果作为独立的 「anomaly_score」 字段，不改变 OK/NG 判定。适合看区域热力图，不适合作为整帧开关；启用前需用现场相机采集 OK 样本并重新标定 「anomaly.threshold」。

> ⚠️ **接 PLC 前请先加断流保护。** 视频断流超过 5 秒时，0.2.3 版的两个线圈都会变为 0；更早的版本可能一直显示合格，请先升级。读取失败、心跳停止或两个线圈都是 0，都要停机或转人工。镜头被挡时，只要画面上叠加了时间或文字，仍会判为合格，请在摄像头上关掉叠加。reCamera Pro 版还没有这项修复，仍要按指南用 MQTT 判断有没有新结果。具体做法和断网测试步骤见部署指南。

## 输出接口

| 接口 | 内容 |
|---|---|
| Modbus TCP 502，线圈 0-1 | NG / OK 判定（两类套餐均支持） |
| Modbus TCP 502，HR 0-7 | 缺陷类别、数量、主缺陷位置、心跳（两类套餐均支持） |
| MQTT 「<设备名>/inspection/<流编号>/results」（边缘 AI 主机）/ 「inspection/<设备名>/results」（reCamera Pro，配置外部 broker 时可选） | 每帧判定、理由与检测框 |
| HTTP 8080 「/preview.mjpg」、「/healthz」、「/events」、「/snapshot.jpg」（仅边缘 AI 主机套餐） | 实时画面、健康计数、最近判定 |

## 部署方式对比

| | IP 摄像头 + reComputer J30 / J40 | IP 摄像头 + reComputer R2000（Hailo-8） | IP 摄像头 + reComputer RK3588 / RK3576（RKNN） | reCamera Pro（RV1126B） |
|---|---|---|---|---|
| 端到端线圈时延 P50 | **9.298 ms**（J40）/ **10.56 ms**（J30） | **11.61 ms** | 按目标板卡现场实测 | 按目标相机现场实测 |
| NPU / 检测器推理 | TensorRT FP16 | Hailo-8 **106.75 FPS** | RKNN INT8 中位数 **23.77 ms**（RK3588）/ **29.49 ms**（RK3576） | RV1126B RKNN INT8 |
| mAP50 | **0.7577** | **0.7091** | —（同款 NEU-DET YOLOX-Tiny 基础权重，以目标板实测为准） | —（同款 NEU-DET YOLOX-Tiny 基础权重，以目标相机实测为准） |
| 可选 DETR 检测器 | 支持 | 不支持 | 不支持 | 不支持 |
| 可选异常检测 / HTTP 8080 / 多路 | 支持 | 支持 | 支持 | 不支持（内置单路，Modbus 502 + 可选 MQTT） |
| 部署前提 | 设备上构建 TensorRT engine | 需通过三项 Hailo 版本检查 | `rknpu2` 2.3.x 与 `rknn_toolkit_lite2`（自动拉取 CDN 模型与共享镜像） | 已安装签名 `inspection-surface` 应用包与 CDN RV1126B 模型 |

## 使用须知

- 阈值需按业务定：从 0.35 提到 0.6，精确率 0.765→0.865，整帧漏检从 7 帧增到 39 帧。
- 验证集每张图都有缺陷，误报率需用自己的产线图像测。
- 在「边缘 AI 主机」套餐下，部署步骤只配置一路相机，其余路加到设备 `config/config.json` 的 `sources` 列表后重启容器。
- 接多路时，线圈表示整个工位：任一路不合格就是不合格，所有路都合格才是合格。逐路结果从 MQTT 取。
- 实测输入是合成视频，定路数前用自己的视频源压测。
- 边缘 AI 主机随包 MQTT broker 为本地调试用（RK3588 / RK3576 仅绑定回环 `127.0.0.1`），生产环境请把 `mqtt.host` 改为带凭据的外部 broker；reCamera Pro 如需 MQTT 请配置外部带认证 broker。

## 许可说明

运行时代码与模型代码（YOLOX、D-FINE、RT-DETRv2、EfficientAD-S）为 Apache-2.0，不含 Ultralytics 代码或权重。该许可不覆盖随附权重和训练数据。Jetson、Hailo-8 与 Rockchip RK3588 / RK3576 目标部署时直接从 Seeed CDN 下载校验后的 ONNX / HEF / RKNN 模型（reCamera Pro 所需的 RV1126B RKNN 权重亦托管于 Seeed CDN，签名 `inspection-surface` 应用包在应用中心目录发布前通过本地上传安装）。检测模型训练自 Roboflow 转载的 NEU-DET（转载页标注 CC BY 4.0，原始发布未附正式许可声明），EfficientAD-S 训练自 DeepPCB。随附权重仅供验证；商用前需换成用自有产线图像训练的模型，需要定制训练可联系我们。
