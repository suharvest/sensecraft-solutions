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
from sensecraft_solution_spec import markdown_parser as mp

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


def _parse_guides(sol_id: str):
    caps = json.loads((SPEC_DIR / "capabilities.json").read_text(encoding="utf-8"))
    valid_step_types = set((caps.get("deployers") or {}).keys())
    prev = mp._STEP_TYPE_PROVIDER
    mp.register_step_type_provider(lambda: valid_step_types)
    try:
        sol_dir = REPO_ROOT / "solutions" / sol_id
        en_text = (sol_dir / "guide.md").read_text(encoding="utf-8")
        zh_text = (sol_dir / "guide_zh.md").read_text(encoding="utf-8")
        en_guide = mp.parse_single_language_guide(en_text, "en")
        zh_guide = mp.parse_single_language_guide(zh_text, "zh")
        parsed, validation = mp.parse_guide_multilang({"en": en_text, "zh": zh_text})
        return en_guide, zh_guide, parsed, validation
    finally:
        mp.register_step_type_provider(prev)


def test_fire_smoke_j30_and_ai_camera_contract():
    sol = _load_yaml("solutions/fire_smoke_detection/solution.yaml")
    catalog = sol["intro"]["device_catalog"]
    assert {"recomputer_j30", "recamera_2002"} <= set(catalog)
    # recamera_pro is intentionally deferred until vision-generic 0.1.1 ships a fire/smoke manifest
    assert "recamera_pro" not in catalog
    assert not (REPO_ROOT / "solutions/fire_smoke_detection/devices/recamera_pro_fire_smoke.yaml").exists()

    presets = {p["id"]: p for p in sol["intro"]["presets"]}
    assert list(presets) == ["ip_camera_box", "ai_camera"]

    compute_opts = {
        o["device_ref"]: o
        for g in presets["ip_camera_box"]["device_groups"]
        if g["id"] == "compute"
        for o in g["options"]
    }
    assert "recomputer_j30" in compute_opts
    assert not compute_opts["recomputer_j30"].get("verified")

    ai_cam = presets["ai_camera"]
    assert not ai_cam.get("verified")
    cam_group = ai_cam["device_groups"][0]
    assert cam_group["default"] == "recamera_2002"
    assert [o["device_ref"] for o in cam_group["options"]] == ["recamera_2002"]
    assert not cam_group["options"][0].get("verified")

    en_guide, zh_guide, parsed, validation = _parse_guides("fire_smoke_detection")
    assert not en_guide.errors and not zh_guide.errors and validation.valid
    en_box = next(p for p in en_guide.presets if p.id == "ip_camera_box")
    zh_box = next(p for p in zh_guide.presets if p.id == "ip_camera_box")
    for guide_box in (en_box, zh_box):
        t_by_id = {t.id: t for t in guide_box.steps[0].targets}
        assert t_by_id["j30_remote"].device == "recomputer_j30"
        assert t_by_id["j30_remote"].config_file == "devices/jetson_fire_smoke.yaml"
        assert t_by_id["j30_local"].device == "recomputer_j30"
        assert t_by_id["j30_local"].config_file == "devices/jetson_fire_smoke.yaml"

    en_ai = next(p for p in en_guide.presets if p.id == "ai_camera")
    zh_ai = next(p for p in zh_guide.presets if p.id == "ai_camera")
    assert en_ai.steps[0].type == zh_ai.steps[0].type == "recamera_cpp"
    assert en_ai.steps[0].config_file == zh_ai.steps[0].config_file == "devices/recamera_2002_fire_smoke.yaml"

    c2002 = _load_yaml("solutions/fire_smoke_detection/devices/recamera_2002_fire_smoke.yaml")
    assert c2002["type"] == "recamera_cpp"
    assert c2002["binary"]["deb_package"]["path"] == VISION_EDGE_DEB_URL
    assert c2002["binary"]["deb_package"]["checksum"]["sha256"] == VISION_EDGE_DEB_SHA256
    assert c2002["binary"]["models"][0]["path"] == FIRE_SMOKE_CVI_URL
    assert c2002["binary"]["models"][0]["checksum"]["sha256"] == FIRE_SMOKE_CVI_SHA256
    assert c2002["binary"]["auto_start"] is False
    dbg = next(i for i in c2002["user_inputs"] if i["id"] == "debug_stream")
    assert dbg["default"] == "disabled"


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

    # Verify parsed EN/ZH Mode objects (ids, devices, config_file, default) and step-level Troubleshooting order
    en_guide, zh_guide, _, validation = _parse_guides("edge_security")
    assert not en_guide.errors and not zh_guide.errors and validation.valid
    expected_modes = [
        ("recamera_pro", "recamera_pro", "devices/recamera_pro_security.yaml", True),
        ("recamera_2002", "recamera_2002", "devices/recamera_2002_security.yaml", False),
    ]
    for guide in (en_guide, zh_guide):
        ai_p = next(p for p in guide.presets if p.id == "ai_camera")
        step1 = ai_p.steps[0]
        got_modes = [(m.id, m.device, m.config_file, bool(m.default)) for m in (step1.modes or [])]
        assert got_modes == expected_modes

    for guide_name, ts_heading, mode_heading in (
        ("guide.md", "### Troubleshooting", "### Mode: reCamera Pro"),
        ("guide_zh.md", "### 故障排查", "### 模式: reCamera Pro"),
    ):
        text = (REPO_ROOT / "solutions/edge_security" / guide_name).read_text(encoding="utf-8")
        ai_section = text.split("{#ai_camera}", 1)[1]
        assert ai_section.index(ts_heading) < ai_section.index(mode_heading)

    # Verify recamera_pro_security.yaml fixes M1, M2, M3, M8, m1
    pro = _load_yaml("solutions/edge_security/devices/recamera_pro_security.yaml")
    assert pro["type"] == "recamera_pro_app"
    rpa = pro["recamera_pro_app"]
    assert rpa["app_id"] == "vision-generic"
    assert rpa["require_installed"] is True
    # M8: omitting `package` prevents automatic install + implicit 404 `.sig` lookup
    assert "package" not in rpa and "signature" not in rpa
    cfg = rpa["config"]
    assert cfg["profile"] == "esk_hub_v1"
    assert cfg["tracker_enabled"] is True
    assert cfg["labels_json"] == '{"0":"person"}'
    assert cfg["model_sha256"] == YOLOV8N_PRO_SHA256
    # M1 + M2: explicit reset of all optional/persisted fields & preview disabled
    for key, expected in (
        ("vb_config_json", ""),
        ("analyzers_json", ""),
        ("classes_filter", ""),
        ("topic_root", ""),
        ("mqtt_username", ""),
        ("mqtt_password", ""),
        ("preview_port", 0),
        ("preview_bind", "127.0.0.1"),
        ("preview_token", ""),
        ("preview_advertise_host", ""),
    ):
        assert cfg[key] == expected, f"Expected base config reset {key}={expected!r}"
    assert [c["when_present"] for c in rpa["config_when"]] == ["mqtt_username", "mqtt_password"]

    # M3 + m1: validation patterns block numeric-only credentials/hosts and out-of-range confidence
    inputs_by_id = {i["id"]: i for i in pro["user_inputs"]}
    assert "default" not in inputs_by_id["mqtt_host"] and inputs_by_id["mqtt_host"]["required"] is True
    assert "preview_token" not in inputs_by_id and "preview_advertise_host" not in inputs_by_id

    host_re = re.compile(inputs_by_id["mqtt_host"]["validation"]["pattern"])
    assert host_re.fullmatch("192.168.1.50") and host_re.fullmatch("hub.local")
    assert not host_re.fullmatch("12345") and not host_re.fullmatch("12.34")

    for cred_id in ("mqtt_username", "mqtt_password"):
        cred_re = re.compile(inputs_by_id[cred_id]["validation"]["pattern"])
        assert cred_re.fullmatch("") and cred_re.fullmatch("user123") and cred_re.fullmatch("p@ss001")
        for bad in ("12345", "00123", "3.14", "-42", " 99 "):
            assert not cred_re.fullmatch(bad), f"{cred_id} must reject coercible numeric {bad!r}"

    conf_re = re.compile(inputs_by_id["confidence"]["validation"]["pattern"])
    for ok in ("0.05", "0.35", "0.5", "0.95"):
        assert conf_re.fullmatch(ok), f"confidence should accept {ok}"
    for bad in ("0.0", "0.04", "0.96", "1.0", "1.5"):
        assert not conf_re.fullmatch(bad), f"confidence must reject {bad}"

    c2002 = _load_yaml("solutions/edge_security/devices/recamera_2002_security.yaml")
    assert c2002["type"] == "recamera_cpp"
    assert c2002["binary"]["deb_package"]["path"] == VISION_EDGE_DEB_URL
    assert c2002["binary"]["deb_package"]["checksum"]["sha256"] == VISION_EDGE_DEB_SHA256
    assert c2002["binary"]["models"][0]["path"] == YOLOV8N_CVI_URL
    assert c2002["binary"]["models"][0]["checksum"]["sha256"] == YOLOV8N_CVI_SHA256
    assert c2002["binary"]["auto_start"] is False
    dbg = next(i for i in c2002["user_inputs"] if i["id"] == "debug_stream")
    assert dbg["default"] == "disabled"

    dash = _load_yaml("solutions/edge_security/devices/ai_camera_dashboard.yaml")
    hub_host_input = next(i for i in dash["user_inputs"] if i["id"] == "hub_host")
    assert "default" not in hub_host_input and hub_host_input["required"] is True


