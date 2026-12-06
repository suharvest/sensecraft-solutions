# Gallery attribution

## Current state: architecture diagram, four console captures and four behaviour captures

`intro.cover_image` and `intro.gallery[]` in `solution.yaml` reference the architecture
diagram, four DPR-2 captures of the current React console (2026-09-07, see below) and four
1440 x 900 captures from the 2026-09-06 wiring session that show behaviour the newer set
does not cover — a raised alarm banner, a source going offline, the command-receipt ledger
and a compensated write. All are captures of the actual web console taken against a real
backend process with real (simulated) field devices behind it — not drawn, not staged
composites of unrelated screens.

| File | What it is | Referenced? | Origin |
|---|---|---|---|
| `architecture.svg` | Schematic block diagram | **Yes** — `intro.gallery[]` | Drawn for this package, first-party |
| `cover-point-trend-zh.jpg` | Point drawer's 24-hour chart: measured supply temperature, written setpoint and predicted setpoint on one axis | **Yes** — `intro.cover_image` | Screen capture, 2026-09-07, see below |
| `console-point-trend-zh.webp` / `-en.jpg` | The whole point drawer — identity, display settings, output policy and the three-line chart | **Yes** — `intro.gallery[]` | Screen capture, 2026-09-07, see below |
| `console-overview-zh.webp` | Site overview: counts, unacknowledged alarms, 24-hour poll-success and write-readback trends, points by protocol, source cards | **Yes** — `intro.gallery[]` | Screen capture, 2026-09-07, see below |
| `console-topology-zh.webp` | Device topology: source to protocol to device to point, offline sources greyed out | **Yes** — `intro.gallery[]` | Screen capture, 2026-09-07, see below |
| `control-dispatch-readback.png` | Data-service page's command-receipts table: manual setpoint and compressor-enable writes with `protocol_acknowledged` status, requested vs. effective value and actor | **Yes** — `intro.gallery[]` | Screen capture, see below |
| `points-source-offline.png` | Point table with the SDM630 Modbus source stopped mid-capture, its ten points showing `offline` quality while the BACnet source stays `good` | **Yes** — `intro.gallery[]` | Screen capture, see below |
| `alarm-banner-source-offline.png` | Point table with the alarm banner raised: one unrecovered, unacknowledged `source-offline` warning after the SDM630 simulator took `SIGTERM` | **Yes** — `intro.gallery[]` | Screen capture, see the 2026-09-06 wiring session below |
| `control-readback-compensated.png` | Command-receipt ledger with the readback column: matched writes, one mismatched-and-compensated write showing the out-of-band value 99, and the compensation command that undid it | **Yes** — `intro.gallery[]` | Screen capture, see the 2026-09-06 wiring session below |
| `console-overview-v170-zh.png` | v1.7.0 site overview (`@suharvest/ui-kit@0.2.0`): device/point counts, alarm status, 24-hour poll-success and write-readback trends, points by protocol | **Yes** — `intro.gallery[]` | Screen capture, 2026-11-28, see below |
| `control-preview-v170-zh.png` | v1.7.0 single-point control modal at step 2 safety preview (`@suharvest/ui-kit@0.2.0`) | **Yes** — `intro.gallery[]` | Screen capture, 2026-11-28, see below |
| `alarms-center-v170-zh.png` | v1.7.0 Alarm Center (`@suharvest/ui-kit@0.2.0`): active HH/H threshold alarms, history and threshold rules tabs | **Yes** — `intro.gallery[]` | Screen capture, 2026-11-28, see below |
| `alarm-drawer-v170-zh.png` | v1.7.0 alarm detail drawer (`@suharvest/ui-kit@0.2.0`): active HH/H alarm cards with alarm IDs and acknowledge buttons | **Yes** — `intro.gallery[]` | Screen capture, 2026-11-28, see below |
| `prediction-v180-zh.png` | v1.8.0 HVAC Control workspace (`hvac-control` profile): prediction workflow promoted to top-level nav with onboarding links | **Yes** — `intro.gallery[]` | Screen capture on RK3576 running `missionpack-knn:v1.8.0`, 2026-12-03 |
| `system-health-v180-zh.png` | v1.8.0 System Management: human-readable health diagnostics, sorted status summary, collapsible technical details | **Yes** — `intro.gallery[]` | Screen capture on RK3576 running `missionpack-knn:v1.8.0`, 2026-12-03 |
| `system-backup-v180-zh.png` | v1.8.0 System Management (Backup & Audit tab): config backup export/import, reconciliation ledger, command audit receipts | **Yes** — `intro.gallery[]` | Screen capture on RK3576 running `missionpack-knn:v1.8.0`, 2026-12-03 |
| `cover.svg` | Schematic cover drawing | No | Drawn for this package, first-party |
| `dashboard.svg` | Sketch of a dashboard layout | No | Drawn for this package, first-party |
| `recomputer.svg` | Schematic device outline | No | Drawn for this package, first-party |

