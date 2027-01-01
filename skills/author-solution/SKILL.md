---
name: author-solution
description: 从原始资料创作一个符合 spec 的一键部署 IoT 方案。基于 Wiki/文档/Git 仓库复现方案，提炼最简路径，输出符合公开契约（spec/CONTRACT.md）的 solution.yaml / guide.md / description.md，并用离线工具 solutionctl 校验。适用于：从资料创建新方案、提炼最简部署路径、校验方案合规性。
argument-hint: "<资料来源URL或路径> [solution_id]"
allowed-tools: Read, Write, Edit, Glob, Grep, Bash, WebFetch, WebSearch
---

# Author Solution Skill

从原始资料（Wiki / 文档 / Git 仓库）创作一个符合 SenseCraft 方案契约的一键部署方案。

## 调用方式

```
/author-solution https://wiki.seeedstudio.com/xxx smart_factory
/author-solution ./raw_materials/ my_solution
/author-solution https://github.com/xxx/xxx       # 自动生成 solution_id
```

`$ARGUMENTS` 包含：资料来源（URL 或本地路径）+ 可选的 solution_id。**如果用户指定了某个 preset，只复现该 preset。**

所有 device YAML 字段、guide.md Step/Target/Mode 语法、`docker_deploy` 派生规则等**机器可读契约**以 **`spec/CONTRACT.md`** 为唯一权威来源（配套 `spec/*.json` schema）。本 skill 讲创作、校验与交付闭环，配套三份专题参考文档（改动或新建方案前必读）：
- [`references/preset-mode-target-guide.md`](references/preset-mode-target-guide.md) — `Preset` / `Target` / `Mode` 拆分决策矩阵、`app_collaboration` 渲染机制与多套餐防复制粘贴指南
- [`references/guide-readability-and-anti-leak.md`](references/guide-readability-and-anti-leak.md) — 部署指南可读性、新手前提、防内部工程/QA 信息泄漏与纯软件标题规范（对齐 CI Guide Lint）
- [`references/verification-and-demo-video.md`](references/verification-and-demo-video.md) — `app_collaboration` 浏览器视觉验收、实机验证门槛与 Mode 1 / Mode 2 双语演示视频规范

---

## 核心理念

- **目标用户**：解决方案商（无开发能力）
- **最小工作单元**：**preset**（而非整个 solution）
- **最简路径**：去掉所有非必要步骤，让用户用最少操作完成部署
- **预配置优先**：能提前配好的全部预配好，用户只需做「连接」和「点击」
- **部署 + 验证完整闭环**：部署完不算完，要让用户立刻看到效果

**每个 preset 必须至少有一个 verify 步骤**（让用户立刻看到结果）。`solutionctl validate` 强制检查 verify step 存在。solution 类用 `type=web_dashboard`；technical 类用交互式 verify（`image_predict` / `text_chat` / `voice_chat` / `http_debug` 等）。可用的 verify/step 类型见 `spec/CONTRACT.md`「Deployer capabilities」表。
- 极少数纯硬件/纯云方案没有本地 dashboard 可指 → 在该 preset 上标 `verify_exempt: true` 豁免（CI 会接受）。

### 选择 verify 验证方式 + 能力不够怎么拓展

**(a) 怎么选** —— 看部署出来的东西是什么，对号入座：

| verify 类型 | 当部署的是… |
|---|---|
| `web_dashboard` | 一个网页 UI / 看板（Grafana、Web 应用）—— 本质是「打开这个 URL」 |
| `image_predict` | 视觉模型 —— 传一张图、看预测结果 |
| `text_chat` | LLM / 聊天 —— 输入 prompt、看回复 |
| `image_text_chat` | 视觉语言模型（VLM）—— 图 + 文字 prompt |
| `image_text_to_image` | 文生图 / 图生图 —— 输入提示词（或图），看生成的图 |
| `voice_chat` | 语音助手 —— 说话、听 ASR/TTS |
| `video_stream` | RTSP / MJPEG / HLS 视频输出 —— 直接在 app 的预览窗口看画面 |
| `robot_inspect` | **机器人 / 机械臂** —— 实时观测面板，轮询机器人主容器的 `/observation` 端点显示关节/传感器状态 |
| `http_debug` | **其他任意 HTTP 接口** —— 发请求看响应的通用调试器（**通用兜底**） |
| 任意步加 `verify=true` | 把一个非标准步骤（如手动 demo）标成 verify 步 |

> 这张是常用速查；**权威完整清单**（含每个类型的配置字段）以 `spec/CONTRACT.md`「Deployer capabilities」表为准。

**(b) 没有合适类型怎么拓展**（按优先级，前 3 条都不改引擎就能做）：

1. **先用通用兜底**：服务暴露 HTTP API 但不是 chat/vision → 用 `http_debug`（任意请求/响应）；只是要打开个页面 → `web_dashboard`（任意 URL）。这俩能覆盖绝大多数「没有专门类型」的情况。
   - 如果结果本身是 RTSP / MJPEG / HLS 视频流，优先用 `video_stream`，不要写成“打开 ffplay/VLC 手动验证”。能在 app 里看到的结果就应在 app 里预览。
   - 如果一个视频方案同时暴露“最新结果 API”（例如二维码识别文本、检测 JSON），不要为了 curl 再单独加一个 `http_debug` 验证步骤；优先用 `video_stream` 的 overlay，在预览窗口里直接叠加结果。原理是：`video.*_url_template` 提供视频流，`data.http_url_template` 轮询最新 JSON（app 通过 `/api/commands/http-proxy` 代理，避免浏览器 CORS），`overlay.script_file` 是前端 canvas renderer，签名为 `(ctx, data, canvas, img)`，每次数据更新时把二维码文本、检测框或状态卡画到视频上。MQTT 输出则用 `mqtt.*` 触发同一个 renderer。只有当 API 返回本身是用户要看的主要结果、且没有可视化预览时，才用 `http_debug`。