def test_fire_smoke_recamera_2002_config_writer_behavior(tmp_path):
    rel = "solutions/fire_smoke_detection/devices/recamera_2002_fire_smoke.yaml"
    act_name = "Configure vision-edge for fire & smoke detection"

    # 1. Default deployment: MQTT + 0600 password_file, network debug WS closed by default (M7)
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
            "VE_DEBUG_STREAM": "disabled",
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

    conf_txt = conf_path.read_text(encoding="utf-8")
    assert f"CONFIG_PATH={cfg_file}" in conf_txt
    assert "STREAM_MODE=none" in conf_txt
    assert "DEBUG_ENABLED=0" in conf_txt

    # 2. Re-run with empty mqtt_host/password + explicit ws_lan opt-in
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
            "VE_DEBUG_STREAM": "ws_lan",
        },
        tmp_path,
    )
    assert res2.returncode == 0, res2.stderr
    assert not pw_file.exists()
    cfg2 = json.loads(cfg_file.read_text(encoding="utf-8"))
    assert cfg2["mqtt"]["enabled"] is False
    assert "password_file" not in cfg2["mqtt"]
    conf_txt2 = conf_path.read_text(encoding="utf-8")
    assert "STREAM_MODE=ws" in conf_txt2
    assert "DEBUG_ENABLED=1" in conf_txt2


