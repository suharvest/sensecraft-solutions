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


def _get_action(rel: str, hook: str, name: str) -> dict:
    doc = _load_yaml(rel)
    for act in (doc.get("actions") or {}).get(hook) or []:
        if act.get("name") == name:
            return act
    raise AssertionError(f"Action {hook}/{name!r} not found in {rel}")


def _run_hook(
    rel: str,
    hook: str,
    action_name: str,
    env_overrides: dict[str, str],
    tmp_path: Path,
    *,
    shell_cmd: list[str] | None = None,
    extra_path: Path | None = None,
    replace_path: str | None = None,
    script_prefix: str = "",
):
    act = _get_action(rel, hook, action_name)
    apps_dir = tmp_path / "apps"
    conf_path = tmp_path / "etc" / "vision-edge.conf"
    secrets_path = tmp_path / "etc" / "vision-edge.secrets"
    path_val = replace_path if replace_path is not None else os.environ.get("PATH", "/usr/bin:/bin")
    if extra_path is not None:
        path_val = f"{extra_path}:{path_val}"
    env = {
        "PATH": path_val,
        "VE_APPS_DIR": str(apps_dir),
        "VE_CONF_PATH": str(conf_path),
        "VE_SECRETS_PATH": str(secrets_path),
        **env_overrides,
    }
    cmd = (shell_cmd or ["/bin/sh", "-c"]) + [script_prefix + act["run"]]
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
    assert {"recomputer_j30", "recamera_pro", "recamera_2002"} <= set(catalog)
    assert (REPO_ROOT / "solutions/fire_smoke_detection/devices/recamera_pro_fire_smoke.yaml").is_file()

    presets = {p["id"]: p for p in sol["intro"]["presets"]}
    assert list(presets) == ["ip_camera_box", "ai_camera"]
    compute_opts = {
        o["device_ref"]: o
        for g in presets["ip_camera_box"]["device_groups"]
        if g["id"] == "compute"
        for o in g["options"]
    }
    assert "recomputer_j30" in compute_opts and compute_opts["recomputer_j30"].get("verified") == ["hardware"]
    for ref in ("recomputer_rk3576", "recomputer_rk3588", "recomputer_j40"):
        assert not compute_opts[ref].get("verified")

    ai_cam = presets["ai_camera"]
    assert not ai_cam.get("verified")
    cam_group = ai_cam["device_groups"][0]
    assert cam_group["default"] == "recamera_pro"
    assert [o["device_ref"] for o in cam_group["options"]] == ["recamera_pro", "recamera_2002"]
    cam_opts = {o["device_ref"]: o for o in cam_group["options"]}
    assert not cam_opts["recamera_pro"].get("verified")
    assert cam_opts["recamera_2002"].get("verified") == ["hardware"]

    en_guide, zh_guide, _, validation = _parse_guides("fire_smoke_detection")
    assert not en_guide.errors and not zh_guide.errors and validation.valid
    for guide in (en_guide, zh_guide):
        box = next(p for p in guide.presets if p.id == "ip_camera_box")
        t_by_id = {t.id: t for t in box.steps[0].targets}
        assert t_by_id["j30_remote"].device == "recomputer_j30"
        assert t_by_id["j30_local"].device == "recomputer_j30"
        ai = next(p for p in guide.presets if p.id == "ai_camera")
        assert ai.steps[0].type == "recamera_pro_app"
        assert ai.steps[0].config_file == "devices/recamera_pro_fire_smoke.yaml"
        m_by_id = {m.id: m for m in ai.steps[0].modes}
        assert m_by_id["recamera_pro"].device == "recamera_pro" and m_by_id["recamera_pro"].default is True
        assert m_by_id["recamera_pro"].config_file == "devices/recamera_pro_fire_smoke.yaml"
        assert m_by_id["recamera_2002"].device == "recamera_2002" and m_by_id["recamera_2002"].default is False
        assert m_by_id["recamera_2002"].config_file == "devices/recamera_2002_fire_smoke.yaml"

    c2002 = _load_yaml("solutions/fire_smoke_detection/devices/recamera_2002_fire_smoke.yaml")
    assert c2002["binary"]["deb_package"]["path"] == VISION_EDGE_DEB_URL
    assert c2002["binary"]["deb_package"]["checksum"]["sha256"] == VISION_EDGE_DEB_SHA256
    assert c2002["binary"]["models"][0]["path"] == FIRE_SMOKE_CVI_URL
    assert c2002["binary"]["models"][0]["checksum"]["sha256"] == FIRE_SMOKE_CVI_SHA256
    assert c2002["binary"]["auto_start"] is True
    assert len(c2002["actions"]["before"]) == 1 and len(c2002["actions"]["after"]) == 1
    inputs_by_id = {i["id"]: i for i in c2002["user_inputs"]}
    assert "mqtt_password" not in inputs_by_id
    for hook in ("before", "after"):
        for act in c2002["actions"][hook]:
            assert "VE_MQTT_PASSWORD" not in (act.get("env") or {})
    assert inputs_by_id["debug_stream"]["default"] == "disabled"

    # Hostname regex enforces RFC 63-char labels, supports multi-label FQDNs, rejects malformed labels/octets
    mh_re = re.compile(inputs_by_id["mqtt_host"]["validation"]["pattern"])
    for ok in (
        "",
        "broker.local",
        "broker.site.region.floor.building.example.com",
        f"{'a' * 63}.local",
        "192.168.1.50",
    ):
        assert mh_re.fullmatch(ok)
    for bad in ("hub..local", "hub-", "999.1.1.1", f"{'a' * 64}.local"):
        assert not mh_re.fullmatch(bad)


