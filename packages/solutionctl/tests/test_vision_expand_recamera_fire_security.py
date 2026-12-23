"""Contract and behavioral tests for reCamera Pro / reCamera 2002 expansion
on ``fire_smoke_detection`` and ``edge_security`` (generic vision base)."""

from __future__ import annotations

import json
import os
import re
import shutil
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

SHELLS: list[list[str]] = [["/bin/sh", "-c"]]
if shutil.which("busybox"):
    SHELLS.append(["busybox", "ash", "-c"])


def _load_yaml(rel: str) -> dict:
    return yaml.safe_load((REPO_ROOT / rel).read_text(encoding="utf-8"))


def _get_action(rel: str, name: str) -> dict:
    doc = _load_yaml(rel)
    for act in (doc.get("actions") or {}).get("after") or []:
        if act.get("name") == name:
            return act
    raise AssertionError(f"Action {name!r} not found in {rel}")


def _make_mock_init(tmp_path: Path, *, fail_on: str = "") -> tuple[Path, Path]:
    log_file = tmp_path / "init.log"
    script = tmp_path / "mock-K92vision-edge"
    script.write_text(
        f"""#!/bin/sh
echo "$1" >> "{log_file}"
if [ "$1" = "{fail_on}" ]; then
  echo "mock init failure on $1" >&2
  exit 1
fi
exit 0
""",
        encoding="utf-8",
    )
    script.chmod(0o755)
    return script, log_file


def _run_config_writer(
    rel: str,
    action_name: str,
    env_overrides: dict[str, str],
    tmp_path: Path,
    *,
    shell_cmd: list[str] | None = None,
    init_script: Path | None = None,
):
    act = _get_action(rel, action_name)
    apps_dir = tmp_path / "apps"
    conf_path = tmp_path / "etc" / "vision-edge.conf"
    secrets_path = tmp_path / "etc" / "vision-edge.secrets"
    if init_script is None:
        init_script, _ = _make_mock_init(tmp_path)
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "VE_APPS_DIR": str(apps_dir),
        "VE_CONF_PATH": str(conf_path),
        "VE_SECRETS_PATH": str(secrets_path),
        "VE_INIT_SCRIPT": str(init_script),
        **env_overrides,
    }
    cmd = (shell_cmd or ["/bin/sh", "-c"]) + [act["run"]]
    res = subprocess.run(cmd, env=env, capture_output=True, text=True)
    return res, apps_dir, conf_path, secrets_path


