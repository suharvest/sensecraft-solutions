# AGENTS.md — Working Guide for AI Agents Assisting SenseCraft Solution Users

This repository holds **open-source solution content** (`solutions/`), the **machine-readable contract** (`spec/`), and **authoring & validation tooling** (`packages/`, `skills/`, `scripts/`). The deployment engine lives in closed-source `app_collaboration` and ships as:

- **`sensecraft-engine`** — standalone CLI binary (`curl -fsSL https://sensecraft-statics.seeed.cc/solution-app/engine/install.sh | sh -s -- --with-content`). Default agent deployment path (`skills/solution-cli/SKILL.md`); no desktop app or Python needed.
- **SenseCraft Solution desktop app** (`provisioning-station`) — only needed for local content preview (Part A), app-only REST flows (`skills/deploy-solution/SKILL.md`, `skills/solution-cli/references/app-only.md`), and legacy `solutionctl deploy` / `manage` / `stage`.

## Five user roles, five workflows

Identify the user role first and load the matching skill — do not mix workflows.

| Part | User role | Typical need | Primary skill / entrypoint |
|---|---|---|---|
| **A** | Operations / AE / marketing | Edit copy or assets and **preview locally** in the app | `skills/preview-solution-content/SKILL.md` (dev app: `skills/solution-app-preview/SKILL.md`) |
| **B** | End user deploying with an agent | "One-click deploy a solution", hardware BOM, verify steps | `skills/solution-cli/SKILL.md` (`sensecraft-engine`); HTTP fallback: `skills/deploy-solution/SKILL.md` |
| **C** | DevOps / CI / scripted | Headless batch deploy, CI automation, offline staging | `skills/solution-cli/references/deploy.md`, `offline.md`; legacy: `skills/author-cli/SKILL.md` |
| **D** | DevOps / agent operating devices | Active apps, container ops, OTA, factory restore, content updates | `skills/solution-cli/references/device-management.md`, `app-only.md` |
| **E** | Solution author / AE | Author/update a solution, validate, and open a PR | `skills/author-solution/SKILL.md` + `scripts/check.py` + `CONTRIBUTING.md` |

## Available skills (single authoritative source: `skills/`)

All repo skills live under `skills/<name>/SKILL.md`. Both `.claude/skills` and `.agents/skills` symlink to `../skills` (enforced by `scripts/public-repo-guard.sh` and `scripts/check.py`; Windows requires `git config core.symlinks true` or reading `skills/` directly).

| Skill | Load it when… |
|---|---|
| `solution-cli` | Consulting, hardware BOM selection, installing `sensecraft-engine`, deploying, monitoring, `verify_required`, device ops, troubleshooting. |
| `author-solution` | Creating or refactoring a solution from source material (reproduce → validate → document). |
| `author-cli` | Offline authoring CLI (`solutionctl validate` / `steps` / `export`) and legacy headless `solutionctl`. |
| `solution-copywriting` | Polishing intro / guide copy (after running `scripts/check.py --scope fast`). |
| `preview-solution-content` / `solution-app-preview` | Local preview in the installed desktop app (≥ 0.6.1) or local dev app checkout. |
| `deploy-solution` | Compatibility path via an already-running desktop app's HTTP API. |
| `prepare-*` / `integrate-jetson-solution` | Preparing deploy artifacts (`docker-images`, `deb-package`, `esp32-firmware`, `himax-firmware`, `recamera-nodered`, Jetson `docker_remote`). |
| `extend-vision-solution` | Extending vision solutions across edge platforms; multi-device source repository layout, template, and check script. |

> **Using `solution-cli` without cloning:** install via desktop app (**Settings → Advanced → AI agent skill**), `npm install -g @seeed-studio/solution-cli && solution-cli install --agent <doubao|claude|codex|all>`, or copy `skills/solution-cli/` into your agent's skills directory.

---

## Core content contracts (5-layer model & single-key binding)

- **5-layer model:** `1. Scenario` (hub/nav) → `2. RD` (`solutions/<id>`, one concrete verifiable outcome) → `3. Preset` (split **only** by wiring/deployment topology, never by chip/SKU) → `4. Role Slot` (`intro.presets[].device_groups[].options[]` + `purchase.require`, see [`docs/product-family-contract.md`](docs/product-family-contract.md)) → `5. How` (derived from `guide.md` step `type=` and `input_requirements`/`output_interfaces` — do not hand-add redundant derived fields).
- **`Target.device === device_ref`:** `intro.device_catalog` keys, `device_groups[].options[].device_ref`, `default`, and `guide.md` `### Target` `device=` attributes share the exact same key (`family_id` from `spec/product-family-manifest.json`, or `generic_*`/`external_*`).
- **Guide grammar & Target/Mode exclusivity:** see [`spec/CONTRACT.md`](spec/CONTRACT.md) and [`docs/guide-heading-keywords.md`](docs/guide-heading-keywords.md) (`### Target` for `docker_deploy`/`recamera_cpp`, `### Mode` for non-Docker variants, strictly mutually exclusive per step).