def test_edge_security_ai_camera_contract():
    sol = _load_yaml("solutions/edge_security/solution.yaml")
    assert {"recamera_pro", "recamera_2002"} <= set(sol["intro"]["device_catalog"])

    presets = {p["id"]: p for p in sol["intro"]["presets"]}
    assert list(presets) == ["single_box", "hub_only", "ai_camera"]
    ai_cam = presets["ai_camera"]
    assert not ai_cam.get("verified")
    cam_group = ai_cam["device_groups"][0]
    assert cam_group["default"] == "recamera_pro"
    assert [o["device_ref"] for o in cam_group["options"]] == ["recamera_pro", "recamera_2002"]
    cam_opts = {o["device_ref"]: o for o in cam_group["options"]}
    assert not cam_opts["recamera_pro"].get("verified")
    assert cam_opts["recamera_2002"].get("verified") == ["hardware"]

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
    rpa = pro["recamera_pro_app"]
    assert rpa["app_id"] == "vision-generic" and rpa["require_installed"] is True
    assert "package" not in rpa and "signature" not in rpa
    cfg = rpa["config"]
    assert cfg["profile"] == "esk_hub_v1" and cfg["tracker_enabled"] is True
    assert cfg["classes_filter"] == "0" and cfg["labels_json"] == '{"0":"person"}'
    assert cfg["model_sha256"] == YOLOV8N_PRO_SHA256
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
        assert cfg[key] == expected
    assert rpa["config_when"] == [
        {
            "when_present": "mqtt_username",
            "config": {"mqtt_username": "{{mqtt_username}}", "mqtt_password": "{{mqtt_password}}"},
        }
    ]

    inputs_by_id = {i["id"]: i for i in pro["user_inputs"]}
    assert "default" not in inputs_by_id["mqtt_host"] and inputs_by_id["mqtt_host"]["required"] is True
    host_re = re.compile(inputs_by_id["mqtt_host"]["validation"]["pattern"])
    for ok_host in (
        "192.168.1.50",
        "hub.local",
        "broker.site.region.floor.building.example.com",
        f"{'a' * 63}.local",
    ):
        assert host_re.fullmatch(ok_host), f"Expected valid host: {ok_host}"
    for bad_host in ("12345", "12.34", "999.999.999.999", "hub..local", "hub-", f"{'a' * 64}.local"):
        assert not host_re.fullmatch(bad_host), f"Expected invalid host: {bad_host}"

    for cred_id in ("mqtt_username", "mqtt_password"):
        cred_re = re.compile(inputs_by_id[cred_id]["validation"]["pattern"])
        assert cred_re.fullmatch("") and cred_re.fullmatch("user123") and cred_re.fullmatch("p@ss001")
        for bad in (
            "12345",
            "00123",
            "3.14",
            "-42",
            "+42",
            "1e3",
            "1E-3",
            "1.5e+2",
            ".5",
            " 99 ",
            "\u00a012345\u00a0",
            "\t009\t",
        ):
            assert not cred_re.fullmatch(bad), f"Expected numeric/whitespace credential rejected: {bad!r}"

    c2002 = _load_yaml("solutions/edge_security/devices/recamera_2002_security.yaml")
    assert c2002["binary"]["auto_start"] is True
    assert len(c2002["actions"]["before"]) == 1 and len(c2002["actions"]["after"]) == 1
    assert "mqtt_password" not in {i["id"] for i in c2002["user_inputs"]}

    # R4-01 + M-R5-01: dashboard works on desktop (default_template from Step 1 mqtt_host) and CLI
    # (explicit device_connections.dashboard_edge_security_ai_camera.hub_host; never substitutes camera host)
    dash = _load_yaml("solutions/edge_security/devices/ai_camera_dashboard.yaml")
    assert dash["inherit_host_from"] == "deploy_edge_security_ai_camera"
    assert dash["web_dashboard"]["url"] == "http://{{hub_host}}:8090"
    assert "{{host}}" not in dash["web_dashboard"]["url"]
    hub_in = next(i for i in dash["user_inputs"] if i["id"] == "hub_host")
    assert "default" not in hub_in and hub_in["required"] is True
    assert hub_in["default_template"] == "{{deploy_edge_security_ai_camera.mqtt_host}}"
    assert "mqtt_host" in {i["id"] for i in pro["user_inputs"]}
    assert "mqtt_host" in {i["id"] for i in c2002["user_inputs"]}
    for gname in ("guide.md", "guide_zh.md"):
        gtxt = (REPO_ROOT / "solutions/edge_security" / gname).read_text(encoding="utf-8")
        assert '"dashboard_edge_security_ai_camera"' in gtxt and '"hub_host"' in gtxt


