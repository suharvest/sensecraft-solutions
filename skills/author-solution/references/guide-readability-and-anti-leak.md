# Deployment Guide Readability & Anti-Leak Rules

This checklist codifies the verified failure patterns from the 60-solution readability audit and aligns authoring with both current linters (`scripts/ci/*`) and upcoming CI Guide Lint checks. Every new or updated solution must satisfy all rules below before PR submission.

---

## 1. Zero Internal Engineering / QA Artifact Leaks (P0 — Hard Ban)

User-facing files (`guide*.md`, `description*.md`, `solution.yaml`, and visible `devices/*.yaml` labels/descriptions) are read by end users and solution integrators, never internal engineers. **Never leak**:

| Category | Forbidden Patterns / Examples | What to Do Instead |
|---|---|---|
| **Internal engine & packaging jargon** | `release hooks`, `deployer`, `release-state/`, `solution YAML`, `devices/deploy.yaml`, `provisioning-station` / `provisioning station`, `solutionctl`, `sensecraft-engine`, `SenseCraft 技能工具`, `prune-stale`, `M7/M8`, `暂存契约`, `可审查契约`, `发布顺序`, `15 分钟看护`, internal legacy compat notes (`jetson_worktime`) | Describe the user-visible action or UI button ("Click **Deploy**", "Edit `/opt/<app>/config.yaml`") |
| **Internal QA / legal / debug notes** | `licence not cleared`, `acceptance blocked` / `验收受阻`, `Draft` / `草稿` / `0.1.0-draft`, `目前未修`, `cat-remote`, `mock hub`, `fixture` / `fixture data`, `AISHELL-1`, `UI chrome`, `/tmp/claude-...`, `._*` macOS AppleDouble artifacts, `"Report it to us"` / placeholder support lines | Remove completely; never ship solutions whose models/images are legally uncleared or unpushed |
| **Unverified / unmeasured disclaimers** | `未实测`, `待测`, `需核实`, `理论值`, `外推`, `untested`, `unmeasured`, `not yet verified` (`lint_untested_wording.py`) | Measure it or give the user an actionable verification check |
| **Fake partners & private links** | `contact@example.com` / `example.com` fake partners, private 404 simulator repos (`tests/simulators/`, `r14_capacity_soak.py`), HuggingFace commit hashes, `-review` tags, `assets/evidence/` acceptance reports | Use only real verified partners and live public URLs |
| **Personal repos & registries** | Personal GitHub or Docker Hub accounts (`suharvest`, `Love4yzp`, `xr686`, `bleaaach`, `biancayoung`, `chenduola6`, `harvestsu`, etc.) | Publish and reference official `Seeed-Studio` / Seeed org repositories and registries |
| **Dev/test artifacts & unfinished prototypes** | `tests/`, `test/`, `node_modules/`, `.venv/`, `.pytest_cache/`, `uv.lock`, `package-lock.json`, `._*`; directories under `solutions/` missing `solution.yaml`, `guide.md`, or `guide_zh.md` | Keep unfinished prototypes outside `solutions/`; every `solutions/<id>/` directory **must** have `solution.yaml`, `description.md`, `description_zh.md`, `guide.md`, `guide_zh.md` |

---

## 2. No Wall-of-Code & Clean `Start Deployment` First Screen

Real browser inspection of `app_collaboration` shows that the text between `## Preset:` and `## Step 1:` renders as a prominent box on the **`Start Deployment` first screen** before the user even sees Step 1.

- **Keep Preset intro concise and scannable**:
  - 1–2 plain sentences on what this preset deploys and who it is for.
  - Compact bullet list or table of required hardware/prerequisites (no wall of red inline-code snippets such as port lists, `extra_hosts: ["host.docker.internal:host-gateway"]`, internal REST endpoints `PUT /system/...`, `X-CSRF-Token`, or `--host 0.0.0.0` flags).