def test_edge_security_recamera_2002_config_writer_behavior(tmp_path):
    rel = "solutions/edge_security/devices/recamera_2002_security.yaml"
    act_name = "Configure vision-edge for Edge Security Shared Hub"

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
            "VE_DEBUG_STREAM": "disabled",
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
    conf_txt = conf_path.read_text(encoding="utf-8")
    assert f"CONFIG_PATH={cfg_file}" in conf_txt
    assert "STREAM_MODE=none" in conf_txt
    assert "DEBUG_ENABLED=0" in conf_txt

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
            "VE_DEBUG_STREAM": "disabled",
        },
        tmp_path,
    )
    assert res2.returncode == 0, res2.stderr
    assert not pw_file.exists()
    cfg2 = json.loads(cfg_file.read_text(encoding="utf-8"))
    assert cfg2["app"]["options"]["output"]["preview_bind_host"] == "0.0.0.0"
    assert cfg2["app"]["options"]["output"]["preview_advertise_host"] == "192.168.10.61"


@pytest.mark.parametrize(
    "overrides",
    [
        {"VE_DEVICE_ID": "123numeric"},
        {"VE_DEVICE_ID": "cam$(id)"},
        {"VE_DEVICE_ID": "cam1\ncam2"},
        {"VE_STREAM_ID": "cam0\ncam1"},
        {"VE_MIN_HITS": "9", "VE_WINDOW_SIZE": "8"},
        {"VE_CONFIDENCE": "1.0"},
        {"VE_CONFIDENCE": "0.04"},
        {"VE_COOLDOWN_S": "05"},
        {"VE_COOLDOWN_S": "301"},
        {"VE_MQTT_PORT": "70000"},
        {"VE_MQTT_HOST": "bad;host"},
        {"VE_MQTT_HOST": "192.168.1.50\n192.168.1.51"},
        {"VE_MQTT_USERNAME": 'bad"quote'},
        {"VE_MQTT_USERNAME": "good_user\nevil_line"},
        {"VE_MQTT_PASSWORD": "line1\nline2"},
        {"VE_MQTT_PASSWORD": "line1\rline2"},
        {"VE_DEBUG_STREAM": "rtsp"},
    ],
)
def test_fire_smoke_config_writer_rejects_invalid_and_multiline_inputs(tmp_path, overrides):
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
        "VE_DEBUG_STREAM": "disabled",
    }
    base.update(overrides)
    res, apps_dir, _ = _run_config_writer(rel, act_name, base, tmp_path)
    assert res.returncode != 0
    assert not (apps_dir / "vision-edge.config.json").exists()


@pytest.mark.parametrize(
    "overrides",
    [
        {"VE_MQTT_HOST": ""},
        {"VE_MQTT_HOST": "192.168.1.50\n192.168.1.51"},
        {"VE_MQTT_USERNAME": "good_user\nevil_line"},
        {"VE_PREVIEW_ADVERTISE_HOST": "192.168.1.60\nevil"},
        {"VE_CONFIDENCE": "1.0"},
        {"VE_DEBUG_STREAM": "both"},
    ],
)
def test_edge_security_config_writer_rejects_invalid_and_multiline_inputs(tmp_path, overrides):
    rel = "solutions/edge_security/devices/recamera_2002_security.yaml"
    act_name = "Configure vision-edge for Edge Security Shared Hub"
    base = {
        "VE_DEVICE_ID": "gate-cam-01",
        "VE_STREAM_ID": "cam-0",
        "VE_CONFIDENCE": "0.35",
        "VE_MQTT_HOST": "192.168.1.50",
        "VE_MQTT_PORT": "1883",
        "VE_MQTT_USERNAME": "u",
        "VE_MQTT_PASSWORD": "p",
        "VE_PREVIEW_ADVERTISE_HOST": "",
        "VE_DEBUG_STREAM": "disabled",
    }
    base.update(overrides)
    res, apps_dir, _ = _run_config_writer(rel, act_name, base, tmp_path)
    assert res.returncode != 0
    assert not (apps_dir / "vision-edge.config.json").exists()