@pytest.mark.parametrize("shell_cmd", SHELLS)
def test_fire_smoke_recamera_2002_writer_and_secrets_filtering(tmp_path, shell_cmd):
    rel = "solutions/fire_smoke_detection/devices/recamera_2002_fire_smoke.yaml"
    pre_name = "Preflight inputs and device prerequisites for fire & smoke"
    act_name = "Write vision-edge configuration for fire & smoke detection"

    apps_dir = tmp_path / "apps"
    etc_dir = tmp_path / "etc"
    apps_dir.mkdir(parents=True)
    etc_dir.mkdir(parents=True)
    pw_cand = apps_dir / "vision-edge.mqtt.password.new"
    pw_cand.write_text('s3cr3t!$%"\\ok', encoding="utf-8")
    pw_cand.chmod(0o600)
    secrets_file = etc_dir / "vision-edge.secrets"
    secrets_file.write_text("VE_RTSP_USER=admin\nVE_RTSP_PASS=keepme\nVE_MQTT_PASSWORD=stale\n", encoding="utf-8")
    secrets_file.chmod(0o600)

    env_auth = {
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
    }

    res_pre, _, _, _ = _run_hook(rel, "before", pre_name, env_auth, tmp_path, shell_cmd=shell_cmd)
    assert res_pre.returncode == 0, res_pre.stderr
    assert not (apps_dir / "vision-edge.config.json").exists()

    res, apps_dir, conf_path, secrets_path = _run_hook(rel, "after", act_name, env_auth, tmp_path, shell_cmd=shell_cmd)
    assert res.returncode == 0, res.stderr
    pw_live = apps_dir / "vision-edge.mqtt.password"
    assert pw_live.read_text(encoding="utf-8") == 's3cr3t!$%"\\ok'
    assert stat.S_IMODE(pw_live.stat().st_mode) == 0o600
    assert not pw_cand.exists()

    cfg = json.loads((apps_dir / "vision-edge.config.json").read_text(encoding="utf-8"))
    assert cfg["schema"] == "vb.config/1"
    assert cfg["backend"]["model_sha256"] == FIRE_SMOKE_CVI_SHA256
    assert cfg["mqtt"]["password_file"] == str(pw_live)
    assert "password" not in cfg["mqtt"]
    assert cfg["streams"][0]["options"]["analyzers"][0]["name"] == "temporal_debounce"
    assert cfg["app"]["options"]["output"]["profile"] == "fire_smoke_v1"
    assert secrets_path.read_text(encoding="utf-8").splitlines() == ["VE_RTSP_USER=admin", "VE_RTSP_PASS=keepme"]
    kv = _parse_kv_lines(conf_path)
    assert kv["CONFIG_PATH"] == str(apps_dir / "vision-edge.config.json")
    assert kv["STREAM_MODE"] == "none" and kv["DEBUG_ENABLED"] == "0"

    # Switch to anonymous + ws_lan opt-in -> removes live password file
    res2, _, _, _ = _run_hook(
        rel, "after", act_name, {**env_auth, "VE_MQTT_HOST": "", "VE_MQTT_USERNAME": "", "VE_DEBUG_STREAM": "ws_lan"},
        tmp_path, shell_cmd=shell_cmd,
    )
    assert res2.returncode == 0, res2.stderr
    assert not pw_live.exists()
    kv2 = _parse_kv_lines(conf_path)
    assert kv2["STREAM_MODE"] == "ws" and kv2["DEBUG_ENABLED"] == "1"


