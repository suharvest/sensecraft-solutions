# 部署指南：水产螯虾打斗与行为识别方案

在 Seeed reCamera 边缘相机上一键部署澳洲淡水龙虾实时打斗检测、公母性别鉴别与蜕壳残食风险预警。

---

## 套餐：边缘 AI 摄像头 {#ai_camera}

一体化端侧水产养殖监测——可选 **reCamera Pro**（RV1126B 3 TOPS NPU，完整 4 级漏斗流水线、8 帧时序拼接验证与公母性别多帧投票）或 **reCamera 2002**（SG2002 1 TOPS TPU，紧凑型 PoE 相机运行原生 C++ 目标检测与靠近打斗初筛报警）。

## 步骤 1：部署螯虾行为监测应用 {#deploy_crayfish type=recamera_pro_app required=true config=devices/recamera_pro.yaml}

在下方选择对应的摄像头模式，部署适配的端侧流水线至 **reCamera Pro**（应用中心）或 **reCamera 2002**（SSH 原生 C++ 部署）。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 显示的部署表单与硬件不符 | 在下方选择与实际硬件对应的模式（**reCamera Pro** 走 HTTPS 应用中心，**reCamera 2002** 走 SSH）。 |
| 无法访问相机 IP | 确认相机已上电并与电脑在同一局域网（USB 直连默认 IP 为 `192.168.42.1`）。 |

### 模式：reCamera Pro（高清） {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/recamera_pro.yaml default=true}

安装部署器会自动检查 reCamera Pro 上的 App Center，下发并安装官方签名包（`crayfish-fight-v0.1.2-core.tar.gz`），写入靠近判定系数并激活推理服务。

### 前置条件

1. 使用网线将 reCamera Pro 连接到路由器，或通过 USB-C 数据线直连工作站。
2. 确保设备 IP 可访问（默认 HTTPS 443 端口，自签证书在本地地址直接信任即可）。
3. 输入 Web 控制台登录凭据（默认用户 `admin`）并选择所需的靠近判定系数。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 登录被拒绝或连接被拒 | 本步骤使用 HTTPS 443 端口的 Web 控制台，账号为 `admin`。请核对设备 IP 与 Web 控制台密码。 |
| 步骤结束后应用未激活 | 部署器最多等待 90 秒完成激活。请确认电脑能下载应用包（`crayfish-fight-v0.1.2-core.tar.gz`），然后重新运行本步骤。 |
| 浏览器提示证书警告 | 相机在 443 端口使用自签名证书，继续访问即可。 |

### 模式：reCamera 2002（标准） {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/recamera_2002.yaml}

通过 SSH 在 reCamera 2002 上安装原生 TPU 硬件加速模型 `crayfish_det_cv181x_bf16.cvimodel`，并启动 C++ 推理报警守护进程（`crayfish-behavior`）。

### 前置条件

1. 通过 USB（默认 IP `192.168.42.1`）或局域网以太网/PoE 连接 reCamera 2002。
2. 默认 SSH 凭据：用户名 `recamera`，密码尝试表单预填的 `recamera.1` 或 `recamera`（早期固件为 `recamera.2`）。
3. 摄像头互斥保护：系统会自动接管并让出正在占用摄像头的后台视频流。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| SSH 连接失败 | USB 连接使用 `192.168.42.1`；Wi-Fi 或有线网络使用路由器上显示的 IP。SSH 用户名为 `recamera`。 |
| 密码被拒绝 | 尝试表单预填的 `recamera.1` 或 `recamera`；早期固件使用 `recamera.2`。 |
| 部署后没有画面或检测结果 | 同一时间只运行一个摄像头管线。重启相机后重新运行本步骤。 |

---

## 步骤 2：验证推流 {#verify_stream type=video_stream required=true verify=true}

验证摄像头画面实时推流与螯虾行为识别状态。

### 部署完成

- **reCamera Pro：** 打开浏览器访问 `https://<camera-ip>/`，确认实时检测框、靠近交互触发与 4 级行为分类事件正常输出。
- **reCamera 2002：** 打开浏览器访问 `http://<camera-ip>/`，确认实时视频流正常播放，并叠加螯虾检测边框与靠近报警信息。