def _parse_kv_lines(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        k, _, v = stripped.partition("=")
        out[k] = v
    return out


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

    en_guide, zh_guide, _, validation = _parse_guides("fire_smoke_detection")
    assert not en_guide.errors and not zh_guide.errors and validation.valid
    for guide in (en_guide, zh_guide):
        box = next(p for p in guide.presets if p.id == "ip_camera_box")
        t_by_id = {t.id: t for t in box.steps[0].targets}
        assert t_by_id["j30_remote"].device == "recomputer_j30"
        assert t_by_id["j30_remote"].config_file == "devices/jetson_fire_smoke.yaml"
        assert t_by_id["j30_local"].device == "recomputer_j30"
        assert t_by_id["j30_local"].config_file == "devices/jetson_fire_smoke.yaml"
        ai = next(p for p in guide.presets if p.id == "ai_camera")
        assert ai.steps[0].type == "recamera_cpp"
        assert ai.steps[0].config_file == "devices/recamera_2002_fire_smoke.yaml"

    c2002 = _load_yaml("solutions/fire_smoke_detection/devices/recamera_2002_fire_smoke.yaml")
    assert c2002["type"] == "recamera_cpp"
    assert c2002["binary"]["deb_package"]["path"] == VISION_EDGE_DEB_URL
    assert c2002["binary"]["deb_package"]["checksum"]["sha256"] == VISION_EDGE_DEB_SHA256
    assert c2002["binary"]["models"][0]["path"] == FIRE_SMOKE_CVI_URL
    assert c2002["binary"]["models"][0]["checksum"]["sha256"] == FIRE_SMOKE_CVI_SHA256
    # M02: engine-managed boot registration must stay enabled
    assert c2002["binary"]["auto_start"] is True
    # M04: never pass MQTT password through actions.after[].env
    inputs_by_id = {i["id"]: i for i in c2002["user_inputs"]}
    assert "mqtt_password" not in inputs_by_id
    for act in (c2002.get("actions") or {}).get("after") or []:
        assert "VE_MQTT_PASSWORD" not in (act.get("env") or {})
    assert inputs_by_id["debug_stream"]["default"] == "disabled"
    # m03: valid IPv4 octets only
    host_re = re.compile(inputs_by_id["host"]["validation"]["pattern"])
    assert host_re.fullmatch("192.168.42.1") and not host_re.fullmatch("999.999.999.999")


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

    en_guide, zh_guide, _, validation = _parse_guides("edge_security")
    assert not en_guide.errors and not zh_guide.errors and validation.valid
    expected_modes = [
        ("recamera_pro", "recamera_pro", "devices/recamera_pro_security.yaml", True),
        ("recamera_2002", "recamera_2002", "devices/recamera_2002_security.yaml", False),
    ]
    for guide in (en_guide, zh_guide):
        ai_p = next(p for p in guide.presets if p.id == "ai_camera")
        got_modes = [(m.id, m.device, m.config_file, bool(m.default)) for m in (ai_p.steps[0].modes or [])]
        assert got_modes == expected_modes

    for guide_name, ts_heading, mode_heading in (
        ("guide.md", "### Troubleshooting", "### Mode: reCamera Pro"),
        ("guide_zh.md", "### 故障排查", "### 模式: reCamera Pro"),
    ):
        text = (REPO_ROOT / "solutions/edge_security" / guide_name).read_text(encoding="utf-8")
        ai_section = text.split("{#ai_camera}", 1)[1]
        assert ai_section.index(ts_heading) < ai_section.index(mode_heading)

    pro = _load_yaml("solutions/edge_security/devices/recamera_pro_security.yaml")
    assert pro["type"] == "recamera_pro_app"
    rpa = pro["recamera_pro_app"]
    assert rpa["app_id"] == "vision-generic"
    assert rpa["require_installed"] is True
    assert "package" not in rpa and "signature" not in rpa
    cfg = rpa["config"]
    assert cfg["profile"] == "esk_hub_v1"
    assert cfg["tracker_enabled"] is True
    assert cfg["labels_json"] == '{"0":"person"}'
    # M01: literal "0" restricts 80-class COCO model to person only
    assert cfg["classes_filter"] == "0"
    assert cfg["model_sha256"] == YOLOV8N_PRO_SHA256
    # M1 + M2 + m01: explicit reset of all optional and tuning fields
    for key, expected in (
        ("iou", 0.45),
        ("track_iou", 0.2),
        ("track_max_lost", 0.75),
        ("max_fps", 0.0),
        ("publish_hz", 1.0),
        ("vb_config_json", ""),
        ("analyzers_json", ""),
        ("topic_root", ""),
        ("mqtt_username", ""),
        ("mqtt_password", ""),
        ("preview_port", 0),
        ("preview_bind", "127.0.0.1"),
        ("preview_token", ""),
        ("preview_advertise_host", ""),
    ):
        assert cfg[key] == expected, f"Expected base config reset {key}={expected!r}"
    # m04: mqtt_password only applied alongside mqtt_username
    assert rpa["config_when"] == [
        {
            "when_present": "mqtt_username",
            "config": {
                "mqtt_username": "{{mqtt_username}}",
                "mqtt_password": "{{mqtt_password}}",
            },
        }
    ]

    inputs_by_id = {i["id"]: i for i in pro["user_inputs"]}
    assert "default" not in inputs_by_id["mqtt_host"] and inputs_by_id["mqtt_host"]["required"] is True
    assert "preview_token" not in inputs_by_id and "preview_advertise_host" not in inputs_by_id

    # m03: valid IPv4 octets + hostname only
    host_re = re.compile(inputs_by_id["mqtt_host"]["validation"]["pattern"])
    assert host_re.fullmatch("192.168.1.50") and host_re.fullmatch("hub.local")
    for bad_host in ("12345", "12.34", "999.999.999.999", "256.0.0.1"):
        assert not host_re.fullmatch(bad_host)

    # M3 + m02: block numeric credentials including ASCII & Unicode whitespace
    for cred_id in ("mqtt_username", "mqtt_password"):
        cred_re = re.compile(inputs_by_id[cred_id]["validation"]["pattern"])
        assert cred_re.fullmatch("") and cred_re.fullmatch("user123") and cred_re.fullmatch("p@ss001")
        for bad in ("12345", "00123", "3.14", "-42", " 99 ", "\u00a012345\u00a0", "\t009\t"):
            assert not cred_re.fullmatch(bad), f"{cred_id} must reject coercible numeric {bad!r}"

    conf_re = re.compile(inputs_by_id["confidence"]["validation"]["pattern"])
    for ok in ("0.05", "0.35", "0.5", "0.95"):
        assert conf_re.fullmatch(ok)
    for bad in ("0.0", "0.04", "0.96", "1.0", "1.5"):
        assert not conf_re.fullmatch(bad)

    c2002 = _load_yaml("solutions/edge_security/devices/recamera_2002_security.yaml")
    assert c2002["type"] == "recamera_cpp"
    assert c2002["binary"]["deb_package"]["path"] == VISION_EDGE_DEB_URL
    assert c2002["binary"]["deb_package"]["checksum"]["sha256"] == VISION_EDGE_DEB_SHA256
    assert c2002["binary"]["models"][0]["path"] == YOLOV8N_CVI_URL
    assert c2002["binary"]["models"][0]["checksum"]["sha256"] == YOLOV8N_CVI_SHA256
    assert c2002["binary"]["auto_start"] is True
    c2002_inputs = {i["id"]: i for i in c2002["user_inputs"]}
    assert "mqtt_password" not in c2002_inputs
    for act in (c2002.get("actions") or {}).get("after") or []:
        assert "VE_MQTT_PASSWORD" not in (act.get("env") or {})
    assert c2002_inputs["debug_stream"]["default"] == "disabled"

    dash = _load_yaml("solutions/edge_security/devices/ai_camera_dashboard.yaml")
    hub_host_input = next(i for i in dash["user_inputs"] if i["id"] == "hub_host")
    assert "default" not in hub_host_input and hub_host_input["required"] is True
    dash_re = re.compile(hub_host_input["validation"]["pattern"])
    assert dash_re.fullmatch("192.168.1.50") and not dash_re.fullmatch("999.1.1.1")


@pytest.mark.parametrize("shell_cmd", SHELLS)
def test_fire_smoke_recamera_2002_config_writer_behavior(tmp_path, shell_cmd):
    rel = "solutions/fire_smoke_detection/devices/recamera_2002_fire_smoke.yaml"
    act_name = "Configure and validate vision-edge for fire & smoke detection"
    init_script, init_log = _make_mock_init(tmp_path)

    # Pre-stage on-device 0600 password file + legacy secrets file with RTSP + stale VE_MQTT_PASSWORD
    apps_dir = tmp_path / "apps"
    apps_dir.mkdir(parents=True)
    pw_file = apps_dir / "vision-edge.mqtt.password"
    pw_file.write_text('s3cr3t!$%"\\ok', encoding="utf-8")
    pw_file.chmod(0o600)

    etc_dir = tmp_path / "etc"
    etc_dir.mkdir(parents=True)
    secrets_file = etc_dir / "vision-edge.secrets"
    secrets_file.write_text(
        "VE_RTSP_USER=admin\nVE_RTSP_PASS=keepme\nVE_MQTT_PASSWORD=stale_secret\n",
        encoding="utf-8",
    )
    secrets_file.chmod(0o600)

    # 1. Authenticated broker using pre-staged 0600 password file; default debug_stream=disabled
    res, apps_dir, conf_path, secrets_path = _run_config_writer(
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
            "VE_DEBUG_STREAM": "disabled",
        },
        tmp_path,
        shell_cmd=shell_cmd,
        init_script=init_script,
    )
    assert res.returncode == 0, res.stderr
    cfg_file = apps_dir / "vision-edge.config.json"
    assert stat.S_IMODE(cfg_file.stat().st_mode) == 0o600
    assert init_log.read_text(encoding="utf-8").splitlines() == ["restart", "status", "stop"]

    cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
    assert cfg["schema"] == "vb.config/1"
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
    assert cfg["app"]["options"]["labels"] == {"0": "smoke", "1": "fire"}
    assert cfg["app"]["options"]["output"]["profile"] == "fire_smoke_v1"

    # M05: legacy VE_MQTT_PASSWORD stripped while unrelated RTSP keys preserved
    sec_lines = secrets_path.read_text(encoding="utf-8").splitlines()
    assert "VE_RTSP_USER=admin" in sec_lines and "VE_RTSP_PASS=keepme" in sec_lines
    assert not any(line.startswith("VE_MQTT_PASSWORD=") for line in sec_lines)

    # Exact key-value assignment check (not matching comments)
    kv = _parse_kv_lines(conf_path)
    assert kv["CONFIG_PATH"] == str(cfg_file)
    assert kv["STREAM_MODE"] == "none"
    assert kv["DEBUG_ENABLED"] == "0"
    assert kv["PREVIEW_ENABLED"] == "1"

    # 2. Switch to anonymous mode + opt-in ws_lan -> removes stale password file
    res2, _, _, _ = _run_config_writer(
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
            "VE_DEBUG_STREAM": "ws_lan",
        },
        tmp_path,
        shell_cmd=shell_cmd,
        init_script=init_script,
    )
    assert res2.returncode == 0, res2.stderr
    assert not pw_file.exists()
    cfg2 = json.loads(cfg_file.read_text(encoding="utf-8"))
    assert cfg2["mqtt"]["enabled"] is False
    assert "password_file" not in cfg2["mqtt"]
    kv2 = _parse_kv_lines(conf_path)
    assert kv2["STREAM_MODE"] == "ws"
    assert kv2["DEBUG_ENABLED"] == "1"