@pytest.mark.parametrize("shell_cmd", SHELLS)
def test_edge_security_recamera_2002_writer_behavior(tmp_path, shell_cmd):
    rel = "solutions/edge_security/devices/recamera_2002_security.yaml"
    act_name = "Write vision-edge configuration for Edge Security Shared Hub"
    apps_dir = tmp_path / "apps"
    apps_dir.mkdir(parents=True)
    pw_cand = apps_dir / "vision-edge.mqtt.password.new"
    pw_cand.write_text("hub-secret", encoding="utf-8")
    pw_cand.chmod(0o600)

    env = {
        "VE_DEVICE_ID": "gate-cam-01",
        "VE_STREAM_ID": "cam-0",
        "VE_CONFIDENCE": "0.35",
        "VE_MQTT_HOST": "192.168.10.20",
        "VE_MQTT_PORT": "1883",
        "VE_MQTT_USERNAME": "hub_user",
        "VE_PREVIEW_ADVERTISE_HOST": "",
        "VE_DEBUG_STREAM": "disabled",
    }
    res, apps_dir, conf_path, _ = _run_hook(rel, "after", act_name, env, tmp_path, shell_cmd=shell_cmd)
    assert res.returncode == 0, res.stderr
    cfg = json.loads((apps_dir / "vision-edge.config.json").read_text(encoding="utf-8"))
    assert cfg["backend"]["model_sha256"] == YOLOV8N_CVI_SHA256
    assert cfg["tracker"]["enabled"] is True
    assert cfg["streams"][0]["options"]["classes_filter"] == [0]
    assert cfg["app"]["options"]["output"]["profile"] == "esk_hub_v1"
    assert cfg["app"]["options"]["output"]["preview_bind_host"] == "127.0.0.1"
    assert cfg["mqtt"]["password_file"] == str(apps_dir / "vision-edge.mqtt.password")
    assert not pw_cand.exists()
    kv = _parse_kv_lines(conf_path)
    assert kv["STREAM_MODE"] == "none" and kv["DEBUG_ENABLED"] == "0"


@pytest.mark.parametrize(
    "rel,pre_name,act_name,base",
    [
        (
            "solutions/fire_smoke_detection/devices/recamera_2002_fire_smoke.yaml",
            "Preflight inputs and device prerequisites for fire & smoke",
            "Write vision-edge configuration for fire & smoke detection",
            {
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
            },
        ),
        (
            "solutions/edge_security/devices/recamera_2002_security.yaml",
            "Preflight inputs and device prerequisites for Edge Security",
            "Write vision-edge configuration for Edge Security Shared Hub",
            {
                "VE_DEVICE_ID": "gate-cam-01",
                "VE_STREAM_ID": "cam-0",
                "VE_CONFIDENCE": "0.35",
                "VE_MQTT_HOST": "192.168.1.50",
                "VE_MQTT_PORT": "1883",
                "VE_MQTT_USERNAME": "",
                "VE_PREVIEW_ADVERTISE_HOST": "",
                "VE_DEBUG_STREAM": "disabled",
            },
        ),
    ],
)
def test_preflight_and_secrets_fail_closed(tmp_path, rel, pre_name, act_name, base):
    """R4-05 + R4-06 + Minor R4-01: preflight enforces postinst prereqs & host length; awk fails closed on read errors."""
    oversized = ".".join(["a" * 60] * 5)
    for bad in (
        {"VE_DEVICE_ID": "cam1\ncam2"},
        {"VE_MQTT_HOST": "hub..local"},
        {"VE_MQTT_HOST": "hub-"},
        {"VE_MQTT_HOST": "999.999.999.999"},
        {"VE_MQTT_HOST": oversized},
        {"VE_CONFIDENCE": "1.0"},
        {"VE_MQTT_USERNAME": "missing_pw_user"},
    ):
        res, _, _, _ = _run_hook(rel, "before", pre_name, {**base, **bad}, tmp_path)
        assert res.returncode != 0

    # R4-06: unsafe vision-edge.secrets permissions rejected in preflight
    etc_dir = tmp_path / "etc"
    etc_dir.mkdir(parents=True)
    sec = etc_dir / "vision-edge.secrets"
    sec.write_text("VE_RTSP_USER=a\nVE_MQTT_PASSWORD=stale\n", encoding="utf-8")
    sec.chmod(0o644)
    res_sec, _, _, _ = _run_hook(rel, "before", pre_name, base, tmp_path)
    assert res_sec.returncode != 0
    sec.chmod(0o600)

    # Exact 0600 required on password file
    apps_dir = tmp_path / "apps"
    apps_dir.mkdir(parents=True)
    pw_cand = apps_dir / "vision-edge.mqtt.password.new"
    pw_cand.write_text("pw-val", encoding="utf-8")
    for bad_mode in (0o400, 0o700, 0o644):
        pw_cand.chmod(bad_mode)
        res_m, _, _, _ = _run_hook(rel, "before", pre_name, {**base, "VE_MQTT_USERNAME": "u"}, tmp_path)
        assert res_m.returncode != 0
    pw_cand.unlink()

    # B-01 + m-02: injected awk silently writing truncated output with exit 0 (BusyBox /dev/full behavior)
    # must fail closed without touching vision-edge.secrets or vision-edge.config.json
    real_awk = shutil.which("awk")
    assert real_awk
    trunc_dir = tmp_path / "trunc_awk"
    trunc_dir.mkdir()
    trunc_awk = trunc_dir / "awk"
    trunc_awk.write_text(
        f"""#!/bin/sh
if [ "$1" = "!/^VE_MQTT_PASSWORD=/" ]; then
  # Simulate BusyBox awk returning 0 after truncated write on /dev/full
  exit 0
fi
exec "{real_awk}" "$@"
""",
        encoding="utf-8",
    )
    trunc_awk.chmod(0o755)
    orig_sec = sec.read_text(encoding="utf-8")
    res_trunc, _, _, _ = _run_hook(rel, "after", act_name, base, tmp_path, extra_path=trunc_dir)
    assert res_trunc.returncode != 0
    assert sec.read_text(encoding="utf-8") == orig_sec
    assert not (apps_dir / "vision-edge.config.json").exists()
    assert not list(etc_dir.glob(".ve_sec.*"))

    # B-01 + m-02: injected cmp exit 2 (I/O error) must fail closed without replacing live secrets
    cmp_dir = tmp_path / "fail_cmp"
    cmp_dir.mkdir()
    bad_cmp = cmp_dir / "cmp"
    bad_cmp.write_text("#!/bin/sh\necho 'injected cmp error' >&2\nexit 2\n", encoding="utf-8")
    bad_cmp.chmod(0o755)
    res_cmp, _, _, _ = _run_hook(rel, "after", act_name, base, tmp_path, extra_path=cmp_dir)
    assert res_cmp.returncode != 0
    assert sec.read_text(encoding="utf-8") == orig_sec
    assert not (apps_dir / "vision-edge.config.json").exists()
    assert not list(etc_dir.glob(".ve_sec.*"))


