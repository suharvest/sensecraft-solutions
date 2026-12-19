---
name: solution-copywriting
description: 优化 IoT 解决方案文案。检查并改进 solutions/ 目录下的介绍页和部署页文案，确保非技术用户能理解。使用场景：优化文案、检查术语、修复文案问题。
argument-hint: "<solution_id> [修改方向]"
allowed-tools: Read, Write, Edit, Glob, Grep
---

# Solution Copywriting Skill

优化 `solutions/` 目录下的介绍页与部署页文案，让非技术用户 30 秒内理解方案价值、按步骤完成部署不卡壳。

## 调用方式

```
/solution-copywriting smart_warehouse                    # 全面检查
/solution-copywriting smart_warehouse 介绍页术语太专业    # 指定修改方向
/solution-copywriting smart_warehouse 部署步骤不清晰
/solution-copywriting smart_warehouse 添加故障排查表格
```

- `$0` = `solution_id`（必填）；`$1...` = 修改方向（可选，指定时优先处理该方向）。

## 执行流程（先跑脚本门禁，再做人工写作判断）

**Step 1：先跑自动化校验（禁止手工重复检查已脚本化的项）**

```bash
# 快速离线内容 / 术语 / 产品名 / 资产 lint（覆盖全部 CI 文案硬规则）
uv run python scripts/check.py --scope fast
# 单方案结构、双语 ID 对齐、标题关键字与死链校验
uv run --package sensecraft-solutionctl solutionctl validate solutions/$0 --spec-dir spec --check-urls
```

以下规则已由脚本强制执行，**直接以脚本输出为准**：
- `scripts/ci/lint_solution_content.py`：禁用内部开发词（`草稿`/`Draft`/`0.1.0-draft`/`验收受阻`/`发布顺序`/`prune-stale`/`M*/M*`/`暂存契约`/`可审查契约`）、孤立 `>` 引用块、指向 `docs/*.md` 的相对链接、介绍页 4 段式结构（zh/en/ja）。
- `scripts/ci/lint_untested_wording.py`：禁用“未实测/待测/需核实/理论值/外推/not yet tested/untested”等无法指导用户行动的措辞。
- `scripts/ci/lint_product_names.py` + `scripts/ci/product-names.json`：产品名黑名单、实验板/内部主机名、型号真实性、J30/J40 交叉校验、正文优先写产品族名、preset 文案与 `device_ref` 一致性。
- `scripts/ci/validate_product_families.py`：`device_catalog` 产品族 ID 与 `purchase.require` 合法性（禁止在产品族条目重复写具体 SKU/产品名/图片/购买链接）。
- `solutionctl validate`（`packages/sensecraft-solution-spec`）：Preset/Step/Target/Mode ID 中英文一致、规范标题关键字（`### 故障排查`/`### 故障排除`/`### Troubleshooting`/`### 部署目标:`/`### 模式:`）、孤儿 H2、合法 deployer `type=`、每 preset ≥1 verify step、死链检测。

**Step 2：读取方案文件，只做需要写作判断的审查**
- `solutions/$0/solution.yaml`
- `solutions/$0/description.md` + `solutions/$0/description_zh.md`
- `solutions/$0/guide.md` + `solutions/$0/guide_zh.md`

**Step 3：按 P0 / P1 / P2 输出改进报告并修改，改完重跑 Step 1 验证全绿。**

---

## 一、介绍页文案标准

### 目标
让非技术用户在 30 秒内看懂：**解决什么问题？对我有什么好处？**

文件采用分离格式：`description.md`（英）与 `description_zh.md`（中）。

### 完整方案（`solution_type: solution`）四段式模板

```markdown
## 这个方案能帮你做什么

[1-2 句话直白说出痛点和解决方案]
- ✓ "仓库管理系统功能强大，但上手成本高——要培训、要记菜单。这个方案把复杂操作变成说话，开口就会用。"
- ✗ "本方案通过集成视觉识别模块实现多模态人机交互能力增强。"

## 核心价值

用 3-4 个要点（动词 + 具体结果 + 可量化指标或具体场景）：

| 好处 | 具体说明 |
|------|---------|
| 零学习成本 | 不用培训、不用记菜单，开口说话就能操作系统 |
| 数据实时准确 | 直接查询数据库，库存数据实时更新 |
| 数据安全可控 | 支持纯本地部署，数据不出厂区 |

## 适用场景

3-4 个具体场景（场景名 + 真实操作或对话示例）：

| 场景 | 怎么用 |
|------|--------|
| 收货入库 | 说"入库 5 台 Watcher"，系统自动登记 |
| 叉车作业 | 司机说"A3 货架还有多少货"，语音播报，不用下车 |

## 使用须知

### 核心硬件设备（显示在架构图之前）

| 设备 | 说明 | 必需 |
|------|------|------|
| SenseCAP Watcher | AI 语音助手 | ✓ 必选 |
| reComputer R1100/R2000 | 运行管理系统（两款均支持） | ✓ 必选 |

### 网络要求（显示在架构图之前）

- Watcher 需连接 2.4GHz WiFi（不支持 5GHz）
- 云方案需要互联网，边缘方案可断网运行
```