@pytest.mark.parametrize("shell_cmd", SHELLS)
def test_edge_security_recamera_2002_config_writer_behavior(tmp_path, shell_cmd):
    rel = "solutions/edge_security/devices/recamera_2002_security.yaml"
    act_name = "Configure and validate vision-edge for Edge Security Shared Hub"
    init_script, init_log = _make_mock_init(tmp_path)

    # Pre-stage on-device 0600 password file
    apps_dir = tmp_path / "apps"
    apps_dir.mkdir(parents=True)
    pw_file = apps_dir / "vision-edge.mqtt.password"
    pw_file.write_text("hub-secret-value", encoding="utf-8")
    pw_file.chmod(0o600)

    res, apps_dir, conf_path, _ = _run_config_writer(
        rel,
        act_name,
        {
            "VE_DEVICE_ID": "gate-cam-01",
            "VE_STREAM_ID": "cam-0",
            "VE_CONFIDENCE": "0.35",
            "VE_MQTT_HOST": "192.168.10.20",
            "VE_MQTT_PORT": "1883",
            "VE_MQTT_USERNAME": "hub_client",
            "VE_PREVIEW_ADVERTISE_HOST": "",
            "VE_DEBUG_STREAM": "disabled",
        },
        tmp_path,
        shell_cmd=shell_cmd,
        init_script=init_script,
    )
    assert res.returncode == 0, res.stderr
    assert init_log.read_text(encoding="utf-8").splitlines() == ["restart", "status", "stop"]
    cfg_file = apps_dir / "vision-edge.config.json"
    cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
    assert cfg["schema"] == "vb.config/1"
    assert cfg["backend"]["model_sha256"] == YOLOV8N_CVI_SHA256
    assert cfg["backend"]["decoder"]["num_classes"] == 80
    assert cfg["tracker"]["enabled"] is True
    assert cfg["streams"][0]["options"]["classes_filter"] == [0]
    assert cfg["app"]["options"]["labels"] == {"0": "person"}
    assert cfg["app"]["options"]["output"]["profile"] == "esk_hub_v1"
    assert cfg["app"]["options"]["output"]["preview_bind_host"] == "127.0.0.1"
    assert cfg["mqtt"]["password_file"] == str(pw_file)
    kv = _parse_kv_lines(conf_path)
    assert kv["CONFIG_PATH"] == str(cfg_file)
    assert kv["STREAM_MODE"] == "none"
    assert kv["DEBUG_ENABLED"] == "0"

    # Setting preview_advertise_host + switching to anonymous broker
    res2, _, _, _ = _run_config_writer(
        rel,
        act_name,
        {
            "VE_DEVICE_ID": "gate-cam-01",
            "VE_STREAM_ID": "cam-0",
            "VE_CONFIDENCE": "0.35",
            "VE_MQTT_HOST": "192.168.10.20",
            "VE_MQTT_PORT": "1883",
            "VE_MQTT_USERNAME": "",
            "VE_PREVIEW_ADVERTISE_HOST": "192.168.10.61",
            "VE_DEBUG_STREAM": "disabled",
        },
        tmp_path,
        shell_cmd=shell_cmd,
        init_script=init_script,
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
        {"VE_MQTT_HOST": "999.999.999.999"},
        {"VE_MQTT_HOST": "192.168.1.50\n192.168.1.51"},
        {"VE_MQTT_USERNAME": 'bad"quote'},
        {"VE_MQTT_USERNAME": "good_user\nevil_line"},
        {"VE_MQTT_USERNAME": "user_without_pw_file"},
        {"VE_DEBUG_STREAM": "rtsp"},
    ],
)
def test_fire_smoke_config_writer_rejects_invalid_and_multiline_inputs(tmp_path, overrides):
    rel = "solutions/fire_smoke_detection/devices/recamera_2002_fire_smoke.yaml"
    act_name = "Configure and validate vision-edge for fire & smoke detection"
    base = {
        "VE_DEVICE_ID": "yard-cam-01",
        "VE_STREAM_ID": "cam-01",
        "VE_CONFIDENCE": "0.35",
        "VE_WINDOW_SIZE": "8",
        "VE_MIN_HITS": "5",
        "VE_COOLDOWN_S": "5.0",
        "VE_MQTT_HOST": "192.168.1.50",
        "VE_MQTT_PORT": "1883",
        "VE_MQTT_USERNAME": "",
        "VE_DEBUG_STREAM": "disabled",
    }
    base.update(overrides)
    res, apps_dir, _, _ = _run_config_writer(rel, act_name, base, tmp_path)
    assert res.returncode != 0
    assert not (apps_dir / "vision-edge.config.json").exists()