def test_filesystem_hardening_rejects_symlinks_and_dirs(tmp_path):
    """Ancestor symlink & directory-destination protection in preflight."""
    rel = "solutions/edge_security/devices/recamera_2002_security.yaml"
    pre_name = "Preflight inputs and device prerequisites for Edge Security"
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
    sym_root = tmp_path / "sym_ancestor"
    sym_root.mkdir()
    real_target = tmp_path / "real_target"
    real_target.mkdir()
    (sym_root / "apps_link").symlink_to(real_target)
    res_anc, _, _, _ = _run_hook(
        rel, "before", pre_name, {**base, "VE_APPS_DIR": str(sym_root / "apps_link" / "nested")}, tmp_path
    )
    assert res_anc.returncode != 0
    assert not (real_target / "nested").exists()

    dir_case = tmp_path / "dir_case"
    (dir_case / "apps" / "vision-edge.config.json").mkdir(parents=True)
    res_dir, _, _, _ = _run_hook(rel, "before", pre_name, base, dir_case)
    assert res_dir.returncode != 0


_ROLLBACK_WRITERS = [
    (
        "solutions/fire_smoke_detection/devices/recamera_2002_fire_smoke.yaml",
        "Write vision-edge configuration for fire & smoke detection",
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
            "VE_MQTT_USERNAME": "u2",
            "VE_DEBUG_STREAM": "ws_lan",
        },
    ),
    (
        "solutions/edge_security/devices/recamera_2002_security.yaml",
        "Write vision-edge configuration for Edge Security Shared Hub",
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
            "VE_MQTT_USERNAME": "u2",
            "VE_PREVIEW_ADVERTISE_HOST": "192.168.1.60",
            "VE_DEBUG_STREAM": "ws_lan",
        },
    ),
]


