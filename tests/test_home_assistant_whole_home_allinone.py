"""Regression tests for home-assistant-local-voice-hub RK3588 16GB single-host preset.

Covers:
* solution.yaml backwards compatibility (shared recomputer_rk3588 purchase
  eligibility preserved for rpi_rk_cloud 8GB split-host, optional ZBT-2 across
  all presets, no premature verified:[hardware] on rk3588_allinone);
* docker-compose.rk3588-allinone.yml profiles ("", usb-mic, esphome), Matcha
  architecture retention + zero-code custom TTS override slots, ZBT_DEVICE
  /dev/null fallback, and pinned image digests;
* devices/rk3588_allinone.yaml unified SSH user, secret isolation, and REAL
  behavioral execution of local + remote memory guards (8GB/12GB/16GB/malformed)
  and port guards (duplicates, profile-specific ports, foreign vs own container);
* devices/ha_connect_allinone.yaml loopback 127.0.0.1 wiring (no voice_host),
  optional wired USB satellite entry, secret isolation, and Assist pipeline;
* assets/respeaker/xvf3800-alsa.sh card-ID auto-detection (2886:0024 r44mm and
  2886:001a Array), ALSA plug 48 kHz -> 16 kHz capture resampling, fail-closed
  behavior on missing/unsupported cards, and explicit AUDIO_ALSA_DEVICE override;
* assets/respeaker/install-respeaker-udev.sh immediate sysfs power/control=on
  for already-connected 2886:001a/2886:0024 devices, udev rules, idempotency,
  and respeaker-volume.sh exit codes (0 applied, 2 deferred, 1 mixer failure);
* assets/esphome/respeaker-44mm-voice-assistant.yaml full YAML AST parsing
  (with ESPHome !lambda tag support) and structural hardware/pipeline checks.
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


def _substitute(template: str, context: dict[str, str]) -> str:
    return re.sub(r"\{\{(\w+)\}\}", lambda m: str(context.get(m.group(1), "")), template)


def _action_scripts(action_name_substr: str) -> list[tuple[str, str]]:
    doc = yaml.safe_load(ALLINONE_DEPLOY.read_text(encoding="utf-8"))
    found: list[tuple[str, str]] = []
    for scope, section in (
        ("local", doc.get("actions") or {}),
        ("remote", (doc.get("remote_overrides") or {}).get("actions") or {}),
    ):
        for action in section.get("before") or []:
            if action_name_substr in action["name"]:
                found.append((scope, action["run"]))
    scopes = [scope for scope, _ in found]
    assert scopes == ["local", "remote"], f"Expected exactly one local and one remote '{action_name_substr}' action, got {scopes}"
    return found


def test_solution_zbt_optional_and_presets_backwards_compatible():
    sol = yaml.safe_load((PKG / "solution.yaml").read_text(encoding="utf-8"))
    catalog = sol["intro"]["device_catalog"]
    # Shared recomputer_rk3588 must stay unrestricted at catalog level so
    # existing rpi_rk_cloud split-host 8GB RK3588 deployments remain eligible.
    assert "purchase" not in catalog["recomputer_rk3588"]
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
    assert not doc.get("preconditions")

    inputs = {i["id"]: i for i in doc["user_inputs"]}
    assert {o["value"] for o in inputs["mic_profile"]["options"]} == {"", "usb-mic", "esphome"}
    assert inputs["zbt_device"]["required"] is False


@pytest.mark.skipif(SH is None, reason="needs POSIX sh")
@pytest.mark.parametrize("scope,script", _action_scripts("Check host memory"))
def test_memory_guard_boundaries_local_and_remote(scope, script, tmp_path):
    cases = [
        ("8gb", "MemTotal:        8192000 kB\n", 1, "INSUFFICIENT_RAM_FOR_ALLINONE"),
        ("12gb", "MemTotal:       12582912 kB\n", 1, "INSUFFICIENT_RAM_FOR_ALLINONE"),
        ("just_below", "MemTotal:       13999999 kB\n", 1, "INSUFFICIENT_RAM_FOR_ALLINONE"),
        ("boundary", "MemTotal:       14000000 kB\n", 0, "Host memory check OK"),
        ("16gb_rk3588", "MemTotal:       16252928 kB\n", 0, "Host memory check OK"),
        ("malformed", "MemTotal:       not-a-number kB\n", 1, "MEMORY_CHECK_FAILED"),
        ("missing_unit", "MemTotal:       16252928\n", 1, "MEMORY_CHECK_FAILED"),
        ("wrong_unit", "MemTotal:       16252928 bytes\n", 1, "MEMORY_CHECK_FAILED"),
        ("overflow", "MemTotal:       9999999999999999999999999 kB\n", 1, "MEMORY_CHECK_FAILED"),
        ("empty", "", 1, "MEMORY_CHECK_FAILED"),
    ]
    for label, content, expected_rc, expected_text in cases:
        meminfo = tmp_path / f"meminfo_{scope}_{label}"
        meminfo.write_text(content, encoding="utf-8")
        r = subprocess.run(
            [SH, "-c", script],
            env={"PATH": "/usr/bin:/bin", "MEMINFO_FILE": str(meminfo)},
            capture_output=True,
            text=True,
            timeout=15,
        )
        assert r.returncode == expected_rc, (scope, label, r.stdout, r.stderr)
        assert expected_text in (r.stdout + r.stderr), (scope, label, r.stdout, r.stderr)

    # Missing / unreadable meminfo must fail closed.
    r_missing = subprocess.run(
        [SH, "-c", script],
        env={"PATH": "/usr/bin:/bin", "MEMINFO_FILE": str(tmp_path / "does_not_exist")},
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert r_missing.returncode == 1
    assert "MEMORY_CHECK_FAILED" in r_missing.stderr


@pytest.mark.skipif(SH is None, reason="needs POSIX sh")
@pytest.mark.parametrize("scope,script", _action_scripts("Check service ports"))
def test_port_guard_behavior_local_and_remote(scope, script, tmp_path):
    stub_dir = tmp_path / f"bin_{scope}"
    stub_dir.mkdir()
    # Stub ss (nothing listening by default), docker, sudo, id.
    (stub_dir / "ss").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    (stub_dir / "docker").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    (stub_dir / "sudo").write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    for f in stub_dir.iterdir():
        f.chmod(0o755)

    base_ctx = {
        "username": "recomputer",
        "ha_port": "8123",
        "voice_port": "8623",
        "wyoming_stt_port": "10300",
        "wyoming_tts_port": "10200",
        "mic_profile": "",
    }
    env = {"PATH": f"{stub_dir}:/usr/bin:/bin", "HOME": str(tmp_path)}

    # 1. Valid defaults pass.
    r_ok = subprocess.run([SH, "-c", _substitute(script, base_ctx)], env=env, capture_output=True, text=True)
    assert r_ok.returncode == 0, r_ok.stderr

    # 2. Core duplicate port rejected.
    r_dup = subprocess.run(
        [SH, "-c", _substitute(script, {**base_ctx, "ha_port": "8623"})],
        env=env,
        capture_output=True,
        text=True,
    )
    assert r_dup.returncode == 1 and "PORT_DUPLICATE" in r_dup.stderr

    # 3. Profile-specific duplicate port rejected (usb-mic: 10700, esphome: 6052).
    r_usb_dup = subprocess.run(
        [SH, "-c", _substitute(script, {**base_ctx, "ha_port": "10700", "mic_profile": "usb-mic"})],
        env=env,
        capture_output=True,
        text=True,
    )
    assert r_usb_dup.returncode == 1 and "PORT_DUPLICATE" in r_usb_dup.stderr

    r_esp_dup = subprocess.run(
        [SH, "-c", _substitute(script, {**base_ctx, "ha_port": "6052", "mic_profile": "esphome"})],
        env=env,
        capture_output=True,
        text=True,
    )
    assert r_esp_dup.returncode == 1 and "PORT_DUPLICATE" in r_esp_dup.stderr

    # 4. Foreign process listening on 8123 rejected.
    (stub_dir / "ss").write_text(
        "#!/bin/sh\n"
        'if [ "$1" = "-ltnH" ]; then echo "LISTEN 0 128 0.0.0.0:8123 0.0.0.0:*"; fi\n'
        'if [ "$1" = "-ltnpH" ] && [ "$2" = "sport = :8123" ]; then echo "LISTEN 0 128 0.0.0.0:8123 0.0.0.0:* users:((\\"other\\",pid=1,fd=3))"; fi\n',
        encoding="utf-8",
    )
    (stub_dir / "ss").chmod(0o755)
    r_foreign = subprocess.run([SH, "-c", _substitute(script, base_ctx)], env=env, capture_output=True, text=True)
    assert r_foreign.returncode == 1
    assert "PORT_IN_USE" in r_foreign.stderr or "PORT_OWNER_UNKNOWN" in r_foreign.stderr

    # 5. Same-project container owning 8123 passes redeploy.
    own_cid = "a" * 64
    proc_cgroup = tmp_path / "own_cgroup"
    proc_cgroup.write_text(f"0::/system.slice/docker-{own_cid}.scope\n", encoding="utf-8")
    (stub_dir / "cat").write_text(
        f"#!/bin/sh\n"
        f'case "${{1:-}}" in /proc/*/cgroup) exec /bin/cat {proc_cgroup} ;; esac\n'
        f'exec /bin/cat "$@"\n',
        encoding="utf-8",
    )
    (stub_dir / "cat").chmod(0o755)
    (stub_dir / "docker").write_text(f"#!/bin/sh\necho {own_cid}\n", encoding="utf-8")
    (stub_dir / "docker").chmod(0o755)
    r_own = subprocess.run([SH, "-c", _substitute(script, base_ctx)], env=env, capture_output=True, text=True)
    assert r_own.returncode == 0, r_own.stderr
    assert "PORT_HELD_BY_THIS_STACK" in r_own.stderr

    # 6. Failing `ss` falls through to `netstat` rather than silently succeeding.
    (stub_dir / "ss").write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    (stub_dir / "ss").chmod(0o755)
    (stub_dir / "netstat").write_text(
        "#!/bin/sh\necho 'tcp 0 0 0.0.0.0:8123 0.0.0.0:* LISTEN'\n",
        encoding="utf-8",
    )
    (stub_dir / "netstat").chmod(0o755)
    r_fallback = subprocess.run([SH, "-c", _substitute(script, base_ctx)], env=env, capture_output=True, text=True)
    assert r_fallback.returncode == 1
    assert "PORT_OWNER_UNKNOWN" in r_fallback.stderr or "PORT_IN_USE" in r_fallback.stderr


def test_allinone_connect_uses_loopback_and_isolates_secrets():
    text = ALLINONE_CONNECT.read_text(encoding="utf-8")
    doc = yaml.safe_load(text)
    assert doc["inherit_host_from"] == "rk3588_allinone_deploy"
    assert not doc.get("actions") and "docker" not in doc and "ssh" not in doc

    inputs = {i["id"]: i for i in doc["user_inputs"]}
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
def test_xvf3800_alsa_script_resolves_both_variants_and_fails_closed_when_absent(tmp_path):
    # 1. 44mm variant (2886:0024 -> r44mm, 48 kHz only)
    cards_44mm = tmp_path / "cards_44mm"
    cards_44mm.write_text(
        " 0 [rockchipes8388 ]: simple-card - rockchip,es8388\n"
        " 3 [r44mm          ]: USB-Audio - reSpeaker XVF3800 4-Mic 44mm\n",
        encoding="utf-8",
    )
    r = subprocess.run(
        [SH, str(ALSA_SCRIPT), "detect"],
        env={"PATH": "/usr/bin:/bin", "ASOUND_CARDS_FILE": str(cards_44mm), "XVF3800_DETECT_RETRIES": "1"},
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
        env={"PATH": "/usr/bin:/bin", "ASOUND_CARDS_FILE": str(cards_array), "XVF3800_DETECT_RETRIES": "1"},
        capture_output=True,
        text=True,
        check=True,
    )
    assert r.stdout.strip() == "plughw:CARD=Array,DEV=0"

    # 3. Missing / unrelated onboard-only card must fail closed (never fall back to default).
    cards_onboard = tmp_path / "cards_onboard"
    cards_onboard.write_text(" 0 [rockchipes8388 ]: simple-card - rockchip,es8388\n", encoding="utf-8")
    r_missing = subprocess.run(
        [SH, str(ALSA_SCRIPT), "detect"],
        env={
            "PATH": "/usr/bin:/bin",
            "ASOUND_CARDS_FILE": str(cards_onboard),
            "XVF3800_DETECT_RETRIES": "2",
            "XVF3800_DETECT_INTERVAL": "0",
        },
        capture_output=True,
        text=True,
    )
    assert r_missing.returncode == 1
    assert "XVF3800_AUDIO_NOT_FOUND" in r_missing.stderr

    # 4. Explicit override bypasses auto-detection.
    r_explicit = subprocess.run(
        [SH, str(ALSA_SCRIPT), "detect"],
        env={
            "PATH": "/usr/bin:/bin",
            "ASOUND_CARDS_FILE": str(cards_onboard),
            "AUDIO_ALSA_DEVICE": "plughw:CARD=Custom,DEV=0",
        },
        capture_output=True,
        text=True,
        check=True,
    )
    assert r_explicit.stdout.strip() == "plughw:CARD=Custom,DEV=0"

    # 5. Stub arecord / aplay to verify exact resampling arguments.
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
            "XVF3800_DETECT_RETRIES": "1",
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
            "XVF3800_DETECT_RETRIES": "1",
        },
        capture_output=True,
        text=True,
        check=True,
    )
    assert r_snd.stdout.strip() == "aplay -D plughw:CARD=r44mm,DEV=0 -r 48000 -c 1 -f S16_LE -t raw"


@pytest.mark.skipif(BASH is None, reason="needs bash")
def test_install_respeaker_udev_applies_immediately_and_reports_mixer_status(tmp_path):
    # Create synthetic sysfs with already-attached 2886:0024 and an unrelated USB device.
    sys_usb = tmp_path / "sys_usb"
    dev_44mm = sys_usb / "1-1.2"
    (dev_44mm / "power").mkdir(parents=True)
    (dev_44mm / "idVendor").write_text("2886\n", encoding="utf-8")
    (dev_44mm / "idProduct").write_text("0024\n", encoding="utf-8")
    (dev_44mm / "power" / "control").write_text("auto\n", encoding="utf-8")

    dev_other = sys_usb / "1-1.3"
    (dev_other / "power").mkdir(parents=True)
    (dev_other / "idVendor").write_text("1d6b\n", encoding="utf-8")
    (dev_other / "idProduct").write_text("0002\n", encoding="utf-8")
    (dev_other / "power" / "control").write_text("auto\n", encoding="utf-8")

    dest = tmp_path / "root"
    env = {"PATH": "/usr/bin:/bin", "DEST_ROOT": str(dest), "SYS_USB_DEVICES": str(sys_usb)}
    r1 = subprocess.run([BASH, str(UDEV_SCRIPT)], env=env, capture_output=True, text=True, check=True)
    assert "USB autosuspend disabled now:" in r1.stdout
    assert (dev_44mm / "power" / "control").read_text(encoding="utf-8").strip() == "on"
    assert (dev_other / "power" / "control").read_text(encoding="utf-8").strip() == "auto"

    vol_script = dest / "usr/local/sbin/respeaker-volume.sh"
    vol_rules = dest / "etc/udev/rules.d/89-respeaker-volume.rules"
    pm_rules = dest / "etc/udev/rules.d/90-respeaker-no-autosuspend.rules"
    svc = dest / "etc/systemd/system/respeaker-volume.service"

    for f in (vol_script, vol_rules, pm_rules, svc):
        assert f.is_file(), f"missing installed file {f}"
    assert stat.S_IMODE(vol_script.stat().st_mode) == 0o755
    subprocess.run([BASH, "-n", str(vol_script)], check=True)

    assert 'ACTION=="add|change"' in pm_rules.read_text(encoding="utf-8")
    for rules_file in (vol_rules, pm_rules):
        txt = rules_file.read_text(encoding="utf-8")
        assert 'idVendor}=="2886"' in txt
        assert 'idProduct}=="001a"' in txt
        assert 'idProduct}=="0024"' in txt

    # Second run is idempotent.
    r2 = subprocess.run([BASH, str(UDEV_SCRIPT)], env=env, capture_output=True, text=True, check=True)
    assert r2.stdout.count("unchanged:") == 4

    # Test installed respeaker-volume.sh exit codes: 2 (deferred), 0 (applied), 1 (mixer failure).
    cards_absent = tmp_path / "cards_absent"
    cards_absent.write_text(" 0 [rockchipes8388 ]: simple-card\n", encoding="utf-8")
    r_defer = subprocess.run(
        [BASH, str(vol_script)],
        env={
            "PATH": "/usr/bin:/bin",
            "ASOUND_CARDS_FILE": str(cards_absent),
            "RESPEAKER_WAIT_SECONDS": "0",
            "RESPEAKER_SETTLE_SECONDS": "0",
        },
        capture_output=True,
        text=True,
    )
    assert r_defer.returncode == 2

    cards_present = tmp_path / "cards_present"
    cards_present.write_text(" 3 [r44mm          ]: USB-Audio - reSpeaker XVF3800 4-Mic 44mm\n", encoding="utf-8")

    amixer_ok = tmp_path / "amixer_ok"
    amixer_ok.write_text(
        "#!/bin/sh\n"
        """if echo "$*" | grep -Fq scontrols; then echo "Simple mixer control 'PCM',0"; echo "Simple mixer control 'PCM',1"; fi\n"""
        "exit 0\n",
        encoding="utf-8",
    )
    amixer_ok.chmod(0o755)
    r_applied = subprocess.run(
        [BASH, str(vol_script)],
        env={
            "PATH": "/usr/bin:/bin",
            "ASOUND_CARDS_FILE": str(cards_present),
            "AMIXER_BIN": str(amixer_ok),
            "RESPEAKER_WAIT_SECONDS": "0",
            "RESPEAKER_SETTLE_SECONDS": "0",
        },
        capture_output=True,
        text=True,
    )
    assert r_applied.returncode == 0
    assert "reSpeaker mixer applied: 85% on hw:r44mm" in r_applied.stdout

    amixer_fail = tmp_path / "amixer_fail"
    amixer_fail.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    amixer_fail.chmod(0o755)
    r_fail = subprocess.run(
        [BASH, str(vol_script)],
        env={
            "PATH": "/usr/bin:/bin",
            "ASOUND_CARDS_FILE": str(cards_present),
            "AMIXER_BIN": str(amixer_fail),
            "RESPEAKER_WAIT_SECONDS": "0",
            "RESPEAKER_SETTLE_SECONDS": "0",
        },
        capture_output=True,
        text=True,
    )
    assert r_fail.returncode == 1
    assert "failed to set reSpeaker mixer level" in r_fail.stderr

    # scontrols failure after PCM,0 succeeds must still exit 1 (never silently return 0).
    amixer_scontrols_fail = tmp_path / "amixer_scontrols_fail"
    amixer_scontrols_fail.write_text(
        "#!/bin/sh\n"
        'if echo "$*" | grep -Fq scontrols; then exit 1; fi\n'
        "exit 0\n",
        encoding="utf-8",
    )
    amixer_scontrols_fail.chmod(0o755)
    r_sc_fail = subprocess.run(
        [BASH, str(vol_script)],
        env={
            "PATH": "/usr/bin:/bin",
            "ASOUND_CARDS_FILE": str(cards_present),
            "AMIXER_BIN": str(amixer_scontrols_fail),
            "RESPEAKER_WAIT_SECONDS": "0",
            "RESPEAKER_SETTLE_SECONDS": "0",
        },
        capture_output=True,
        text=True,
    )
    assert r_sc_fail.returncode == 1
    assert "failed to set reSpeaker mixer level" in r_sc_fail.stderr


def test_esphome_respeaker_44mm_template_parses_and_satisfies_structure():
    class _ESPHomeLoader(yaml.SafeLoader):
        pass

    for tag in ("!lambda", "!secret", "!include"):
        _ESPHomeLoader.add_constructor(tag, lambda loader, node: loader.construct_scalar(node))

    text = ESPHOME_YAML.read_text(encoding="utf-8")
    doc = yaml.load(text, Loader=_ESPHomeLoader)
    assert isinstance(doc, dict)

    assert doc["esphome"]["min_version"] == "2026.11.0"
    assert doc["esp32"]["board"] == "seeed_xiao_esp32_s3_plus"
    assert doc["esp32"]["flash_size"] == "16MB"
    assert doc["esp32"]["cpu_frequency"] == "240MHz"
    assert doc["psram"]["mode"] == "octal"

    assert doc["i2c"][0]["sda"] == "GPIO5"
    assert doc["i2c"][0]["scl"] == "GPIO6"
    assert doc["i2s_audio"][0]["full_duplex"] is True
    assert doc["i2s_audio"][0]["i2s_lrclk_pin"] == "GPIO7"
    assert doc["i2s_audio"][0]["i2s_bclk_pin"] == "GPIO8"

    mic_raw = next(m for m in doc["microphone"] if m["id"] == "i2s_mics_raw")
    assert mic_raw["i2s_din_pin"] == "GPIO43"
    assert mic_raw["i2s_mode"] == "secondary"
    mic_resamp = next(m for m in doc["microphone"] if m["id"] == "i2s_mics")
    assert mic_resamp["platform"] == "resampler" and mic_resamp["sample_rate"] == 16000

    hw_spk = next(s for s in doc["speaker"] if s["id"] == "hw_speaker")
    assert hw_spk["i2s_dout_pin"] == "GPIO44"
    assert hw_spk["i2s_mode"] == "secondary"
    assert doc["media_player"][0]["volume_max"] == "85%"

    assert doc["micro_wake_word"]["models"][0]["model"] == "okay_nabu"
    assert doc["voice_assistant"]["use_wake_word"] is False
    assert doc["voice_assistant"]["noise_suppression_level"] == 0
    assert doc["respeaker_xvf3800"]["address"] == 0x2C
    assert {s["id"] for s in doc["script"]} >= {"play_sound", "xvf_i2s_unpacked", "led_apply"}
    assert "I2S_INPUT_PACKED" in text

    # Placeholder-only credentials.
    assert doc["wifi"]["ssid"] == "YOUR_WIFI_SSID"
    assert doc["wifi"]["password"] == "YOUR_WIFI_PASSWORD"
    assert doc["wifi"]["ap"]["password"] == "CHANGE_ME_AP_PASSWORD"
    assert doc["api"]["encryption"]["key"] == "CHANGE_ME_BASE64_API_KEY"
    assert doc["ota"][0]["password"] == "CHANGE_ME_OTA_PASSWORD"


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
    assert "本单机套餐不支持在 reComputer RK3576（8GB）上单机合并运行" in zh
    assert "Pair with Home Assistant (both options)" in en
    assert "接入 Home Assistant（两种路径通用）" in zh