@pytest.mark.parametrize(
    "overrides",
    [
        {"VE_MQTT_HOST": ""},
        {"VE_MQTT_HOST": "999.999.999.999"},
        {"VE_MQTT_HOST": "192.168.1.50\n192.168.1.51"},
        {"VE_MQTT_USERNAME": "good_user\nevil_line"},
        {"VE_MQTT_USERNAME": "user_without_pw_file"},
        {"VE_PREVIEW_ADVERTISE_HOST": "192.168.1.60\nevil"},
        {"VE_PREVIEW_ADVERTISE_HOST": "999.1.1.1"},
        {"VE_CONFIDENCE": "1.0"},
        {"VE_DEBUG_STREAM": "both"},
    ],
)
def test_edge_security_config_writer_rejects_invalid_and_multiline_inputs(tmp_path, overrides):
    rel = "solutions/edge_security/devices/recamera_2002_security.yaml"
    act_name = "Configure and validate vision-edge for Edge Security Shared Hub"
    base = {
        "VE_DEVICE_ID": "gate-cam-01",
        "VE_STREAM_ID": "cam-0",
        "VE_CONFIDENCE": "0.35",
        "VE_MQTT_HOST": "192.168.1.50",
        "VE_MQTT_PORT": "1883",
        "VE_MQTT_USERNAME": "",
        "VE_PREVIEW_ADVERTISE_HOST": "",
        "VE_DEBUG_STREAM": "disabled",
    }
    base.update(overrides)
    res, apps_dir, _, _ = _run_config_writer(rel, act_name, base, tmp_path)
    assert res.returncode != 0
    assert not (apps_dir / "vision-edge.config.json").exists()


