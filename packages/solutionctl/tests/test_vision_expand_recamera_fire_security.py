"""Contract and behavioral tests for reCamera Pro / reCamera 2002 expansion
on ``fire_smoke_detection`` and ``edge_security`` (generic vision base)."""

from __future__ import annotations

import json
import os
import re
import stat
import subprocess
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
SPEC_DIR = REPO_ROOT / "spec"

VISION_EDGE_DEB_URL = (
    "https://sensecraft-statics.seeed.cc/solution-app/recamera_ecosystem/"
    "packages/vision-edge_0.1.0_riscv64.deb"
)
VISION_EDGE_DEB_SHA256 = (
    "52fe31d9b28bdf90b0ae2fb1ed42454033f59fac4d29e555a47f1870db77f984"
)
FIRE_SMOKE_CVI_URL = (
    "https://sensecraft-statics.seeed.cc/solution-app/fire_smoke_detection/"
    "models/fire_smoke_yolo11n_cv181x_int8.cvimodel"
)
FIRE_SMOKE_CVI_SHA256 = (
    "5432481c4a6e7fb802899312b5a33e335725d873d684e91f1a9f24df95634a2b"
)
VISION_GENERIC_PKG_URL = (
    "https://sensecraft-statics.seeed.cc/solution-app/recamera_pro/"
    "packages/vision-generic-0.1.0-arm64.tar.gz"
)
FIRE_SMOKE_PRO_SHA256 = (
    "64b1b194143e4cf4a424b9702eafe913e905ef82383fc1672424c049a036b294"
)
YOLOV8N_CVI_URL = (
    "https://sensecraft-statics.seeed.cc/solution-app/recamera_ecosystem/"
    "packages/yolo8n_cv181x_int8.cvimodel"
)
YOLOV8N_CVI_SHA256 = (
    "c7d634f568fee4d7c2a6396fa4babeb2b1174980a9ef806cd3436f3793eaf8d0"
)
YOLOV8N_PRO_SHA256 = (
    "bb14763094ff06e9f39246eb330da8ae42fb28d1302e2a9d819cf2af2420107a"
)


def _load_yaml(rel: str) -> dict:
    return yaml.safe_load((REPO_ROOT / rel).read_text(encoding="utf-8"))


def _get_action(rel: str, name: str) -> dict:
    doc = _load_yaml(rel)
    for act in (doc.get("actions") or {}).get("after") or []:
        if act.get("name") == name:
            return act
    raise AssertionError(f"Action {name!r} not found in {rel}")


def _run_config_writer(rel: str, action_name: str, env_overrides: dict[str, str], tmp_path: Path):
    act = _get_action(rel, action_name)
    apps_dir = tmp_path / "apps"
    conf_path = tmp_path / "etc" / "vision-edge.conf"
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "VE_APPS_DIR": str(apps_dir),
        "VE_CONF_PATH": str(conf_path),
        **env_overrides,
    }
    res = subprocess.run(
        ["/bin/sh", "-c", act["run"]],
        env=env,
        capture_output=True,
        text=True,
    )
    return res, apps_dir, conf_path