### 前端抽取与渲染顺序（写作时必须配合）

前端会按 H2 标题把介绍页拆成四块渲染：
1. **主描述块**：`这个方案能帮你做什么` → `核心价值` → `适用场景`
2. **使用须知区块**（前端自动抽取 H2 `## 使用须知` / `## Usage Notes` 独立渲染，YAML `input_requirements` 自动作为 H3 追加到末尾）— **必须用 H2，不能用 H3**
3. **Preset 卡片 + 设备选择器 + 架构图**
4. **方案对比区块**（前端自动抽取 H2 `## 方案对比` / `## Deployment Comparison` 放到架构图之后）— 多 preset 方案必须提供，承载 preset 差异表与可选功能（H3）

### 技术演示（`solution_type: technical`）介绍页模板

不使用四段式业务包装，按「能力产物 → 集成场景 → 接口 → 技术规格」顺序写：

```markdown
## 这个能力做什么

[1-2 句话说明补上什么能力、输入什么、输出什么；首段专业缩写不超过 2 个。]
- ✓ "把摄像头画面实时转换成深度图，告诉你画面中每个物体离镜头多远。"
- ✗ "基于 Depth Anything V3 模型的单目深度估计解决方案。"

## 部署后你会得到什么

用 3-4 条把接口翻译成人能理解的能力产物（如“本地听写服务”“可播放音频流”）。

## 适合接到哪些系统

2-4 个具体集成场景，说明“和什么系统搭配 + 完成什么动作”。

## 给程序对接的接口

| 接口类型 | 说明 | 端口/路径 | 数据格式 |
|---------|------|----------|---------|
| RTSP 视频流 | AI 处理后的深度图视频 | :8554/depth | 视频帧 |

> 与 `solution.yaml` 的 `output_interfaces` 一致；若前端已自动渲染接口卡片，正文只保留通俗摘要，避免重复堆端口。

## 技术规格

| 指标 | 数值 |
|------|------|
| 推理延迟 | < 50ms |
| 支持硬件 | Jetson Orin NX / AGX Orin |
```

**技术演示写作原则**：
- 首屏讲能力产物，不要贴端口表或 `curl`（测试命令放到 `guide.md` 的部署完成或验证步骤）。
- `ASR/TTS/RTSP/MQTT/ONNX/TensorRT/RKNN` 等缩写可放进接口表或规格表，但首屏必须有通俗解释。
- 表格列名优先写「能力 / 怎么连接 / 返回什么」，再补端口与协议。

---

## 二、术语通俗化对照表

| 专业术语 | 通俗替代 |
|---------|---------|
| ASR 语音识别 | 听懂你说的话 |
| TTS 语音合成 | 说话给你听 |
| 推理 / Inference | 分析判断 |
| 边缘计算 | 本地处理（不需要联网） |
| API 调用 | 连接到你的系统 |
| Docker 容器 | 一键部署包 |
| MQTT 消息 | 数据传输 |
| 隐私模糊处理 | 自动打码保护隐私 |
| 热力图 | 人流分布图 |
| OPC-UA | 工业设备通讯 |
| LLM / 大语言模型 | AI 对话能力 |
| 多模态 | 能看能听能说 |
| 向量数据库 | 记忆存储 |
| RAG | 根据资料回答问题 |
| MCP 协议 | 设备连接方式 |
| 串口 / Serial | USB 连接 |
| 固件 / Firmware | 设备内部程序 |
| 烧录 | 写入程序 |
| 部署 Ollama / 部署 XX 工具 | 利用本地算力运行本地模型（强调隐私/本地化价值，不暴露底层工具名） |
| 电脑 / Computer / 任何机器 | 具体产品族名（见 `spec/product-family-manifest.json`） |
| 边缘网关 / 边缘 AI 计算机 | 直接写设备在方案里做什么（如“运行 XX 服务”），不贴定位标签 |

---

## 三、部署页文案标准