@pytest.mark.parametrize("shell_cmd", SHELLS)
@pytest.mark.parametrize(
    "rel,act_name,base_env,updated_env",
    [
        (
            "solutions/fire_smoke_detection/devices/recamera_2002_fire_smoke.yaml",
            "Configure and validate vision-edge for fire & smoke detection",
            {
                "VE_DEVICE_ID": "yard-old",
                "VE_STREAM_ID": "cam-01",
                "VE_CONFIDENCE": "0.35",
                "VE_WINDOW_SIZE": "8",
                "VE_MIN_HITS": "5",
                "VE_COOLDOWN_S": "5.0",
                "VE_MQTT_HOST": "192.168.1.50",
                "VE_MQTT_PORT": "1883",
                "VE_MQTT_USERNAME": "u1",
                "VE_DEBUG_STREAM": "disabled",
            },
            {
                "VE_DEVICE_ID": "yard-new",
                "VE_STREAM_ID": "cam-01",
                "VE_CONFIDENCE": "0.5",
                "VE_WINDOW_SIZE": "8",
                "VE_MIN_HITS": "5",
                "VE_COOLDOWN_S": "5.0",
                "VE_MQTT_HOST": "192.168.1.51",
                "VE_MQTT_PORT": "1883",
                "VE_MQTT_USERNAME": "",
                "VE_DEBUG_STREAM": "ws_lan",
            },
        ),
        (
            "solutions/edge_security/devices/recamera_2002_security.yaml",
            "Configure and validate vision-edge for Edge Security Shared Hub",
            {
                "VE_DEVICE_ID": "gate-old",
                "VE_STREAM_ID": "cam-0",
                "VE_CONFIDENCE": "0.35",
                "VE_MQTT_HOST": "192.168.1.50",
                "VE_MQTT_PORT": "1883",
                "VE_MQTT_USERNAME": "u1",
                "VE_PREVIEW_ADVERTISE_HOST": "",
                "VE_DEBUG_STREAM": "disabled",
            },
            {
                "VE_DEVICE_ID": "gate-new",
                "VE_STREAM_ID": "cam-0",
                "VE_CONFIDENCE": "0.5",
                "VE_MQTT_HOST": "192.168.1.51",
                "VE_MQTT_PORT": "1883",
                "VE_MQTT_USERNAME": "",
                "VE_PREVIEW_ADVERTISE_HOST": "192.168.1.60",
                "VE_DEBUG_STREAM": "ws_lan",
            },
        ),
    ],
)
def test_activation_failure_rolls_back_config_secrets_and_restarts_previous(
    tmp_path, shell_cmd, rel, act_name, base_env, updated_env
):
    """M03: activation failure rolls back config, password, conf, secrets, and restarts old config."""
    apps_dir = tmp_path / "apps"
    etc_dir = tmp_path / "etc"
    apps_dir.mkdir(parents=True)
    etc_dir.mkdir(parents=True)
    pw_file = apps_dir / "vision-edge.mqtt.password"
    pw_file.write_text("orig-pw", encoding="utf-8")
    pw_file.chmod(0o600)
    sec_file = etc_dir / "vision-edge.secrets"
    sec_file.write_text("VE_RTSP_USER=r\n", encoding="utf-8")
    sec_file.chmod(0o600)

    # 1. Initial successful deploy
    ok_init, _ = _make_mock_init(tmp_path)
    res_ok, apps_dir, conf_path, secrets_path = _run_config_writer(
        rel, act_name, base_env, tmp_path, shell_cmd=shell_cmd, init_script=ok_init
    )
    assert res_ok.returncode == 0, res_ok.stderr
    cfg_file = apps_dir / "vision-edge.config.json"
    orig_cfg = cfg_file.read_text(encoding="utf-8")
    orig_conf = conf_path.read_text(encoding="utf-8")

    # Add a legacy VE_MQTT_PASSWORD line to verify secrets rollback too
    secrets_path.write_text("VE_RTSP_USER=r\nVE_MQTT_PASSWORD=legacy\n", encoding="utf-8")
    orig_sec = secrets_path.read_text(encoding="utf-8")

    # 2. Failed activation on `status` -> rolls back ALL files and restarts previous config
    fail_init, fail_log = _make_mock_init(tmp_path, fail_on="status")
    fail_log.write_text("", encoding="utf-8")
    res_fail, _, _, _ = _run_config_writer(
        rel, act_name, updated_env, tmp_path, shell_cmd=shell_cmd, init_script=fail_init
    )
    assert res_fail.returncode != 0
    assert cfg_file.read_text(encoding="utf-8") == orig_cfg
    assert conf_path.read_text(encoding="utf-8") == orig_conf
    assert pw_file.read_text(encoding="utf-8") == "orig-pw"
    assert secrets_path.read_text(encoding="utf-8") == orig_sec
    # Mock init received: restart (new), status (failed), restart (rollback to previous)
    assert fail_log.read_text(encoding="utf-8").splitlines() == ["restart", "status", "restart"]