def test_fire_smoke_j30_and_ai_camera_contract():
    sol = _load_yaml("solutions/fire_smoke_detection/solution.yaml")
    catalog = sol["intro"]["device_catalog"]
    assert {"recomputer_j30", "recamera_pro", "recamera_2002"} <= set(catalog)

    presets = {p["id"]: p for p in sol["intro"]["presets"]}
    assert list(presets) == ["ip_camera_box", "ai_camera"]

    # ip_camera_box includes recomputer_j30 without hardware verified badge
    compute_opts = {
        o["device_ref"]: o
        for g in presets["ip_camera_box"]["device_groups"]
        if g["id"] == "compute"
        for o in g["options"]
    }
    assert "recomputer_j30" in compute_opts
    assert not compute_opts["recomputer_j30"].get("verified")

    # ai_camera preset covers recamera_pro (default) + recamera_2002, no verified badge
    ai_cam = presets["ai_camera"]
    assert not ai_cam.get("verified")
    cam_group = ai_cam["device_groups"][0]
    assert cam_group["default"] == "recamera_pro"
    assert [o["device_ref"] for o in cam_group["options"]] == ["recamera_pro", "recamera_2002"]
    for opt in cam_group["options"]:
        assert not opt.get("verified")

    # Check Mode headings and step-level Troubleshooting before first Mode in EN and ZH
    for guide_name, ts_heading, mode_heading in (
        ("guide.md", "### Troubleshooting", "### Mode: reCamera Pro"),
        ("guide_zh.md", "### 故障排查", "### 模式: reCamera Pro"),
    ):
        text = (REPO_ROOT / "solutions/fire_smoke_detection" / guide_name).read_text(encoding="utf-8")
        assert "{#j30_remote type=remote device=recomputer_j30" in text
        assert "{#j30_local type=local device=recomputer_j30" in text
        ai_section = text.split("{#ai_camera}", 1)[1]
        ts_pos = ai_section.index(ts_heading)
        mode_pos = ai_section.index(mode_heading)
        assert ts_pos < mode_pos, f"{guide_name}: step-level Troubleshooting must precede first Mode"

    # Check pinned Pro & 2002 configs
    pro = _load_yaml("solutions/fire_smoke_detection/devices/recamera_pro_fire_smoke.yaml")
    assert pro["type"] == "recamera_pro_app"
    rpa = pro["recamera_pro_app"]
    assert rpa["app_id"] == "vision-generic"
    assert rpa["package"] == VISION_GENERIC_PKG_URL
    assert rpa["require_installed"] is True
    assert "signature" not in rpa
    assert rpa["config"]["profile"] == "fire_smoke_v1"
    assert rpa["config"]["tracker_enabled"] is False
    assert rpa["config"]["labels_json"] == '{"0":"smoke","1":"fire"}'
    assert rpa["config"]["model_sha256"] == FIRE_SMOKE_PRO_SHA256
    mqtt_host_input = next(i for i in pro["user_inputs"] if i["id"] == "mqtt_host")
    assert "default" not in mqtt_host_input and mqtt_host_input["required"] is False

    c2002 = _load_yaml("solutions/fire_smoke_detection/devices/recamera_2002_fire_smoke.yaml")
    assert c2002["type"] == "recamera_cpp"
    assert c2002["binary"]["deb_package"]["path"] == VISION_EDGE_DEB_URL
    assert c2002["binary"]["deb_package"]["checksum"]["sha256"] == VISION_EDGE_DEB_SHA256
    assert c2002["binary"]["models"][0]["path"] == FIRE_SMOKE_CVI_URL
    assert c2002["binary"]["models"][0]["checksum"]["sha256"] == FIRE_SMOKE_CVI_SHA256
    assert c2002["binary"]["auto_start"] is False


