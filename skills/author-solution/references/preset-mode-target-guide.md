# Architecture & Splitting Guide: Preset vs Mode vs Target

This reference defines when to split a solution into separate **Presets**, when to use **`### Target`**, and when to use **`### Mode`**, grounded in `spec/CONTRACT.md`, `docs/guide-heading-keywords.md`, `packages/solutionctl/src/solutionctl/commands/validate.py`, and `app_collaboration` rendering behavior.

---

## 1. Five-Layer Content Model

```
1. Scenario (hub / navigation)
  └─ 2. Solution / RD (solutions/<id> — one concrete, verifiable user outcome)
       └─ 3. Preset (wiring / deployment topology ONLY — never chip/SKU)
            └─ 4. Role Slot (intro.presets[].device_groups[].options[] + purchase.require)
                 └─ 5. How (derived from guide.md step type=, input_requirements, output_interfaces)
```

Do not hand-author derived fields in `solution.yaml` that are already inferred from `guide.md` or `purchase_profile`.

---

## 2. Decision Matrix: `Preset` vs `Target` vs `Mode`

| Dimension | `## Preset:` / `## 套餐:` | `### Target` / `### 部署目标` | `### Mode:` / `### 模式:` |
|---|---|---|---|
| **When to use** | Different **wiring or deployment topology** (e.g., all-in-one AI Camera vs existing IP camera + AI Box; Single Box vs Shared Hub; Cloud vs Edge) | **`docker_deploy`** (primary: `local` vs `remote` AND multiple edge-box hardware variants sharing one topology) or **`recamera_cpp`** | **Non-Docker steps** (`recamera_pro_app`, `recamera_console_app`, `esp32_usb`, `ha_integration`, `web_dashboard`, verify steps, etc.) with mutually exclusive hardware models, app variants, or verify UX |
| **When NOT to use** | Do **not** split presets solely by chip/SKU (RK3576 vs RK3588 vs Jetson vs Hailo under the same IP-camera + box topology) | Do **not** use on non-Docker / non-`recamera_cpp` steps; never mix with `### Mode` | **Forbidden** on `docker_deploy` steps; never mix with `### Target` in the same step |
| **UI rendering (`app_collaboration`)** | Separate selectable solution cards on the detail page; each opens its own step sequence | Two method cards (`Local` / `Remote`); when ≥2 targets share a method and declare `device=`, renders a **Device dropdown** inside that card instead of flat cards | Single **dropdown selector** inside one collapsible step card (`renderModeSectionContent`), swapping a virtual device (`type`, `config`, `user_inputs`, `inherit_host_from`, renderer) |
| **Catalog binding** | `intro.presets[].device_groups[].options[].device_ref` | `Target.device === device_ref` (must exist in `intro.device_catalog`) | `Mode.device === device_ref` (must exist in `intro.device_catalog`) |
| **EN / ZH parity** | Matching preset IDs & order | Matching count, IDs, `type`, `device`, `config`, `default`, and `target_inherit_from` | Matching count, IDs, order, `device`, `config`, `default` |

---

## 3. Exact Syntax & Rules

### 3.1 `Preset` (`## Preset:` / `## 套餐:`)

```markdown
## Preset: Single Box (All-in-One) {#single_box}
```
```markdown
## 套餐: 单机一体部署 {#single_box}
```

- Every preset ID in `guide.md` / `guide_zh.md` must match `intro.presets[].id` in `solution.yaml`.
- Keep preset names concise and topology-focused — omit redundant chip lists from the title when the preset spans multiple boards.
- **Industrial / fanless coherence**: if a preset title mentions `industrial`, `fanless`, `工业`, or `无风扇`, and uses a multi-form host family (per `spec/product-family-manifest.json`), that catalog entry **must** set `purchase.require.form: [industrial]` (enforced by `scripts/ci/lint_content_consistency.py`).
- **Role slots (`device_groups`)**: populate `role` (`primary_host`, `edge_camera`, `gateway`, `sensor`, `display_terminal`, `accessory`, `hub`), `options[].device_ref`, and `default` using the exact `family_id` from `spec/product-family-manifest.json`. Only use `generic_*` / `external_*` when no family exists.