def _setup_rollback_fixture(tmp_path, shell_cmd, initial_state, rel, act_name, old_env):
    apps_dir = tmp_path / "apps"
    etc_dir = tmp_path / "etc"
    apps_dir.mkdir(parents=True)
    etc_dir.mkdir(parents=True)
    pw_live = apps_dir / "vision-edge.mqtt.password"
    cfg_file = apps_dir / "vision-edge.config.json"
    conf_path = etc_dir / "vision-edge.conf"
    secrets_path = etc_dir / "vision-edge.secrets"

    orig_cfg = None
    orig_conf = None
    if initial_state == "existing":
        pw_live.write_text("old-pw", encoding="utf-8")
        pw_live.chmod(0o600)
        res_ok, _, _, _ = _run_hook(rel, "after", act_name, old_env, tmp_path, shell_cmd=shell_cmd)
        assert res_ok.returncode == 0, res_ok.stderr
        orig_cfg = cfg_file.read_text(encoding="utf-8")
        orig_conf = conf_path.read_text(encoding="utf-8")

    pw_cand = apps_dir / "vision-edge.mqtt.password.new"
    pw_cand.write_text("new-pw", encoding="utf-8")
    pw_cand.chmod(0o600)
    secrets_path.write_text("VE_RTSP_USER=admin\nVE_MQTT_PASSWORD=legacy\n", encoding="utf-8")
    secrets_path.chmod(0o600)
    orig_sec = secrets_path.read_text(encoding="utf-8")
    return apps_dir, etc_dir, cfg_file, conf_path, pw_live, pw_cand, secrets_path, orig_cfg, orig_conf, orig_sec


def _assert_rolled_back(
    initial_state, apps_dir, etc_dir, cfg_file, conf_path, pw_live, pw_cand, secrets_path, orig_cfg, orig_conf, orig_sec
):
    if initial_state == "existing":
        assert cfg_file.read_text(encoding="utf-8") == orig_cfg
        assert conf_path.read_text(encoding="utf-8") == orig_conf
        assert pw_live.read_text(encoding="utf-8") == "old-pw"
    else:
        assert not cfg_file.exists()
        assert not conf_path.exists()
        assert not pw_live.exists()
    assert pw_cand.read_text(encoding="utf-8") == "new-pw"
    assert secrets_path.read_text(encoding="utf-8") == orig_sec
    assert not list(apps_dir.glob(".ve_*"))
    assert not list(etc_dir.glob(".ve_*"))


@pytest.mark.parametrize("shell_cmd", SHELLS)
@pytest.mark.parametrize("initial_state", ["existing", "first_install"])
@pytest.mark.parametrize(
    "fail_dest",
    ["vision-edge.mqtt.password", "vision-edge.config.json", "vision-edge.conf", "vision-edge.secrets"],
)
@pytest.mark.parametrize("rel,act_name,old_env,new_env", _ROLLBACK_WRITERS)
def test_mid_commit_rename_failure_rolls_back_all_live_files(
    tmp_path, shell_cmd, initial_state, fail_dest, rel, act_name, old_env, new_env
):
    """M-R6-01 & m-R7-03: promotion mv failure restores existing or removes first-install live files."""
    apps_dir, etc_dir, cfg_file, conf_path, pw_live, pw_cand, secrets_path, orig_cfg, orig_conf, orig_sec = (
        _setup_rollback_fixture(tmp_path, shell_cmd, initial_state, rel, act_name, old_env)
    )

    # Inject mv failure ONLY on the promotion move (not backup restoration) for `fail_dest`.
    # Use a shell function so both /bin/sh and standalone busybox ash intercept `mv`.
    real_mv = shutil.which("mv")
    assert real_mv
    mv_prefix = f"""mv() {{
  _src=""
  _dst=""
  for _arg in "$@"; do
    case "$_arg" in
      -*) ;;
      *) if [ -z "$_src" ]; then _src="$_arg"; else _dst="$_arg"; fi ;;
    esac
  done
  case "$_src" in
    *.ve_*_bak.*) "{real_mv}" "$@"; return $? ;;
  esac
  case "$_dst" in
    */{fail_dest}) echo "injected promotion mv failure for {fail_dest}" >&2; return 1 ;;
  esac
  "{real_mv}" "$@"
}}
"""

    res_fail, _, _, _ = _run_hook(
        rel, "after", act_name, new_env, tmp_path, shell_cmd=shell_cmd, script_prefix=mv_prefix
    )
    assert res_fail.returncode != 0
    assert f"injected promotion mv failure for {fail_dest}" in res_fail.stderr
    _assert_rolled_back(
        initial_state, apps_dir, etc_dir, cfg_file, conf_path, pw_live, pw_cand, secrets_path, orig_cfg, orig_conf, orig_sec
    )