def test_edge_security_ai_camera_contract():
    sol = _load_yaml("solutions/edge_security/solution.yaml")
    catalog = sol["intro"]["device_catalog"]
    assert {"recamera_pro", "recamera_2002"} <= set(catalog)

    presets = {p["id"]: p for p in sol["intro"]["presets"]}
    assert list(presets) == ["single_box", "hub_only", "ai_camera"]
    ai_cam = presets["ai_camera"]
    assert not ai_cam.get("verified")
    cam_group = ai_cam["device_groups"][0]
    assert cam_group["default"] == "recamera_pro"
    assert [o["device_ref"] for o in cam_group["options"]] == ["recamera_pro", "recamera_2002"]
    for opt in cam_group["options"]:
        assert not opt.get("verified")

    for guide_name, ts_heading, mode_heading in (
        ("guide.md", "### Troubleshooting", "### Mode: reCamera Pro"),
        ("guide_zh.md", "### 故障排查", "### 模式: reCamera Pro"),
    ):
        text = (REPO_ROOT / "solutions/edge_security" / guide_name).read_text(encoding="utf-8")
        ai_section = text.split("{#ai_camera}", 1)[1]
        ts_pos = ai_section.index(ts_heading)
        mode_pos = ai_section.index(mode_heading)
        assert ts_pos < mode_pos, f"{guide_name}: step-level Troubleshooting must precede first Mode"

    pro = _load_yaml("solutions/edge_security/devices/recamera_pro_security.yaml")
    assert pro["type"] == "recamera_pro_app"
    rpa = pro["recamera_pro_app"]
    assert rpa["app_id"] == "vision-generic"
    assert rpa["package"] == VISION_GENERIC_PKG_URL
    assert rpa["require_installed"] is True
    assert "signature" not in rpa
    assert rpa["config"]["profile"] == "esk_hub_v1"
    assert rpa["config"]["tracker_enabled"] is True
    assert rpa["config"]["labels_json"] == '{"0":"person"}'
    assert rpa["config"]["model_sha256"] == YOLOV8N_PRO_SHA256
    # Non-loopback preview must stay gated behind preview_token
    assert "preview_bind" not in rpa["config"]
    preview_rule = next(c for c in rpa["config_when"] if c.get("when_present") == "preview_token")
    assert preview_rule["config"]["preview_bind"] == "0.0.0.0"
    assert preview_rule["config"]["preview_port"] == 8099
    mqtt_host_input = next(i for i in pro["user_inputs"] if i["id"] == "mqtt_host")
    assert "default" not in mqtt_host_input and mqtt_host_input["required"] is True

    c2002 = _load_yaml("solutions/edge_security/devices/recamera_2002_security.yaml")
    assert c2002["type"] == "recamera_cpp"
    assert c2002["binary"]["deb_package"]["path"] == VISION_EDGE_DEB_URL
    assert c2002["binary"]["deb_package"]["checksum"]["sha256"] == VISION_EDGE_DEB_SHA256
    assert c2002["binary"]["models"][0]["path"] == YOLOV8N_CVI_URL
    assert c2002["binary"]["models"][0]["checksum"]["sha256"] == YOLOV8N_CVI_SHA256
    assert c2002["binary"]["auto_start"] is False

    dash = _load_yaml("solutions/edge_security/devices/ai_camera_dashboard.yaml")
    hub_host_input = next(i for i in dash["user_inputs"] if i["id"] == "hub_host")
    assert "default" not in hub_host_input and hub_host_input["required"] is True


def test_fire_smoke_recamera_2002_config_writer_behavior(tmp_path):
    rel = "solutions/fire_smoke_detection/devices/recamera_2002_fire_smoke.yaml"
    act_name = "Configure vision-edge for fire & smoke detection"

    # 1. With MQTT broker + credentials -> 0600 password_file, no inline password
    res, apps_dir, conf_path = _run_config_writer(
        rel,
        act_name,
        {
            "VE_DEVICE_ID": "yard-cam-01",
            "VE_STREAM_ID": "cam-01",
            "VE_CONFIDENCE": "0.35",
            "VE_WINDOW_SIZE": "8",
            "VE_MIN_HITS": "5",
            "VE_COOLDOWN_S": "5.0",
            "VE_MQTT_HOST": "broker.local",
            "VE_MQTT_PORT": "1883",
            "VE_MQTT_USERNAME": "edge_user",
            "VE_MQTT_PASSWORD": 's3cr3t!$%"\\ok',
        },
        tmp_path,
    )
    assert res.returncode == 0, res.stderr
    cfg_file = apps_dir / "vision-edge.config.json"
    pw_file = apps_dir / "vision-edge.mqtt.password"
    assert stat.S_IMODE(cfg_file.stat().st_mode) == 0o600
    assert stat.S_IMODE(pw_file.stat().st_mode) == 0o600
    assert pw_file.read_text(encoding="utf-8") == 's3cr3t!$%"\\ok'

    cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
    assert cfg["schema"] == "vb.config/1"
    assert cfg["device_id"] == "yard-cam-01"
    assert cfg["backend"]["name"] == "cvi"
    assert cfg["backend"]["model_sha256"] == FIRE_SMOKE_CVI_SHA256
    assert cfg["backend"]["decoder"] == {
        "type": "yolov8_dfl",
        "num_classes": 2,
        "reg_max": 16,
        "strides": [8, 16, 32],
    }
    assert cfg["tracker"] == {"enabled": False}
    assert "password" not in cfg["mqtt"]
    assert cfg["mqtt"]["enabled"] is True
    assert cfg["mqtt"]["username"] == "edge_user"
    assert cfg["mqtt"]["password_file"] == str(pw_file)
    assert cfg["streams"][0]["url"] == "camera://vpss0"
    an = cfg["streams"][0]["options"]["analyzers"]
    assert len(an) == 1 and an[0]["name"] == "temporal_debounce"
    assert an[0]["config"] == {
        "window_size": 8,
        "min_hits": 5,
        "min_confidence": 0.35,
        "cooldown_s": 5.0,
        "classes": [0, 1],
    }
    assert cfg["app"]["options"]["labels"] == {"0": "smoke", "1": "fire"}
    assert cfg["app"]["options"]["output"]["profile"] == "fire_smoke_v1"
    assert "STREAM_MODE=ws" in conf_path.read_text(encoding="utf-8")

    # 2. Re-run with empty mqtt_host & empty mqtt_password -> removes stale password file & disables mqtt
    res2, _, _ = _run_config_writer(
        rel,
        act_name,
        {
            "VE_DEVICE_ID": "yard-cam-01",
            "VE_STREAM_ID": "cam-01",
            "VE_CONFIDENCE": "0.4",
            "VE_WINDOW_SIZE": "6",
            "VE_MIN_HITS": "4",
            "VE_COOLDOWN_S": "3.0",
            "VE_MQTT_HOST": "",
            "VE_MQTT_PORT": "1883",
            "VE_MQTT_USERNAME": "",
            "VE_MQTT_PASSWORD": "",
        },
        tmp_path,
    )
    assert res2.returncode == 0, res2.stderr
    assert not pw_file.exists()
    cfg2 = json.loads(cfg_file.read_text(encoding="utf-8"))
    assert cfg2["mqtt"]["enabled"] is False
    assert "password_file" not in cfg2["mqtt"]


