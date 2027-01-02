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

Install `ffmpeg` (with `ffprobe`) and run `--scope full` locally before merging or releasing, and always after changing `qa_video.sh` or its tests. GitHub CI has no `ffmpeg`: `demo-video-test` is skipped there but still shows `[PASS]`. To confirm the tests really ran:

```bash
uv run --with pytest pytest skills/author-solution/tests -q   # expect "passed", not "skipped"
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

## 4. Demo Video Rules

This section is the only copy of the demo video rules. Other skills link here.

### 4.1 What counts as genuine

A demo video shows the product running on the device named in its caption, in real time.

| Allowed | Not allowed |
|---|---|
| Crop to the active panel; hide empty sidebars and filter bars | Rebuild, redraw or wrap the UI in a custom page |
| Cut the start and the end of the recording | Cut waiting time, silence or slow responses out of the middle |
| Overlay labels, captions and numbers measured **in the same recording** | Show a latency or FPS that belongs to another run, or that appears before or after the event it describes |
| Feed a prepared clip or synthetic speech as the **input** | Speed up, slow down, loop, reverse, or render UI frames offline |
| Record screen and sound together in one take | Paste a separately captured stream into the video area of a UI recording |

- If the preview in the browser stutters, fix the preview or record the device's own smooth output. Do not present once-a-second snapshots as live video.
- Keep the untouched recording until the video is published, so timing questions can be answered.
- State the device, and say so when the input is a prepared clip, a simulator or test data.
- No internal addresses, serial numbers, account names, real customers or office footage. Look at the browser status bar too: hovering a link shows its address.

### 4.2 What to record

Verify every step, but record only steps that show customer value: calibration and pairing, live detection, voice interaction, dashboards reacting to real events. Skip "Deploy" clicks and progress bars.

| Mode | Shows | Content |
|---|---|---|
| **Mode 1: effect in the UI** | What the customer gets | The real UI, focused on the active panel. Voice: natural cloud speech as the input, never a robotic local voice; the reply is the deployed system's own audio. Home voice gateways use the Home Assistant UI. |
| **Mode 2: device performance** | How much the device can carry | Full-screen streams with a small translucent overlay (at most 6% of the picture). Vision: streams, FPS per stream and in total, latency, GPU/NPU load. Voice: concurrent channels, or end-to-end latency for a single channel. |

Before a Mode 2 recording, stop unrelated services on the device, and restore them afterwards.

### 4.3 Two languages

Deliver `<name>_en.mp4` and `<name>_zh.mp4`. Interface, speech, captions and overlay all match the language. Record each language on the device; for Mode 2 without visible UI text, the same recording may carry two overlays.

- Host videos on the Seeed CDN, never in git. Local `.gif` files are not allowed; use `.webp` for short loops.
- Use the same two videos on the reference design page, the scenario pages that link to it, and slides. Do not create a separate site layout for them.
- In `solution.yaml`, attach both under `intro.gallery[]`:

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

### 4.4 Overlay and encoding

Render a transparent overlay or a cropped still with [`scripts/render_hud.mjs`](../scripts/render_hud.mjs) (needs Playwright; run with `--help` for options). It produces stills only.

```bash
node skills/author-solution/scripts/render_hud.mjs --input hud.html --output hud_en.png
ffmpeg -i raw.mkv -i hud_en.png -filter_complex "[0:v][1:v]overlay=0:0" \
  -c:v libx264 -pix_fmt yuv420p -crf 20 -movflags +faststart -c:a aac -b:a 128k demo_en.mp4