@pytest.mark.parametrize("shell_cmd", SHELLS)
@pytest.mark.parametrize("initial_state", ["existing", "first_install"])
@pytest.mark.parametrize("rel,act_name,old_env,new_env", _ROLLBACK_WRITERS)
def test_candidate_removal_failure_rolls_back_all_live_files(
    tmp_path, shell_cmd, initial_state, rel, act_name, old_env, new_env
):
    """M-R7-01: failure removing staged candidate password rolls back all promoted live files."""
    apps_dir, etc_dir, cfg_file, conf_path, pw_live, pw_cand, secrets_path, orig_cfg, orig_conf, orig_sec = (
        _setup_rollback_fixture(tmp_path, shell_cmd, initial_state, rel, act_name, old_env)
    )

    real_rm = shutil.which("rm")
    assert real_rm
    rm_prefix = f"""rm() {{
  for _arg in "$@"; do
    case "$_arg" in
      */vision-edge.mqtt.password.new) echo "injected rm failure for candidate password" >&2; return 1 ;;
    esac
  done
  "{real_rm}" "$@"
}}
"""

    res_fail, _, _, _ = _run_hook(
        rel, "after", act_name, new_env, tmp_path, shell_cmd=shell_cmd, script_prefix=rm_prefix
    )
    assert res_fail.returncode != 0
    assert "injected rm failure for candidate password" in res_fail.stderr
    _assert_rolled_back(
        initial_state, apps_dir, etc_dir, cfg_file, conf_path, pw_live, pw_cand, secrets_path, orig_cfg, orig_conf, orig_sec
    )


def test_config_writer_actions_do_not_interpolate_placeholders_in_shell():
    for rel in (
        "solutions/fire_smoke_detection/devices/recamera_2002_fire_smoke.yaml",
        "solutions/edge_security/devices/recamera_2002_security.yaml",
    ):
        doc = _load_yaml(rel)
        for hook in ("before", "after"):
            for act in (doc.get("actions") or {}).get(hook) or []:
                assert not re.search(r"\{\{", act.get("run", "")), f"Inline {{{{ in {rel}: {hook}/{act['name']}"


def _fake_root_ls_prefix(meta_by_path: dict[str, tuple[str, str]]) -> str:
    """Build POSIX shell overrides for `id` (returns 0) and `ls` (controlled mode/owner)."""
    real_ls = shutil.which("ls")
    assert real_ls
    cases = []
    for path_str, (mode, owner) in meta_by_path.items():
        cases.append(f'      "{path_str}") printf "%s 2 %s %s 4096 Jan 1 00:00 %s\\n" "{mode}" "{owner}" "{owner}" "$2"; return 0 ;;')
    case_body = "\n".join(cases)
    return f"""id() {{
  if [ "${{1:-}}" = "-u" ]; then echo 0; return 0; fi
  command id "$@"
}}
ls() {{
  if [ "${{1:-}}" = "-ld" ] && [ "$#" -eq 2 ]; then
    case "$2" in
{case_body}
      *)
        if [ -d "$2" ]; then
          printf "drwxr-xr-x 2 root root 4096 Jan 1 00:00 %s\\n" "$2"
        else
          printf -- "-rw------- 1 root root 10 Jan 1 00:00 %s\\n" "$2"
        fi
        return 0
        ;;
    esac
  fi
  "{real_ls}" "$@"
}}
"""