> **语法与结构契约**：Step/Target/Mode 属性、`{#id ...}` 规则、合法 deployer 类型、规范 H2/H3 标题关键字均以 [`spec/CONTRACT.md`](../../spec/CONTRACT.md) 与 [`skills/author-solution/SKILL.md`](../author-solution/SKILL.md) 为准（由 `solutionctl validate` 自动校验）。本节只规定**面向用户的写作与排版质量**。

### 1. Preset 全局说明（推荐）

在 `## Preset:` / `## 套餐:` 与第一个步骤之间，用统一结构概括该套餐：
- 1–2 句适用场景与特点；
- 设备表格：`\| Device \| Purpose \|` / `\| 设备 \| 用途 \|`（用表格而非列表）；
- 能力列表：`**What you'll get:**` / `**部署完成后你可以：**`（3–4 条）；
- 一行前提：`**Requirements:**` / `**前提条件：**`（用 `·` 分隔，可带链接）。

### 2. 步骤摘要与 Target 内容边界

- **步骤副标题**：`## Step` / `## 步骤` 下方第一段纯文本会显示在折叠卡片 header。只写 **1 句**“这步做什么 / 看到什么算成功”（中文 ≤60 字，英文 ≤120 字符），不要塞 URL、命令或排障细节。
- **Target 标题**：按 `author-solution` 规范省略方向词（不写“本地/远程/Local/Remote”），由前端按 `type=` + `device_name=` 自动渲染。
- **Target 下方只放一行简短说明**：表格、列表、图片必须放进 `### Wiring` / `### 接线` 子节，否则会在选择卡片上显示原始 Markdown 文本。

### 3. 步骤子节写作要求

| 英文 | 中文 | 写作要点 |
|---|---|---|
| `### Prerequisites` | `### 前置条件` | 硬性前提（驱动版本、端口占用、磁盘余量），不要混在正文段 |
| `### Wiring` | `### 接线` | 仅写硬件连接与前置物理操作（图片 + 有序步骤列表；列表外的说明/Note 渲染在列表下方） |
| `### Deployment Complete` | `### 部署完成` | 部署后的具体下一步（打开地址、初始化账号、核验信号） |
| `### Troubleshooting` | `### 故障排查` / `### 故障排除` | 必须是两列表格（`\| 现象 \| 处理 \|` / `\| Issue \| Action \|`），标题后不加额外字 |

- **详细数据面板**：对外提供 API / 数据流的验证步骤，确认部署页展示了连接详情（自动生成或设备 YAML 中 `data_channels` 配置）。
- **尖括号占位符转义（重要渲染坑，脚本未检查）**：裸文本中的 `<device-ip>`、`<jetson-ip>` 会被浏览器当成 HTML 标签吞掉，导致页面内容消失：
  - **裸文本中必须转义**：`http://\<device-ip\>:8080`
  - **backtick 内与代码块内不要转义**：`` `<device-ip>` ``（反斜杠会原样显示）

### 4. 工程参考与 Wiki 链接规范（面向 PGC / 方案贡献者）

需要深入技术细节、工勘约束、协议定义或参数调优时，推荐链接到工程 Wiki（`wiki.seeedstudio.com`）：
- **非强制**：无 Wiki 链接不阻断 CI。
- **免维护 UTM**：直接写干净裸链接，App 渲染/外跳时自动注入 UTM（自定义 UTM 会被保留）；App 部署页右上角也会按 `solution.yaml` 的 `links.wiki` 自动提供常驻「📖 工程 Wiki」入口。

推荐固定样式：
1. **步骤提示 Callout**（工勘约束 / 硬件矩阵）：
   - 中文：`> 📖 **工程与技术参考：** 涉及镜头盲区与工勘约束，可参考 [工程 Wiki · 安装与盲区约束](https://wiki.seeedstudio.com/solutions/<slug>/#siting-constraints)。`
   - 英文：`> 📖 **Engineering Reference:** For camera siting constraints and coverage blindspots, see [Engineering Wiki · Siting & Blindspots](https://wiki.seeedstudio.com/solutions/<slug>/#siting-constraints).`
2. **故障排查表格与深度参数提示块**：保持表头干净（`\| 现象 \| 处理 \|` / `\| Issue \| Action \|`，**严禁往 `<th>` 塞链接或说明**），把深度参考写在表格上方的 `> 💡 **参数与深度排障：** ...` 提示块或具体单元格中。
3. **部署完成 / 下一步动作**：在 `### Deployment Complete` / `### 部署完成` 下的 `#### 后续步骤`（`#### Next Steps`）列出完整工程 Wiki 与数据字典链接（注意不要用孤儿 H2）。