### 3.2 `Target` (`### Target` / `### 部署目标`)

```markdown
## Step 1: Deploy the Security Stack {#deploy_stack type=docker_deploy required=true config=devices/jetson_hub_stack.yaml}

Choose your hardware platform and deployment method, enter the camera RTSP URL, and start the stack.

### Target {#jetson_j40_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_hub_stack.yaml default=true}

Deploy over SSH to a reComputer J40 (Jetson Orin NX 16GB).

### Target {#jetson_j40_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_hub_stack.yaml}

Deploy directly on this reComputer J40.

### Target {#rk3588_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_detector.yaml}

Deploy over SSH to a reComputer RK3588.

### Target {#rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_detector.yaml}

Deploy directly on this reComputer RK3588.
```

ZH uses `### 部署目标 {#...}` with identical attributes and IDs.

**Mandatory Target Rules (enforced by `solutionctl validate`):**
1. **Omit `: Name`**: write `### Target {#id ...}` (ZH: `### 部署目标 {#id ...}`). Never write bare direction words (`Local`, `Remote`, `本地`, `远程`, `本机`, `远端`); the UI derives labels from i18n via `type=` + `device_name=`.
2. **Clean `device_name=`**: chip or product family name only — never add parenthetical notes (use `"reComputer RK3576"`, not `"RK3576 (reComputer / ROCK 5T)"`).
3. **Dual-target requirement on `docker_deploy`**: every new `docker_deploy` step **must** expose both `type=local` and `type=remote` targets (matched against `sensecraft-engine package validate`).
4. **Device-aware grouping**: whenever a method (`local` or `remote`) has **2 or more** targets in a `docker_deploy` step, **every** target in that method must declare a **unique `device=`** value matching a key in `intro.device_catalog` (`Target.device === device_ref`). Omitting `device=` causes `app_collaboration` to fall back to flat cards (one card per board) and fails validation.
5. **Safe defaults (Home Assistant)**: **never** set `ha_local` as `default=true`. Local Home Assistant Docker relies on Linux host networking and fails on macOS and Windows. Default to `ha_remote` (or a remote target) instead.
6. **Target inheritance**: when a later `docker_deploy` step in the **same preset** deploys to the same host, set `target_inherit_from=<earlier_step_id>` on the downstream step instead of forcing the user to pick local/remote again.

### 3.3 `Mode` (`### Mode:` / `### 模式:`)

```markdown
## Step 1: Deploy Camera App {#deploy_camera type=recamera_pro_app required=true config=devices/recamera_pro.yaml}

Select the mode matching your camera below to configure **reCamera Pro** (App Center) or install the native C++ app on **reCamera 2002** (SSH).

### Troubleshooting

| Symptom | Fix |
|---|---|
| Wrong deployment fields shown | Select the mode below that matches your camera hardware (**reCamera Pro** or **reCamera 2002**). |

### Mode: reCamera Pro {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/recamera_pro.yaml default=true}

Configure and activate the app via reCamera Pro's HTTPS App Center.

### Prerequisites

1. Connect reCamera Pro to the same LAN (HTTPS port `443`, default user `admin`).

### Troubleshooting

| Symptom | Fix |
|---|---|
| Login rejected | Verify the device IP and web console password for `admin`. |

### Mode: reCamera 2002 {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/recamera_2002.yaml}

Install the native C++ package over SSH on reCamera 2002.

### Prerequisites

1. Over USB the default IP is `192.168.42.1`; over Ethernet/Wi-Fi check your router.
2. Enable SSH on the device Security page if not already enabled; default user `recamera`.

### Troubleshooting

| Symptom | Fix |
|---|---|
| SSH connection failed | Check cable/network and verify the camera IP. |
```

ZH uses `### 模式: <显示名称> {#<id> ...}` with identical IDs, order, `device`, `config`, and `default`.