def test_filesystem_hardening_rejects_symlinks_ancestors_dirs_and_unsafe_pw(tmp_path):
    """M06 + m05: reject symlink ancestors, directory destinations, and world-readable password files."""
    rel = "solutions/edge_security/devices/recamera_2002_security.yaml"
    act_name = "Configure and validate vision-edge for Edge Security Shared Hub"
    base = {
        "VE_DEVICE_ID": "gate-cam-01",
        "VE_STREAM_ID": "cam-0",
        "VE_CONFIDENCE": "0.35",
        "VE_MQTT_HOST": "192.168.1.50",
        "VE_MQTT_PORT": "1883",
        "VE_MQTT_USERNAME": "",
        "VE_PREVIEW_ADVERTISE_HOST": "",
        "VE_DEBUG_STREAM": "disabled",
    }

    # 1. Symlink ancestor directory (m05)
    sym_root = tmp_path / "sym_ancestor"
    sym_root.mkdir()
    real_target = tmp_path / "real_target"
    real_target.mkdir()
    (sym_root / "apps_link").symlink_to(real_target)
    init_script, _ = _make_mock_init(tmp_path)
    res_anc, _, _, _ = _run_config_writer(
        rel,
        act_name,
        {**base, "VE_APPS_DIR": str(sym_root / "apps_link" / "nested")},
        tmp_path,
        init_script=init_script,
    )
    assert res_anc.returncode != 0
    assert not (real_target / "nested").exists()

    # 2. Directory at destination file path
    dir_case = tmp_path / "dir_case"
    (dir_case / "apps" / "vision-edge.config.json").mkdir(parents=True)
    res_dir, _, _, _ = _run_config_writer(rel, act_name, base, dir_case)
    assert res_dir.returncode != 0

    # 3. World-readable on-device password file rejected when mqtt_username is set
    pw_case = tmp_path / "pw_case"
    (pw_case / "apps").mkdir(parents=True)
    bad_pw = pw_case / "apps" / "vision-edge.mqtt.password"
    bad_pw.write_text("secret", encoding="utf-8")
    bad_pw.chmod(0o644)
    res_pw, _, _, _ = _run_config_writer(
        rel, act_name, {**base, "VE_MQTT_USERNAME": "hub_user"}, pw_case
    )
    assert res_pw.returncode != 0