- **Keep Step summary to 1 sentence**:
  - Text between `## Step N:` and the first `###` renders inside the collapsed step header card. Limit to **≤60 Chinese characters / ≤120 English characters** — state only what this step does and what success looks like.
- **No >40-line inline scripts or 64-char SHA256 digest walls in `guide*.md`**:
  - Never paste long migration/rollback/upgrade Bash or Python scripts (`>40` lines), massive single-line `docker inspect` scripts, or raw 64-character SHA256 hashes into user-facing guides.
  - Automate required install/upgrade logic inside `devices/*.yaml` (`actions.before` / `actions.after`) or `assets/scripts/`, and link deep operator runbooks on `wiki.seeedstudio.com`.
- **Never tell users to work around UI bugs with manual `curl` + `X-CSRF-Token` or editing `solution.yaml`**: fix the deployment config or app instead.

---

## 3. Mandatory Beginner Prerequisites (Top of Every Preset)

Every preset must clearly state prerequisites before Step 1 (or in Step 1's `### Prerequisites` / `### 前置条件`) so beginners and new developers do not hit silent blockers:

1. **Exact Hardware & Account Requirements**:
   - List every required device and quantity — must match `intro.presets[].device_groups` and the steps in `guide*.md` (e.g., if Step 3 needs 2 LoRa nodes, BOM must list 2).
   - State required third-party accounts, API keys, or cloud tokens AND **explicitly explain where to get or generate each key/secret** (never say "enter the admin access key" without saying where it comes from).
2. **Default IP, SSH Enablement & Credentials**:
   - **reCamera 2002**: USB default IP `192.168.42.1`; Ethernet/Wi-Fi IP from router; how to enable SSH on the device Security page; consistent default credentials (`recamera` / current password).
   - **reCamera Pro**: LAN HTTPS port `443`, web console user `admin` (distinct from SSH), and whether an App Center app must be pre-installed.
   - **reComputer (Jetson / RK / R11 / R20)**: LAN IP or mDNS hostname, default SSH user (`recomputer`), and reminder to use the device's current SSH password.
3. **Realistic `estimated_time` & Resource Requirements**:
   - `intro.stats.estimated_time` must match real first-deploy duration (including model download or TensorRT engine build). Never put `10min` on the card while the guide warns first startup takes `15–30 min` (enforced by `lint_content_consistency.py`).
   - State free disk space (e.g., `≥ 20 GB` for LLM weights, `≥ 6 GB` for vision stacks), RAM/VRAM, and driver/runtime requirements (`JetPack 6.x` + `nvidia-container-toolkit`, `librknnrt.so` version, `HailoRT` version, `mosquitto-clients`, or Linux `udev` rules if needed).
4. **Restricted-Network / CN Mirror Hint**:
   - Whenever models download from HuggingFace, include the `HF_ENDPOINT=https://hf-mirror.com` hint for users in China (and ensure scripts honor `HF_ENDPOINT` rather than hardcoding `huggingface.co`).

---

## 4. Executable Commands, Internal Consistency & Safe Defaults

1. **Directory Context + Restart Command for Every Config Edit / Log Check**:
   - Never write bare `docker compose logs` or `edit config.yaml` without telling the user **where** the deployed files live on the target machine (matching `docker_remote.remote_path`, e.g., `cd /opt/<project>` or `cd ~/my_solution`).
   - Never print a generated password, token or key in a deployment step: the log is kept and shared. Print the command that reads it, for a local deployment and with `ssh <user>@<host>` in front for a remote one. Checked by `scripts/ci/lint_secret_output.py`.
   - Always include the apply/restart command after editing compose or `.env` files: use **`docker compose up -d <service>`** (not `docker compose restart`, which does not reload compose/env changes).
2. **Never Put `localhost:` in a Remote Target**:
   - Remote target instructions, post-deploy URLs, and troubleshooting must use `http://\<device-ip\>:<port>` (in Markdown prose) or `http://{{deploy.host}}:<port>` (in `devices/*.yaml`), never `http://localhost:...`.
3. **Never Set `ha_local` as `default=true`**:
   - Home Assistant local Docker requires Linux host networking and fails on macOS and Windows. Always default Home Assistant steps to `ha_remote` (or remote target).
4. **Zero Hard Blockers or Self-Contradictions**:
   - Cross-check all port numbers (e.g., Vision Chat `8002` vs Text Chat `8001`), step references (`Step 1` / `Step 2`), container counts, model names (`Qwen3.5-4B` vs `Qwen3-4B-AWQ`), GPIO numbers (never mix SG2002 Linux sysfs GPIOs with ESP32-S3 GPIOs), and preset capabilities (never tell a preset that lacks on-device face recognition to verify with face unlock).
   - Never ship a guide pointing to an un-built/un-pushed Docker image, a missing model download URL, or an unspecified git branch/tag.

---

## 5. Language & Asset Hygiene

1. **Strict EN / ZH Separation**:
   - Zero stray Chinese characters in English `description.md` / `guide.md` / English `solution.yaml` fields.
   - Zero untranslated English template headers (`Troubleshooting`, `Symptom`, `Cause / fix`, `Issue | Solution`, `What you'll get`, `Requirements`, `Prerequisites`, `Wiring`, `Deployment Complete`) in `guide_zh.md`.
   - Use canonical Chinese terms: `套餐` (not `预设` / `套餐预设` / `Preset`), `可部署方案` (not `参考设计`) — enforced by `lint_content_consistency.py`.
2. **Match Media UI Language to Page Language**:
   - English pages must show English UI screenshots/videos; Chinese pages must show Chinese UI screenshots/videos.
   - Use `src_i18n: { zh: ... }` and `thumbnail_i18n: { zh: ... }` on `intro.gallery[]` items in `solution.yaml`, and localized image paths in `description_zh.md` / `guide_zh.md`.
   - Never commit placeholder strings (e.g., `[[NAME]]`), duplicate repetitive long screenshots, blank grey covers, or raw SVG schematics as `cover_image`.
3. **Asset & Link Contracts**:
   - No local `.gif` files (`lint_no_local_gifs.py`) — convert to animated `.webp` or host on Seeed CDN (`files.seeedstudio.com`).
   - No relative `docs/*.md` links in `description*.md` / `guide*.md` (`lint_solution_content.py`).
   - Escape angle-bracket placeholders in prose (`http://\<device-ip\>:8080`), never inside backticks or code fences (`` `http://<device-ip>:8080` ``).

---

## 6. Step Headings: Pure Software Steps vs `### Wiring`

`packages/sensecraft-solution-spec/src/sensecraft_solution_spec/markdown_parser.py` recognizes four special H3 subsections (`Prerequisites`/`前置条件`, `Wiring`/`接线`, `Troubleshooting`/`故障排查`/`故障排除`, `Deployment Complete`/`部署完成`). Any other H3 heading inside a Step is valid and renders cleanly inside `section.description` (only orphan **H2** headings are rejected).

- **Use `### Wiring` / `### 接线` ONLY for physical hardware connections** (power, USB, Ethernet, PoE, camera cables, sensors, GPIO wiring).
- **Pure software / Docker / cloud / dashboard / preview steps MUST NOT use `### Wiring` / `### 接线`**:
  - Put OS, Docker, port, disk, driver, and account requirements in **`### Prerequisites`** / **`### 前置条件`** (renders above the step body as "Before You Start / 开始之前").
  - Put software setup steps or verification checklists in the step body or under **`### What to check`** / **`### 部署步骤`** / **`### 检查内容`** (H3).
  - Put post-deploy URLs, first-login actions, and next steps in **`### Deployment Complete`** / **`### 部署完成`** (using `####` H4 for sub-topics).
  - Put recovery actions in **`### Troubleshooting`** / **`### 故障排查`** (2-column Markdown table with clean headers).
