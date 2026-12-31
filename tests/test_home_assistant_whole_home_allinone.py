"""Regression tests for home-assistant-local-voice-hub RK3588 16GB single-host preset.

Covers:
* docker-compose.rk3588-allinone.yml profiles ("", usb-mic, esphome), OVS_PROFILE
  1-line override, ZBT_DEVICE /dev/null fallback, and pinned image digests;
* devices/rk3588_allinone.yaml unified SSH user, secret isolation, 16GB RAM guard,
  and port collision checks;
* devices/ha_connect_allinone.yaml loopback 127.0.0.1 wiring (no voice_host input),
  optional wired USB satellite entry, secret isolation, and Assist pipeline;
* assets/respeaker/xvf3800-alsa.sh card-ID auto-detection (2886:0024 r44mm and
  2886:001a Array) and ALSA plug 48 kHz -> 16 kHz capture resampling;
* assets/respeaker/install-respeaker-udev.sh idempotent udev + 85% mixer setup;
* assets/esphome/respeaker-44mm-voice-assistant.yaml pinout, I2S secondary mode,
  micro_wake_word, and placeholder-only secrets;
* solution.yaml backwards compatibility and optional ZBT-2 across all presets.
"""

from __future__ import annotations

import os
import re
import shutil
import stat
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "solutions" / "home-assistant-local-voice-hub"
COMPOSE_FILE = PKG / "assets" / "docker" / "docker-compose.rk3588-allinone.yml"
ALLINONE_DEPLOY = PKG / "devices" / "rk3588_allinone.yaml"
ALLINONE_CONNECT = PKG / "devices" / "ha_connect_allinone.yaml"
ALLINONE_VERIFY = PKG / "devices" / "verify_ha_allinone.yaml"
ALSA_SCRIPT = PKG / "assets" / "respeaker" / "xvf3800-alsa.sh"
UDEV_SCRIPT = PKG / "assets" / "respeaker" / "install-respeaker-udev.sh"
ESPHOME_YAML = PKG / "assets" / "esphome" / "respeaker-44mm-voice-assistant.yaml"

SH = shutil.which("sh")
BASH = shutil.which("bash")
DOCKER = shutil.which("docker")

BASE_COMPOSE_ENV = {
    "HA_IMAGE": "ghcr.io/home-assistant/home-assistant:2026.9.3",
    "HA_DIGEST": "sha256:d8922685169707fd91e8b9729902d975f06157d005e422874d201e0261dda196",
    "TZ": "Asia/Shanghai",
    "HA_PORT": "8123",
    "HA_CONFIG_DIR": "/tmp/ha-config",
    "ZBT_DEVICE": "",
    "ESPHOME_IMAGE": "esphome/esphome:2026.12.3",
    "ESPHOME_DIGEST": "sha256:9b712089c8e9f840f6d546c5cca810398373b93cdb9693ee9e7de532594b1a9e",
    "ESPHOME_CONFIG_DIR": "/tmp/esphome",
}


def _docker_compose_available() -> bool:
    if not DOCKER:
        return False
    r = subprocess.run([DOCKER, "compose", "version"], capture_output=True, text=True)
    return r.returncode == 0


def test_solution_zbt_optional_and_presets_backwards_compatible():
    sol = yaml.safe_load((PKG / "solution.yaml").read_text(encoding="utf-8"))
    catalog = sol["intro"]["device_catalog"]
    assert catalog["recomputer_rk3588"]["purchase"] == {"require": {"ram_gb": [16]}}
    assert catalog["respeaker_xvf3800_44mm"]["purchase"] == {"require": {"enclosure": ["case"]}}
    assert "generic_speaker_5w" in catalog

    presets = {p["id"]: p for p in sol["intro"]["presets"]}
    assert {"rpi_jetson", "rpi_rk_cloud", "rk3588_allinone"} <= set(presets)

    # ZBT-2 must be optional in every preset.
    for pid, preset in presets.items():
        radio_groups = [
            g
            for g in preset["device_groups"]
            if any(o.get("device_ref") == "home_assistant_connect_zbt" for o in g.get("options", []))
        ]
        assert radio_groups, f"{pid} missing ZBT-2 device group"
        for g in radio_groups:
            assert g["required"] is False, f"{pid}: ZBT-2 must have required: false"

    # Single-host preset must not claim hardware verification until bench run completes.
    allinone = presets["rk3588_allinone"]
    assert not allinone.get("verified")
    # Existing verified status on rpi_rk_cloud stays intact.
    assert presets["rpi_rk_cloud"]["verified"] == ["hardware"]