def test_rollback_failure_reports_error_and_preserves_backup(tmp_path):
    """M03: if restoring a backup fails during rollback, report error and keep backup intact."""
    rel = "solutions/edge_security/devices/recamera_2002_security.yaml"
    act_name = "Configure and validate vision-edge for Edge Security Shared Hub"
    base = {
        "VE_DEVICE_ID": "gate-old",
        "VE_STREAM_ID": "cam-0",
        "VE_CONFIDENCE": "0.35",
        "VE_MQTT_HOST": "192.168.1.50",
        "VE_MQTT_PORT": "1883",
        "VE_MQTT_USERNAME": "",
        "VE_PREVIEW_ADVERTISE_HOST": "",
        "VE_DEBUG_STREAM": "disabled",
    }
    ok_init, _ = _make_mock_init(tmp_path)
    res_ok, apps_dir, _, _ = _run_config_writer(rel, act_name, base, tmp_path, init_script=ok_init)
    assert res_ok.returncode == 0, res_ok.stderr

    # Mock init script makes apps_dir read-only during activation failure so mv rollback fails
    lock_init = tmp_path / "lock-init"
    lock_init.write_text(
        f"""#!/bin/sh
if [ "$1" = "status" ]; then
  chmod 500 "{apps_dir}"
  exit 1
fi
exit 0
""",
        encoding="utf-8",
    )
    lock_init.chmod(0o755)
    try:
        res_fail, _, _, _ = _run_config_writer(
            rel, act_name, {**base, "VE_DEVICE_ID": "gate-new"}, tmp_path, init_script=lock_init
        )
        assert res_fail.returncode != 0
        assert "failed to restore" in res_fail.stderr
        assert "rollback incomplete" in res_fail.stderr
        backups = list(apps_dir.glob(".ve_cfg_bak.*"))
        assert len(backups) == 1
        assert json.loads(backups[0].read_text(encoding="utf-8"))["device_id"] == "gate-old"
    finally:
        apps_dir.chmod(0o755)


def test_config_writer_actions_do_not_interpolate_placeholders_in_shell():
    for rel in (
        "solutions/fire_smoke_detection/devices/recamera_2002_fire_smoke.yaml",
        "solutions/edge_security/devices/recamera_2002_security.yaml",
    ):
        doc = _load_yaml(rel)
        for act in (doc.get("actions") or {}).get("after") or []:
            assert not re.search(r"\{\{", act.get("run", "")), f"Inline {{{{ in {rel}: {act['name']}"
