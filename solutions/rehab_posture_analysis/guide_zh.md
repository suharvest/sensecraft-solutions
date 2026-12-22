## 套餐：边缘 AI 摄像头 {#ai_camera}

在 **reCamera Pro**（RV1126B RKNN INT8 NPU，支持 Result Hub v2 交互式 HUD 看板）上直接部署实时 33 关键点康复姿态分析。

- **硬件要求：** reCamera Pro（RV1126B）已通电并通过 USB 或网线接入本地网络。
- **推理模型：** 硬件加速的 33 关键点 YOLO11n-Pose INT8 模型（`.rknn`）。
- **隐私保护：** 运动学分析全部在摄像头本地完成，无需上传云端视频。
- **使用说明：** 仅作康复训练辅助工具，非临床医疗诊断设备。

## 步骤 1：部署康复姿态分析应用 {#deploy_rehab type=recamera_pro_app required=true config=devices/recamera_pro.yaml}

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

---

## 步骤 2：查看康复分析看板 {#verify_rehab type=web_dashboard required=true config=devices/verify_recamera_pro.yaml}

打开交互式 Result Hub v2 数据看板（`https://<camera-ip>/#/apps/rehab-posture-analysis`），实时查看骨架跟踪、关节活动度（ROM）与代偿动作告警。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 页面无法打开 | 访问 `https://<camera-ip>/#/apps/rehab-posture-analysis`，并确认步骤 1 已完成。接受自签名证书警告。 |
| 33 个关键点未全部跟踪 | 站立或就坐在距相机 2.0–3.5 m 处，使全身处于画面内。 |
| 没有出现代偿提示 | 确认步骤 1 中选择的动作与实际做的动作一致。 |

### 部署完成

- 在浏览器中打开 `https://<camera-ip>/#/apps/rehab-posture-analysis`。
- **患者就位验证：** 站在或坐在摄像头前方 2.0–3.5 米处，确认全身 33 处解剖骨架标志均被准确捕捉。
- **动作与计数验证：** 完成所选康复动作，观察次数计数（Reps）、关节角度仪表（ROM）以及动作质量实时评分（满分 100.0）。
- **代偿纠错验证：** 尝试做出轻微代偿动作（如深蹲时膝盖内扣或抬臂时耸肩），确认对应关节变红高亮并显示纠错提示。