def test_allinone_deploy_yaml_contract():
    text = ALLINONE_DEPLOY.read_text(encoding="utf-8")
    doc = yaml.safe_load(text)
    assert doc["id"] == "rk3588_allinone"
    assert doc["device_class"] == "rk3588"
    assert doc["ssh"]["default_user"] == "recomputer"
    assert doc["docker"]["compose_file"] == "assets/docker/docker-compose.rk3588-allinone.yml"
    assert doc["docker"]["environment"]["OVS_PROFILE"] == "rk3588-default"
    assert doc["remote_overrides"]["environment"]["OVS_PROFILE"] == "rk3588-default"
    assert "llm_api_key" not in text and "api_key" not in text
    # Must not inherit ha_rpi's port-8123 skip precondition (which would skip voice stack).
    assert not doc.get("preconditions")

    inputs = {i["id"]: i for i in doc["user_inputs"]}
    assert {o["value"] for o in inputs["mic_profile"]["options"]} == {"", "usb-mic", "esphome"}
    assert inputs["zbt_device"]["required"] is False


def test_allinone_connect_uses_loopback_and_isolates_secrets():
    text = ALLINONE_CONNECT.read_text(encoding="utf-8")
    doc = yaml.safe_load(text)
    assert doc["inherit_host_from"] == "rk3588_allinone_deploy"
    assert not doc.get("actions") and "docker" not in doc and "ssh" not in doc

    inputs = {i["id"]: i for i in doc["user_inputs"]}
    # No cross-host voice_host input needed on single host.
    assert "voice_host" not in inputs
    for secret in ("llm_api_key", "ha_password"):
        assert inputs[secret]["type"] == "password"
        assert "validation" not in inputs[secret]
        assert not re.search(r"\{\{\s*" + secret + r"\s*\}\}", text)

    entries = {e["id"]: e for e in doc["ha_integration"]["entries"]}
    for eid in ("stt", "tts", "satellite"):
        host_field = next(f for f in entries[eid]["data"] if f["name"] == "host")
        assert host_field == {"name": "host", "value": "127.0.0.1"}
    assert entries["satellite"]["skip_if_empty"] == ["wyoming_satellite_port"]
    assert entries["llm"]["skip_if_empty"] == ["llm_api_key"]
    assert not entries["stt"].get("skip_if_empty") and not entries["tts"].get("skip_if_empty")

    (sub,) = entries["llm"]["subentries"]
    sub_fields = {f["name"]: f for f in sub["data"]}
    assert sub_fields["llm_hass_api"] == {"name": "llm_hass_api", "value": "", "type": "list"}
    assert "do not say it is done" in sub_fields["prompt"]["value"]

    pipeline = doc["ha_integration"]["pipeline"]
    assert pipeline["name"] == "Home Voice"
    assert pipeline["prefer_local_intents"] is True
    assert pipeline["stt"] == "stt" and pipeline["tts"] == "tts"
    assert pipeline["conversation"] == "llm.agent"

    # Prefill compatibility with Step 1 inputs.
    step1_ids = {i["id"] for i in yaml.safe_load(ALLINONE_DEPLOY.read_text(encoding="utf-8"))["user_inputs"]}
    assert {"ha_port", "wyoming_stt_port", "wyoming_tts_port", "llm_base_url"} <= set(inputs) & step1_ids


