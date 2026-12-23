# Verification & Demo Video Rules

Every solution must pass **automated CLI validation**, **browser visual inspection in `app_collaboration`**, and — where applicable — **real-hardware verification** and **Mode 1 / Mode 2 demo video standards**.

---

## 1. Automated Validation Gate (Mandatory)

Run from the repository root before previewing or opening a PR:

```bash
# Fast offline lints & contracts (second-level iteration)
uv run python scripts/check.py --scope fast

# Full offline CI gate (all linters, unit tests, and solutionctl validate across solutions/)
uv run python scripts/check.py --scope full

# Single-solution validation with dead URL check
uv run --package sensecraft-solutionctl solutionctl validate solutions/<solution_id> --spec-dir spec --check-urls

# Public/closed repo boundary & skills symlink check
sh scripts/public-repo-guard.sh
```

Also inspect the assembled steps and rendered localized guide payload:

```bash
uv run --package sensecraft-solutionctl solutionctl steps solutions/<solution_id> --lang en
uv run --package sensecraft-solutionctl solutionctl steps solutions/<solution_id> --lang zh
```

---

## 2. Browser Visual Verification in `app_collaboration` (Mandatory)

Passing Markdown/YAML validators is **not** enough. Audit evidence showed serious UI regressions (walls of red inline code on screen 1, blank grey cover cards, wrong-language screenshots, raw Markdown leaking onto target cards) that are invisible when reading raw Markdown.

Load your edits in `app_collaboration` using either:
- `skills/preview-solution-content/SKILL.md` (import zip into installed desktop app ≥ 0.6.1), or
- `skills/solution-app-preview/SKILL.md` (`skills/solution-app-preview/preview.sh preview`, pointing `PS_SOLUTIONS_DIR` at your working tree).

Visually inspect **both English (`EN`) and Chinese (`ZH`)** views across all three screens:

| Screen | What to Check Visually |
|---|---|
| **1. Home / Solution Card** | Cover image loads cleanly (real running UI/scene, not blank grey, not SVG/cutout placeholder, not wrong-language screenshot); title, 1-line summary, and `estimated_time` fit cleanly without clipping. |
| **2. Solution Detail Page** | First screen explains user value in 30 seconds (no backend REST paths or internal status codes); `## Usage Notes` / `## 使用须知` and `## Deployment Comparison` / `## 方案对比` extract into their dedicated blocks; gallery images/videos match the active locale (`EN` UI on EN page, `ZH` UI on ZH page) with no repetitive duplicate long screenshots. |
| **3. `Start Deployment` First Screen & Steps** | Preset intro box above Step 1 is short, calm, and beginner-friendly (no giant grey wall filled with red inline-code snippets); collapsed step summaries are 1 concise line; `docker_deploy` steps with multiple boards group cleanly into 2 cards (`Local` / `Remote`) + Device dropdown; `### Mode` steps render as a single dropdown inside one step card; no raw `{#...}` markers, no swallowed `<device-ip>` tags, and no raw Markdown tables/lists leaking onto Target selector cards. |

---

## 3. Real-Hardware Functional Verification (Before `verified: [hardware]`)

Only add `verified: [hardware]` to a preset in `solution.yaml` after completing a real-device end-to-end run:

1. **Pre-flight check**: verify disk headroom, memory, free ports, required peripherals (`/dev/video*`, `/dev/ttyUSB*`, audio devices), and NPU/GPU runtime on the target device.
2. **Official engine path**: deploy through `sensecraft-engine` / `solution-cli` or the desktop app (not manual `docker compose up` workarounds).
3. **Verify real business output**: container `Up (healthy)` is not sufficient — confirm live detections, MQTT payloads, audio responses, dashboard data, or interactive verify-step output on real inputs, and verify logs show the intended hardware backend (no silent CPU fallback).
4. **Separate UI/copy bugs from runtime blockers**: track localization, copy, or layout defects separately so they are fixed without masking functional pass/fail status.

---

## 4. Demo Video Rules (Mode 1 & Mode 2)

### 4.1 Recording Triage: Only Record Informative Steps

**Skip** trivial click-only steps (clicking "Deploy", watching a progress bar, or clicking "Mark Complete").

Record **only** steps that prove customer value or real system behavior:
- **Configuration / commissioning / onboarding**: ROI or counting-line calibration, device pairing, servo/robot commissioning, or dashboard/Home Assistant onboarding with real state transitions.
- **Vision workloads**: real live camera feed or smooth (`15+` fps) annotated inference overlay showing bounding boxes, keypoints, tracking IDs, or counting lines — **never** pass off 1-Hz HTTP JPEG snapshot polling as real-time video.
- **Voice / audio workloads**: natural human speech input + synchronized focused Web UI transcript/response + real system audio output + measured latency/accuracy metrics.

