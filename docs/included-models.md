# Included models: commercial use / 随附模型的商用标注

Every solution lists the AI models it installs in `intro.included_models`. The app shows the list on the solution page and above the deployment steps, in two groups: **Validation only** and **Commercial use allowed**.

每个方案都要在 `intro.included_models` 里列出会安装的 AI 模型。应用在方案页和部署步骤上方按「仅供验证」「可商用」两组显示。

```yaml
intro:
  included_models:
    - name: Shelf product detector (SKU-110K)
      name_i18n:
        zh: 商品检测（SKU-110K）
      commercial_use: validation_only
      note: Trained on SKU-110K, academic and non-commercial use only. Before commercial use, retrain on your own images.
      note_i18n:
        zh: 用 SKU-110K 训练，仅限学术和非商用。商用前需用自有图像重新训练。
      source: https://github.com/eg4000/SKU110K_CVPR19
      presets: [ip_camera_box]
      files: ["yolox_tiny_sku110k*"]
```

| Field | Meaning / 含义 |
|---|---|
| `commercial_use` | `allowed`, `validation_only` or `unconfirmed`. `unconfirmed` is shown as validation only. / `unconfirmed` 对用户按「仅供验证」显示 |
| `note`, `note_i18n.zh` | What the licence says, and what to change before commercial use. Facts only. / 许可事实，以及商用前要换成什么 |
| `source` | URL of the licence or model card. Required for `allowed`. / 许可依据链接，`allowed` 必填 |
| `presets` | Presets that install the model. Leave out when all of them do. / 只在部分套餐安装时填写 |
| `files` | File name patterns the entry covers. Read by the check only. / 覆盖的文件名，仅供校验使用 |

A solution without models writes `included_models: []`. 没有模型的方案写空列表。

## Choosing the value / 怎么选

Look at the code, the weights and the training data separately. A code licence does not cover the other two. 代码、权重、训练数据的许可要分开看，代码许可不等于另外两项的许可。

- `allowed`: the publisher licenses the weights for commercial use, and no restriction on the training data is known. 权重许可允许商用，且未发现训练数据有限制。
- `validation_only`: non-commercial or research-only terms on the weights or the training data, and AGPL / GPL weights. State the AGPL / GPL conditions in `note`. 权重或数据限非商用、仅研究，以及 AGPL / GPL 权重；后者要在 `note` 写明条件。
- `unconfirmed`: nothing found, or sources disagree. Do not guess. 未查到依据或说法冲突时使用，不要推断。

## Check / 校验

`uv run python scripts/check.py --check included-models-lint` fails when the field is missing, when a model file named in `devices/**/*.yaml` has no entry, or when an entry is incomplete. It cannot see models packed inside container images, app packages or firmware, so list those by hand.

字段缺失、设备配置里的模型文件没有标注、标注不完整时，检查不通过。打包在镜像、应用包和固件里的模型检查不到，需要手动列出。