def test_allinone_verify_inherits_host():
    doc = yaml.safe_load(ALLINONE_VERIFY.read_text(encoding="utf-8"))
    assert doc["inherit_host_from"] == "rk3588_allinone_deploy"
    inputs = {i["id"]: i for i in doc["user_inputs"]}
    assert inputs["ha_host"]["default_template"] == "{{rk3588_allinone_deploy.host}}"


@pytest.mark.skipif(not _docker_compose_available(), reason="needs docker compose")
def test_compose_profiles_ovs_override_and_zbt_fallback():
    base_env = {**os.environ, **BASE_COMPOSE_ENV}

    def render(extra_env: dict[str, str]) -> dict:
        env = {**base_env, **extra_env}
        r = subprocess.run(
            [DOCKER, "compose", "-f", str(COMPOSE_FILE), "config"],
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert r.returncode == 0, r.stderr
        return yaml.safe_load(r.stdout)

    # Core stack (empty profile): Matcha architecture retained, weights auto-downloaded
    # on user device (never pre-bundled).
    core = render({"COMPOSE_PROFILES": ""})
    assert set(core["services"]) == {"homeassistant", "voice", "wyoming-adapter"}
    voice_env = core["services"]["voice"]["environment"]
    assert voice_env["OVS_PROFILE"] == "rk3588-default"
    assert voice_env["OVS_PROFILE_DEFAULT"] == "rk3588-default"
    assert voice_env["OVS_AUTO_DOWNLOAD_ARTIFACTS"] == "1"
    assert voice_env["MATCHA_ONNX_PATH"] == "/opt/tts/models/model-steps-3.onnx"
    assert voice_env["SHERPA_TTS_MODEL_DIR"] == "/opt/tts/models/matcha-icefall-zh-en"
    assert voice_env["RK_ENSURE_MATCHA_RESOURCES"] == "1"
    ha_devices = core["services"]["homeassistant"]["devices"]
    assert any(d.get("source") == "/dev/null" and d.get("target") == "/dev/null" for d in ha_devices)

    # Zero-code custom commercial Matcha voice swap + OVS_PROFILE override.
    custom = render(
        {
            "COMPOSE_PROFILES": "",
            "OVS_PROFILE": "rk3588-custom-matcha",
            "RK_TTS_MODELS_SOURCE": "/opt/custom-tts",
            "MATCHA_ONNX_PATH": "/opt/tts/models/custom/model-steps-3.onnx",
            "SHERPA_TTS_MODEL_DIR": "/opt/tts/models/custom",
            "RK_ENSURE_MATCHA_RESOURCES": "0",
        }
    )
    custom_env = custom["services"]["voice"]["environment"]
    assert custom_env["OVS_PROFILE"] == "rk3588-custom-matcha"
    assert custom_env["OVS_PROFILE_DEFAULT"] == "rk3588-custom-matcha"
    assert custom_env["MATCHA_ONNX_PATH"] == "/opt/tts/models/custom/model-steps-3.onnx"
    assert custom_env["SHERPA_TTS_MODEL_DIR"] == "/opt/tts/models/custom"
    assert custom_env["RK_ENSURE_MATCHA_RESOURCES"] == "0"
    assert any(
        v.get("source") == "/opt/custom-tts" and v.get("target") == "/opt/tts/models"
        for v in custom["services"]["voice"]["volumes"]
    )

    # Wired USB mic profile
    usb = render({"COMPOSE_PROFILES": "usb-mic"})
    assert set(usb["services"]) == {
        "homeassistant",
        "voice",
        "wyoming-adapter",
        "openwakeword",
        "wyoming-satellite",
    }
    sat = usb["services"]["wyoming-satellite"]
    assert "@sha256:" in sat["image"]
    assert "@sha256:" in usb["services"]["openwakeword"]["image"]
    assert any("/dev/snd" in str(d) for d in sat["devices"])
    assert "audio" in sat["group_add"]

    # Wireless ESPHome builder profile
    esp = render({"COMPOSE_PROFILES": "esphome"})
    assert set(esp["services"]) == {"homeassistant", "voice", "wyoming-adapter", "esphome"}


@pytest.mark.skipif(SH is None, reason="needs POSIX sh")
def test_xvf3800_alsa_script_resolves_both_usb_variants_and_resamples(tmp_path):
    # 1. 44mm variant (2886:0024 -> r44mm, 48 kHz only)
    cards_44mm = tmp_path / "cards_44mm"
    cards_44mm.write_text(
        " 0 [rockchipes8388 ]: simple-card - rockchip,es8388\n"
        " 3 [r44mm          ]: USB-Audio - reSpeaker XVF3800 4-Mic 44mm\n",
        encoding="utf-8",
    )
    r = subprocess.run(
        [SH, str(ALSA_SCRIPT), "detect"],
        env={"PATH": "/usr/bin:/bin", "ASOUND_CARDS_FILE": str(cards_44mm)},
        capture_output=True,
        text=True,
        check=True,
    )
    assert r.stdout.strip() == "plughw:CARD=r44mm,DEV=0"

    # 2. 4-Mic Array variant (2886:001a -> Array)
    cards_array = tmp_path / "cards_array"
    cards_array.write_text(" 2 [Array          ]: USB-Audio - reSpeaker XVF3800 4-Mic Array\n", encoding="utf-8")
    r = subprocess.run(
        [SH, str(ALSA_SCRIPT), "detect"],
        env={"PATH": "/usr/bin:/bin", "ASOUND_CARDS_FILE": str(cards_array)},
        capture_output=True,
        text=True,
        check=True,
    )
    assert r.stdout.strip() == "plughw:CARD=Array,DEV=0"

    # 3. Explicit override
    r = subprocess.run(
        [SH, str(ALSA_SCRIPT), "detect"],
        env={"PATH": "/usr/bin:/bin", "AUDIO_ALSA_DEVICE": "plughw:CARD=Custom,DEV=0"},
        capture_output=True,
        text=True,
        check=True,
    )
    assert r.stdout.strip() == "plughw:CARD=Custom,DEV=0"

    # 4. Stub arecord / aplay to verify exact resampling arguments
    stub_arecord = tmp_path / "stub_arecord"
    stub_aplay = tmp_path / "stub_aplay"
    stub_arecord.write_text("#!/bin/sh\nprintf 'arecord %s\\n' \"$*\"\n", encoding="utf-8")
    stub_aplay.write_text("#!/bin/sh\nprintf 'aplay %s\\n' \"$*\"\n", encoding="utf-8")
    stub_arecord.chmod(0o755)
    stub_aplay.chmod(0o755)

    r_mic = subprocess.run(
        [SH, str(ALSA_SCRIPT), "mic"],
        env={
            "PATH": "/usr/bin:/bin",
            "ASOUND_CARDS_FILE": str(cards_44mm),
            "ARECORD_BIN": str(stub_arecord),
        },
        capture_output=True,
        text=True,
        check=True,
    )
    assert r_mic.stdout.strip() == "arecord -D plughw:CARD=r44mm,DEV=0 -r 16000 -c 1 -f S16_LE -t raw"

    r_snd = subprocess.run(
        [SH, str(ALSA_SCRIPT), "snd"],
        env={
            "PATH": "/usr/bin:/bin",
            "ASOUND_CARDS_FILE": str(cards_44mm),
            "APLAY_BIN": str(stub_aplay),
            "XVF3800_SND_RATE": "48000",
        },
        capture_output=True,
        text=True,
        check=True,
    )
    assert r_snd.stdout.strip() == "aplay -D plughw:CARD=r44mm,DEV=0 -r 48000 -c 1 -f S16_LE -t raw"


@pytest.mark.skipif(BASH is None, reason="needs bash")
def test_install_respeaker_udev_script_installs_and_is_idempotent(tmp_path):
    env = {"PATH": "/usr/bin:/bin", "DEST_ROOT": str(tmp_path)}
    r1 = subprocess.run([BASH, str(UDEV_SCRIPT)], env=env, capture_output=True, text=True, check=True)
    assert "reSpeaker XVF3800 host audio setup OK" in r1.stdout

    vol_script = tmp_path / "usr/local/sbin/respeaker-volume.sh"
    vol_rules = tmp_path / "etc/udev/rules.d/89-respeaker-volume.rules"
    pm_rules = tmp_path / "etc/udev/rules.d/90-respeaker-no-autosuspend.rules"
    svc = tmp_path / "etc/systemd/system/respeaker-volume.service"

    for f in (vol_script, vol_rules, pm_rules, svc):
        assert f.is_file(), f"missing installed file {f}"
    assert stat.S_IMODE(vol_script.stat().st_mode) == 0o755
    subprocess.run([BASH, "-n", str(vol_script)], check=True)

    vol_text = vol_script.read_text(encoding="utf-8")
    assert "85%" in vol_text and "r44mm" in vol_text and "Array" in vol_text
    for rules_file in (vol_rules, pm_rules):
        txt = rules_file.read_text(encoding="utf-8")
        assert 'idVendor}=="2886"' in txt
        assert 'idProduct}=="001a"' in txt
        assert 'idProduct}=="0024"' in txt

    # Second run is idempotent.
    r2 = subprocess.run([BASH, str(UDEV_SCRIPT)], env=env, capture_output=True, text=True, check=True)
    assert r2.stdout.count("unchanged:") == 4


def test_esphome_respeaker_44mm_template_invariants():
    text = ESPHOME_YAML.read_text(encoding="utf-8")
    # Verified hardware mappings for SKU 100065276 (reSpeaker XVF3800 44mm + XIAO ESP32-S3 Plus).
    assert "board: seeed_xiao_esp32_s3_plus" in text
    assert "flash_size: 16MB" in text
    assert "sda: GPIO5" in text and "scl: GPIO6" in text
    assert "i2s_lrclk_pin: GPIO7" in text and "i2s_bclk_pin: GPIO8" in text
    assert "i2s_din_pin: GPIO43" in text and "i2s_dout_pin: GPIO44" in text
    assert "full_duplex: true" in text
    assert "i2s_mode: secondary" in text
    assert 'sample_rate: "48000"' in text
    assert "micro_wake_word:" in text and "model: okay_nabu" in text
    assert "volume_max: 85%" in text
    assert "I2S_INPUT_PACKED" in text
    # Placeholder-only credentials.
    for placeholder in (
        "YOUR_WIFI_SSID",
        "YOUR_WIFI_PASSWORD",
        "CHANGE_ME_BASE64_API_KEY",
        "CHANGE_ME_OTA_PASSWORD",
        "CHANGE_ME_AP_PASSWORD",
    ):
        assert placeholder in text


def test_guides_document_rk3588_allinone_and_rk3576_exclusion():
    en = (PKG / "guide.md").read_text(encoding="utf-8")
    zh = (PKG / "guide_zh.md").read_text(encoding="utf-8")
    for text in (en, zh):
        assert "{#rk3588_allinone}" in text
        assert "{#rk3588_allinone_deploy type=docker_deploy required=true config=devices/rk3588_allinone.yaml}" in text
        assert "{#rk3588_allinone_connect type=ha_integration required=true config=devices/ha_connect_allinone.yaml}" in text
        assert "{#rk3588_allinone_verify type=web_dashboard required=true config=devices/verify_ha_allinone.yaml}" in text
        assert "100020767" in text and "100065276" in text and "100052499" in text
        assert "RK3576" in text
        assert "127.0.0.1" in text
    assert "Do **not** run Home Assistant and the local voice stack on the same **reComputer RK3576 (8GB)**" in en
    assert "不建议在 reComputer RK3576（8GB）上单机合并运行" in zh