### 4.2 Mode 1 vs Mode 2

| Mode | Purpose | Required Framing & Content |
|---|---|---|
| **Mode 1 — UI / Customer Effect Demo** (`结合界面的效果演示`) | Show end-user workflow and business value inside the real UI | **Focused framing, zero clutter**: crop/hide empty sidebars and filter bars to focus on the active panel.<br>• **Vision**: keep the real Web UI shell (nav, alert counters, status bar) and backfill smooth, strictly forward-only (`has_b_frames=0`, integer-multiple FPS such as `30` fps for a `15` fps source) annotated video into the UI video slots.<br>• **Voice / Audio**: use **natural cloud TTS** (e.g., MiniMax T2A v2 / Volcano TTS via `secret-run` — never robotic `espeak`/local TTS) to simulate human speech input, and **keep the real deployed system's audio output** (e.g., Matcha-TTS / Kokoro / Supertonic) strictly synced with the live transcript/response UI.<br>• **Gateway / Industrial Console**: pre-seed realistic devices and live telemetry points before recording; walk through Overview, Sources, Points Table/Drawer, and Northbound Data Service. |
| **Mode 2 — Hardware Performance & Capacity Demo** (`设备性能与支持路数演示`) | Prove real hardware throughput, concurrency, and latency | **Exclusive benchmark rule**: stop unrelated services/containers on the test device before measuring so GPU/NPU/VPU/CPU and RAM are dedicated to the benchmark; restore them afterwards.<br>• **Vision**: full-bleed multi-stream video base + compact translucent HUD overlay (`<= 6%` screen area, no separate side panel or opaque full-screen summary card) showing concurrent stream count, total & per-stream FPS, inference/pipeline latency, and GPU/NPU/NVDEC utilization.<br>• **Voice / Audio**: clear HUD overlay showing **concurrent channel count** across devices (for multi-channel workloads, with solo-audio focus on the highlighted active channel so audio never overlaps into noise) **or** **single-stream E2E latency** (ms) + stage breakdown (`ASR` / `LLM TTFT` / `TTS TTFA` / `E2E` / `RTF`). |

### 4.3 Mandatory Bilingual Delivery (`_zh` + `_en`) & `gallery` Schema

Produce **two separate localized deliverables** by default — `<name>_en.mp4` (pure English UI, speech/TTS, captions, HUD) and `<name>_zh.mp4` (pure Chinese UI, speech/TTS, captions, HUD):
- Never mix an English UI with Chinese voiceover/HUD (or vice versa) unless the feature explicitly demonstrates cross-lingual translation.
- For **Mode 2**, reuse the exact same sequential base footage and benchmark data; swap only the localized HUD overlay to render both `_en.mp4` and `_zh.mp4`.
- Wire both locales in `solution.yaml` under `intro.gallery[]` (`MediaItem` schema):

```yaml
intro:
  gallery:
    - type: video
      src: https://files.seeedstudio.com/solutions/<solution_id>/demo_en.mp4
      src_i18n:
        zh: https://files.seeedstudio.com/solutions/<solution_id>/demo_zh.mp4
      thumbnail: gallery/demo-cover-en.png
      thumbnail_i18n:
        zh: gallery/demo-cover-zh.png
      caption: Live Demo — Real-Time Detection & Alerts
      caption_i18n:
        zh: 实机演示：实时检测与告警联动
```

### 4.4 Encoding & Video QA Gate

- **Container & codecs**: MP4, H.264 (`libx264`), `yuv420p`, `-movflags +faststart`; AAC (`128k`) audio track whenever audio is present. Host `.mp4` files on Seeed CDN / OSS (never commit large videos or local `.gif` files to git; use animated `.webp` only for compact local preview loops).
- **Forward-only motion**: strictly monotonic forward PTS and content — **never** use reverse (`step=-1`) or ping-pong loops to pad clip duration.
- **Visual & technical QA before publishing**:
  1. Verify `codec_name=h264`, `pix_fmt=yuv420p`, exact target FPS, and non-silent AAC audio when audio is expected.
  2. Zero black intervals (`>= 0.5s`) and zero frozen/polling stalls (full-frame and video-quadrant check).
  3. Inspect a sampled frame strip (e.g., 5 fps) to confirm smooth forward motion, legible unclipped HUD/UI text, and strict locale purity.
