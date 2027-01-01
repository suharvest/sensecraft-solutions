"""Tests for smart-badge-voice-transcription RK3576/RK3588 BLE permissions and config writer."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
SOL_DIR = REPO_ROOT / "solutions" / "smart-badge-voice-transcription"


def _extract_python_writer(device_yaml: Path) -> str:
    data = yaml.safe_load(device_yaml.read_text(encoding="utf-8"))
    for action in data["actions"]["after_upload"]:
        if action["name"] == "Write the Clip configuration":
            script = action["run"]
            m = re.search(r"python3 - \"\$D\" <<'PY'\n(.*?)\nPY", script, re.DOTALL)
            assert m, f"python writer block not found in {device_yaml}"
            return m.group(1)
    raise AssertionError(f"Write the Clip configuration action not found in {device_yaml}")


def _run_writer(device_yaml: Path, tmp_path: Path, inputs: dict[str, str], *, existing_key: str | None = None):
    writer = _extract_python_writer(device_yaml)
    # Neutralize os.chown(10001, 10001) in non-root unit tests.
    writer = writer.replace("os.chown(path + \".tmp\", 10001, 10001)", "pass")
    if existing_key is not None:
        (tmp_path / "api_key").write_text(existing_key + "\n", encoding="utf-8")
    defaults = {
        "clip_name": "",
        "clip_mac": "",
        "clip_label": "",
        "clip_language": "auto",
        "wifi_sync": "false",
        "wifi_iface": "wlan0",
        "api_key": "",
        "summary_enabled": "false",
        "llm_base_url": "",
        "llm_model": "",
        "llm_api_key": "",
    }
    defaults.update(inputs)
    (tmp_path / ".inputs").write_text(
        "\n".join(f"{k}={v}" for k, v in defaults.items()) + "\n",
        encoding="utf-8",
    )
    return subprocess.run(
        [sys.executable, "-", str(tmp_path)],
        input=writer,
        text=True,
        capture_output=True,
        check=False,
    )


@pytest.mark.parametrize("compose_name,profile_name", [
    ("rk3576.yml", "rk3576-sensevoice.json"),
    ("rk3588.yml", "rk3588-sensevoice.json"),
])
def test_rk_compose_grants_ble_dbus_and_profile(compose_name, profile_name):
    compose = yaml.safe_load((SOL_DIR / "assets" / "docker" / compose_name).read_text(encoding="utf-8"))
    clip = compose["services"]["clip-pt"]
    assert "${CLIP_CONFIG_DIR:-/opt/clip-private-transcription/config}:/config:ro" in clip["volumes"]
    assert "/run/dbus:/run/dbus" in clip["volumes"]
    assert "/sys/class/bluetooth:/sys/class/bluetooth:ro" in clip["volumes"]
    assert set(clip["cap_add"]) >= {"NET_ADMIN", "NET_RAW"}
    assert "${CLIP_BLUETOOTH_GID:-10001}" in clip["group_add"]

    slv = compose["services"]["slv-sensevoice"]
    assert slv["environment"]["OVS_PROFILE_JSON"] == f"/config/profiles/{profile_name}"
    assert f"./profiles/{profile_name}:/config/profiles/{profile_name}:ro" in slv["volumes"]

    profile = json.loads((SOL_DIR / "assets" / "docker" / "profiles" / profile_name).read_text(encoding="utf-8"))
    expected_soc = compose_name.removesuffix(".yml")
    assert profile["env"]["RK_PLATFORM"] == expected_soc
    assert profile["env"]["ASR_PLATFORM"] == expected_soc
    assert profile["env"]["ASR_BACKEND"] == "sensevoice_rknn"


@pytest.mark.parametrize("device_file,compat_token", [
    ("rk3576_stack.yaml", "rockchip,rk3576"),
    ("rk3588_stack.yaml", "rockchip,rk3588"),
])
def test_rk_device_yaml_prechecks_and_optional_inputs(device_file, compat_token):
    data = yaml.safe_load((SOL_DIR / "devices" / device_file).read_text(encoding="utf-8"))
    before_script = data["actions"]["before"][0]["run"]
    assert compat_token in before_script
    assert "/sys/class/bluetooth/hci0" in before_script
    assert "/run/dbus/system_bus_socket" in before_script
    assert "BLUETOOTH_SERVICE_INACTIVE" in before_script
    assert "BLUEZ_DBUS_UNAVAILABLE" in before_script
    assert "BLUEZ_PROBE_UNAVAILABLE" in before_script
    assert "--print-reply --reply-timeout=5000" in before_script

    inputs = {item["id"]: item for item in data["user_inputs"]}
    assert inputs["clip_name"]["required"] is False
    assert inputs["api_key"]["required"] is False
    assert "Clip name" in inputs["clip_mac"]["description"]


@pytest.mark.parametrize("device_file", ["rk3576_stack.yaml", "rk3588_stack.yaml"])
def test_config_writer_allows_empty_clip_and_empty_api_key_for_web_onboarding(device_file, tmp_path):
    res = _run_writer(SOL_DIR / "devices" / device_file, tmp_path, {})
    assert res.returncode == 0, res.stderr
    cfg = json.loads((tmp_path / "config.yaml").read_text(encoding="utf-8"))
    assert cfg["devices"] == []
    assert cfg["api"]["key"] == ""
    assert not (tmp_path / "api_key").exists()


@pytest.mark.parametrize("device_file", ["rk3576_stack.yaml", "rk3588_stack.yaml"])
def test_config_writer_accepts_explicit_clip_and_enterprise_key(device_file, tmp_path):
    key64 = "a" * 64
    res = _run_writer(
        SOL_DIR / "devices" / device_file,
        tmp_path,
        {"clip_name": "Clip 7036", "clip_mac": "aa:bb:cc:dd:ee:ff", "clip_label": "Desk", "api_key": key64},
    )
    assert res.returncode == 0, res.stderr
    cfg = json.loads((tmp_path / "config.yaml").read_text(encoding="utf-8"))
    assert cfg["devices"] == [{"name": "Clip 7036", "address": "AA:BB:CC:DD:EE:FF", "label": "Desk", "language": "auto"}]
    assert cfg["api"]["key"] == key64
    assert (tmp_path / "api_key").read_text(encoding="utf-8").strip() == key64


@pytest.mark.parametrize("device_file", ["rk3576_stack.yaml", "rk3588_stack.yaml"])
def test_config_writer_rejects_mac_without_name_and_bad_name(device_file, tmp_path):
    r1 = _run_writer(SOL_DIR / "devices" / device_file, tmp_path, {"clip_mac": "AA:BB:CC:DD:EE:FF"})
    assert r1.returncode != 0 and "CLIP_NAME_REQUIRED_FOR_MAC" in r1.stderr

    r2 = _run_writer(SOL_DIR / "devices" / device_file, tmp_path, {"clip_name": "bad-name"})
    assert r2.returncode != 0 and "CLIP_NAME_INVALID" in r2.stderr


@pytest.mark.parametrize("device_file", ["rk3576_stack.yaml", "rk3588_stack.yaml"])
def test_config_writer_legacy_api_key_reuse_replacement_and_malformed_fail_closed(device_file, tmp_path):
    legacy = "b" * 64
    replacement = "c" * 64

    # 1. Valid legacy api_key is preserved when form input is empty.
    r_reuse = _run_writer(SOL_DIR / "devices" / device_file, tmp_path, {}, existing_key=legacy)
    assert r_reuse.returncode == 0, r_reuse.stderr
    cfg = json.loads((tmp_path / "config.yaml").read_text(encoding="utf-8"))
    assert cfg["api"]["key"] == legacy
    assert (tmp_path / "api_key").read_text(encoding="utf-8").strip() == legacy

    # 2. Explicit enterprise key replaces legacy key.
    r_replace = _run_writer(
        SOL_DIR / "devices" / device_file, tmp_path, {"api_key": replacement}, existing_key=legacy
    )
    assert r_replace.returncode == 0, r_replace.stderr
    cfg2 = json.loads((tmp_path / "config.yaml").read_text(encoding="utf-8"))
    assert cfg2["api"]["key"] == replacement
    assert (tmp_path / "api_key").read_text(encoding="utf-8").strip() == replacement

    # 3. Malformed, empty, or whitespace-only legacy api_key fails closed without overwriting config.yaml.
    before_cfg = (tmp_path / "config.yaml").read_text(encoding="utf-8")
    for bad_key in ("corrupted-key", "", "   ", "\n"):
        (tmp_path / "api_key").write_text(bad_key, encoding="utf-8")
        r_bad = _run_writer(SOL_DIR / "devices" / device_file, tmp_path, {})
        assert r_bad.returncode != 0 and "API_KEY_FILE_INVALID" in r_bad.stderr, f"failed for {bad_key!r}"
        assert (tmp_path / "config.yaml").read_text(encoding="utf-8") == before_cfg
