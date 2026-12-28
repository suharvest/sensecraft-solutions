## 这个方案能帮你做什么

在 **reCamera Pro**、**reCamera 2002** 或搭配 **reComputer J40 / J30 / RK3588 / RK3576** 边缘主机的现有 IP 摄像头上实时监测驾驶员或夜间值班人员的警觉状态。多阶段视觉流水线先检测人脸（Pro 与边缘主机采用 `YuNet-640`，reCamera 2002 采用 `yolov8n_face`），提取 468 点 FaceMesh 关键点，并在边缘 AI 主机上进一步运行 `6DRepNet` 头部姿态估计，实时计算眼宽比（EAR）、闭眼时长占比（PERCLOS）、嘴宽比（MAR）哈欠频率以及低头点头/分神状态，通过 MQTT 本地输出疲劳预警，无需上传云端视频。

## 核心价值

| 价值 | 说明 |
|------|------|
| 纯本地推理，无云端上传 | 人脸、关键点与头部姿态计算均在本地边缘设备完成，无需调用云端接口；局域网内授权终端仍可通过调试页面或 RTSP 查看画面用于机位校准与验证 |
| EAR / MAR 灵敏度可调 | AI 摄像头与边缘 AI 主机部署表单均直接提供闭眼阈值（低/默认/高：`0.18 / 0.21 / 0.25`）与哈欠阈值（低/默认/高：`0.75 / 0.65 / 0.55`）三档调节 |
| AI 摄像头与边缘主机双形态可选 | 既可在 reCamera Pro / reCamera 2002 单机运行，也可由 reComputer J40 / J30（TensorRT FP16）或 RK3588 / RK3576（RKNN FP16）接入现有 RTSP 摄像头并叠加 6DRepNet 头部姿态检测 |
| 开放 MQTT 告警联动 | 通过标准 1883 端口输出 MQTT 事件，可接入声光蜂鸣器、车载终端、调度平台或 Home Assistant 自动化 |

## 适用场景

| 场景 | 怎么用 |
|------|--------|
| 厂区车辆与工程机械驾驶舱（DMS） | 为叉车、矿卡、园区接驳车提供离线疲劳驾驶辅助提醒 |
| 夜间监控室与配电房值守防瞌睡 | 单人值班打瞌睡时通过 MQTT 触发本地声光提醒或值班台告警 |
| 人因工程与端侧视觉教学实验 | 实时采集 EAR / MAR / PERCLOS 与头部姿态指标用于本地看板展示与分析 |

## 使用须知

### 硬件与安装要求

- **支持设备：** reCamera Pro（应用中心 `facemesh-reader` 0.2.0，YuNet-640 + FaceMesh-468 FP16）、reCamera 2002（原生 C++ `facemesh-reader` 0.4.2），或「IP 摄像头 + 边缘 AI 主机」（`reComputer J40 / J30` TensorRT FP16、`reComputer RK3588 / RK3576` RKNN FP16，含 6DRepNet 头部姿态）。
- **reCamera 2002 的速度**（`facemesh-reader` 0.4.2）：画面里没有人或有一个人时，每秒约 10 次结果，已到设定的推理上限。如果在摄像头控制台打开了隐私打码，有一个人时约 4.5 次；不打开就是关着的。在一台系统版本 0.2.2 的相机上实测；有一个人的数据是把录像输入应用测得的，不是真人站在镜头前。
- **安装位置：** 固定在驾驶员或值守人员正前方约 0.5–1.5 米处，避免方向盘、显示器边框或手部长期遮挡眼口区域。
- **照明条件：** 标准可见光镜头需要基本的室内或座舱照明；佩戴深色墨镜或全黑无补光环境会显著降低关键点精度。

### 安全边界与联动说明

- **仅作辅助提醒，非车规或生命安全认证系统。** 请勿单独依赖本方案作为强制安全联锁或法规级 DMS 认证依据，上线前务必结合现场实测与人工值守机制。
- **局域网 MQTT、HTTP 与 RTSP 说明：** reCamera 2002 部署表单仅提供 `mqtt_host` 与 `mqtt_port`（不含用户名/密码字段），且不改动本机 `/etc/mosquitto/mosquitto.conf`；reCamera Pro 留空 `mqtt_host` 时仅本地预览，填写后可转发至外部认证 broker；边缘 AI 主机随包 Mosquitto（`127.0.0.1:1883`）与只读调试页（`127.0.0.1:8080`）默认均仅绑定本机回环（远程调试请走 SSH 端口转发，仅在隔离 VLAN 内可按需修改 `.env` 中的 `HTTP_BIND_HOST`），接入远端系统时在 `config/config.json` 指定外部认证 broker。
- **头部姿态模型条款（边缘 AI 主机）：** 6DRepNet 的代码采用 MIT 许可证。其权重用 300W-LP 训练，该数据集源自 300-W；[300-W 官网](https://ibug.doc.ic.ac.uk/resources/300-W/)声明数据仅供研究，不允许用于训练商用算法。模型默认启用。如需关闭，在 `config/config.json` 中把 `model.headpose_path` 设为 `""`，再重启 `drowsiness` 容器；关闭后点头和分心告警不可用。重新部署会恢复启用。出处见 [NOTICE](https://github.com/Seeed-Solution/edge-face-runtime/blob/main/NOTICE)。

## 源码

边缘 AI 盒子：[edge-face-runtime](https://github.com/Seeed-Solution/edge-face-runtime) · reCamera Pro：[facemesh-reader](https://github.com/Seeed-Studio/recamera-pro-ext-api/tree/main/apps/facemesh-reader) · reCamera 2002：[facemesh-reader](https://github.com/suharvest/sscma-example-sg200x/tree/main/solutions/facemesh-reader)