**Mandatory Mode Rules & Runtime Details:**
1. **Strict mutual exclusion**: a step cannot define both `### Target` and `### Mode`; `docker_deploy` steps cannot define `### Mode`.
2. **ID & default constraints**: mode IDs must be non-empty, unique within the step, and never use reserved words `target` or `mode`. At most **one** mode per step may set `default=true`.
3. **`Mode.device === device_ref`**: whenever `device=` is specified, it must match a key in `intro.device_catalog`. Note that older `sensecraft-engine` binaries (`<= 0.0.20`) omit `Mode.device` / `Mode.device_name` from `spec` output and select modes explicitly by `mode_id`, so guide copy must still tell users to select the mode matching their hardware.
4. **Step-level `### Troubleshooting` before the first `### Mode`**: required for `sensecraft-engine package validate` compatibility, alongside per-mode `### Troubleshooting` tables.
5. **`ModeInfo` supported subsections**: each `### Mode` parses `description`, `### Prerequisites`, and `### Troubleshooting`. Put post-step checklists inside the mode body rather than adding a `### Deployment Complete` subheading inside a mode.
6. **Cross-deployer modes work**: a step whose header declares `type=recamera_pro_app` can contain modes whose `config=` YAMLs use different deployers (e.g., `recamera_pro_app` + `recamera_cpp`, or verify modes combining `video_stream` + `http_debug`). `app_collaboration` builds a virtual device per selected mode using that mode's `type`, `config`, `user_inputs`, `inherit_host_from`, and UI renderer.

---

## 4. Avoiding Multi-Preset Copy-Paste Bloat

Audit finding: several multi-preset solutions grew to 800–1,576 lines by copying identical steps, Wiki callouts, and 15-row troubleshooting tables 4–8 times. Follow these rules to keep guides crisp:

1. **Collapse board-only presets first**:
   - Same topology on multiple Docker boxes (J40 / J30 / RK3588 / RK3576 / R2000 Hailo) → **one preset** with `### Target` + `device=` (see `solutions/edge_security/guide.md`).
   - Same topology on `reCamera Pro` + `reCamera 2002` → **one `ai_camera` preset** with `### Mode` + `device=` (see `solutions/crayfish_behavior_recognition/guide.md` and `solutions/recamera_heatmap_grafana/guide.md`).
2. **Put cross-preset comparisons in `description.md`, not repeated in `guide.md`**:
   - Put hardware comparison tables, sizing notes, and shared architecture explanations once in `description.md` (`## Deployment Comparison` / `## 方案对比` and `## Usage Notes` / `## 使用须知`).
3. **Never duplicate identical troubleshooting tables under every target**:
   - Put shared errors (ports, Docker, RTSP, MQTT, common board checks) once in a **step-level** `### Troubleshooting` before the `### Target` list.
   - Keep each `### Target` body to **1 short line** (e.g., `Deploy over SSH to a reComputer RK3588.`). Add a target-level `### Troubleshooting` only when that target has truly unique failure modes.
4. **Respect global step ID uniqueness (first-preset-wins)**:
   - Step IDs (`{#id}`) are resolved globally per guide file. Reusing a step ID across presets is valid **only** when both definitions are byte-identical (intentional shared step).
   - If step text or targets differ at all between presets, give each a unique suffixed ID (`#dashboard_ai_camera`, `#dashboard_rk`), and keep each preset's steps lean rather than pasting 20 lines of boilerplate per step.
5. **Use `target_inherit_from` and `inherit_host_from`**:
   - Downstream Docker steps inherit target method via `target_inherit_from=<upstream_step_id>`.
   - Verify steps (`web_dashboard`, `video_stream`, `http_debug`, etc.) inherit the deployed host via `inherit_host_from: <upstream_step_id>` in their device YAML and `{{deploy.host}}` in URLs — never duplicate host instructions across steps.
6. **Avoid repeating Engineering Wiki callouts**:
   - Link the Wiki once in `solution.yaml` (`intro.links.wiki` — automatically shown in the deploy page header) and at most once per relevant step/completion block, never 20+ times across a single guide.
