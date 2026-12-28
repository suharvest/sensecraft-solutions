---
description: 'reCamera Pro 动作计次与姿态提示：支持的动作、安装机位、部署步骤、计次核对结果、WebSocket 与 MQTT 数据格式'
title: 'reCamera Pro 动作计次与姿态提示'
sidebar_label: '动作计次与姿态提示'
keywords:
  - 动作计次
  - 姿态估计
  - MediaPipe Pose
  - 关节角度
  - 动作提示
  - solution-cli
  - reCamera Pro
  - RV1126B
image: https://files.seeedstudio.com/ReferenceDesign/landpage_asset/rehab_posture_analysis/cover-zh-49df730f.png
slug: /solutions/rehab-posture-analysis
sidebar_position: 3
last_update:
  date: 12/24/2026
  author: seeed-solutions-hub
createdAt: '2026-10-30'
updatedAt: '2026-12-24'
url: https://wiki.seeedstudio.com/cn/solutions/rehab-posture-analysis/
generated_from: sensecraft-solutions@rehab_posture_analysis
---

:::caution[使用须知]
reCamera Pro 应用尚未发布，暂时无法安装。

次数、角度和动作提示仅供锻炼参考，不用于医疗。一次跟踪一个人，约 4 米以内，头和全身都在画面里。
:::

## 这套方案是干什么的

reCamera Pro 在本地运行 MediaPipe Pose，跟踪一个人的 33 个关键点，测量关节角度并计次。结果叠加在相机的实时画面上，也可以通过 WebSocket 和 MQTT 输出。姿态分析不需要云端。

| 动作 | 计次条件 | 动作提示 |
|---|---|---|
| 肩外展 | 手臂抬到 140°（可调）再放下 | 耸肩、躯干侧倾 |
| 屈肘弯举 | 肘弯到 75° 以下再伸到 140° 以上 | 肘外展、躯干后仰 |
| 坐姿伸膝 | 膝伸展后再放到 110° 以下 | 伸膝不到 150°、躯干后靠 |
| 深蹲与坐立 | 膝弯到 100° 再伸到 155° 以上 | 只计次数 |

- 应用源码：[github.com/Seeed-Studio/recamera-pro-ext-api](https://github.com/Seeed-Studio/recamera-pro-ext-api)
- 选型与部署：[可部署方案页](https://www.seeedstudio.com.cn/solutions/reference-designs/rehab_posture_analysis/deploy)

<div align="center">
  <img class='img-responsive' width={680} src="https://files.seeedstudio.com/ReferenceDesign/landpage_asset/rehab_posture_analysis/features-rom-1c741f39.gif" alt="实时画面上的骨架、关节角度和次数"/>
</div>

---

## 需要哪些硬件

| | 设备 | 配置 |
|---|---|---|
| <img src="https://media-cdn.seeedstudio.com/media/catalog/product/cache/961a49e1875f8c1f40e5990d74e68365/g/a/gallery_img_1_1.png" alt="reCamera Pro" width="110" /> | [reCamera Pro (2GB)](https://www.seeedstudio.com/reCamera-Pro-2GB.html) | 瑞芯微 RV1126B · 3 TOPS NPU<br/>2GB LPDDR4 |

---

## 现场怎么部署

### 一、机位

- **高度**：1.2–1.5 米，基本水平，不要从天花板俯拍；
- **距离**：站姿 2.0–3.5 米，坐姿 1.5–2.5 米；
- **画面**：头和全身都要入镜，避免正对强逆光；
- **深蹲**：从侧面或斜侧面拍。正面拍时膝盖在画面里几乎不弯，不会计次；
- **多人**：应用先跟踪画面里最大的人。这个人短暂被挡时次数保留，离开后下一个人从 0 开始。

### 二、安装应用

<div class="get_one_now_container" style="text-align: center; margin: 24px 0;">
    <a class="get_one_now_item" href="https://www.seeedstudio.com.cn/solutions/reference-designs/rehab_posture_analysis/deploy" target="_blank" style="display: inline-flex; align-items: center; justify-content: center; background: #8fc31f; color: #ffffff !important; padding: 12px 28px; border-radius: 6px; font-weight: bold; text-decoration: none; font-size: 15px; box-shadow: 0 4px 12px rgba(143,195,31,0.35); line-height: 1.4;">
        <span style="color: #ffffff !important;">查看现场选型与部署指南 🖱️</span>
    </a>
</div><br />

```bash
npm install -g @seeed-studio/solution-cli
solution-cli doctor
solution-cli device scan
solution-cli hub get rehab_posture_analysis --locale zh
```

按[部署指南](https://www.seeedstudio.com.cn/solutions/reference-designs/rehab_posture_analysis/deploy)选择动作并安装，然后打开 `https://<camera_ip>/#/apps/rehab-posture-analysis` 查看实时画面。

---

## 计次核对

把录好的真人视频输入应用，与人工计数比较。

| 视频 | 人工计数 | 应用计数 |
|---|---|---|
| 交替哑铃弯举 | 19 | 19 |
| 杠铃弯举，背景有其他人 | 4 | 4 |
| 深蹲，斜侧面，第 1 段 | 4 | 4 |
| 深蹲，斜侧面，第 2 段 | 2 | 2 |
| 深蹲，侧面 | 6 | 6 |
| 深蹲，背面 | 2 | 2 |

- 测试方式为主机视频回放；第 1 段弯举和前三段深蹲另用 RV1126B 仿真器核对，次数相同。reCamera Pro 真机的帧率和耗时在实测后补充。
- 计次需要约 8 帧/秒。低于这个帧率时，把应用设置里的“判定生效防抖帧数”改为 2。
- 两肩倾斜小于约 25° 的轻微耸肩通常不会提示。

## 模型

MediaPipe Pose Landmarker（Full），Google 官方权重，Apache-2.0，未重新训练，转换为 RKNN FP16。见[模型卡](https://storage.googleapis.com/mediapipe-assets/Model%20Card%20BlazePose%20GHUM%203D.pdf)。

---

## 数据接口

应用每帧输出骨架图元和一条 `rehab` 事件：

```json
{
  "kind": "rehab",
  "exercise": "bicep_curl",
  "reps": 11,
  "phase": "peak",
  "status": "COMPENSATION DETECTED",
  "valid": true,
  "rom_deg": 43.0,
  "peak_rom_deg": 71.0,
  "score": 85.0,
  "compensations": ["elbow_flare"],
  "edge": false
}
```

- `phase`、`status` 为当前阶段和状态；深蹲的 `status` 为 `COUNTING`，`score` 为 `null`，`compensations` 为空。
- `edge` 在次数或动作提示变化的那一帧为 `true`。

### MQTT

MQTT 默认关闭。在应用的输出设置里启用，并填写自己的 MQTT 服务器地址。

- **主题**：`recamera/rehab-posture-analysis/state`，其中 `recamera` 是可以修改的基础主题；
- **内容**：默认的 raw 格式发送完整 JSON，`rehab` 事件在 `events` 数组里；选择自定义映射时，只发送动作、次数、阶段、状态、角度、得分和提示这几项。