---

## Part A — Edit copy & local preview

Use `skills/preview-solution-content/SKILL.md` (installed desktop app ≥ 0.6.1) or `skills/solution-app-preview/SKILL.md` (local dev app).

- **Preview vs. release boundary (strict):** preview is local-only and never runs git ops, edits `bundled_hashes.json`, or triggers OTA. Publishing is a separate signed release flow (`RELEASE_STATUS.json` + `scripts/generate_solution_manifest.py --publish-artifact-dir DIR --no-upload` before `--upload-signed` + reviewed `solutions/bundled_hashes.json` refresh).

## Part B — AI-driven deployment

- **Default (`sensecraft-engine`):** load `skills/solution-cli/SKILL.md` and `skills/solution-cli/references/deploy.md` (`content pull` → `solution list` → `deploy-info` → `deploy --detach` → `status` / `logs` → `verify.md`).
- **Desktop app HTTP fallback:** load `skills/deploy-solution/SKILL.md` (`/api/solutions/{id}/deploy-info` → `/api/deployments/start` → poll status → `/summary`).

## Part C — DevOps / CI / scripted & offline deployment

- **Default (`sensecraft-engine`):** see `skills/solution-cli/references/deploy.md` (`--params body.json --yes --detach --skip-verify`, exit codes `0`–`5`) and `offline.md` for air-gapped bundles.
- **Legacy (`solutionctl` / `provisioning-station`):** see `skills/author-cli/SKILL.md`.

## Part D — Device operations

- **Default (`sensecraft-engine`):** `sensecraft-engine docker`, `content`, `schema`, and `api` (`skills/solution-cli/references/device-management.md`).
- **App-only endpoints** (exit `4` / `requires_desktop_app`): use desktop app or `provisioning-station serve --headless` per `skills/solution-cli/references/app-only.md`.

## Part E — Authoring & submitting a new solution

Human-facing guide: [`docs/AE-提交指南.md`](docs/AE-提交指南.md). Workflow: **author → validate → preview → PR**.

1. **Author:** load `skills/author-solution/SKILL.md` (plus matching `prepare-*` and `skills/solution-copywriting/SKILL.md`). Keep flat layout (`solution.yaml`, bilingual `description*.md`/`guide*.md`, `devices/`, `assets/`, `gallery/`), ≥1 verify step per preset, `readiness/<id>.yaml` with the installed AI models and known issues (see [`docs/readiness.md`](docs/readiness.md)), host large binaries on CDN.
2. **Validate (single CI entrypoint — `scripts/check.py`):**
   ```bash
   uv sync --all-packages
   uv run python scripts/check.py --scope fast               # offline linters & contracts
   uv run python scripts/check.py --scope full               # full offline CI gate (linters + tests + solutionctl validate)
   uv run python scripts/check.py --check solutionctl-network # dead URL check
   sh scripts/public-repo-guard.sh                           # open/closed boundary & skills symlink guard
   python3 scripts/ci/check_engine_load.py                   # load every preset with the installed engine, no deployment
   uv run --package sensecraft-solutionctl solutionctl validate solutions/<id> --spec-dir spec --check-urls
   ```
   Run `--scope full` locally with `ffmpeg` installed before merging or releasing: GitHub CI has no `ffmpeg`, so `demo-video-test` is skipped there but still shows `[PASS]`. Demo videos live on the CDN, not in git, so check each one locally with `qa_video.sh` before upload and again on the file downloaded from the CDN ([rules](skills/author-solution/references/verification-and-demo-video.md#45-check-before-publishing)).
3. **Preview & Submit:** verify on real hardware before `verified: [hardware]`; submit one solution per PR with DCO sign-off (`git commit -s`; see [`CONTRIBUTING.md`](CONTRIBUTING.md)).

---

## Non-negotiable rules (all workflows)

- **Credentials:** never invent SSH hosts, usernames, passwords, or device params — always ask the user, and redact passwords as `<REDACTED>`.
- **Destructive operations:** confirm before `--replace-existing`, container/app `update`, `restore`, `action: stop`, or cancelling an in-flight deployment.
- **Context budget:** prefer compact endpoints/commands (`deploy-info`, `status`, `summary`, `active`); fetch filtered `logs` only after a failure.
- **Language:** pass `lang=zh` / `--lang zh` when the user speaks Chinese.