@pytest.mark.parametrize("shell_cmd", SHELLS)
@pytest.mark.parametrize(
    "rel,pre_name,act_name,base",
    [
        (
            "solutions/fire_smoke_detection/devices/recamera_2002_fire_smoke.yaml",
            "Preflight inputs and device prerequisites for fire & smoke",
            "Write vision-edge configuration for fire & smoke detection",
            {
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
            },
        ),
        (
            "solutions/edge_security/devices/recamera_2002_security.yaml",
            "Preflight inputs and device prerequisites for Edge Security",
            "Write vision-edge configuration for Edge Security Shared Hub",
            {
                "VE_DEVICE_ID": "gate-cam-01",
                "VE_STREAM_ID": "cam-0",
                "VE_CONFIDENCE": "0.35",
                "VE_MQTT_HOST": "192.168.1.50",
                "VE_MQTT_PORT": "1883",
                "VE_MQTT_USERNAME": "",
                "VE_PREVIEW_ADVERTISE_HOST": "",
                "VE_DEBUG_STREAM": "disabled",
            },
        ),
    ],
)
def test_userdata_owner_allowance_and_strict_boundaries(tmp_path, shell_cmd, rel, pre_name, act_name, base):
    """Allow recamera owner ONLY on exact /userdata ancestor (0755, non-symlink); enforce root everywhere else."""
    fake_ud = tmp_path / "userdata"
    fake_local = fake_ud / "local"
    fake_apps = fake_local / "apps"
    fake_apps.mkdir(parents=True)
    etc_dir = tmp_path / "etc"
    etc_dir.mkdir(parents=True)

    def _run_mapped(hook: str, name: str, apps_dir: Path, meta_map: dict[str, tuple[str, str]], *, remap_exact: bool = True):
        act = _get_action(rel, hook, name)
        body = act["run"]
        if remap_exact:
            assert body.count('"/userdata"') == 2
            body = body.replace('"/userdata"', f'"{fake_ud}"')
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "VE_APPS_DIR": str(apps_dir),
            "VE_CONF_PATH": str(etc_dir / "vision-edge.conf"),
            "VE_SECRETS_PATH": str(etc_dir / "vision-edge.secrets"),
            **base,
        }
        prefix = _fake_root_ls_prefix(meta_map)
        return subprocess.run(shell_cmd + [prefix + body], env=env, capture_output=True, text=True)

    # 1. Stock reCamera OS layout: /userdata is recamera 0755, /userdata/local and apps are root -> PASS
    stock_meta = {
        str(fake_ud): ("drwxr-xr-x", "recamera"),
        str(fake_local): ("drwx------", "root"),
        str(fake_apps): ("drwx------", "root"),
    }
    for hook, name in (("before", pre_name), ("after", act_name)):
        res = _run_mapped(hook, name, fake_apps, stock_meta, remap_exact=True)
        assert res.returncode == 0, f"{hook} failed on stock layout: {res.stderr}"

    # 2. Unmodified script rejects non-exact */userdata owned by recamera
    for hook, name in (("before", pre_name), ("after", act_name)):
        res = _run_mapped(hook, name, fake_apps, stock_meta, remap_exact=False)
        assert res.returncode != 0 and "Untrusted owner (recamera)" in res.stderr

    # 3. Group-writable or world-writable /userdata owned by recamera -> REJECT
    for bad_mode in ("drwxrwxr-x", "drwxr-xrwx"):
        bad_meta = {**stock_meta, str(fake_ud): (bad_mode, "recamera")}
        for hook, name in (("before", pre_name), ("after", act_name)):
            res = _run_mapped(hook, name, fake_apps, bad_meta, remap_exact=True)
            assert res.returncode != 0 and "Untrusted writable permissions" in res.stderr

    # 4. Non-root, non-recamera owner on /userdata -> REJECT
    nobody_meta = {**stock_meta, str(fake_ud): ("drwxr-xr-x", "nobody")}
    for hook, name in (("before", pre_name), ("after", act_name)):
        res = _run_mapped(hook, name, fake_apps, nobody_meta, remap_exact=True)
        assert res.returncode != 0 and "Untrusted owner (nobody)" in res.stderr

    # 5. /userdata/local owned by recamera -> REJECT (root required below /userdata)
    local_recam = {**stock_meta, str(fake_local): ("drwxr-xr-x", "recamera")}
    for hook, name in (("before", pre_name), ("after", act_name)):
        res = _run_mapped(hook, name, fake_apps, local_recam, remap_exact=True)
        assert res.returncode != 0 and f"Untrusted owner (recamera) for {fake_local}" in res.stderr

    # 6. Leaf VE_APPS_DIR=/userdata owned by recamera -> REJECT
    for hook, name in (("before", pre_name), ("after", act_name)):
        res = _run_mapped(hook, name, fake_ud, stock_meta, remap_exact=True)
        assert res.returncode != 0 and f"Untrusted owner (recamera) for {fake_ud}" in res.stderr

    # 7. Symlink /userdata -> REJECT
    sym_case = tmp_path / "sym_ud_case"
    sym_case.mkdir()
    real_dir = sym_case / "real_ud"
    (real_dir / "local" / "apps").mkdir(parents=True)
    sym_ud = sym_case / "userdata"
    sym_ud.symlink_to(real_dir)
    for hook, name in (("before", pre_name), ("after", act_name)):
        act = _get_action(rel, hook, name)
        body = act["run"].replace('"/userdata"', f'"{sym_ud}"')
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "VE_APPS_DIR": str(sym_ud / "local" / "apps"),
            "VE_CONF_PATH": str(etc_dir / "vision-edge.conf"),
            "VE_SECRETS_PATH": str(etc_dir / "vision-edge.secrets"),
            **base,
        }
        res = subprocess.run(shell_cmd + [_fake_root_ls_prefix({}) + body], env=env, capture_output=True, text=True)
        assert res.returncode != 0 and "Refusing symlink ancestor" in res.stderr