---

## 四、solution.yaml 与产品硬件配置

`solution.yaml` 字段契约、多语言 `_i18n` 字段及产品族规范见：
- [`spec/CONTRACT.md`](../../spec/CONTRACT.md)（权威字段与 YAML/guide 职责划分）
- [`docs/product-family-contract.md`](../../docs/product-family-contract.md) + [`spec/product-family-manifest.json`](../../spec/product-family-manifest.json)（产品硬件只写 `family_id` 与 `purchase.require`，不写具体 SKU/产品图/购买 URL）
- [`skills/author-solution/SKILL.md`](../author-solution/SKILL.md)（最小可复制 `solution.yaml` 骨架）

---

## 五、人工写作质量检查清单（脚本之外的审美与体验项）

运行完 `uv run python scripts/check.py --scope fast` 与 `solutionctl validate --check-urls` 后，逐项复核脚本无法判断的维度：

### 介绍页
- [ ] **30 秒测试**：非技术人员 30 秒内能说出“干什么用、有什么好处”
- [ ] **价值可感知**：每个核心价值有具体数字或可验证场景，不空喊形容词
- [ ] **场景具体**：每个场景有真实操作步骤或对话示例
- [ ] **边界透明**：明确硬件要求、网络要求、能力边界与多型号支持说明（如“两款均支持”）
- [ ] **术语通俗化**：无未解释的专业术语；技术工具名（如 Ollama）转为用户价值表达
- [ ] **设备描述只写功能**：不贴“边缘网关”等定位标签，只写设备在方案中的作用
- [ ] **双段/顺序正确**：`## 使用须知`（H2，含核心硬件与网络要求）与多 preset 时的 `## 方案对比`（H2）位置正确
- [ ] **类型匹配**：`technical` 首屏讲能力产物与集成场景、无 `curl`/API 表抢屏；`solution` 有操作界面/看板描述与完整业务链路

### 部署页
- [ ] **步骤摘要简洁**：首句 ≤60 中文字 / ≤120 英文字符，Target 下无未包裹进 `### Wiring` 的表格/列表
- [ ] **接线与前提分明**：硬性前提在 `### 前置条件`，物理连接在 `### 接线`，不混在正文
- [ ] **排障表实用**：每步有两列 `### 故障排查` / `### Troubleshooting` 表格，覆盖真实常见报错且表头干净
- [ ] **部署后指引闭环**：有清晰的 `### 部署完成` 下一步操作与验收信号
- [ ] **尖括号占位符转义**：裸文本用 `\<device-ip\>`，backtick/代码块内不转义

---

## 六、常见文案问题分级（P0 / P1 / P2）

| 级别 | 问题类型 | 表现 | 修复方法 |
|---|---|---|---|
| **P0** | 术语堆砌 | 首段出现 3+ 未解释专业术语 | 按「术语通俗化对照表」替换 |
| **P0** | 价值模糊 | 无法 30 秒说清“干什么用” | 重写「这个方案能帮你做什么」 |
| **P0** | 类型错配 | `technical` 过度包装成业务方案，或 `solution` 缺少 UI/看板描述 | 按 `solution_type` 切换模板 |
| **P0** | 暴露底层工具 / 贴定位标签 | 写“部署 Ollama”或“边缘网关”而非用户价值与职责 | 改为用户价值与设备实际作用 |
| **P0** | 尖括号未转义 | `<device-ip>` 被浏览器当作 HTML 标签吞掉 | 裸文本转义 `\<device-ip\>`；代码内不转义 |
| **P1** | Target 内容未包裹 | 选择卡片显示原始 Markdown 表格/列表 | 移入 `### Wiring` / `### 接线` |
| **P1** | 缺接线/前提/排障 | 硬件步骤缺图或步骤缺故障排查表格 | 补齐对应子节 |
| **P1** | `technical` 缺通俗接口说明 | 只堆端口或与 `output_interfaces` 脱节 | 补通俗能力翻译并与 YAML 对齐 |
| **P2** | 场景抽象 / 边界不清 | 只罗列功能、缺少对话示例或限制说明 | 补具体示例与「使用须知」 |

---

## 七、参考范例

- **介绍页**：`solutions/smart_warehouse/description.md` + `description_zh.md`（痛点直白、真实对话示例、多型号标注清晰、方案对比表置底）
- **部署页**：`solutions/smart_warehouse/guide.md` + `guide_zh.md`（多 preset 说明规范、local/remote targets 完整、每步含排障表与部署后验证）
