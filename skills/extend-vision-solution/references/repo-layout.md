# 方案仓库结构与发布

适用于一个方案支持多种设备的源码仓库。模板在 `../templates/multi-device-repo/`。

## 1. 基座能做什么

基座是 [Seeed-Solution/vision-base](https://github.com/Seeed-Solution/vision-base)。它原来在 `retail-vision` 里，
现在那里的副本已冻结，不要再从 `retail-vision` 固定基座或构建基座镜像。
能力随版本变化，**写代码前核对你要固定的那个提交**，不要照抄下表。

| 要确认的事 | 看哪里 |
|---|---|
| 内置分析器、事件字段、业务钩子 | `docs/extending.md`、`contracts/vb-config.schema.json` |
| C++ 运行时已注册的芯片 | `git grep 'register_backend("' -- core-cpp/vb/backends` |
| 两阶段文字识别 | `docs/extending.md` 的 `stage2` 一节，`contracts/vb-config.schema.json` |
| Python 取流源与自动退回软件解码（**不在基座里**） | [retail-vision](https://github.com/Seeed-Solution/retail-vision) 的 `core-py/retail_core/video.py`：`register_source` / `FallbackVideoSource` |
| 能否输出原分辨率帧 | 上述取流源的 `read()` 返回的是原图还是已缩放、加边的图 |

核对时注意两条边界：

- 基座的分析器和 Python 钩子只拿到框、关键点和轨迹，**拿不到像素**。文字识别先用 `stage2`；
  其他要按框裁剪原图再跑第二个模型的方案，属于多模型串联，需要自己的 `core/`。
- 取流源如果只返回缩放到模型尺寸的画面，就不能用于裁剪小字、小脸。需要原分辨率画面时用
  `retail_core.native`，它随 `retail-vision` 发布，要单独固定版本。

同一套规则在 reCamera 上也用基座的算法库，不重写：Pro 通过 C 接口（`vb_c_api.h`）调用，2002 静态链接 `vb_algo`。

## 2. 目录

```
project.yaml            方案、基座版本、模型、设备清单
run.sh                  在盒子上识别设备、下载并校验模型、启动；内容只来自 project.yaml
core/                   业务逻辑和多模型串联，不出现平台名分支
backends/<芯片>/        只做取帧和推理
boards/<设备>/          只有 config/ 和 docker-compose.yml
contracts/              输出 schema + samples/ 标准样例
docker/                 每种芯片一个 Dockerfile
tests/                  标准样例比对
LICENSE
```

检测 + 规则的方案删掉 `core/` 和 `backends/`，直接用基座镜像时 `docker/` 也不需要；计数口径、白名单这类业务语义写成基座的事件钩子。

取帧要能按框裁剪原图。盒子的源用上表中 `retail_core` 的取流模块，`backends/` 里只写接入代码，不出现
`cv2.VideoCapture`、`rtspsrc` 这类自带取流。

## 3. project.yaml 字段

`run.sh` 用 awk 读这个文件，板子上不需要 YAML 库。所以每行只写一个键，列表写成 `[a, b]`，
`source` 和 `package` 写成下一级缩进。许可证内容不受限制，可以用 YAML 锚点避免重复。

必填：

| 字段 | 说明 |
|---|---|
| `id` / `version` / `license` | 方案标识（也是 compose 项目名）、版本、源码许可证 |
| `source.repo` | 本仓库的 GitHub 地址，与方案的 `intro.links.github` 指向同一处 |
| `pipeline` | `detect_rules` 或 `multi_model` |
| `base.repo` / `base.ref` | 基座地址（`Seeed-Solution/vision-base`）和固定的 tag 或提交号，不写分支名。没有 `box` 设备时可省略 |
| `contracts.schema` / `contracts.samples` | 输出 schema 或校验器文件、标准样例目录 |
| `models[]` | 每个文件一条：`id`、`url`、`sha256`、`licenses` |
| `models[].licenses` | `code`、`weights`、`training_data` 三项，各有 `terms` 和 `evidence`（链接）。查不到时 `terms` 写 `not found`，`evidence` 可省略 |
| `devices[].id` | 与方案 `intro.device_catalog` 用同一个键 |
| `devices[].runtime` | `box`、`recamera-pro` 或 `recamera-2002` |
| `box` 设备 | `backend`、`image` |
| reCamera 设备 | `source.repo` / `source.path` / `source.commit`（40 位）和 `package.name` / `package.version` |

可选：

| 字段 | 说明 |
|---|---|
| `modes` | 一个镜像有多种模式时列出，第一个是默认值 |
| `devices[].verified` | `hardware`：在这个设备上跑通完整流程；`partial`：见 `note`；`none`：没跑过 |
| `devices[].note` | 验证范围的说明；`verified: partial` 时必填 |
| `devices[].match` | `/proc/device-tree/compatible` 里能认出这块板子的文字，用于自动识别 |
| `devices[].board` | 几个设备共用一个 `boards/` 目录时写目录名，默认与 `id` 相同 |
| `devices[].trt_workspace_mib` | 生成 TensorRT engine 的内存上限，默认 1024 |
| `devices[].modes`、`models[].modes`、`models[].devices` | 只适用于部分模式或设备时填写，不写表示全部 |

同一台 reCamera 的不同模式来自不同应用时，按模式各写一条，`id` 相同。

`run.sh [设备|auto] [模式]` 接受完整的键，也接受 `rk3588`、`recamera-pro` 这类简写。有模式时配置文件名是
`config.<模式>.json`，compose 里用 `APP_MODE` 取当前模式。Jetson 模组按 `p3767-xxxx` 编号区分，
只写 `tegra234` 会把 Orin Nano 和 Orin NX 认成同一种。

reCamera 源码的位置：Pro 在扩展 API 仓库的 `apps/<应用>`，2002 在 sscma-example-sg200x 的 `solutions/<应用>`。

- **Pro**：继承 kit 的 `App`。需要裁剪原图时 `model_frame` 用 `cpu`、`hw`，或用 `hw-roi` 并只通过
  `crop_roi_hw` 裁剪；`hw-direct` 没有原分辨率像素。NPU 由固件调度，不指定 `core_mask`。
- **2002**：用 `af::App` 的 `with_camera` 和 `on_frame`。

## 4. 标准样例

`contracts/samples/<名称>/` 放 `input.*` 和 `expected.json`，允许误差写在 `contracts/samples/tolerance.json`。
每个平台处理同一个 `input.*`，把结果存成 `<结果目录>/<名称>.json`，然后比对：

```bash
python3 tests/compare_samples.py <结果目录>
```

比对脚本只读 JSON，C++ 和 Python 的结果都能用。数值允许误差（`absolute`，个别字段用 `fields` 单独设），
文字、类别和数量必须一致。`expected.json` 只列需要一致的字段，延迟、时间戳这类每次都变的不写。

## 5. 检查脚本

`scripts/check_solution_repo.py <方案仓库目录>` 检查：

- `project.yaml` 字段齐全、取值有效，没有残留的 `<...>`
- 每个 `box` 设备有对应的 `boards/` 目录，里面没有代码
- `core/` 里没有平台名分支，也没有导入厂商运行时
- 仓库里没有自带取流（`tests/`、`tools/`、`training/`、`third_party/` 除外，离线脚本可以读文件）
- 仓库里没有 `vision_base/` 目录，包括上面四个目录：副本会盖住固定版本的包。基座一律按 tag 或提交号依赖
- `LICENSE` 存在

还有自带取流时只报取流这一项，不再另报缺 `base`；改用基座原生运行时或 `retail_core` 取流模块之后，`base.repo` 和 `base.ref` 必填（仍指向 `vision-base`；`retail_core` 在依赖文件里单独固定）。
在 git 仓库里运行时跳过被忽略的文件，例如 `run.sh` 下载的模型。

它是静态检查，发现不了改名或动态拼接的写法，也不核对许可证内容是否属实。

## 6. 发布前核对

```bash
git fetch origin && git remote set-head origin --auto
test -z "$(git status --porcelain)"                      # 没有未提交的改动
git merge-base --is-ancestor HEAD origin/HEAD            # 提交已在默认分支
docker build -f docker/Dockerfile.rknn \
  --build-arg BASE_IMAGE=<基座镜像@digest> \
  --build-arg SOURCE_REPO=https://github.com/<org>/<repo> \
  --build-arg SOURCE_COMMIT="$(git rev-parse HEAD)" -t <镜像:版本> .
docker inspect -f '{{json .Config.Labels}}' <镜像:版本>   # 核对仓库和提交号
```

基于基座的镜像用 `vision-base` 的 `tools/vb_release.py` 构建和核对，它写入四个 `org.seeed.vb.*` 标签并确认实际父镜像。
登记到 `scripts/ci/vision_base_compliant_registry.json` 时，`base_repo` 只能是 `Seeed-Solution/vision-base`，
`tag` 必填，compose 里的标签必须与它一致；
已登记的 `retail-vision` 条目保持原样，不能再用于新服务。

前两条核对任一失败就不要构建发布版本。安装包没有 label，把提交号写进包的描述字段，
并更新 `project.yaml` 里的 `source.commit`。reCamera 平台仓库同样要先合入默认分支。

已上线（`active`）的服务换镜像分两个 PR，旧镜像条目保留：

1. 只改登记表，登记新镜像（`verified`，`tag` 写实际标签）。
2. 同时改该服务的 `pinned_digest` 和 compose 里的 `标签@digest`，其他字段不动。

新镜像必须在同一镜像仓库，标签版本必须更高：`0.2.1-856f12c5` 按 `0.2.1` 比较，同版本重新构建要提升版本号；
`w1-3-b7252074` 这类旧标签低于任何版本号。不能降级或换回旧镜像。
