## 这个方案能帮你做什么

将 **reCamera 2002**、**reCamera Pro** 或搭配 **reComputer J40 / J30 / RK3588 / RK3576** 边缘主机的现有 IP 摄像头对准产线包装标签、设备铭牌或非联网数显仪表屏幕，即可在边缘侧实时提取中英文文字。方案运行两阶段 PaddleOCR 流水线（reCamera 2002 使用 PP-OCRv3，RK3588 / RK3576 使用 PP-OCRv4-mobile，Jetson Orin 使用 PP-OCRv5-server），先定位文本区域再识别字符，通过 MQTT 直接输出通过契约校验的结构化 JSON，视频流无需上传云端。

## 核心价值

| 价值 | 说明 |
|------|------|
| 纯本地两阶段 OCR | 文本检测与字符识别全部在所选摄像头 TPU/NPU 或配套边缘 AI 主机 NPU/GPU 本地完成，无云端 OCR 调用费用，原始视频不出局域网 |
| 中英文与多语种模型可选 | reCamera 2002 与 Rockchip 边缘主机支持中文与数字字母混合模型（`ppocr_keys_v1.txt`）及纯英文专用模型（`en_dict.txt`）按需部署；Jetson Orin 采用多语种统一 PP-OCRv5-server 模型与词表（`ppocrv5_dict.txt`） |
| 内置图像增强选项 | reCamera 2002 与边缘 AI 主机表单均提供 `adaptive`（自适应）、`clahe`（对比度增强）与 `gray`（灰度降噪）预处理，改善反光标签与低对比度液晶屏的识读效果 |
| 直连 MES、SCADA 与 Home Assistant | 通过标准 MQTT 发布结构化识别结果，可直接接入工厂 MES、Node-RED 规则引擎或 Home Assistant 看板 |

## 适用场景

| 场景 | 怎么用 |
|------|--------|
| 产线标签与批次号核对 | 自动识读纸箱、料盒上的生产日期、批次号与物流标签，替代人工扫码或目检抄录 |
| 非联网老旧仪表数字化 | 面向无 Modbus/RS-485 接口的压力表、温控仪、电能表，以非侵入视觉方式采集数显读数 |
| 资产铭牌与库位标识录入 | 将设备编号、货架标签与工位铭牌实时转为 MQTT 数据流写入本地业务系统 |

## 使用须知

### 硬件与机位

- **支持硬件：** reCamera 2002（原生 C++ `ppocr-reader` 0.6.1，PP-OCRv3）、reCamera Pro（应用中心 `ppocr-reader` 应用），或「IP 摄像头 + 边缘 AI 主机」（`reComputer J40 / J30` PP-OCRv5-server TensorRT FP16、`reComputer RK3588 / RK3576` PP-OCRv4-mobile RKNN FP16）。
- **构图与照明：** 固定机位正对文本平面，确保文字在画面中清晰可辨，尽量避免覆膜标签或液晶屏表面的强镜面反光。
- **图像增强：** 建议先从 `none` 起步；遇到褪色热敏标签或低对比度屏幕时切换为 `clahe`，存在色彩干扰时尝试 `gray`。（reCamera Pro 使用应用中心 `ppocr-reader` 应用自带的预处理流程。）

### 网络与系统对接

- 桌面调试可通过 USB（`192.168.42.1`）直连，现场部署接入与 MQTT 服务器同一局域网的以太网或 Wi-Fi。
- reCamera 2002 部署表单仅提供 `mqtt_host` 与 `mqtt_port`（不含 MQTT 用户名/密码字段），且不会修改摄像头本机 `/etc/mosquitto/mosquitto.conf`。使用 `mqtt_host=localhost` 可发布至本机 broker，或将其指向隔离 VLAN 内的外部局域网 broker（如需上游鉴权可经桥接转发）。
- reCamera Pro 留空 `mqtt_host` 时仅在设备本地页面预览；填写外部 MQTT 服务器地址（可选填 `mqtt_username` / `mqtt_password`）后自动启用事件转发。
- **现场验证说明：** 光照条件、字体样式与拍摄倾角会直接影响 OCR 准确率。接入自动化判定或 MES 写入前，请在真实安装距离下使用现场实拍标签/仪表样本做一轮准确率验证。

## 源码

边缘 AI 盒子：[edge-ocr-runtime](https://github.com/Seeed-Solution/edge-ocr-runtime) · reCamera Pro：[ppocr-reader](https://github.com/Seeed-Studio/recamera-pro-ext-api/tree/main/apps/ppocr-reader) · reCamera 2002：[ppocr-reader](https://github.com/suharvest/sscma-example-sg200x/tree/main/solutions/ppocr-reader)