@pytest.mark.parametrize(
    "rel,act_name,base_env",
    [
        (
            "solutions/fire_smoke_detection/devices/recamera_2002_fire_smoke.yaml",
            "Configure vision-edge for fire & smoke detection",
            {
                "VE_DEVICE_ID": "yard-cam-01",
                "VE_STREAM_ID": "cam-01",
                "VE_CONFIDENCE": "0.35",
                "VE_WINDOW_SIZE": "8",
                "VE_MIN_HITS": "5",
                "VE_COOLDOWN_S": "5.0",
                "VE_MQTT_HOST": "192.168.1.50",
                "VE_MQTT_PORT": "1883",
                "VE_MQTT_USERNAME": "u",
                "VE_MQTT_PASSWORD": "old-password",
                "VE_DEBUG_STREAM": "disabled",
            },
        ),
        (
            "solutions/edge_security/devices/recamera_2002_security.yaml",
            "Configure vision-edge for Edge Security Shared Hub",
            {
                "VE_DEVICE_ID": "gate-cam-01",
                "VE_STREAM_ID": "cam-0",
                "VE_CONFIDENCE": "0.35",
                "VE_MQTT_HOST": "192.168.1.50",
                "VE_MQTT_PORT": "1883",
                "VE_MQTT_USERNAME": "u",
                "VE_MQTT_PASSWORD": "old-password",
                "VE_PREVIEW_ADVERTISE_HOST": "",
                "VE_DEBUG_STREAM": "disabled",
            },
        ),
    ],
)
def test_config_writer_filesystem_hardening_and_atomic_preservation(tmp_path, rel, act_name, base_env):
    # 1. Establish valid working live config + password
    res, apps_dir, conf_path = _run_config_writer(rel, act_name, base_env, tmp_path)
    assert res.returncode == 0, res.stderr
    cfg_file = apps_dir / "vision-edge.config.json"
    pw_file = apps_dir / "vision-edge.mqtt.password"
    orig_cfg = cfg_file.read_text(encoding="utf-8")
    orig_pw = pw_file.read_text(encoding="utf-8")

    # 2. Failed update (e.g. symlink at conf_path) must leave live config AND password completely intact (M5 + M6)
    victim = tmp_path / "victim.conf"
    victim.write_text("untouched", encoding="utf-8")
    conf_path.unlink()
    conf_path.symlink_to(victim)
    res_fail, _, _ = _run_config_writer(
        rel, act_name, {**base_env, "VE_MQTT_PASSWORD": ""}, tmp_path
    )
    assert res_fail.returncode != 0
    assert cfg_file.read_text(encoding="utf-8") == orig_cfg
    assert pw_file.read_text(encoding="utf-8") == orig_pw
    assert victim.read_text(encoding="utf-8") == "untouched"

    # 3. Directory at destination file path must be rejected (M6)
    dir_case = tmp_path / "dir_case"
    (dir_case / "apps" / "vision-edge.config.json").mkdir(parents=True)
    res_dir, _, _ = _run_config_writer(rel, act_name, base_env, dir_case)
    assert res_dir.returncode != 0

    # 4. Symlink parent directory must be rejected (M6)
    sym_case = tmp_path / "sym_case"
    sym_case.mkdir()
    real_dir = tmp_path / "real_apps"
    real_dir.mkdir()
    (sym_case / "apps").symlink_to(real_dir)
    res_sym, _, _ = _run_config_writer(rel, act_name, base_env, sym_case)
    assert res_sym.returncode != 0
    assert not (real_dir / "vision-edge.config.json").exists()


def test_config_writer_actions_do_not_interpolate_placeholders_in_shell():
    for rel in (
        "solutions/fire_smoke_detection/devices/recamera_2002_fire_smoke.yaml",
        "solutions/edge_security/devices/recamera_2002_security.yaml",
    ):
        doc = _load_yaml(rel)
        for act in (doc.get("actions") or {}).get("after") or []:
            assert not re.search(r"\{\{", act.get("run", "")), f"Inline {{{{ in {rel}: {act['name']}"