`cover.svg`, `dashboard.svg` and `recomputer.svg` stay on disk, unreferenced, for history —
each would read as product photography or as a screenshot of a running console if it were
ever wired back in, which would present a drawing as evidence the system has been seen
working.

Licensing: the three unreferenced SVGs and `architecture.svg` are original drawings made for
this package; no third-party asset, brand mark or stock image is included. The six PNG
captures are original screen captures of this repository's own software, taken by the
packaging agent; nothing in them is a third-party asset either.

## Capture inventory (2026-09-06, spark, UTC+8)

| File | Size | Dimensions | SHA-256 | Captured at (local) |
|---|---:|---|---|---|
| `points-overview-running.png` | 152 KB | 1440x900 | `c9faa1d0750b04516edbb5af21e6980601e05914e49a052c30f4ffb603c3d7fc` | 2026-09-06 06:12 CST |
| `access-registration.png` | 64 KB | 1440x900 | `c362311d508bb4d2d7003dbd49031bc859cd5d5ad9b636fa4a01d5a71b7c18e8` | 2026-09-06 06:12 CST |
| `control-dispatch-readback.png` | 179 KB | 1440x900 | `aabe3ef80e771e8737b410de008cb0410fa3184b90d16e5ac60a2b3eb35da178` | 2026-09-06 06:12 CST |
| `points-source-offline.png` | 144 KB | 1440x900 | `b5fd6ef07d679ace77560ae595d15d67352294853623680f55bdf012d451002b` | 2026-09-06 06:13 CST (fault-injected re-capture) |

## How the four PNG captures were taken

- **Where:** the `spark` fleet device (x86_64 Linux, not a customer site), in a disposable
  `git worktree` at `~/b2-screens` off commit `d3046db` of `feature/building-energy`
  (`Solution_HVAC_SmartControl`).
- **What was actually running**, all as bare processes started by the packaging agent, none
  of it Docker: the FastAPI backend (`uvicorn app_server.main:app`) with the production
  frontend build served from it; the detachable protocol simulators from
  `tests/simulators/` — Modbus TCP running the built-in **Eastron SDM630** device profile
  (`--device-profile sdm630`) with a 24-point daily load-curve shape accelerated
  (`--profile-hours-per-second 60`) so the meter's real-time behaviour was visible inside a
  practical capture window, a BACnet/IP device exposing an analog input, a writable analog
  output and a writable binary value, and the amqtt-based MQTT broker used as the northbound
  publish target; the gateway's own built-in MQTT broker for the native data-service page.
- **What is real vs. simulated:** the web console, the point registry, the write/readback
  control path, the command-receipt ledger and every value shown are the product's real
  runtime behaviour. The *field devices* behind that runtime are the repository's own
  protocol simulators, not a physical SDM630 meter or a physical HVAC controller — this is
  disclosed in every caption on these four images and in `solution.yaml`'s per-image
  caption text.
- **Data run duration:** the SDM630 source, the BACnet source and a scripted setpoint
  dispatcher (issuing a new HVAC setpoint write roughly every 45 seconds, alternating
  20–25 °C) ran continuously for at least 15 minutes before any of the four captures were
  taken, so the command-receipt history and the meter's live readings reflect sustained
  operation rather than a cold-started single sample.
