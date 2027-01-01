# LICENSES.md — home_assistant_whole_home

Maintainer notes on licence status. Not shown on the customer pages.

## Voice runtime (reComputer J40)

| Component | Source | Status |
|---|---|---|
| Voice runtime image `nrd6-ovs-jetson:20261008` (Qwen3-ASR + Matcha TTS, profile `jetson-edgellm-v091-matcha`) | sensecraft-missionpack.seeed.cn registry | Image published 2026-10-08. Models are downloaded on first start into the `jetson-models` volume. No licence-cleared distributable voice artifact is recorded yet; licensed language resources are not released. |
| Wyoming adapter `wyoming-slv-adapter:20261008` | sensecraft-missionpack.seeed.cn registry, pinned by digest | Image published 2026-10-08. |

Commercial redistribution of the voice models and language resources stays blocked until their licences are recorded here.

## Home Assistant & Voice Terminal side

| Component | Licence | Notes |
|---|---|---|
| Home Assistant 2026.9.3 | Apache-2.0 | Pinned by digest in `devices/ha_rpi.yaml` and `devices/rk3588_allinone.yaml`. |
| ESPHome 2026.9.1 / 2026.12.3 (optional compose profile) | MIT / GPLv3 (per upstream) | Pinned by digest (`2026.12.3` in `devices/rk3588_allinone.yaml` for reSpeaker 44mm `speaker_source` + `i2s_mode: secondary`). |
| `rhasspy/wyoming-openwakeword:2.1.0` (optional `usb-mic` profile) | Apache-2.0 (per upstream) | Pinned by multi-arch digest in `assets/docker/docker-compose.rk3588-allinone.yml`. |
| `sker65/wyoming-satellite` (optional `usb-mic` profile) | MIT (upstream `rhasspy/wyoming-satellite`) | Pinned by multi-arch digest in `assets/docker/docker-compose.rk3588-allinone.yml`; overridable via `WYOMING_SATELLITE_IMAGE`. |
| `formatBCE/Respeaker-ESPHome-integration@2026.12.0` (`aic3104`, `respeaker_xvf3800`) | GPL-3.0 (per upstream) | Fetched at user compile time by ESPHome from `assets/esphome/respeaker-44mm-voice-assistant.yaml`; not vendored here. |
| Xiaomi Home integration | Xiaomi non-commercial licence | Not bundled. The customer page tells users it is non-commercial only and must be installed by the user. |

## RK3588 Single-Host Speech Models & Zero-Code Custom Matcha Slot

| Component | Licence / Source | Distribution Policy |
|---|---|---|
| `Qwen3-ASR` (0.6B) | Apache-2.0 (Alibaba Qwen upstream) | Commercial use and redistribution permitted with upstream `LICENSE`/`NOTICE`. Downloaded on first start into `rk-asr-models`. |
| `Matcha-TTS` runtime / code | MIT / Apache-2.0 (per upstream) | Runtime code stays on Matcha architecture (`OVS_PROFILE=rk3588-default`). |
| `matcha-icefall-zh-en` pre-trained weights | Third-party pre-trained checkpoint (trained on third-party corpora including Baker/CSMSC; commercial redistribution not cleared) | **Never pre-bundled** in device firmware, SD/eMMC images, container images, or compose packages. Downloaded directly on the end user's device at first start via `OVS_AUTO_DOWNLOAD_ARTIFACTS=1` from third-party Hugging Face / mirror endpoints (`HF_ENDPOINT`). |
| Custom commercial `model-steps-3.onnx` (pluggable slot) | Customer / Seeed proprietary or commercially cleared voice | Zero-code replacement supported via `RK_TTS_MODELS_SOURCE` (host dir mounted to `/opt/tts/models`), `MATCHA_ONNX_PATH`, `SHERPA_TTS_MODEL_DIR`, and `RK_ENSURE_MATCHA_RESOURCES=0` (or `OVS_PROFILE`) in `assets/docker/docker-compose.rk3588-allinone.yml`. |

Gallery screenshot provenance: `gallery/ATTRIBUTION.md`.
