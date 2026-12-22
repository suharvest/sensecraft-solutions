## 套餐：边缘 AI 摄像头 {#ai_camera}

在 **reCamera Pro**（RV1126B RKNN INT8 NPU，支持 Result Hub v2 交互式 HUD 看板）或 **reCamera 2002**（SG2002 CVI TPU INT8，轻量 Web 推流与 OSD）上直接部署实时 33 关键点康复姿态分析。

- **隐私保护：** 运动学分析全部在摄像头本地完成，无需上传云端视频。
- **使用说明：** 仅作康复训练辅助工具，非临床医疗诊断设备。

## 步骤 1：部署康复姿态分析应用 {#deploy_rehab type=recamera_pro_app required=true config=devices/recamera_pro.yaml}

在下方选择对应摄像头硬件模式，安装并激活康复姿态分析流水线。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 显示的部署表单与硬件不符 | 在下方选择与实际硬件对应的模式（**reCamera Pro** 走应用中心 HTTPS，**reCamera 2002** 走 SSH）。 |
| 无法访问相机 IP | 确认相机已上电并与电脑在同一局域网（USB 直连默认 IP 为 `192.168.42.1`）。 |

### 模式：reCamera Pro {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/recamera_pro.yaml default=true}

通过 reCamera Pro 原生应用中心（App Center）安装并激活康复动作分析应用（`rehab-posture-analysis-v0.1.0-core.tar.gz`）。

### 前置条件

1. 使用网线将 reCamera Pro 连接到路由器，或通过 USB-C 数据线直连工作站。
2. 确保设备 IP 可访问（默认 HTTPS 443 端口，自签证书在本地地址直接信任即可）。
3. 输入 Web 控制台登录凭据（默认用户 `admin`）并选择初始评测的康复项目（深蹲/坐立、肩外展抬升、屈肘肌力或坐姿伸膝）。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 登录被拒绝或连接被拒 | 本步骤使用 HTTPS 443 端口的 Web 控制台，账号为 `admin`。请核对设备 IP 与 Web 控制台密码。 |
| 运行的康复动作不对 | 动作（深蹲、肩外展、肱二头肌弯举、坐姿伸膝）在本步骤中选择；选好目标动作后重新运行本步骤。 |
| 浏览器提示证书警告 | 相机在 443 端口使用自签名证书，继续访问即可。 |

### 模式：reCamera 2002 {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/recamera_2002.yaml}

通过 SSH 下发 33 点 INT8 `.cvimodel` 模型并在 reCamera 2002 上启动原生 C++ 康复姿态分析后台服务（`rehab-posture-analysis`）。

### 前置条件

1. 通过 USB（默认 IP `192.168.42.1`）或局域网 Wi-Fi/以太网连接 reCamera 2002。
2. 默认 SSH 凭据：用户名 `recamera`，密码尝试表单预填的 `recamera.1` 或 `recamera`。
3. 摄像头互斥保护：系统会自动接管并让出正在占用摄像头的后台视频流。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| SSH 连接失败 | USB 连接使用 `192.168.42.1`；Wi-Fi 或有线网络使用路由器上显示的 IP。SSH 用户名为 `recamera`。 |
| 密码被拒绝 | 尝试表单预填的 `recamera.1` 或 `recamera`。 |
| 部署后没有画面或指标 | 同一时间只运行一个摄像头管线。重启相机后重新运行本步骤。 |

---

## 步骤 2：查看康复分析看板 {#verify_rehab type=web_dashboard required=true config=devices/verify_recamera_pro.yaml}

选择与步骤 1 对应的摄像头模式，打开实时看板并验证 33 关键点跟踪、关节活动度（ROM）与动作计数。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 打开的看板协议或地址不对 | 选择与步骤 1 相同的摄像头模式（**reCamera Pro** 使用 HTTPS，**reCamera 2002** 使用 HTTP）。 |
| 没有画面或缺少关键点 | 确认步骤 1 已部署完成，并站在距相机 2.0–3.5 米处使全身入镜。 |

### 模式：reCamera Pro {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/verify_recamera_pro.yaml default=true}

打开交互式 Result Hub v2 数据看板（`https://<camera-ip>/#/apps/rehab-posture-analysis`），实时查看骨架跟踪、关节活动度（ROM）与代偿动作告警。

**验证要点：**
- 在浏览器中打开 `https://<camera-ip>/#/apps/rehab-posture-analysis`。
- **患者就位验证：** 站在或坐在摄像头前方 2.0–3.5 米处，确认全身 33 处解剖骨架标志均被准确捕捉。
- **动作与计数验证：** 完成所选康复动作，观察次数计数（Reps）、关节角度仪表（ROM）以及动作质量实时评分（满分 100.0）。
- **代偿纠错验证：** 尝试做出轻微代偿动作（如深蹲时膝盖内扣或抬臂时耸肩），确认对应关节变红高亮并显示纠错提示。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 页面无法打开 | 访问 `https://<camera-ip>/#/apps/rehab-posture-analysis`，并确认步骤 1 已完成。接受自签名证书警告。 |
| 33 个关键点未全部跟踪 | 站立或就坐在距相机 2.0–3.5 m 处，使全身处于画面内。 |
| 没有出现代偿提示 | 确认步骤 1 中选择的动作与实际做的动作一致。 |

### 模式：reCamera 2002 {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/verify_recamera_2002.yaml}

打开 reCamera 2002 控制台（`http://<camera-ip>/`），验证摄像头画面推流与康复运动学叠加层。

**验证要点：**
- 打开浏览器访问 `http://<camera-ip>/`。
- 确认视频画面正常流出，并实时叠加 33 骨骼关键点与次数/ROM 指标。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 页面无法打开 | 访问 `http://<camera-ip>/`（HTTP，不是 HTTPS），并确认步骤 1 已完成。 |
| 骨骼点或重复次数指标缺失 | 保持全身在画面内且光线充足。 |