def test_edge_security_recamera_2002_config_writer_behavior(tmp_path):
    rel = "solutions/edge_security/devices/recamera_2002_security.yaml"
    act_name = "Configure vision-edge for Edge Security Shared Hub"

    # 1. Loopback preview when preview_advertise_host is empty
    res, apps_dir, conf_path = _run_config_writer(
        rel,
        act_name,
        {
            "VE_DEVICE_ID": "gate-cam-01",
            "VE_STREAM_ID": "cam-0",
            "VE_CONFIDENCE": "0.35",
            "VE_MQTT_HOST": "192.168.10.20",
            "VE_MQTT_PORT": "1883",
            "VE_MQTT_USERNAME": "hub_client",
            "VE_MQTT_PASSWORD": "hub-secret-value",
            "VE_PREVIEW_ADVERTISE_HOST": "",
        },
        tmp_path,
    )
    assert res.returncode == 0, res.stderr
    cfg_file = apps_dir / "vision-edge.config.json"
    pw_file = apps_dir / "vision-edge.mqtt.password"
    cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
    assert cfg["schema"] == "vb.config/1"
    assert cfg["backend"]["model_sha256"] == YOLOV8N_CVI_SHA256
    assert cfg["backend"]["decoder"]["num_classes"] == 80
    assert cfg["tracker"]["enabled"] is True
    assert cfg["streams"][0]["options"]["classes_filter"] == [0]
    assert cfg["streams"][0]["options"]["analyzers"] == []
    assert cfg["app"]["options"]["labels"] == {"0": "person"}
    assert cfg["app"]["options"]["output"]["profile"] == "esk_hub_v1"
    assert cfg["app"]["options"]["output"]["preview_bind_host"] == "127.0.0.1"
    assert cfg["mqtt"]["topic_root"] == "sensecraft/security/gate-cam-01"
    assert "password" not in cfg["mqtt"]
    assert cfg["mqtt"]["password_file"] == str(pw_file)
    assert stat.S_IMODE(pw_file.stat().st_mode) == 0o600
    assert "STREAM_MODE=ws" in conf_path.read_text(encoding="utf-8")

    # 2. Setting preview_advertise_host binds preview to 0.0.0.0
    res2, _, _ = _run_config_writer(
        rel,
        act_name,
        {
            "VE_DEVICE_ID": "gate-cam-01",
            "VE_STREAM_ID": "cam-0",
            "VE_CONFIDENCE": "0.35",
            "VE_MQTT_HOST": "192.168.10.20",
            "VE_MQTT_PORT": "1883",
            "VE_MQTT_USERNAME": "",
            "VE_MQTT_PASSWORD": "",
            "VE_PREVIEW_ADVERTISE_HOST": "192.168.10.61",
        },
        tmp_path,
    )
    assert res2.returncode == 0, res2.stderr
    cfg2 = json.loads(cfg_file.read_text(encoding="utf-8"))
    assert cfg2["app"]["options"]["output"]["preview_bind_host"] == "0.0.0.0"
    assert cfg2["app"]["options"]["output"]["preview_advertise_host"] == "192.168.10.61"


