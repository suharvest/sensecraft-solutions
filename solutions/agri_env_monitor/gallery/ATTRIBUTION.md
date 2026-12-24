# Gallery attribution

## architecture.svg (cover image)

Drawn for this solution. Wordless apart from product and protocol names, which
are identical in English and Chinese, so one asset serves both guides.

It is a diagram, not a screenshot of a running system.

## offline-acceptance.svg

Drawn for this solution. Shows the offline acceptance scenario: the M2 gateway
running its built-in ChirpStack as the network server, the bridge and Home
Assistant on a local host, and no WAN link.

Same caveat: a diagram, not a screenshot.

## Pending: Home Assistant dashboard screenshot (superseded 2026-09-07)

**Both gallery images are placeholders for the screenshot that should lead this
page.** The local smoke run (2026-09-05) produced the entity set the dashboard
draws — 15 entities across 3 devices, verified through the Home Assistant REST
and WebSocket APIs — but it captured API responses and container logs only
(`evaluation/runs/2026-09-05-smoke/raw/`: `api_states_after_replay.json`,
`api_states_after_offline.json`, `ha_devices.json`, `notifications.json`,
`bridge_availability.log`, `docker_compose_ps.txt`). No screenshot was taken.

To replace these: run the stack, import
`assets/homeassistant/agri_env_dashboard.yaml`, and capture the overview view.
Any screenshot that goes on this page must come from a real run — a mock-up
would misrepresent what the dashboard shows. Until then the diagrams stand in.

**Superseded 2026-09-07**: this section described the placeholder state as of
2026-09-05. It has since been replaced by real screenshots and a GIF from a
Docker replay run — see "2026-09-07 real local run" below. `architecture.svg`
is kept as the cover image (architecture diagram, not a screenshot);
`offline-acceptance.svg` is no longer referenced by the gallery.

## measurementId table — licence unconfirmed

`assets/config/measurements.yaml` maps SenseCAP `measurementId` values to Home
Assistant entity semantics. The `id -> physical quantity` half of that mapping
was read out of the SenseCAP decoder sources:

> https://github.com/Seeed-Solution/SenseCAP-Decoder
> commit `d0a234205fb9574dd03abd49561b60c243c0d1e3` (2026-04-09)

**That repository has no LICENSE file** and its README has no licensing section.
The only licence declaration anywhere in it is a third-party contributed file
header that reads `@license Unlicensed for internal use`
(`S2100/datacake/SenseCAP_S2100_Datacake_Decoder.js:1-8`). So the licence for
the decoder sources is **unconfirmed**.

What this package does about it:

- No decoder JavaScript is copied into this repository. Only the factual
  `id -> quantity` correspondence is used, with the decoder source file and
  line number cited on each entry in `assets/config/measurements.yaml`.
- The `device_class`, `unit_of_measurement` and `state_class` columns are not
  from the decoder at all — they were chosen against the Home Assistant sensor
  documentation.
- Presets 2 and 3 ask the operator to install the decoder into their own The
  Things Stack payload formatter or ChirpStack device-profile codec. The guide
  links the upstream repository rather than redistributing it.

**Open item:** distributing the decoder with a solution requires a licensing
decision from Seeed. Confirm it before this package ships the decoder itself
rather than linking to it.

## 2026-09-07 real local run — screenshots replace the placeholders above