- **Capture 4's fault:** the SDM630 Modbus TCP simulator process was stopped
  (`SIGTERM`) immediately before this capture and left down long enough for the gateway's
  existing poll-and-quality-degrade path (5 s poll interval) to mark its ten points
  `offline`; the HVAC BACnet source was left running throughout, which is why it still
  reads `good` in the same screenshot. This exercises the point table's pre-existing
  stale/offline quality states (B2 §3's UI text explicitly reuses this mechanism); it is
  **not** a capture of the new alarm-envelope banner (`frontend/src/shell/alarmBanner.js`)
  or of the control-rollback coordinator (`app_server/services/control_rollback.py`) —
  as of commit `d3046db`, neither is wired into the live sampling or
  prediction cycle yet (see `Solution_HVAC_SmartControl/docs/building-energy-impl-notes.md`,
  §2 "Not wired into the prediction cycle yet" and §3 "Raising them ... is left to the
  cycle-wiring step"), so no screenshot in this package shows a live alarm banner or a live
  rollback event. Capture 3's writes are manual, operator-confirmed commands with a verified
  field readback — real write-and-readback, not a rollback demonstration.
- **No site data:** every host, IP address and identifier visible (`127.0.0.1`, the
  `sdm630-meter` / `hvac-bacnet` source ids, the `b2-admin` demo account) is local-loopback
  or a name created for this capture session. Nothing about a real building, customer or
  network is present, so no redaction was required.
- **Reproduce it:** `tests/simulators/README.md` documents the simulator CLI;
  `tests/simulators/protocols/sdm630.py` is the SDM630 device profile;
  `app_server/adapters/meter_point_templates.py` is the built-in register template
  (`eastron_sdm630_v2`) whose CSV was resolved and fed through the same
  `/api/v1/sources/{id}/discoveries` candidate/confirm flow the console's own Access page
  wizard uses.

Full transcript (commands run, `docker ps` before/after, raw `solutionctl validate` output,
and the original PNGs alongside the ones committed here) is in
`Solution_HVAC_SmartControl/evaluation/runs/2026-09-06-b2-screens/` on the Mac working copy.

## Capture inventory addendum (2026-09-06, spark, UTC+8) — wiring session

| File | Size | Dimensions | SHA-256 | Captured at (local) |
|---|---:|---|---|---|
| `alarm-banner-source-offline.png` | 151 KB | 1440x900 | `c54aeda665b2bfac404ff7f8ffd2e59cf757edc2aa4dced88221300c03f9102a` | 2026-09-06 08:09 CST |
| `control-readback-compensated.png` | 135 KB | 1440x900 | `2d23357c933c55fdc7834f1022bfba29f0bb867cf37c6307be5da510ea5aab8b` | 2026-09-06 08:08 CST |

### How these two were taken

- **Where:** the same `spark` fleet device, in the same disposable `git worktree`
  `~/b2-screens`, this time at commit `4b30192` of `feature/building-energy`
  (`Solution_HVAC_SmartControl`) — the commit that gives the receipts table its
  readback column. Bare processes started by the packaging agent, no Docker; the
  five containers in `docker ps` before and after were identical and untouched.
- **What was running:** the FastAPI backend (`uvicorn app_server.main:app`, port
  18280, `MISSIONPACK_DATA_DIR` pointed at a throwaway directory) with the
  production frontend build served from it; two Modbus TCP simulators from
  `tests/simulators/` — the **Eastron SDM630** device profile on port 15020
  (`--profile-hours-per-second 60`) and a plain writable device on port 15023
  standing in for the HVAC control register.
- **Why a Modbus control register and not the BACnet setpoint:** compensation
  targets are only built for points whose adapter can be restored, and the
  production cycle supplies no BACnet write priority to
  `build_rollback_targets()`, so BACnet points are skipped
  (`app_server/services/prediction_rollback_bridge.py`). A writable Modbus
  holding register is therefore the only shape that exercises a real
  compensation end to end.
- **`control-readback-compensated.png`:** a prediction run with
  `rollback: {enabled: true, settle_seconds: 2.5}` wrote its output to the
  holding register; the register was then changed out of band to `99` by a
  separate Modbus client before the settle window expired. The gateway read the
  point back, found the mismatch, restored the frozen pre-write value, and wrote
  a `mismatch-compensated` readback event against the original command. Both the
  original write and the compensation are visible in the ledger, the latter
  issued by `plugin:prediction:rollback`. Earlier rows in the same capture show
  `verified` writes from cycles nobody interfered with — the two verdicts appear
  side by side because both really happened.
- **`alarm-banner-source-offline.png`:** the SDM630 simulator process was sent
  `SIGTERM`; the source went `offline`, the health/alarm bridge raised one
  `source-offline` alarm, and the shell's 5-second poll of `GET /api/health/latest`
  put it in the banner. Unlike `points-source-offline.png` (an earlier capture of
  the pre-existing per-point quality state only), this one **is** the alarm
  envelope path.
- **What is real vs. simulated:** identical to the first four captures — the
  console, the point registry, the write/readback/compensate path, the durable
  command ledger and the alarm register are the product's real runtime; the field
  devices are this repository's protocol simulators. Every caption says so.
- **No site data:** every host and identifier visible (`127.0.0.1`, the
  `sdm630-meter` / `hvac-ctrl` source ids, the `b2-admin` demo account) is
  local-loopback or created for this session.

Transcript for these two (driver scripts, raw receipts, health payloads, pytest
output) is in `Solution_HVAC_SmartControl/evaluation/runs/2026-09-06-b2-wire-e2e/`.

## 2026-09-07 — crops

`access-registration.png` (since removed, see below) and
`control-readback-compensated.png` (1440 × 900 → 1440 × 866) were cropped to
their content. The other four screenshots already filled their frames and are
byte-identical to before. The gallery order was already correct: console
screenshots first, the architecture diagram last.

## 2026-09-07 — console captures re-taken at DPR 2

`points-overview-running.png` and `access-registration.png` are gone. Both were
1440 x 900 captures cropped afterwards (the Access one down to a 1440 x 346
strip), and both showed a two-source instance that the current console renders
differently.

Their replacements come from the console dashboard branch
(`Solution_HVAC_SmartControl`, `feature/building-energy`, e54dfb1; capture set at
`docs/console-react/dashboard-2026-09-07/`) run against the **e2e fixture site** —
4 protocols, 13 devices, 120 points, two sources deliberately offline. It is a
fixture, not a commissioned building: the values are generated and the alarms and
quality flags are what the fixture seeds.

Captured with Playwright + Chrome at `deviceScaleFactor: 2`, full page. Cropped to
content and saved as JPEG quality 90; nothing inside the frame was altered or
scaled.

| File | Before | After |
|---|---|---|
| `cover-point-trend-zh.jpg` | 3200 x 2400 | 1438 x 742 (the history-chart card only: heading, series selector, legend, axes) |
| `console-point-trend-zh.webp` | 3200 x 2400 | 2000 x 2400 (drawer, blank left column trimmed) |
| `console-point-trend-en.webp` | 3200 x 2400 | 2000 x 2400 |
| `console-overview-zh.webp` | 3200 x 2790 | 3200 x 2760 |
| `console-topology-zh.webp` | 3200 x 2646 | 2480 x 2646 (blank right margin removed) |

The four 2026-09-06 captures kept in the gallery
(`control-dispatch-readback.png`, `points-source-offline.png`,
`alarm-banner-source-offline.png`, `control-readback-compensated.png`) were **not**
re-taken. They are still 1440 x 900 DPR-1. Each shows a scenario that has to be
staged — a simulator killed with SIGTERM, a register changed out of band — and the
fixture site the new captures run against does not stage them. Re-take these when
that scenario runs again.

## 2026-09-09 — English-fixture re-takes of the four 2026-09-06 captures

`points-en.png`, `control-dispatch-readback-en.png`, `points-source-offline-en.png`,
`alarm-banner-source-offline-en.png` and `control-readback-compensated-en.png`
replace the gap noted above: the four 2026-09-06 captures stayed on the English
reference-design page with the UI switched to English but the underlying point
names (`送风温度`, `送风设定`, `回风温度`, `冷水阀开度`) untranslated, since those
names are operator-entered `display_name` fields the console renders verbatim
regardless of UI language.

These five are real screenshots of the actual React console (`frontend/console`
in `Solution_HVAC_SmartControl`, commit `28b9cba`), run against the console's own
mocked-gateway Playwright fixtures (`e2e/fixtures.ts`, `e2e/mocks.ts` — the same
fixture set `screenshots.spec.ts` uses for its tracked `zh`/`en` captures) with
`localStorage.sensecraft.lang = 'en'` and the point `display_name` fields
translated for this capture only (Supply air temp / Supply air setpoint / Return
air temp / Chilled valve position). The alarm banner (`alarm-ahu-01-offline`,
`SOURCE_UNREACHABLE`) and the command-receipt ledger (readback verdicts
`matched`, `mismatched, compensated`, `mismatched, compensation failed`, `not
read back`) are the fixture's existing scenarios, unchanged beyond the name
translation above.

The `offline`-quality point-table state (`points-source-offline-en.png`) is
**not** one of the fixture's existing states: `e2e/fixtures.ts` at `28b9cba`
gives `ahu-01.supply-temp`/`ahu-01.supply-setpoint` quality `good`,
`ahu-02.return-temp` quality `stale`. The capture script for this file
overrides both `opcua-ahu-01` points' `live.quality` to `offline` before
mocking the response — a fixture edit made for this screenshot, matching
the same source (`opcua-ahu-01`) the existing `alarm-ahu-01-offline` alarm
already points at, not a re-run of a live SIGTERM fault injection. No live
backend, no protocol simulators were run for any of the five captures.
Viewport 1440 x 900, `deviceScaleFactor: 2` (2880 x 1800 PNGs, uncropped),
matching the 2026-09-06 captures' aspect ratio.

OCR (`tesseract -l chi_sim+eng`) over all five files finds no Chinese text.
The hits are false positives: single-stroke misreads of hyphens in point
IDs like `ahu-01.supply-temp` and in the ledger's placeholder dashes ("一"),
verified against the rendered screenshots — not exclusively point-ID
hyphens.

## 2026-11-28 — v1.7.0 console captures (`@suharvest/ui-kit@0.2.0`, DPR-2)

Four DPR-2 screenshots of the v1.7.0 React console built with `@suharvest/ui-kit@0.2.0`
from `Solution_HVAC_SmartControl`, branch `feat/si-gateway-all`, commit `5cfac53`.
Captured against `mock_service.py` at viewport `1440x900` with `deviceScaleFactor: 2`
(resulting in `2880x1800` PNGs, uncropped).

| File | Bytes | Dimensions | SHA-256 | Source |
|---|---:|---|---|---|
| `console-overview-v170-zh.png` | 196,937 | 2880 x 1800 | `be8b6ba7916be9d526db15fdbb72b98fa294b7eede656fc6fd56cdc4b8551963` | `01_overview_kit020_2x.png` (`mock_service.py`, `5cfac53`) |
| `control-preview-v170-zh.png` | 411,145 | 2880 x 1800 | `4cbb309db0401f855c12b28960342ee7d96c7c5f762849f2359cd6f064a6486d` | `03_control_preview_kit020_2x.png` (`mock_service.py`, `5cfac53`) |
| `alarms-center-v170-zh.png` | 175,296 | 2880 x 1800 | `8c0831591f41f838bb2c3737688d971822a74388a92b1ffd76abefe8abfa9d95` | `05_alarms_active_kit020_2x.png` (`mock_service.py`, `5cfac53`) |
| `alarm-drawer-v170-zh.png` | 219,978 | 2880 x 1800 | `ea82bfdd9c460e25346f9d4722df2f9e040d75e8357e611dfc776422d8251681` | `06_alarm_drawer_kit020_2x.png` (`mock_service.py`, `5cfac53`) |

## Missing: a photograph of the equipment

There is no picture of the meter, the HVAC unit or the gateway in a plant room
or a control cabinet. Every image on this page is a console screenshot, and the
cover should be a photograph of the equipment on site. It has to be supplied.
