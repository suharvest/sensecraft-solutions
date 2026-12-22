# `guide.md` Heading Keywords & Syntax Reference

Single source of truth for deployment guide heading keywords, step attributes, and `### Target` / `### Mode` rules.
Implemented in [`packages/sensecraft-solution-spec/src/sensecraft_solution_spec/markdown_parser.py`](../packages/sensecraft-solution-spec/src/sensecraft_solution_spec/markdown_parser.py) and enforced offline by `solutionctl validate` ([`packages/solutionctl/src/solutionctl/commands/validate.py`](../packages/solutionctl/src/solutionctl/commands/validate.py)).

## Canonical Heading Keywords

Every `##` (H2) heading in `guide.md` / `guide_zh.md` **must** be either a Preset header or a Step header; any other top-level H2 is rejected as an orphan H2.

| Level | Element | EN Keyword | ZH Keyword | Example (EN) |
|---|---|---|---|---|
| `#` | Completion (top-level) | `Deployment Complete` | `部署完成` | `# Deployment Complete` |
| `##` | Preset | `Preset:` | `套餐:` / `套餐：` | `## Preset: IP Camera + Edge Box {#ip_camera_box}` |
| `##` | Step | `Step N:` | `步骤 N:` / `步骤N：` | `## Step 1: Deploy Service {#deploy type=docker_deploy required=true config=devices/app.yaml}` |
| `###` | Target | `Target` (omit `: Name`) | `部署目标` (omit `: 名称`) | `### Target {#rk3576 type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576.yaml}` |
| `###` | Mode | `Mode:` | `模式:` / `模式：` | `### Mode: reCamera Pro {#recamera_pro config=devices/pro.yaml default=true}` |
| `###` | Prerequisites | `Prerequisites` | `前置条件` | `### Prerequisites` |
| `###` | Wiring | `Wiring` | `接线` | `### Wiring` |
| `###` | Troubleshooting | `Troubleshooting` | `故障排查` / `故障排除` | `### Troubleshooting` |
| `###` | Post-deploy | `Deployment Complete` | `部署完成` | `### Deployment Complete` |

## Step Attributes (`{#step_id ...}`)

| Attribute | Required | Values / Semantics |
|---|---|---|
| `type=` | Yes | Deployer type from `spec/capabilities.json` or `docker_deploy` (plugin types use `<plugin-id>/<type>`). |
| `config=` | Conditional | Relative path to `devices/<file>.yaml` (must exist on disk). |
| `required=` | No (default `true`) | `true` \| `false`. |
| `verify=` | No (default `false`) | `true` counts a non-verify deployer (e.g., `type=manual`) toward the ≥1 verify step per preset rule. |
| `target_inherit_from=` | No | Earlier step ID in the **same preset** that defines `### Target` subsections; downstream step follows upstream target selection. |

## `### Target` vs `### Mode` Rules (Strict Mutual Exclusion)

1. **`### Target` (`### 部署目标`)**:
   - Parsed only for `docker_deploy` (primary: `local` vs `remote` container deployment and multi-hardware selection) and `recamera_cpp` steps.
   - Omit `: Name` in authoring (`### Target {#id ...}`); never use bare direction words (`Local`, `Remote`, `本地`, `远程`, `本机`, `远端`) as target names.
   - Supported attributes: `type=local|remote`, `device=<device_ref>`, `device_name="<product/chip>"`, `config=devices/<file>.yaml`, `default=true`.
   - **`Target.device === device_ref` contract**: whenever `device=` is declared, it must match a key in `intro.device_catalog` (same `family_id` / `generic_*` / `external_*` key used in `device_groups[].options[].device_ref`).
   - `docker_deploy` steps **must not** define `### Mode`.
2. **`### Mode` (`### 模式`)**:
   - Used on non-Docker steps (`recamera_console_app`, `recamera_pro_app`, `esp32_usb`, `ha_integration`, `web_dashboard`, verify steps, etc.) for single-select hardware/app/UI variants.
   - Supported attributes: `device=<device_ref>`, `device_name="<product/chip>"`, `config=devices/<file>.yaml`, `default=true` (at most one default; IDs cannot be `target` or `mode`).
   - **`Mode.device === device_ref` contract**: whenever `device=` is declared on a mode, it must match a key in `intro.device_catalog`. Note: `sensecraft-solution-spec` / `solutionctl` parse and validate `Mode.device` / `Mode.device_name`, while older `sensecraft-engine` binaries (`<= 0.0.20`) omit these attributes from `spec` output and rely on explicit `mode_id` selection — guide prose must still instruct users to pick the matching mode.
   - Keep a shared step-level `### Troubleshooting` / `### 故障排查` section before the first `### Mode` (required by `sensecraft-engine package validate`) alongside per-mode troubleshooting.
3. **Strict mutual exclusion**: a single step **must never** define both `### Target` and `### Mode`.
4. **EN/ZH parity**: `guide.md` and `guide_zh.md` must match in preset IDs, step IDs/types/required/config/`target_inherit_from`, target count/IDs/types/devices/configs/defaults, and mode count/IDs/devices/configs/defaults.
