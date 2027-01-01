# Readiness labels / 等级标签

A preset with a recorded run on real hardware gets one label in the app, on its card on the solution page. A preset without such a record gets **no label**.

有真机运行记录的套餐，在应用的方案详情页上显示一个等级标签。没有记录的套餐**不显示任何标签**。

| `level` | English | 中文 | Meaning / 含义 |
|---|---|---|---|
| `ready` | Production-ready | 可商用 | Every model is licensed for commercial use, every listed device is checked, nothing known is open. With AI models, results are accepted on real data. / 模型许可都明确允许商用，型号都验证过，没有已知问题；带 AI 模型的，效果用真实数据验收过 |
| `pilot` | Pilot-ready | 可试点 | Runs on real hardware, something must be settled first. / 真机跑通过，商用前还有事要处理 |
| `demo` | Demo only | 仅供演示 | A core function uses a non-commercial model, or the bundled model cannot do the real job. / 核心功能用了非商用模型，或自带模型做不了实际工作 |

The worst reason decides the level. The worst three reasons are shown when the user hovers, focuses or taps the label. 取最差的一项定等级，悬停、聚焦或点按时显示最差的三条原因。

## Where things are / 文件

| File | Content |
|---|---|
| `readiness/models.yaml` | Licence evidence per model. / 每个模型的许可依据 |
| `readiness/<solution id>.yaml` | Models the solution installs, known issues, sources of hardware runs. / 方案装了哪些模型、已知问题、真机记录出处 |
| `solution.yaml` → `verified` | `hardware`: a maintainer ran it on the device or on a board with the same chip, see below. `results`: a maintainer accepted the results on real data. / 在设备或同芯片开发板上跑过（见下）；效果验收过 |
| `solution.yaml` → `readiness` | **Generated.** Do not edit. / 自动生成，不要手改 |

`readiness/` is outside `solutions/`, so it is not shipped. `readiness/` 不进发布包。

After a change run `python scripts/readiness.py --write`. `scripts/check.py` fails when a label is out of date, when a model file named in `devices/**/*.yaml` is not covered, or when evidence is incomplete. Models packed inside container images, app packages and firmware cannot be detected: list them by hand.

修改后运行 `python scripts/readiness.py --write`。标签过期、设备配置里的模型没有登记、依据不完整时，检查不通过。镜像、应用包和固件里的模型检查不到，要手动登记。

## What counts as a run on real hardware / 什么算真机记录

All three are needed: every required step of the guide was carried out and passed on the device, the date and version are known, and there is evidence that can be opened. A benchmark of one model or one part does not count.

三条都要有：在设备上把指南的必做步骤走完并通过；有日期和版本；有能打开的证据。只有单个模型或单项性能数据的，不算。

**A development board with the same chip counts as the product.** Name the board that was used in `device`, for example `"Radxa ROCK 5T (stands for reComputer RK3588)"`.

**同芯片的开发板等同于正式型号。** `device` 里写明实际用的是哪块开发板。

| Development board / 开发板 | Stands for / 等同于 |
|---|---|
| Radxa ROCK 5T | reComputer RK3588 |
| EmbedFire LubanCat-3 / 鲁班猫 3 | reComputer RK3576 |
| Raspberry Pi 5 + Hailo-8 / 树莓派 5 + Hailo-8 | reComputer R2000 (Hailo-8) |

Boards with another chip do not count, for example a Raspberry Pi 5 for a reComputer R1000, or an Orin Nano for an Orin NX. 芯片不同的不算，例如树莓派 5 不能代表 reComputer R1000，Orin Nano 不能代表 Orin NX。

## `commercial_use` of a model / 模型的取值

Judge the code, the weights and the training data separately. 代码、权重、训练数据的许可分开看。

- `allowed`: the publisher licenses the weights for commercial use and no restriction on the training data is known. Needs a `source` URL. 权重许可允许商用，且未发现训练数据有限制，必须附依据链接。
- `paid_licence`: AGPL weights that the publisher also sells a commercial licence for. AGPL 权重，可以购买商业许可。→ `pilot`
- `not_allowed`: non-commercial or research-only terms on the weights or training data. 权重或训练数据限非商用或仅研究。→ `demo`; `pilot` when the model is `optional` and the function can be turned off. 可选功能的模型算 `pilot`。
- `unconfirmed`: nothing found, or sources disagree. Do not guess. 未查到或说法冲突，不要推断。→ `pilot`

**Pretrained weights (provisional) / 预训练权重（暂定）:** what the starting weights were pretrained on, such as COCO or ImageNet, does not change the value; it is recorded as `pretrained_on`. Weights trained on COCO and used as they are count as `unconfirmed`. This rule is not final.

起步权重用什么数据预训练（如 COCO、ImageNet），不影响取值，只记在 `pretrained_on`。直接用 COCO 训练、没有再微调的权重算 `unconfirmed`。**这条口径是暂定的，还没有最终确认。**

## Known issues / 已知问题

Write only what cannot be derived: a safety or stability limit, or a bundled model that does not do the job. Each needs `level` (`pilot` or `demo`), `text` (what is missing) and `fix` (how to close it) in English and Chinese, and a `source`.

只写推导不出来的：安全或稳定性限制，或自带模型做不了实际工作。每条写清差什么、怎么补，中英文都要有，并附出处。