```

### 4.5 Check before publishing

Videos are not in git, so CI never checks them. Run [`scripts/qa_video.sh`](../scripts/qa_video.sh) locally for both languages, once **before upload** and again on **the file downloaded back from the CDN**:

```bash
# Live picture: pass the rate measured for this solution, not the container's 30 fps
bash skills/author-solution/scripts/qa_video.sh demo_en.mp4 --content-fps 15
# The live view is hidden while an alert page is open
bash skills/author-solution/scripts/qa_video.sh demo_en.mp4 --content-fps 15 --static-ok 12.5-22
# Voice or dashboard, no moving picture
bash skills/author-solution/scripts/qa_video.sh demo_en.mp4 --no-live-picture --require-audio
```

It fails on a damaged file, wrong codec, backward timestamps, a black gap, a stall, or a picture running well below the stated rate. A stall is three lost pictures in a row: 0.67 s at 6 fps, 0.27 s at 15 fps. An empty scene with nobody moving also reads as still; confirm it by eye, then list it in `--static-ok`.

The script cannot recognise a faked UI or an edited timeline. Watch the whole video once, and check the contact sheet it writes for loading screens, wrong-language text, internal addresses and unreadable labels.

---

## 5. Test Footage: Finding It and Recording the Licence

### 5.1 Where to look, in this order

1. **Own footage.** Best for people, conflict, falls and any recognisable place. Get written consent from everyone in the picture, and film once for reuse across solutions.
2. **Stock sites**, clip by clip, within the limits below.
3. **Public datasets**, only when the licence covers showing the footage commercially.

Stock site policies, read on 2027-01-01. Read them again before use:

| Site | Use in a detection demo | Why |
|---|---|---|
| [Pexels](https://www.pexels.com/license/) | Neutral scenes only | Commercial use and editing are allowed. Identifiable people "may not appear in a bad light". Its [terms](https://www.pexels.com/terms-of-service/) ban bulk copying, and scraping for machine learning. |
| [Pixabay](https://pixabay.com/service/license-summary/) | Neutral scenes only | Free use and editing are allowed. Its [terms](https://pixabay.com/service/terms/) ban immoral or illegal use, "especially" with a recognisable person, and scraping for machine learning. Clips showing brands or logos cannot be used commercially. |
| [Coverr](https://coverr.co/license) | **No** | Nothing from Coverr may be used to "train, fine-tune, distill or evaluate AI models". Running a detector on a clip and showing the result is too close to evaluation. |
| [Mixkit](https://mixkit.co/license/) | **Not for now** | Unclear: its free licence also depends on an Envato usage policy that could not be read. |

Neutral scenes are, for example, traffic, parking, shelves or people walking by. Never use stock clips for fights, theft, falls, weapons or anything else that shows a person as an offender or a victim; film those yourself with consent that names the role.

Search for the camera position the solution needs (height, angle, distance), not only the topic. Check that the event happens inside the picture, and run the clip through the device before recording.

### 5.2 Deciding whether it can be shown

Read the licence on the **original** source, together with any terms or policy it refers to. A copy on another site cannot grant rights the author did not give.

Check five points, and quote the wording for each one that is restricted:

1. **Commercial use:** may it appear on a product page?
2. **Adaptation:** may it be cropped and have boxes and labels drawn on it?
3. **Redistribution:** may the edited video be hosted on our CDN, and the clip be shipped in a package if the demo needs it?
4. **People:** is there consent, and does it cover how the person is shown?
5. **AI use:** is there any limit on training, evaluating, testing or processing with AI? Our demos run a model on the footage, so a ban on evaluation rules the clip out even when commercial use is allowed.

| What you find | Record as |
|---|---|
| All five points pass, e.g. own footage with consent, or CC0, CC BY, MIT and Apache-2.0 with the notice kept | `allowed` |
| "Non-commercial", "academic", "research only", CC BY-NC, prior approval required, or a ban on evaluating AI models | `denied` |
| No licence, unknown origin, a policy that cannot be opened, or the page and its licence field disagree | `unclear` |

- Only `allowed` footage goes into a new video. Ask the project owner about the other two; do not decide alone.
- A licence covers the author's copyright, not the people shown. Blur readable number plates and faces unless there is consent.
- The licence of a **model** is separate from the licence of the **footage**. Check both.
- CC BY, MIT and Apache-2.0 need attribution: put it in the record below and keep it with the published material.

### 5.3 Recording it

Every video and every screenshot showing third-party material gets one record, written in the same change that adds the file. Use the same fields everywhere:

| Field | Content |
|---|---|
| `media` | The published files that show this material |
| `origin` | `own`, `stock`, `dataset` or `generated` |
| `title` | Name of the clip or dataset, including the file name |
| `source_url` | Page it was downloaded from (not needed for `own` and `generated`) |
| `license` | Licence name as written there |
| `license_url` | Page where the licence was read (not needed for `own` and `generated`) |
| `commercial_use` | `allowed`, `denied` or `unclear`, judged on all five points in 5.2 |
| `checked` | Date the licence was read |
| `note` | Attribution text, consent, limits such as AI use, or what is still open |

- Images inside a solution package: `solutions/<id>/gallery/ATTRIBUTION.md`, one table row per record.
- Demo videos on the website: `media-sources.yaml` next to the reference design's `overlay.yaml` in the content hub, which checks that every demo video has a record.
