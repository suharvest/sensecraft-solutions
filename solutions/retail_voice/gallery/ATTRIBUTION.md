# Gallery attribution

This gallery is the union of the two packages merged into `retail_voice` on
2026-09-07, one per preset. Every file shared by both was byte-identical, so
nothing had to be reconciled.

Six of the seven files were copied byte-for-byte from
`solutions/smart_retail_voice_ai/gallery/`, the earlier cloud-connected package
for the same hardware. Nothing was regenerated, retouched or re-rendered, so the
provenance below is inherited from that package rather than established here.
SHA-256 of the copies, recorded so a later divergence is visible:

| File | SHA-256 |
|---|---|
| `respeaker.jpg` | `11fed631e50e04c036edaa5a85eb00e78d12f47e06b0b55a94c0b1e5f06cb42a` |
| `rerouter.webp` | `0e42a28031b480f9867a7081af251729c9520ed6bc44fddc33dc835ecc12e95e` |
| `recomputer-rk3576.jpg` | `18c81f01025ecd90844f8d009418657a357928f05c37bfd63433ac4a6a8ed7e4` |
| `architecture.png` | `0635d0f1e7ac393dded8649467a144afca24d9cf57ccb635494c7541726b57f3` |
| `cover.webp` | `f028d0e5392d7276220bdf70aa6062cdcbee3c721d242dbb0d5fd8d50a33315d` |
| `wan_lan.png` | `d86a47574dd2db5fbaf665689c73730f046e44a74f956718547c91441489dcdc` |
| `boot-mode.webp` | `25b34b87ecfca7f4100db9808fbd324e5d60e1e2819a4baa99815b2830e8a32c` |

## What each file shows

- **`recordings-console.webp`** — the SenseCraft Voice recordings console
  (录音管理), showing the transcript list with speaker labels (顾客 A / 店员 B /
  顾客 C / 店长 D), per-record status (中间结果 / 最终结果) and PII placeholders
  ([[NAME]], [[PHONE]], [[LOCATION]]) already redacted. It is the cover and
  leads the gallery — see the 2026-09-08 note below.
- **`architecture.png`** — despite the name, a flat-lay photograph of the actual
  kit: a reRouter CM4, its power supply, a USB cable and a reSpeaker XVF3800.
  No longer the cover (see 2026-09-08 note) but kept in the gallery — it shows
  the hardware, not the software, so it still adds information the console
  screenshot doesn't.
- **`respeaker.jpg`** — Seeed product photography of the reSpeaker XVF3800,
  the array both presets use.