2. **自定义校验 / 健康检查**：在 device YAML 的 `actions.before` / `actions.after` 写 `run:` 脚本（设备上跑任意 shell，可 `sudo: true`）—— 做部署前预检、部署后健康检查。参考 `solutions/gpt_oss_20b/devices/jetson_deploy.yaml` 的 "Validate Jetson runtime"。**这是不改引擎就能拓展的主力。** 字段名（`actions` / `before` / `after` / `run` / `sudo`）以 `spec/device.schema.json` 为准。
3. **标记任意步**：`{#id type=... verify=true}` 把任意步骤当成 verify 步。
4. **以上都不满足**（需要一个全新的交互式 verify 类型 / 新 UI 控件）：这是**引擎（闭源）侧能力**，本仓库加不了 —— 要么用插件原型化（见 `docs/plugin-development.md`），要么提一个[能力需求 issue](https://github.com/suharvest/sensecraft-solutions/issues/new?template=new-capability-request.md)说明你要的交互形态。

> **关于插件（原型化自定义 verify 类型）**：完整开发指南见 [`docs/plugin-development.md`](../../docs/plugin-development.md)。App 的**插件机制**（`spec/plugin.schema.json` 的 `contributes.deployers[]`）现在可以**给方案步骤注册新 `type=`**。用法约定：
> - **命名空间**：插件类型写成 `<plugin-id>/<type>`（如 `type=myplugin/robot_arm`），一眼看出来源、不和内置/其他插件撞名。
> - **声明依赖（最小 lockfile）**：在 `solution.yaml` 顶层加 `requires_plugins:`，列出 `- {id: <plugin-id>, version: <ver>}`，把这个方案依赖的插件钉死。
> - **verify 步要标 `verify=true`**：`validate` 离线、不知道插件类型的 category，所以插件做的 verify 步必须显式标 `{#id type=<plugin-id>/<type> verify=true}` 才算「该 preset 的 verify 步」。
> - **validate 对插件类型只 WARN 不 ERROR**：用了命名空间插件类型的方案能离线自检通过（给 WARNING 提示其来源 + 是否漏了 requires_plugins）；但**非命名空间的真未知类型（没有 `/`）仍然 ERROR**——那是拼写错误，不是插件。
> - **插件类型方案不进公开 catalog**：直到该类型被「收编」成官方内置类型之前，带插件类型的方案只在装了对应插件的本地/私有环境可部署，**不收进公开仓库**。

**校验现在查得更全**：`solutionctl validate --check-urls` 会查 schema、引用文件存在、i18n 完整、重复 id、device-ref、**死链（404/410）**、compose/flow 可解析、EN/ZH 结构一致。本地提交前自己跑一遍即可和 CI 一致。
> 说明：`--check-urls` 把 401/403/408/429 当「资源在、只是挡爬虫/限流」放过（如 `files.seeedstudio.com` 套了 Cloudflare，对脚本返回 403 但浏览器/App 正常显示）——这些图片**可放心用**，只有 404/410 这种真死链才报错。

**诚实标注验证等级（可选但推荐）**：在 preset 上加 `verified:` 列表对用户透明——
- `deploy-smoke`：声明它能在 CI 里起得来。**前提**：该 preset 有一个 `type: docker_deploy` 的 device YAML 在 `docker:` 块里标了 `ci_smoke: true`（仅限轻量 x86 栈；GPU/Jetson/烧固件的别标，CI 起不来）。validate 会强制这个一致性，标了 deploy-smoke 却没 ci_smoke gate 会报错。
  > **注意**：`ci_smoke` 是校验器直接从 raw YAML 读取的键，**不在** Pydantic `DockerConfig` schema 里——照写就行，别因为 schema 里没有它就以为是多余字段而删掉。
- `hardware`：你（或维护者）在真设备上跑过。
- 结果对不对（模型准不准等）永远不自动验证，靠人。

---

## 整体流程

```
资料 → 阅读分析 → 手动部署（第一轮）→ 整理配置文件 → 校验（solutionctl）→ 输出文档
                          ↑                                    |
                          └─────── 修复配置文件 ←──────────────┘
```

第一轮手动部署是为了理解方案、发现问题、积累经验。
之后用生成的配置文件走 `solutionctl validate`，验证配置文件符合契约。

---

## Phase 1: 资料收集与分析

**Step 1**：读取/抓取原始资料
- URL → WebFetch
- 本地路径 → 读取所有相关文件
- Git 仓库 → clone 并分析 README、docs、docker-compose 等

**Step 2**：提取关键信息，生成结构化摘要

```
## 方案概述
- 名称 / 解决什么问题 / 核心硬件（产品族 + 能力要求）/ 核心软件

## 部署步骤（原始）
1. ...

## 简化方案
- 合并/删除的步骤 / 预配置的内容 / 暴露的配置项

## 方案类型判定（solution / technical）
```

**核心硬件必须先对照离线产品族快照（强制）**：

```bash
# 按 family id、英文标题或中文标题搜索
jq --arg q 'J40' '
  ($q | ascii_downcase) as $needle
  | .families | to_entries[]
  | select(
      ([.key, .value.title.en // "", .value.title["zh-hans"] // ""]
       | join(" ") | ascii_downcase | contains($needle))
    )
  | {family_id: .key, title: .value.title}
' spec/product-family-manifest.json

# 查看选中产品族可以约束的 axes / values
jq --arg id 'recomputer_j40' \
  '.families[$id] | {title, axes}' spec/product-family-manifest.json
```

- 找到产品族：记录其 `family_id`，后续直接用作 `device_catalog` key、
  `device_ref` 和 default；需要 16 GB、特定模组等能力时，记录 manifest
  中的 axis/value，后续写入 `purchase.require`。
- **禁止**按页面产品名自造 key，也禁止记录或写入具体 SKU、具体产品名、
  产品图或购买链接。运行时 App 会从 Typesense `purchase_profile` 获取这些数据。
- 只有快照确实找不到该硬件时，才能使用 `generic_` / `external_` 前缀，并在
  结构化摘要中说明为什么没有可用的 `purchase_profile` family。
- 完整规则和更多查询示例见 `docs/product-family-contract.md`。

### 方案类型判定（必须做）

- **完整方案 (solution)**：打通多个技术模块形成业务闭环，有用户能直接使用的看板/管理界面（Grafana / Frigate / Node-RED Dashboard 等）
- **技术演示 (technical)**：单一 AI 能力或数据处理管道，主要价值在于输出数据/接口供其他系统集成

| 特征 | → solution | → technical |
|------|-----------|------------|
| 有面向用户的看板/仪表盘 | ✓ | |
| 端到端业务闭环 | ✓ | |
| 主要是单一 AI 能力 / 数据管道 | | ✓ |
| 主要价值在输出数据/接口 | | ✓ |
| 组合了多个独立功能模块 | ✓ | |

**注意**：有 Frigate 看板、Grafana 仪表盘的就是完整方案，不要因为「用了 AI 检测」就标 technical。

类型差异要点：
- technical 需声明输出接口（每个 interface 至少有 port/endpoint/topic/path/url 之一）
- 无论哪种类型，需要外部输入（摄像头/传感器）就声明输入要求
- 字段名以 `spec/solution.schema.json` 为准

**technical 文案边界（必须执行）**：
- 技术演示不是 API 文档。介绍页首屏先讲「这个能力能接到什么系统、补上什么能力」，再讲端口/协议。
- 正文必须把接口翻译成人能理解的产物，例如「本地听写服务」「可播放音频流」「识别结果 JSON」，不要只写 ASR/TTS/RTSP/RKNN。
- curl/代码示例不要放在介绍页前半段；放到 guide.md 的部署完成、接口详情或验证步骤里。
- 如果前端已经根据输出接口自动展示接口卡片，description 里不要重复堆完整 API 表，只保留通俗解释或简化表。

**Step 3**：向用户确认简化方案 + **修改边界**：
- 默认只改部署产物（docker-compose.yml、flow.json、device YAML），不改应用源码
- 用户可能允许改 docker-compose 中的环境变量、端口映射等

---

## Phase 2: 手动部署（第一轮）

亲手走通全流程，理解每一步实际发生了什么。

**Step 4**：准备目标设备的连接信息（IP / SSH 用户名密码 / 串口等）。

**Step 5**：逐步执行简化后的部署，直接在目标设备上操作：

```bash
# Docker
ssh user@device "cd /opt/myapp && docker compose up -d"
# 固件
esptool.py --chip esp32s3 write_flash 0x10000 firmware.bin
# reCamera
scp package.deb recamera@192.168.42.1:/tmp/ && ssh recamera@192.168.42.1 "opkg install /tmp/package.deb"
```

每一步记录：实际执行的命令和输出、遇到的问题、用户需要填的值（→ `user_inputs`）、可合并/自动化的步骤（→ `actions`）。

**Step 6**：验证最终结果，Web 界面截图录屏留证。

**Step 7**：记录部署笔记，作为下一步生成配置文件的输入。

### Phase 2.5: HuggingFace 资源下载规范

需要从 HuggingFace 拉模型/权重时，**不要在镜像里装 `huggingface_hub`**（库 + 依赖体积大，会让镜像膨胀几百 MB）。改用宿主机 curl 下载，模型 bind-mount 进容器：

- 下载脚本里不要硬编码 `huggingface.co`，用环境变量 `HF_ENDPOINT` / `HF_ENDPOINT_HOST` 控制 endpoint，受限网络下可切换镜像
- 验收：下载脚本的 curl/wget 命令里不出现硬编码 `huggingface.co`（注释里写没关系）
- 没有共享下载库：模型优先在容器内用 `HF_ENDPOINT` 环境变量下载（部署器会按地区注入镜像）；确需宿主机侧下载脚本时，把 `solutions/z_image_turbo/assets/scripts/hf_download.sh` 复制到本方案的 `assets/scripts/` 并随部署上传

### Phase 2.6: Docker 镜像与受限网络

引擎会在部署时探测目标设备的网络，判定为受限网络（CN）后**自动把 compose 里的公共镜像改写成国内镜像源**（`mysql:latest` → `docker.m.daocloud.io/library/mysql:latest`）。作者不用自己配镜像源，但要满足两个前提，否则重写会被静默跳过。

**1. compose 文件名必须能被引擎识别**

引擎只对它认得的文件名做重写，判定规则见 `docker_remote_deployer._looks_like_compose_file`：

| 写法 | 是否识别 |
|---|---|
| `docker-compose.yml` / `compose.yaml` | ✓ |
| `docker-compose.face-jetson.yml`（点号限定） | ✓ |
| `docker-compose-jetson-voice.yml`（连字符限定） | ✓ |
| `voice-stack.yml`、`my-compose.yaml` | ✗ |

不被识别的文件原样上传，公共镜像直连 Docker Hub，在国内部署超时失败，**而日志只报 `Pull failed`，完全指不回文件名**。2026-08-27 客户 Jetson 上踩过（smart_warehouse 步骤 6，`mysql:latest` / `redis:8.0` 拉不下来）。

CI 的 `scripts/check_compose_naming.py` 会拦住不合规的命名。

**2. 私有 registry 的镜像不会被改写**

第一段含 `.` 或 `:` 的镜像（如 `sensecraft-missionpack.seeed.cn/solution/xxx`）被视为已固定到特定 registry，引擎跳过不动。这是对的——自建 registry 本来就该直连。所以**自建镜像要确保国内可达**，别指望镜像源兜底。

**3. action 脚本里自己拉的镜像用 `${DOCKER_REGISTRY_PREFIX}`**

`before` / `after` 动作里如果有 `docker run`/`docker pull`，compose 重写管不到，要显式加前缀变量：

```bash
docker run --rm ${DOCKER_REGISTRY_PREFIX}library/alpine sh -c '...'
```

该变量由引擎按探测结果注入，非受限网络下为空串，不影响。官方镜像必须写全 `library/<name>`：Docker 只在直连 Docker Hub 时自动补 `library/`，加了镜像源前缀后 `docker.m.daocloud.io/alpine` 与 `docker.m.daocloud.io/library/alpine` 是两个路径，前者实测间歇性 401/502。空前缀时 `library/alpine` 等同 `alpine`。`solutionctl validate` 会拦截 `${DOCKER_REGISTRY_PREFIX}<不带 / 的名字>`。

### Phase 2.7: Home Assistant 与 MQTT 联动标准范式 (Canonical HA Stack)

当方案依赖 reCamera MQTT 自动发现（MQTT Discovery）或 IoT 设备 MQTT 上报并与 Home Assistant 联动时，必须遵循标准双容器 Canonical HA 架构，以确保开箱即用且支持复用已有生态。参考基准实现见 `solutions/recamera_ecosystem/`。

**1. 双容器 Docker Compose 栈（Dual-container Compose Stack）**
- **严禁部署裸 HA**：Home Assistant 容器镜像自身并不包含 MQTT Broker，而无论是 reCamera（如 SG2002 / RK3576）还是其他 IoT 边缘设备均作为 MQTT Client 发布消息，两者之间必须有 Broker 承载。
- **打包标准**：方案必须通过 canonical `devices/homeassistant_deploy.yaml` 统一部署，并在 `assets/docker/docker-compose.yml` 中打包 `homeassistant`（端口 8123）与 `mosquitto`（端口 1883，挂载 `mosquitto.conf` 并开启匿名访问 `allow_anonymous true`）。严禁省略 Mosquitto 部署裸 HA。

**2. 探测前置条件（Preconditions）**
- `homeassistant_deploy.yaml` 的 `preconditions` 必须同时探测端口 8123（HA API）与端口 1883（MQTT Broker）：
  ```yaml
  preconditions:
    - command: "((curl -s -m 2 http://127.0.0.1:8123/api/ || curl -s -m 2 http://localhost:8123/api/) | grep -Eqi 'API running|Unauthorized') && (nc -z 127.0.0.1 1883 2>/dev/null || (echo > /dev/tcp/127.0.0.1/1883) 2>/dev/null || ss -tuln 2>/dev/null | grep -q ':1883 ')"
      description: "Check if Home Assistant and MQTT Broker are already running on ports 8123 and 1883"
      satisfied_message: "Home Assistant and MQTT broker are already running on this host, skipping Docker installation."
      satisfied_message_i18n:
        zh: "检测到该主机已运行 Home Assistant 和 MQTT Broker，自动跳过 Docker 安装。"
  ```
- 当用户本机或局域网已存在运行中的 HA 及 Broker 时，引擎自动跳过容器安装。

**3. 步骤可选性、默认目标与现有服务复用（Step Optionality & Safe Defaults）**
- 在 `guide.md` 和 `guide_zh.md` 中，部署步骤必须标记为可选：`required=false`（例如 `## Step 2: Deploy Home Assistant (Optional) {#deploy_ha type=docker_deploy required=false config=devices/homeassistant_deploy.yaml}`）。
- **严禁把 `ha_local` 设为 `default=true`**：Home Assistant 容器依赖 Linux host 网络模式，在 macOS / Windows 上默认点部署必败。必须默认选中远程目标（如 `ha_remote`），或让用户显式切换本地。
- 必须在前置条件和正文文案中明确说明：如果用户已经拥有运行中的独立 Home Assistant（例如另一台机器上的 HAOS 硬件设备）或外部 MQTT Broker，可以直接跳过/取消勾选此步骤，并将设备直接指向现有的 Broker 地址。

**4. 部署后指引（Guide Post-Deployment Guidance）**
- **适用范围**：适用于未通过 `ha_integration` 自动配置所需 `mqtt` 集成、需用户手工接入 MQTT 的方案（若 `ha_integration` 仅用于创建看板或自动化而未配置 MQTT，仍需保留以下手工指引）。
- 部署完成说明中必须包含明确的操作路径：
  1. 浏览器打开 `http://<host>:8123` 完成初始管理员账户初始化；
  2. 在 Home Assistant 中进入 **Settings (设置) -> Devices & Services (设备与服务) -> Add Integration (添加集成)**，搜索并添加官方 **MQTT** 集成；
  3. Broker 地址填写宿主机 IP（本地填 `127.0.0.1`），端口 `1883`，无需账号密码；
  4. 保存后，reCamera 发布的自动发现实体（如 `binary_sensor.recamera_motion`）将自动在 HA 中显现。

**5. ha_integration Deployer 能力边界（自动接入与自定义组件安装）**
- **自动 Onboarding**：`ha_login` 会探测 `/api/onboarding`，全新未初始化的 HA 会自动创建管理员并完成基础配置。
- **自定义组件安装（`components_dir` + 必填 `domain`）三路自动分流**：使用 `components_dir` 时**必须同时配置 `domain`**（运行时缺少 `domain` 会被 deployer 拒绝）；引擎自动探测 HAOS 与 Docker Core、本地与远程环境，无需修改引擎即可覆盖以下三种环境：
  - **HAOS**：通过 Supervisor API 自动检测/安装/启动 SSH Add-on，拷贝到 `<config_dir>/custom_components/<domain>` 并重启 HA；
  - **本机 Docker / 本机目录**（`ha_host` 为 `localhost`/`127.0.0.1` 或 `target_type=local`）：优先直拷到 `$HOME/home-assistant/config/custom_components/<domain>`，否则通过 `docker ps` 定位 `homeassistant` 容器并用 `docker cp` 解包到 `/config/custom_components/<domain>` 后重启；
  - **远程 Docker Core**：经宿主机 SSH + `docker exec` 解包到容器 `/config/custom_components/<domain>` 并重启（需提供宿主机 SSH 凭据）。
  - 注：`components_dir` 按文件级拷贝/解包覆盖目标目录（升级时新包已删除的旧文件仍会留在磁盘上），并默认重启 HA；引擎不包含 HACS 安装能力，第三方集成（如 `frigate-hass-integration`）可通过 `components_dir` + `domain` 打包随方案安装。
- **纯 API 模式（省略 `components_dir`）**：跳过 HAOS/Docker 探测、SSH 与拷贝，默认不重启 HA（除非显式配置 `restart: true`，或已配置的顶层集成在 config-entry reload 时主动要求重启），直接经 REST/WS API 配置：
  - `entries`：配置原生或已安装集成的 Config Flow（如 `mqtt`/`onvif`/`esphome`/`wyoming`/`litellm`）；MQTT 查到已 `loaded` 直接复用，通用集成遇 `already_configured`/`single_instance_allowed` 视为成功跳过。
  - `addons`：仅 HAOS Supervisor 可用；设 `optional: true` 可在非 HAOS（Docker Core）环境自动跳过。
  - `automations` 与 `dashboards`：均已在引擎实现幂等更新与跨方案冲突保护（自动化通过 `[Managed by SenseCraft: {solution_id}]` 标记识别归属，看板通过 `_sensecraft_managed.solution_id` 字段识别归属）。
  - `pipeline`：经 WS API 创建/更新 Assist 语音管线。

---

## Phase 3: 整理配置文件

**Step 8**：生成 solution 目录结构（**扁平结构，不要用 intro/、deploy/sections/ 等老结构**）

```
solutions/<solution_id>/
├── solution.yaml
├── description.md / description_zh.md
├── guide.md / guide_zh.md
├── gallery/
├── devices/               # 设备配置 YAML
└── assets/                # 部署产物（compose、flow.json 等）
```

> **发布目录卫生硬边界**：
> - 未完成的原型/实验品**严禁放进 `solutions/`**——每个 `solutions/<id>/` 目录必须齐全包含 `solution.yaml`、`description.md`、`description_zh.md`、`guide.md`、`guide_zh.md`。
> - 严禁提交任何开发/测试/锁文件或系统垃圾：`tests/`、`test/`、`node_modules/`、`.venv/`、`.pytest_cache/`、`uv.lock`、`package-lock.json`、macOS `._*` 文件（`scripts/ci/lint_solution_assets.py` 会拦截）。

**Step 9**：编写设备配置 YAML

device YAML 的字段、各部署类型（`docker_local` / `docker_remote` / `esp32_usb` / `recamera_cpp` / ...）的必填字段，全部以 **`spec/CONTRACT.md`** 的「Device schema fields」和「Deployer capabilities」表为准（schema 文件：`spec/device.schema.json`）。关键映射：

| 手动部署中做了什么 | 配置文件中怎么写 |
|---|---|
| `docker compose up`（本地） | `type: docker_local`，`docker.compose_file` |
| SSH 到远程跑 docker | `type: docker_remote`，`docker_remote.compose_file` |
| 同一方案既支持本地又支持远程 | guide.md 里写 `type=docker_deploy`（见 Step 10），由引擎派生 local/remote 两个视图 |
| `esptool.py write_flash` | `type: esp32_usb`，`firmware.flash_config` |
| `opkg install xxx.deb` | `type: recamera_cpp`，`binary` |
| 手动跑的 shell 命令 | `actions.before` / `actions.after` |
| 用户需要填的值 | `user_inputs` 列表 |

> **reCamera C++ 应用必须优先做 deb 包**：如果原项目产物是 C/C++ 可执行文件，不要在 solution 里用 `files:` 复制裸二进制，也不要用 `actions.after` 做 `chmod + nohup`。正确做法是使用 `skills/prepare-deb-package` 打包成 `.deb`，在 device YAML 中写 `binary.deb_package.path/name/includes_init_script/checksum`，并提供 `/etc/init.d/S92<service>` 管理启动、停止和卸载。这样切换应用、重复部署、卸载还原才可控。只有一次性诊断脚本或非长期运行文件才考虑 `files:`。

> **禁止在应用方案中包含控制台升级/安装步骤（强制架构边界）**：
> 严禁任何应用方案（包括 technical demo / 演示类方案）在 `guide.md` 中包含控制台升级或安装步骤（例如 `update_console`、`deploy_console`，或在 `devices/` 中打包 `recamera_console.yaml`）。
> 控制台（Console / Supervisor）属于设备级运行时基础设施（Runtime Infrastructure），其版本管理、环境准备与踩坑适配由 `solution-cli`、设备诊断以及引擎的 runtime hooks 统一接管。应用方案的步骤必须仅关注自身业务工作负载的部署（如 `install_motion`、`deploy_yolo` 等）与验证闭环。

> **`docker_deploy` 派生规则**（一个 device YAML 写成 `type: docker_deploy`，引擎在加载时拆成 `docker_local` + `docker_remote` 两个视图）的完整规则见 `spec/CONTRACT.md`「docker_deploy view 派生规则」。要点：`remote_path` 必填且无 `solution_id` 兜底；`remote_overrides.actions` 是整体替换不是合并。

**Step 10**：编写 guide.md

每个 `## Step` 对应一个部署动作。Step / Target / Mode 的完整语法、`{#id ...}` 属性块解析规则见 **`spec/CONTRACT.md`**「guide.md Step/Target 语法」和 **`docs/guide-heading-keywords.md`**；拆分决策与反复制粘贴规范详见 [`references/preset-mode-target-guide.md`](references/preset-mode-target-guide.md)。

#### 架构拆分决策：`Preset` vs `Target` vs `Mode`

| 维度 | `## Preset:` / `## 套餐:` | `### Target` / `### 部署目标` | `### Mode:` / `### 模式:` |
|---|---|---|---|
| **拆分依据** | **仅按接线或部署拓扑**（如 AI 摄像头一体 vs 现有 IP 摄像头+AI 盒子；单机一体 vs 独立中心）——**禁止按芯片/SKU 拆套餐** | **`docker_deploy`**（本地 vs 远程，以及同拓扑下的多型号 AI 盒子如 J40/J30/RK3588/RK3576/R2000）和 `recamera_cpp` | **非 Docker 步骤**（`recamera_pro_app`、`recamera_console_app`、`esp32_usb`、`ha_integration`、verify 步等）下的型号/应用/验证变体单选 |
| **前端渲染 (`app_collaboration`)** | 详情页独立套餐卡，各自对应一套步骤流 | `Local` / `Remote` 两张方式卡；同方式下 ≥2 个 target 且声明 `device=` 时，卡内自动收敛为**设备下拉框** | 同一折叠步骤卡片内的**模式下拉框**（`renderModeSectionContent`），切换后按该模式的 `type`/`config`/`user_inputs`/`inherit_host_from` 渲染虚拟设备 |
| **硬约束** | `industrial`/`fanless` 标题配合多形态设备族须写 `purchase.require.form: [industrial]` | 新 `docker_deploy` 步必须同时提供 `local` 和 `remote`；同方式 ≥2 target 必须全部带唯一 `device=`；`Target.device === device_ref` | `docker_deploy` **严禁**定义 Mode；单步严禁混用 Target 与 Mode；`Mode.device === device_ref`；首个 `### Mode` 前须保留步骤级 `### Troubleshooting` |

> **避免多套餐复制粘贴膨胀**：先用 `### Target`（带 `device=`）或 `### Mode`（带 `device=`）收拢同拓扑硬件，不要把同一套步骤和 15 行排障表复制 4–8 遍；跨套餐对比只写一次在 `description.md`（`## 方案对比`）；公共排障放步骤级 `### Troubleshooting`，每个 `### Target` 正文控制在 1 句话。

标准格式：

```markdown
## Step 1: Deploy Services {#backend type=docker_deploy required=true config=devices/docker.yaml}

One-line description.

### Target {#j40_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson.yaml default=true}

Deploy over SSH to a reComputer J40.

### Target {#j40_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/jetson.yaml}

Deploy directly on this reComputer J40.

### Troubleshooting
| Issue | Solution |
|-------|----------|
| Docker not found | Install Docker Desktop |
```

> **Step 摘要与 `Start Deployment` 首屏简洁性**：
>
> - **`Start Deployment` 套餐简介**（`## Preset:` 与 `## Step 1:` 之间）直接渲染在部署向导首屏灰框里：只写 1–2 句白话适用说明 + 精简硬件/前提清单，**不要堆满红色行内代码**（端口列表、内部接口路径、`extra_hosts`、CLI 参数等）。
> - **`## Step ...` 摘要**（标题后、首个 `###` 前的正文）显示在折叠步骤卡片上：只写 **1 句**“用户现在做什么 / 看到什么算成功”（中文 ≤60 字，英文 ≤120 字符），不要塞 URL、命令或长背景。详细检查项放 `### What to check` / `### 检查内容`，排障放 `### Troubleshooting` / `### 故障排查`。

> **Target 命名、分组与安全默认规范**：
>
> - **Target 标题不写名字** — 写成 `### Target {#id ...}`（中文 `### 部署目标 {#id ...}`），冒号和名字都省略。**禁止写"本地/远程/Local/Remote/本机/远端"**等方向词，前端根据 `type=` + `device_name=` 自动从 i18n 渲染显示名（`type=local` → `在这台电脑上部署 / Deploy on This Machine`；`type=remote device_name="Jetson"` → `部署到 Jetson / Deploy to Jetson`）。
> - **`device_name=` 只写芯片/产品族名**，不带括号备注 — ❌ `"RK3576 (reComputer / ROCK 5T)"` → ✓ `"reComputer RK3576"`。
> - **双目标 + `device=` 分组**：新建 `docker_deploy` 步骤必须同时暴露 `local` 与 `remote`；同一方式（`local` 或 `remote`）下有 ≥2 个 Target 时，**每个 Target 都必须带唯一 `device=<device_ref>`**（与 `intro.device_catalog` 键名一致），否则前端会退化成平铺多张卡片且校验报错。
> - **远程 Target 禁止出现 `localhost:` / `127.0.0.1:`**（改用 `http://\<device-ip\>:port` 或 `{{deploy.host}}`）；**Home Assistant 禁止设 `ha_local` 为 `default=true`**（macOS/Windows 必败）。

> **Target 与 Mode 架构正交互斥规范（强制，与 `spec/CONTRACT.md` / `docs/guide-heading-keywords.md` 一致）**：
>
> - **`### Target` / `### 部署目标`**：解析器仅对 `docker_deploy` 与 `recamera_cpp` 解析 Target；`docker_deploy` 步骤**严禁定义 `### Mode`**；`Target.device === device_ref`。
> - **`### Mode` / `### 模式`**：用于非 Docker 步骤下同一业务逻辑的不同硬件型号、应用或验证端点单选（支持跨 deployer，例如同一步下 `reCamera Pro` App Center + `reCamera 2002` SSH C++）。**拥有 Modes 的步骤严禁定义 `### Target`**。
> - **Mode 语法与属性**：
>   - 英文：`### Mode: <Display Name> {#<id> device=<device_ref> device_name="<Name>" config=devices/<file>.yaml default=true}`
>   - 中文：`### 模式: <显示名称> {#<id> device=<device_ref> device_name="<Name>" config=devices/<file>.yaml default=true}`
>   - `{#id}` 步骤内唯一，禁止用保留词 `target` / `mode`；每步最多 1 个 `default=true`；`Mode.device === device_ref`。
>   - **引擎兼容细节**：(1) 首个 `### Mode` **之前**必须保留步骤级 `### Troubleshooting` / `### 故障排查`（`sensecraft-engine package validate` 要求）；(2) `ModeInfo` 只解析 `description`、`### Prerequisites`、`### Troubleshooting`，不要在 Mode 内写 `### Deployment Complete`；(3) 旧版 `sensecraft-engine <= 0.0.20` 不会输出 `Mode.device`，正文仍须提示用户选择匹配自己设备的模式。
>   - 双语 Guide 的 Mode 数量、ID、顺序、`device`、`config`、`default` 必须严格一致。

> **部署指南可读性与防泄漏硬红线（对齐 CI Guide Lint，完整规则见 [`references/guide-readability-and-anti-leak.md`](references/guide-readability-and-anti-leak.md)）**：
>
> 1. **严禁泄漏内部工程/QA/法务信息**：`guide*.md`、`description*.md` 和用户可见的 `solution.yaml` 字段中**禁止**出现 `release hooks`、`deployer`、`release-state/`、`solution YAML`、`devices/deploy.yaml`、`provisioning-station`、`solutionctl`、`sensecraft-engine`、`licence not cleared`、`/tmp/claude-...`、`example.com` 假伙伴、`cat-remote`、`mock hub`、`fixture`、`._*`、`"Report it to us"`、内部测试脚本或未公开私有仓库链接。
> 2. **禁止代码墙与哈希墙**：不要在 `guide*.md` 中内联 >40 行的迁移/回滚/巡检脚本，也不要粘贴 64 位 SHA256 哈希或镜像 digest 墙；自动化逻辑写进 `devices/*.yaml` 的 `actions` 或 `assets/scripts/`，深度排障放工程 Wiki。
> 3. **每个套餐顶部补齐新手前提**：明确硬件数量与账号/密钥获取途径（与 `device_groups` 和步骤一致）、默认 IP / 安全页开启 SSH 方法与一致的默认凭据、与正文一致的真实 `estimated_time`、磁盘/显存/驱动版本检查命令（JetPack / `librknnrt.so` / HailoRT / `udev`），以及涉及 HuggingFace 下载时的 `HF_ENDPOINT=https://hf-mirror.com` 提示。
> 4. **命令可直接执行**：每次让用户改配置文件（如 `config.yaml`）或看 `docker compose logs`，必须写清远程部署目录（如 `cd /opt/<project>`，与 `remote_path` 一致）和生效重启命令（改 compose/环境变量必须用 `docker compose up -d <service>`，而非 `restart`）。
> 5. **仅用官方组织仓库 & 严守中英隔离**：GitHub / Docker Hub / 镜像仓库一律用 `Seeed-Studio` 等官方组织链接，**禁止个人账号仓库**；英文指南/描述严禁混入中文，截图与视频界面语言必须匹配页面语言。

> **多语言 guide 语法与可见文案（必须检查）**：
>
> 结构关键字既是语法也是可见标题，必须匹配文件语言：`guide.md` 用
> `## Preset:` / `## Step N:` / `### Target` / `### Troubleshooting`；
> `guide_zh.md` 用 `## 套餐:` / `## 步骤 N:` / `### 部署目标` /
> `### 故障排查`。不要写半翻译形式，例如 `### 目标 {...}`（解析不了）
> 或在中文文件里保留 `### Troubleshooting`、`| Symptom | Cause / fix |`。
>
> 中文文件的正文、表头、故障现象、按钮说明必须中文优先。允许保留的英文只限：
> 产品/品牌名、命令、环境变量、文件路径、URL、API 名、模型名，以及设备实际播报
> 或用户必须说出的英文短句。即使保留英文短句，也要先给中文解释，例如
> `播报物体太大、夹不住（英文提示类似 "too big for me to grip"）`。
>
> 交付前至少运行一次：
>
> ```bash
> rg -n "Troubleshooting|Symptom|Cause / fix|Issue \\| Solution|What you'll get|Requirements|Prerequisites|Wiring|Deployment Complete" solutions/<id>/*_zh.md
> uv run --package sensecraft-solutionctl solutionctl deploy-info <id> --lang zh
> ```
>
> 第一条只应命中允许保留的英文命令/产品名；第二条要人眼检查中文部署页没有英文模板表头、没有原始 `{#...}` 标记泄漏。

> **多个 docker_deploy 步部署到同一台机器** —— 用 `target_inherit_from=<upstream_step_id>` 让下游步自动跟随上游的 local/remote 选择。只继承 method（local/remote），不绑死 target id。同一 preset 内才能继承；引用的 step 必须在自己之前、且自己有 targets。

> **verify 步要复用上游 deploy 的 host** —— 在 verify 步的 device YAML 里写 `inherit_host_from: <step_id>` 显式声明（`inherit_host_from` 是 device schema 顶层字段，见 CONTRACT）。
>
> **`<step_id>` 是上游那个 deploy `## Step` 的 id（guide.md 里 `{#...}` 的值），不是 device id、也不是 target id。** 端点模板用 `{{deploy.host}}`，引擎会替换成被继承步骤实际选定的 host。多 deploy 步的方案必须显式写，自动 fallback（"最近的 deploy 步"）会选错。
>
> 最小 `web_dashboard` verify device YAML：
>
> ```yaml
> version: "1.0"
> id: dashboard
> name: Open Dashboard
> type: web_dashboard
> inherit_host_from: web        # ← 上游 deploy 步的 STEP id（## Step {#web ...}）
> web_dashboard:
>   url: "http://{{deploy.host}}:8080"   # {{deploy.host}} = 继承到的 host
>   title: My Dashboard
>   description: 页面能加载出数据即代表部署成功。
> ```

> **`### Wiring` / `### 接线` 严格限定为物理硬件接线说明**，纯软件/Docker/云端/看板/预览步骤**禁止使用 `### Wiring` / `### 接线`**！
> - 纯软件步骤的硬性前提（Docker、端口、磁盘、驱动、账号）→ 写 **`### Prerequisites` / `### 前置条件`**；
> - 纯软件步骤的操作说明或核验项 → 写在步骤正文或合法的 H3 子标题下（如 `### What to check` / `### 部署步骤` / `### 检查内容`，解析器支持任意 H3，只拦截孤儿 H2）。
> - 在 `### Wiring` 中，**列表项**渲染成编号步骤，**列表之外的内容**（引子、列表后的说明、`> **Note:**` 提示、代码块）渲染在编号列表下方。

> **guide.md 里 H2 只能是 `## Preset:` 或 `## Step N:`（必带 `{#id}`）** —— 其他任何顶层 `## ...`（如 `## Quick Verification` / `## API Reference` / `## Next Steps`）都是孤儿 H2，校验会拦。
>
> - 部署完成后的总结/验证/链接 → 写成 `### Deployment Complete`，放在该 preset **最后一个 step 的所有 `### Target` 之前**。
> - 附录小节（验证、API 表、下一步等）→ 写成 `#### XXX`（H4），嵌在 `### Deployment Complete` 下面。
> - **某个步骤**的硬性前提（驱动、运行时、端口占用、磁盘余量）→ 写成该 step 下的 `### Prerequisites` / `### 前置条件`，渲染在步骤正文上方（标题「开始之前 / Before You Start」）。
> - **整个方案**的介绍性文字、选型说明 → 放进 `description.md`，guide.md 只讲怎么部署。

```markdown
## Step 3: Open Dashboard {#dashboard type=web_dashboard ...}

### Deployment Complete

Your service is now running.

#### Quick Verification
1. Open http://...

#### Next Steps
- [Documentation](https://...)

### Target {#local type=local ...}
```

**Step 11**：编写 solution.yaml + description

字段以 `spec/solution.schema.json`、`spec/device.schema.json` 和 `spec/CONTRACT.md` 为准（注意 `solutionctl validate` 会拒绝 `solution.yaml` 中未在 schema 声明的未知字段，避免 `extra="ignore"` 静默丢数据）。关键点：
- **统一使用 `*_i18n: { zh: ... }`**：不要再写旧式 `name_zh` / `summary_zh` / `guide_file_zh` 字段。
- **方案类型与接口契约**：
  - `intro.solution_type`（`solution` | `technical`）必须明确。
  - `technical` 类需声明 `intro.output_interfaces[]`（`type`、`description`/`description_i18n`，以及 `port`/`endpoint`/`topic`/`method`/`schema_type`/`payload_example`）。
  - 需要外部输入的方案声明 `intro.input_requirements[]`（`type`、`description`/`description_i18n`）。
- **产品族与 `device_groups`**：
  - 先检索 `spec/product-family-manifest.json`：选中的 `family_id` 直接作为 `device_catalog` key、`device_groups[].options[].device_ref`、`default` 以及 `guide.md` 中 `Target`/`Mode` 的 `device=`（单一键绑定）。
  - 为每个 `device_groups[]` 填上准确 `role`（`primary_host` / `edge_camera` / `gateway` / `sensor` / `display_terminal` / `accessory` / `hub`）；能力要求只用 manifest 声明的 axis/value 写进 `purchase.require`（如套餐名含 `industrial`/`工业` 且为多形态产品族，须写 `form: [industrial]`）；禁止写具体 SKU、产品图或购买 URL。
  - 只有 manifest 中确实没有对应产品族，才使用 `generic_` / `external_` key，并在交付说明中写明原因。
- **随附模型的商用标注**：`intro.included_models[]` 列出方案会安装的每个 AI 模型，并写明 `commercial_use`（`allowed` / `validation_only` / `unconfirmed`）、`note` + `note_i18n.zh` 和依据 `source`；没有模型写 `included_models: []`。代码许可不等于权重和训练数据许可，查不到依据用 `unconfirmed`。规则见 `docs/included-models.md`（`lint_included_models.py` 强制检查）。
- **`user_inputs`（`devices/*.yaml`）**：支持 `type`（`text`/`password`/`select`/`serial_port` 等）、`default`、`default_i18n`、`default_template`、`options`/`options_source`、`show_when`、`reconfigurable`、`validation`；文件路径/模型路径类输入请用 `type: text`（不要用不存在的输入类型）。
- **`stats.estimated_time` 一致性**：必须反映真实首次部署时间（含下载模型或构建 TRT 引擎），且与 `description*.md`、`guide*.md` 正文耗时一致（`lint_content_consistency.py` 强制检查）。
- **`gallery` 媒体与双语本地化**：`intro.gallery[]` 每条支持 `type: image | video`、`src`、`src_i18n: { zh: ... }`、`thumbnail`、`thumbnail_i18n: { zh: ... }`、`caption`、`caption_i18n: { zh: ... }`。英文页和中文页截图/视频必须使用对应语言 UI；禁止本地 `.gif`（用压缩动态 `.webp` 或 Seeed CDN 链接）；封面图用真实运行画面（不用 SVG 框图、产品抠图或灰白占位）。`--check-urls` 只把 404/410 当死链，`files.seeedstudio.com` 的 Cloudflare 403 会被放过。

#### 最小可复制的 `solution.yaml` 骨架（solution 类型）

下面是一个**经 `solutionctl validate` 通过**的最小骨架（一个 `docker_deploy` 部署步 + 一个 `web_dashboard` verify 步）。复制后改 id/name/镜像即可。完整字段含义查 `spec/CONTRACT.md`。

```yaml
version: "1.0"
id: hello_dashboard
name: Hello Dashboard
name_i18n:
  zh: 你好看板

intro:
  summary: A minimal one-click web dashboard you can deploy and open.
  summary_i18n:
    zh: 一个可一键部署并打开的最小 Web 看板。
  description_file: description.md
  description_file_i18n:
    zh: description_zh.md
  cover_image: gallery/cover.png        # 本地相对路径，或公共 CDN URL 均可
  category: sensing
  solution_type: solution               # solution | technical
  tags: [demo, dashboard]
  included_models: []                   # 会安装的 AI 模型及能否商用；没有模型写空列表

  device_catalog:                        # 介绍页展示的设备（device_ref 来源）
    generic_edge_server:                 # 无 purchase_profile 时才使用 generic_
      name: Edge Server
      name_i18n:
        zh: 边缘服务器
      image: gallery/cover.png
      description: Runs the dashboard container
      description_i18n:
        zh: 运行看板容器

  presets:
    - id: default                        # 必须与 guide.md 的 {#default} 一致
      name: Default
      name_i18n:
        zh: 默认
      description: Deploy the dashboard on a server.
      description_i18n:
        zh: 在服务器上部署看板。
      verified:
        - deploy-smoke                   # 需配套 device YAML 的 docker.ci_smoke: true
      device_groups:                     # 介绍页展示所需设备，options[].device_ref 必须在 device_catalog 中
        - id: host
          name: Server
          name_i18n:
            zh: 服务器
          type: single
          required: true
          options:
            - device_ref: generic_edge_server
          default: generic_edge_server

  stats:
    difficulty: beginner
    estimated_time: 5min

deployment:                              # 部署步骤本身从 guide.md 解析，这里只给文件名
  guide_file: guide.md
  guide_file_i18n:
    zh: guide_zh.md
  selection_mode: sequential
```

配套的最小 `devices/web.yaml`（`docker_deploy` + ci_smoke）：

```yaml
version: "1.0"
id: web
name: Deploy Dashboard
type: docker_deploy
docker:
  ci_smoke: true                         # raw-YAML 键，不在 Pydantic schema 里（见 F2 说明）
  compose_file: ../assets/docker/docker-compose.yml
docker_remote:
  compose_file: ../assets/docker/docker-compose.yml
  remote_path: /opt/hello_dashboard      # remote_path 必填，无 solution_id 兜底
user_inputs:
  - id: host
    name: Server IP
    type: text
    default: "127.0.0.1"
    required: true
```

`web_dashboard` verify device YAML 见上方 Step 10 的 F4 范例；guide.md 见 Step 10 的 Step/Target 格式。

`description.md` 遵循 `skills/solution-copywriting` 规范。

---

## Phase 4: 校验

**Step 12**：用统一校验入口 `scripts/check.py` 与离线工具 `solutionctl` 校验方案符合公开契约。

在本仓库内（推荐，与 CI `guard.yml` 的 `validate` 门禁完全一致）：

```bash
# 快速离线 lint & 契约检查（含 compose 命名、产品族、产品名、未实测措辞、四段式/禁用词、资源、GIF）
uv run python scripts/check.py --scope fast

# 完整离线 CI 门禁（全部 lint + 单测 + 全量 solutionctl validate）
uv run python scripts/check.py --scope full

# 单方案迭代校验（含死链检测）
uv run --package sensecraft-solutionctl solutionctl validate solutions/<solution_id> --spec-dir spec --check-urls
```

校验工具从本仓库内运行（clone-first，不依赖 PyPI 发布）。如果要在仓库外的位置校验某个 solution，指向本仓库的 `spec/` 即可：

```bash
uv run --package sensecraft-solutionctl solutionctl validate <solution_path> --spec-dir <repo>/spec
```

`scripts/check.py --scope full` 统一覆盖：
- `solutionctl validate`（离线）：**solution.yaml / device YAML** schema、**guide.md / guide_zh.md** Step/Target/Mode 语法与合法 `type=`、每 preset ≥1 verify step、孤儿 H2、Target 禁用方向词、Target/Mode 正交互斥、中英文结构一致；
- `scripts/ci/validate_product_families.py`：产品族 key、`device_ref`/default、`purchase.require` 以及禁止重复具体 SKU/产品名/图片/购买链接；
- 全部内容与资源 lint（`lint_solution_content.py`、`lint_untested_wording.py`、`lint_product_names.py`、`lint_solution_assets.py`、`lint_no_local_gifs.py`、`check_compose_naming.py`）及相关单测。

**必须全绿**才算合格。

失败 → 修复循环（修改 device YAML / compose / flow.json / guide.md，**不改应用源码**），重跑直到通过。

---

## Phase 5: 输出文档与素材（截图与演示视频）

**Step 13**：封面图、截图与演示视频（完整规范见 [`references/verification-and-demo-video.md`](references/verification-and-demo-video.md)）
- **封面图与截图**：
  - 使用真实运行中的看板/画面实拍（1280×720，必须有真实数据，禁止空看板、loading 状态、SVG 框图或抠图当 `cover_image`）。
  - 截图界面语言必须匹配页面语言（通过 `gallery[].src_i18n` 和中英文文档分别引用对应语言截图）；禁止提交本地 `.gif`（改用动态 `.webp` 或 CDN）。
- **演示视频（Mode 1 / Mode 2 规范）**：
  - **只录有信息量的步骤**：跳过纯“点击部署 / 看进度条 / 点完成”等无信息操作，只录配置校准、实时视觉效果、语音对话或硬件压测。
  - **Mode 1（结合界面的效果演示）**：聚焦真实业务 UI（裁掉空侧边栏与杂乱筛选条）；视觉类保持流畅前向推理画面（15+ fps，严禁把 1 Hz JPEG 轮询冒充实时视频，严禁倒放/往复循环）；语音类用**自然云端 TTS（如 MiniMax）模拟真人提问输入**，并**保留被测设备真实系统的语音输出**与界面字幕同步。
  - **Mode 2（设备性能与支持路数演示）**：压测前先停掉目标设备上的无关服务（测完恢复）；视觉类用全屏多路视频 + 紧凑半透明 HUD 叠加（≤6% 画面面积，展示路数、总/单路 FPS、推理延迟与 GPU/NPU 利用率）；语音类用 HUD 展示多路并发路数（单轨聚焦当前高亮路播报，避免叠音）或单路端到端延迟（`ASR / LLM TTFT / TTS TTFA / E2E / RTF`）。
  - **强制双语交付**：默认产出纯中文（`_zh.mp4`）与纯英文（`_en.mp4`）两份视频（H.264 `yuv420p` + AAC），在 `solution.yaml` 的 `intro.gallery[]` 通过 `src` + `src_i18n.zh` 分别挂载，Mode 2 复用同一底片仅替换本地化 HUD。

**Step 14**：确保 description / guide 文件完整。所有文件存在、步骤定义齐全。

---

## Phase 6: 文案优化

**Step 15**：用 `skills/solution-copywriting` 做全维度检查（介绍页按类型选模板、technical 首屏可读性、部署页 Troubleshooting/Wiring 子节、中英文 ID 一致、术语通俗化）。审核改动（P0 必须修，P1 应该修，P2 视情况）。

---

## Phase 7: 交付前自检（CLI 门禁 + 浏览器视觉验收）

**Step 16**：跑统一校验门禁并在真实浏览器中验收（详细流程见 [`references/verification-and-demo-video.md`](references/verification-and-demo-video.md)）—— 任何失败必须修复后再交付。

```bash
uv run python scripts/check.py --scope full
uv run --package sensecraft-solutionctl solutionctl validate solutions/<solution_id> --spec-dir spec --check-urls
sh scripts/public-repo-guard.sh
```

**强制浏览器视觉检查（`app_collaboration`）**：用 `preview-solution-content` 或 `solution-app-preview` 加载本地改动，在真实浏览器里分别切 **EN** 和 **ZH** 检查三屏——只看原始 Markdown 很容易漏掉真实渲染问题：
- [ ] **首页方案卡片**：封面图正常加载、有真实运行数据（无空白灰块、无 SVG/抠图占位、无中英文错配），卡片摘要与 `estimated_time` 清晰准确
- [ ] **方案详情页**：30 秒内看懂业务价值（不是后端 REST 接口文档），`使用须知` / `方案对比` 区块抽取正常，图库/视频语言与当前页面语言一致且无重复长图
- [ ] **`Start Deployment` 部署首屏与步骤**：套餐简介清爽易读（无满屏红色行内代码墙吓退小白），多板卡 `docker_deploy` 收敛为 `Local` / `Remote` 两卡 + 设备下拉框，`### Mode` 渲染为单卡下拉框，无 `{#...}` 泄漏、无被吞掉的 `<device-ip>`、无裸表格泄漏到 Target 选择卡

**人眼自检清单**（工具查不到的）：
- [ ] **零内部信息泄漏**：`guide*.md`、`description*.md`、`solution.yaml` 无 `release hooks`/`deployer`/`release-state/`/`solution YAML`/`devices/deploy.yaml`/`provisioning-station`/`licence not cleared`/`/tmp/claude-`/`example.com`/`cat-remote`/`mock hub`/`fixture`/`._*`/`"Report it to us"` 等内部工程或 QA 痕迹
- [ ] **无代码墙 / 哈希墙 & 无多套餐复制粘贴**：`guide*.md` 无 >40 行内联脚本和 64 位 SHA256 哈希墙；未按芯片/SKU 拆出重复套餐，同拓扑板卡已收敛为 `### Target`（`device=`）或 `### Mode`
- [ ] **新手前提齐全 & 命令可执行**：每套餐开头写清硬件数量/账号密钥来源、默认 IP/SSH 开启方法/凭据、真实 `estimated_time` 与磁盘/驱动要求、`HF_ENDPOINT=https://hf-mirror.com`（适用时）；每条改配置/看日志命令都带目录上下文与 `docker compose up -d` 重启命令；远程 Target 无 `localhost:`；未把 `ha_local` 设为 `default=true`
- [ ] **中英严格隔离 & 官方仓库**：英文页无残留中文，中文页无英文模板表头；所有 GitHub / Docker Hub 链接均为官方组织仓库（无个人账号）
- [ ] **步骤结构正确**：每个 deploy step 对得上 verify step；RTSP + HTTP 结果类优先用 `video_stream` 叠加 overlay；reCamera C++ 长驻应用用 `.deb + init script`；严禁包含控制台升级/安装步骤（`update_console`/`deploy_console`/`recamera_console.yaml`）；纯软件步骤**未**滥用 `### Wiring` / `### 接线`
- [ ] **介绍页与产品族契约**：description 风格匹配 `solution_type`（technical 首屏无端口表/curl，首段缩写 ≤2）；产品硬件来自 `spec/product-family-manifest.json`，`device_catalog`/`device_ref`/`default`/`Target.device`/`Mode.device` 单一键绑定，无具体 SKU
- [ ] **镜像与受限网络**：compose 文件名以 `docker-compose` / `compose` 开头；action 脚本内自拉镜像带 `${DOCKER_REGISTRY_PREFIX}library/<name>`；自建 registry 国内可达
- [ ] **演示视频（如有）**：符合 Mode 1 / Mode 2 规范、跳过纯点击部署、双语 `_zh`/`_en` 交付、语音类用自然云 TTS 模拟人声输入并保留真实系统输出、H.264 `yuv420p` + AAC 且单向前进无卡顿黑屏

---

## 输出清单

- [ ] `solution.yaml` — preset ID 与 guide.md 一致，方案类型已设置
- [ ] technical 类已声明输出接口（每个含 routing 字段）
- [ ] technical 介绍页先讲能力产物和集成场景，再讲接口
- [ ] 需要外部输入的方案已声明输入要求
- [ ] `description.md` + `_zh.md` — 类型对应风格
- [ ] `guide.md` + `_zh.md` — 中英文结构一致，每个 preset 至少 1 个 verify step
- [ ] `devices/` — 配置文件，`solutionctl validate` 通过
- [ ] `gallery/` — 封面图、步骤截图、Demo（cover 有真实数据）
- [ ] `assets/` — 部署产物
- [ ] 手动部署通过（Phase 2）
- [ ] `uv run python scripts/check.py --scope full` 与 `sh scripts/public-repo-guard.sh` 全绿（Phase 4 / Phase 7）
- [ ] `solutionctl validate solutions/<id> --spec-dir spec --check-urls` 无死链（Phase 4 / Phase 7）
- [ ] `app_collaboration` 浏览器 EN/ZH 三屏（卡片、详情页、`Start Deployment` 首屏）视觉验收通过（Phase 7）
- [ ] 文案优化与防泄漏自检完成（Phase 6 / Phase 7）

---

## 相关 skill / 契约

| 资源 | 内容 |
|---|---|
| `references/preset-mode-target-guide.md` | `Preset` / `Target` / `Mode` 决策矩阵、`app_collaboration` 渲染机制、防多套餐复制粘贴 |
| `references/guide-readability-and-anti-leak.md` | 部署指南可读性、防内部工程/QA 泄漏清单、新手前提、可执行命令与标题规范 |
| `references/verification-and-demo-video.md` | `app_collaboration` 浏览器视觉验收、实机验证门槛、Mode 1 / Mode 2 双语演示视频规范 |
| `spec/CONTRACT.md` | 机器可读契约：device/solution schema 字段、guide.md Step/Target/Mode 语法、docker_deploy 派生规则、heading 关键字 |
| `docs/guide-heading-keywords.md` | 权威标题关键字与 Target/Mode 互斥规范 |
| `spec/*.json` | solution / device / capabilities / plugin schema |
| `spec/product-family-manifest.json` | 产品族 family id、标题、能力轴与离线 SKU 属性快照 |
| `docs/product-family-contract.md` | 产品族选型、`purchase.require` 与快照刷新流程 |
| `skills/solution-copywriting` | 文案优化规范（介绍页四段式、术语通俗化、部署指南可读性审查） |
| `skills/preview-solution-content` / `skills/solution-app-preview` | 在桌面 App 或本地 dev 服务中实时预览方案渲染效果 |
| `skills/prepare-docker-images` | 准备 Docker 镜像与 compose 文件 |
| `skills/prepare-recamera-nodered` | 准备 reCamera Node-RED flow |
| `skills/prepare-esp32-firmware` | 准备 ESP32 固件 |
| `skills/prepare-himax-firmware` | 准备 Himax WE2 固件与 AI 模型 |
| `skills/prepare-deb-package` | 准备 reCamera C++ deb 包 |
| `skills/integrate-jetson-solution` | 从结构化输入生成 Jetson 方案 |