@pytest.mark.parametrize(
    "overrides",
    [
        {"VE_DEVICE_ID": "123numeric"},
        {"VE_DEVICE_ID": "cam$(id)"},
        {"VE_MIN_HITS": "9", "VE_WINDOW_SIZE": "8"},
        {"VE_CONFIDENCE": "1.5"},
        {"VE_COOLDOWN_S": "05"},
        {"VE_MQTT_PORT": "70000"},
        {"VE_MQTT_HOST": "bad;host"},
        {"VE_MQTT_USERNAME": 'bad"quote'},
        {"VE_MQTT_PASSWORD": "line1\nline2"},
        {"VE_MQTT_PASSWORD": "line1\rline2"},
    ],
)
def test_fire_smoke_config_writer_rejects_invalid_inputs(tmp_path, overrides):
    rel = "solutions/fire_smoke_detection/devices/recamera_2002_fire_smoke.yaml"
    act_name = "Configure vision-edge for fire & smoke detection"
    base = {
        "VE_DEVICE_ID": "yard-cam-01",
        "VE_STREAM_ID": "cam-01",
        "VE_CONFIDENCE": "0.35",
        "VE_WINDOW_SIZE": "8",
        "VE_MIN_HITS": "5",
        "VE_COOLDOWN_S": "5.0",
        "VE_MQTT_HOST": "192.168.1.50",
        "VE_MQTT_PORT": "1883",
        "VE_MQTT_USERNAME": "u",
        "VE_MQTT_PASSWORD": "p",
    }
    base.update(overrides)
    res, apps_dir, _ = _run_config_writer(rel, act_name, base, tmp_path)
    assert res.returncode != 0
    assert not (apps_dir / "vision-edge.config.json").exists()


def test_edge_security_config_writer_rejects_empty_mqtt_host_and_symlinks(tmp_path):
    rel = "solutions/edge_security/devices/recamera_2002_security.yaml"
    act_name = "Configure vision-edge for Edge Security Shared Hub"
    base = {
        "VE_DEVICE_ID": "gate-cam-01",
        "VE_STREAM_ID": "cam-0",
        "VE_CONFIDENCE": "0.35",
        "VE_MQTT_HOST": "",
        "VE_MQTT_PORT": "1883",
        "VE_MQTT_USERNAME": "",
        "VE_MQTT_PASSWORD": "",
        "VE_PREVIEW_ADVERTISE_HOST": "",
    }
    res, apps_dir, _ = _run_config_writer(rel, act_name, base, tmp_path)
    assert res.returncode != 0

    # Symlink target must be refused
    apps_dir.mkdir(parents=True, exist_ok=True)
    victim = tmp_path / "victim.txt"
    victim.write_text("untouched", encoding="utf-8")
    (apps_dir / "vision-edge.config.json").symlink_to(victim)
    base["VE_MQTT_HOST"] = "192.168.1.50"
    res2, _, _ = _run_config_writer(rel, act_name, base, tmp_path)
    assert res2.returncode != 0
    assert victim.read_text(encoding="utf-8") == "untouched"


def test_config_writer_actions_do_not_interpolate_placeholders_in_shell():
    for rel in (
        "solutions/fire_smoke_detection/devices/recamera_2002_fire_smoke.yaml",
        "solutions/edge_security/devices/recamera_2002_security.yaml",
    ):
        doc = _load_yaml(rel)
        for act in (doc.get("actions") or {}).get("after") or []:
            assert not re.search(r"\{\{", act.get("run", "")), f"Inline {{{{ in {rel}: {act['name']}"