Ran the actual `agri-env-monitor` stack (upstream project at
`~/project/agri-env-monitor`, not yet merged into this package) on the local
Mac: `docker compose -p agri-env up -d --build` from `deploy/docker-compose.yml`
brings up `agri-env-homeassistant` (`ghcr.io/home-assistant/home-assistant:stable`,
pinned digest per that repo's compose comment), `agri-env-mosquitto`
(`eclipse-mosquitto:2.0.20`) and `agri-env-bridge` (local build,
`agri-env-bridge:0.1.0`) on ports 18123/18883 (8123/1883 were already used by
other local containers). HA onboarding was reset (removed
`.storage/{auth,auth_provider.homeassistant,onboarding,http.auth}` inside the
container's `ha-config` volume, since the account created during the
2026-09-05 smoke run had no recorded password) and redone fresh with a new
admin account; MQTT integration was added by hand through the UI after the
scripted `tools/ha_bootstrap.py` MQTT flow step failed (`Invalid flow
specified`) — onboarding/user/core_config/integration steps all completed
via the script, only the MQTT config-entry flow needed the manual fallback.
Data is `tools/replay.py --source all` publishing the repo's own
`tests/fixtures/{sensecap_cloud_uplink,ttn_uplink,chirpstack_uplink}.json`
messages over MQTT to the bridge — the same fixture used in the
2026-09-05 smoke run, not synthetic invented values. The bridge decodes them
into HA MQTT-discovery sensors under `sensor.sensecap_<eui>_<measurement>`.

A "农业环境监测" dashboard was created in this HA instance from
`assets/homeassistant/agri_env_dashboard.yaml` (raw YAML config editor,
pasted verbatim) — three views: 总览 (overview cards), 趋势 (history-graph
cards), 告警 (automation list). `assets/homeassistant/automations.yaml` was
installed via `docker cp` into `/config/automations.yaml` and reloaded through
the automation reload API, giving the four threshold automations
(`agri_env_soil_moisture_low/recovered`, `agri_env_air_temperature_high/
recovered`) real entities to render.

- `ha-overview-local-20260907.jpg` — 总览 tab after a fresh `replay.py --source
  all` run: real decoded values for all three fixture devices (SenseCAP
  `2CF7F1C0000000AA/BB/CC`) — air temp/humidity/CO2, soil temp/moisture/EC,
  hourly rainfall, and per-device battery. Not a mock-up; every number came
  through the bridge from the MQTT payload the fixture defines. macOS host:
  Apple M4 (arm64), Docker Desktop 28.0.4.
- `ha-history-graph-local-20260907.jpg` — 趋势 tab, `history-graph` cards for
  air temp/humidity (24h), soil (24h) and rainfall (7d), captured right after
  a replay so the legend shows live current values (38.5 °C / 59.9% / 612 ppm
  etc.) rather than "不可用". The graph lines themselves are flat/short because
  this is a single replay burst, not a real multi-hour deployment — the
  legend values are the evidence, not the sparkline shape.
  技术页 wiki 缺图预留位可直接复用这张替换后续真实长时段曲线。
- `ha-alert-triggered-local-20260907.jpg` — HA notification panel (bell icon)
  showing "空气温度过高: SenseCAP 2CF7F1C0000000AA Temperature 当前 38.5°C，
  高于阈值 35°C" — the `agri_env_air_temperature_high` automation actually
  fired because the fixture's replayed AA temperature value (38.5 °C, the same
  value documented in the 2026-09-05 smoke run's manual boundary test) is
  above the 35 °C threshold configured in `automations.yaml`. This is a real
  automation trigger, not a staged notification.
- `agri-env-refresh-local-20260907.webp` — two frames captured via
  `claude-in-chrome`'s `gif_creator`: before frame shows all five 总览 cards
  as "不可用" (bridge's `BRIDGE_UNAVAILABLE_AFTER=60` watchdog had marked the
  fixture devices offline since the previous replay), after frame — taken
  ~2s after a fresh `tools/replay.py --source all` call — shows the same
  cards populated with live values. Demonstrates the bridge→MQTT→HA discovery
  pipeline actually refreshing state, not a scripted animation.

All four files are real software output from a locally-run stack; no image
was hand-drawn or mocked. Source data is the repo's `tests/fixtures/*.json`
MQTT payload fixtures (three synthetic-but-fixed demo device EUIs — the same
convention as the 2026-09-05 smoke run, not live sensors). Licence: none of
these HA UI screenshots contain third-party dataset content; HA and Mosquitto
are Apache-2.0 / EPL, screenshotted as running software, not redistributed.

## Crop, 2026-09-07

`ha-overview-local-20260907.jpg` was cropped from 1600 × 779 to 1600 × 285 —
the empty dashboard canvas below the four cards was removed, nothing inside the
frame changed. The other two screenshots were already filled to their edges and
are untouched.

## Missing: a photograph of the sensors in the field

This page has no picture of the hardware where it is installed — a soil probe
in a bed, a weather station on a mast, a gateway on a greenhouse wall. Every
image here is a Home Assistant screenshot. A field photograph is the right
cover for this page and has to be supplied; none exists in this working tree or
in the hub repository.

Second pass the same day: the overview was cropped again on the right, 1600 ×
285 → 1372 × 285, dropping the empty column beside the last card. The
navigation rail on the left is kept — it is what makes the picture read as Home
Assistant.

`ha-history-graph-local-20260907.jpg` is left at 1600 × 779. Its cards are laid
out in a single narrow column about 320 px wide, so cropping to the charts would
leave an image too narrow to use; it stays a gallery image and not the cover.

## Custom Ops Dashboard application

The Custom Ops Dashboard preset runs Agri-Env Ops Dashboard 0.2.0.

- Author: biancayoung and contributors. Copyright (c) 2026 The Agri-Env Ops
  Dashboard contributors, MIT licence
- Source: https://github.com/biancayoung/agri-env-ops-dashboard, commit
  `7175cbee0479e12448237c568149fcaf6fbbd7d8`
- Fonts inside the image: Barlow, Barlow Condensed, IBM Plex Mono and Noto
  Sans SC, SIL Open Font License 1.1