- **`rerouter.webp`** — Seeed product photography of the reRouter CM4.
- **`recomputer-rk3576.jpg`** — official product photography for reComputer
  RK3576-30 (SKU 100052518, family `recomputer_rk3576`), downloaded 2026-09-07
  from the Seeed media CDN:
  <https://media-cdn.seeedstudio.com/media/catalog/product/cache/961a49e1875f8c1f40e5990d74e68365/2/-/2-rk3576.jpg>
  (product page <https://www.seeedstudio.com/reComputer-RK3576-30-p-6815.html>).
  First-party Seeed material. It replaced `voice-web-recordings.png`, an
  admin-console screenshot that showed an empty dataset (all counters zero,
  "No data" table).
- **`cover.webp`** — a reRouter and a reSpeaker on a table in a shop. Not
  referenced by `intro.cover_image` or `intro.gallery` any more; see the
  2026-09-07 note below. The file stays in this directory.
- **`wan_lan.png`**, **`boot-mode.webp`** — wiring and boot-jumper diagrams used
  by the reRouter firmware step in the guide.

The earlier packages' client screenshots were **not** carried over. They were
taken against builds whose pages differ from what these two presets deploy, and
a gallery image that shows a UI the user will not see is worse than no image.
Those files (`edge-client.png`, `edge-client-asr.png`, `edge-client-device.png`,
`rerouter.webp` and the rest of `solutions/smart_retail_voice_ai/gallery/`) no
longer exist in this repository: that package was deleted on 2026-09-08 when it
was merged into this one. The files that this gallery uses were copied before
the deletion and are listed above with their SHA-256.

## Provenance limits

These are Seeed first-party product and setup images as far as the upstream
package records; no third-party dataset or licensed footage is involved, and no
identifiable person appears in any of them. What is **not** established here:
the original photographer, the shoot date, and whether any of them were produced
under a contract with usage limits. Nothing in the earlier packages documented
that, and this file does not invent it. If these images move to a context where
that matters, confirm with whoever produced them.

None of these images is evidence of measured behaviour. Every number quoted on
the solution page comes from the sources cited in `description.md`, not from a
screenshot.

## 2026-09-07 — cover changed

The cover was `cover.webp`, a picture of a reRouter and a reSpeaker on a table
in a shop. Whatever its origin, it does not read as a photograph: the laptop
keys and the shelving behind it do not hold up at full size, and this page
cannot carry a rendered scene as its cover. It is no longer referenced by
`intro.cover_image` or `intro.gallery`; the file stays in this directory.

The cover is now `architecture.png` — despite the name, a flat-lay photograph
of the actual kit (reRouter CM4, power supply, USB cable, reSpeaker XVF3800),
first-party Seeed material, unmodified.

**Still missing (as of 2026-09-07):** a photograph of the kit installed at a
counter, and a console screenshot showing real transcripts. The client
screenshots that used to sit in `solutions/smart_retail_voice_ai/gallery/`
showed an empty transcript list; that directory was deleted on 2026-09-08 and
nothing here depends on it.

## 2026-09-08 — cover changed again, to a real console screenshot

`architecture.png` is a photograph of the hardware kit, not of the software.
It doesn't tell a reader what the demo does — retail voice transcription —
without reading the caption. This is not a documented rule in this repository
(`skills/author-solution/SKILL.md` asks for a dashboard cover with real data,
but does not itself ban hardware or architecture photos elsewhere); it is the
editorial call made for this page, on the request that a cover here show the
software rather than the box it ships in.

The cover is now `recordings-console.webp`: the SenseCraft Voice recordings
console (`sensecraft_voice/sensecraft-voice-web`, page `/recordings`),
captured at 3200×2000 px (1600×1000 CSS viewport, device scale factor 2) with
Playwright, using the repository's own `scripts/shot-recordings.mjs` fixture
data adapted for a higher-resolution capture
(`scripts/shot-cover.mjs`, not committed to that repo — a one-off local
script). SHA-256: `5e48deb5dbc746e77bd44d6d0d4788ce010fd3edb2a0de158d104426141d8317`.

Source of the on-screen content:
- The console itself was run locally (`npm run dev`) against the current
  `sensecraft-voice-web` frontend source, so the chrome, layout and Chinese
  copy come from the real codebase, not a mockup. This capture was not
  checked against the specific pinned image digest this solution's server
  stack deploys — if that digest is ever behind the repository's `main`,
  the screenshot could show a UI slightly newer than what a deployment
  currently runs.
- The table rows are not real customer recordings, and no PII-redaction
  pipeline ran over them. Per the source script's
  own comment, the backend API was stubbed with `page.route()` so the
  screenshot "不依赖真实环境，也不会把真实 PII 截进图里" (doesn't depend on a
  real environment and doesn't capture real PII into the image). No live
  microphone, no real store, no real customer or employee is behind any row.
  The transcript text is placeholder retail dialogue the fixture authors
  wrote for this purpose, with `[[NAME]]`, `[[PHONE]]`, `[[LOCATION]]` already
  in the redacted placeholder form the real pipeline produces after PII
  removal — i.e. the redaction *format* shown is real, the *conversations*
  are not.

`architecture.png` stays in the gallery (see "What each file shows" above) —
it still documents the physical kit, just no longer as the cover.

## 2026-09-09 — recordings-console-en.webp (English fixture)

`recordings-console-en.webp` is the English-fixture equivalent of
`recordings-console.webp`. Real screenshot of the same SenseCraft Voice
recordings console (`sensecraft_voice/sensecraft-voice-web`, page
`/recordings`), run locally (`npm run dev`) against the current frontend
source with `localStorage.sensecraft.lang = 'en'`. The backend API is
stubbed via `page.route()`, same approach as the repository's own
`scripts/shot-recordings.mjs` (not committed to that repo: a one-off local
script, `shot-recordings-en.mjs`, adapted from it for this capture only).

The fixture data — device names ("Store terminal N"), speaker labels
("Customer A" / "Clerk B" / "Customer C" / "Store manager D") and
transcript text — is placeholder retail dialogue translated from the
Chinese fixture in `shot-recordings.mjs`, with the same `[[NAME]]`,
`[[PHONE]]`, `[[LOCATION]]` redaction placeholders the real pipeline
produces. No real device, store, customer or employee is behind any row;
no live microphone.

Captured at 1280 x 960 CSS viewport, `deviceScaleFactor: 2` (2560 x 2622
PNG, full page). OCR (`tesseract -l chi_sim+eng`) finds no Chinese text;
the handful of hits are misreads of UI icon glyphs and the volume-slider
dashes, verified against the rendered screenshot.

## 2026-12-23 — dialogue-console-live.webp (verified Mode 1 demo frame)

`dialogue-console-live.webp` (1280×720) is a clean 16:9 frame extracted at `t=28.0s`
from the verified Mode 1 English demo video (`retail_voice_orin_nx_demo_v3_en.mp4`,
published on Seeed CDN as
`https://files.seeedstudio.com/ReferenceDesign/landpage_asset/retail_voice/retail_voice_orin_nx_demo_v3_en-d7225da6.mp4`).
It shows the SenseCraft Voice dialogue mode UI with speaker-separated transcripts,
automatic `[[PHONE]]` PII redaction highlight, and live audio waveform bar in a
clean 16:9 layout suitable for solution cards. `recordings-console.webp` remains
in `intro.gallery[]` immediately after it.

## MinIO server image

The server stack stores audio in MinIO, licensed under the GNU AGPL v3.

- Image: `sensecraft-missionpack.seeed.cn/solution/minio:RELEASE.2025-09-07T16-13-09Z`.
  An unmodified copy of the official `minio/minio` image of that release for
  linux/amd64 and linux/arm64. MinIO no longer offers it for download.
- Platform digests, unchanged from the official image: amd64
  `sha256:a1a8bd4ac40ad7881a245bab97323e18f971e4d4cba2c2007ec1bedd21cbaba2`, arm64
  `sha256:9966a92a734f9411e32f4f41d7d9d826fcdc0f68c4e20b70295bd4e7c11f8a2f`
- Source code of this release: https://github.com/minio/minio/tree/RELEASE.2025-09-07T16-13-09Z
- The licence text is in the image at `/licenses/LICENSE`
