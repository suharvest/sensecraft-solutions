"""Contract and behavioral tests for reCamera Pro / reCamera 2002 expansion
on ``fire_smoke_detection`` and ``edge_security`` (generic vision base)."""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import stat
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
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


class _HealthzServer:
    """Ephemeral localhost HTTP server serving configurable /healthz JSON."""

    def __init__(self, payload: dict):
        self.payload = payload
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                body = json.dumps(outer.payload).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format, *args):
                return

        self._server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_port}/healthz"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=2)


def _make_mock_init(tmp_path: Path, *, fail_on: str = "", sleep_on: str = "", log_name: str = "init.log") -> tuple[Path, Path]:
    log_file = tmp_path / log_name
    script = tmp_path / f"mock-init-{log_name}.sh"
    script.write_text(
        f"""#!/bin/sh
echo "$1" >> "{log_file}"
if [ -n "{sleep_on}" ] && [ "$1" = "{sleep_on}" ]; then
  sleep 10
fi
if [ -n "{fail_on}" ] && [ "$1" = "{fail_on}" ]; then
  echo "mock init failure on $1" >&2
  exit 1
fi
exit 0
""",
        encoding="utf-8",
    )
    script.chmod(0o755)
    return script, log_file


def _run_hook(
    rel: str,
    hook: str,
    action_name: str,
    env_overrides: dict[str, str],
    tmp_path: Path,
    *,
    shell_cmd: list[str] | None = None,
    init_script: Path | None = None,
    healthz_url: str | None = None,
    extra_path: Path | None = None,
):
    act = _get_action(rel, hook, action_name)
    apps_dir = tmp_path / "apps"
    conf_path = tmp_path / "etc" / "vision-edge.conf"
    secrets_path = tmp_path / "etc" / "vision-edge.secrets"
    if init_script is None:
        init_script, _ = _make_mock_init(tmp_path)
    path_val = os.environ.get("PATH", "/usr/bin:/bin")
    if extra_path is not None:
        path_val = f"{extra_path}:{path_val}"
    env = {
        "PATH": path_val,
        "VE_APPS_DIR": str(apps_dir),
        "VE_CONF_PATH": str(conf_path),
        "VE_SECRETS_PATH": str(secrets_path),
        "VE_INIT_SCRIPT": str(init_script),
        "VE_HEALTHZ_TRIES": "2",
        "VE_HEALTHZ_SLEEP": "0.05",
        **({"VE_HEALTHZ_URL": healthz_url} if healthz_url else {}),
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
    assert "recomputer_j30" in compute_opts and not compute_opts["recomputer_j30"].get("verified")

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
        assert t_by_id["j30_local"].device == "recomputer_j30"
        ai = next(p for p in guide.presets if p.id == "ai_camera")
        assert ai.steps[0].type == "recamera_cpp"
        assert ai.steps[0].config_file == "devices/recamera_2002_fire_smoke.yaml"

    c2002 = _load_yaml("solutions/fire_smoke_detection/devices/recamera_2002_fire_smoke.yaml")
    assert c2002["binary"]["deb_package"]["path"] == VISION_EDGE_DEB_URL
    assert c2002["binary"]["deb_package"]["checksum"]["sha256"] == VISION_EDGE_DEB_SHA256
    assert c2002["binary"]["models"][0]["path"] == FIRE_SMOKE_CVI_URL
    assert c2002["binary"]["models"][0]["checksum"]["sha256"] == FIRE_SMOKE_CVI_SHA256
    assert c2002["binary"]["auto_start"] is True
    assert len(c2002["actions"]["before"]) == 1
    assert len(c2002["actions"]["after"]) == 1
    inputs_by_id = {i["id"]: i for i in c2002["user_inputs"]}
    assert "mqtt_password" not in inputs_by_id
    for hook in ("before", "after"):
        for act in c2002["actions"][hook]:
            assert "VE_MQTT_PASSWORD" not in (act.get("env") or {})
    assert inputs_by_id["debug_stream"]["default"] == "disabled"
    host_re = re.compile(inputs_by_id["host"]["validation"]["pattern"])
    assert host_re.fullmatch("192.168.42.1") and not host_re.fullmatch("999.999.999.999")
    mh_re = re.compile(inputs_by_id["mqtt_host"]["validation"]["pattern"])
    assert mh_re.fullmatch("") and mh_re.fullmatch("broker.local") and mh_re.fullmatch("192.168.1.50")
    for bad in ("hub..local", "hub-", "999.1.1.1"):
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
    assert host_re.fullmatch("192.168.1.50") and host_re.fullmatch("hub.local")
    for bad_host in ("12345", "12.34", "999.999.999.999", "hub..local", "hub-"):
        assert not host_re.fullmatch(bad_host)

    for cred_id in ("mqtt_username", "mqtt_password"):
        cred_re = re.compile(inputs_by_id[cred_id]["validation"]["pattern"])
        assert cred_re.fullmatch("") and cred_re.fullmatch("user123") and cred_re.fullmatch("p@ss001")
        for bad in ("12345", "00123", "3.14", "-42", " 99 ", "\u00a012345\u00a0", "\t009\t"):
            assert not cred_re.fullmatch(bad)

    c2002 = _load_yaml("solutions/edge_security/devices/recamera_2002_security.yaml")
    assert c2002["binary"]["auto_start"] is True
    assert len(c2002["actions"]["before"]) == 1 and len(c2002["actions"]["after"]) == 1
    assert "mqtt_password" not in {i["id"] for i in c2002["user_inputs"]}

    # M-R3-01: dashboard URL resolves directly from Step 1's `mqtt_host` (present in both camera modes)
    dash = _load_yaml("solutions/edge_security/devices/ai_camera_dashboard.yaml")
    assert dash["inherit_host_from"] == "deploy_edge_security_ai_camera"
    assert dash["web_dashboard"]["url"] == "http://{{deploy.mqtt_host}}:8090"
    assert not dash.get("user_inputs")
    assert "mqtt_host" in {i["id"] for i in pro["user_inputs"]}
    assert "mqtt_host" in {i["id"] for i in c2002["user_inputs"]}


@pytest.mark.parametrize("shell_cmd", SHELLS)
def test_fire_smoke_recamera_2002_lifecycle_and_candidate_pw(tmp_path, shell_cmd):
    rel = "solutions/fire_smoke_detection/devices/recamera_2002_fire_smoke.yaml"
    pre_name = "Preflight inputs and on-device credentials for fire & smoke"
    act_name = "Configure and validate vision-edge for fire & smoke detection"
    init_script, init_log = _make_mock_init(tmp_path)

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

    # Preflight passes without mutating disk
    res_pre, _, _, _ = _run_hook(rel, "before", pre_name, env_auth, tmp_path, shell_cmd=shell_cmd)
    assert res_pre.returncode == 0, res_pre.stderr
    assert not (apps_dir / "vision-edge.config.json").exists()

    healthy = {
        "status": "ok",
        "device_id": "yard-cam-01",
        "model_sha256": FIRE_SMOKE_CVI_SHA256,
        "infer_failed": False,
        "frame_stale": False,
        "frames": 12,
        "mqtt_connected": True,
    }
    with _HealthzServer(healthy) as srv:
        res, apps_dir, conf_path, secrets_path = _run_hook(
            rel, "after", act_name, env_auth, tmp_path,
            shell_cmd=shell_cmd, init_script=init_script, healthz_url=srv.url,
        )
    assert res.returncode == 0, res.stderr
    pw_live = apps_dir / "vision-edge.mqtt.password"
    assert pw_live.read_text(encoding="utf-8") == 's3cr3t!$%"\\ok'
    assert stat.S_IMODE(pw_live.stat().st_mode) == 0o600
    assert not pw_cand.exists()
    assert init_log.read_text(encoding="utf-8").splitlines() == ["restart", "status", "stop"]

    cfg = json.loads((apps_dir / "vision-edge.config.json").read_text(encoding="utf-8"))
    assert cfg["mqtt"]["password_file"] == str(pw_live)
    assert "password" not in cfg["mqtt"]
    sec_lines = secrets_path.read_text(encoding="utf-8").splitlines()
    assert sec_lines == ["VE_RTSP_USER=admin", "VE_RTSP_PASS=keepme"]
    kv = _parse_kv_lines(conf_path)
    assert kv["STREAM_MODE"] == "none" and kv["DEBUG_ENABLED"] == "0"


@pytest.mark.parametrize("shell_cmd", SHELLS)
def test_edge_security_recamera_2002_lifecycle_and_readiness_rollback(tmp_path, shell_cmd):
    rel = "solutions/edge_security/devices/recamera_2002_security.yaml"
    act_name = "Configure and validate vision-edge for Edge Security Shared Hub"
    apps_dir = tmp_path / "apps"
    etc_dir = tmp_path / "etc"
    apps_dir.mkdir(parents=True)
    etc_dir.mkdir(parents=True)
    pw_live = apps_dir / "vision-edge.mqtt.password"
    pw_live.write_text("old-pw", encoding="utf-8")
    pw_live.chmod(0o600)

    old_env = {
        "VE_DEVICE_ID": "gate-old",
        "VE_STREAM_ID": "cam-0",
        "VE_CONFIDENCE": "0.35",
        "VE_MQTT_HOST": "192.168.10.20",
        "VE_MQTT_PORT": "1883",
        "VE_MQTT_USERNAME": "hub_user",
        "VE_PREVIEW_ADVERTISE_HOST": "",
        "VE_DEBUG_STREAM": "disabled",
    }
    init_ok, _ = _make_mock_init(tmp_path, log_name="ok.log")
    with _HealthzServer({
        "status": "ok",
        "device_id": "gate-old",
        "model_sha256": YOLOV8N_CVI_SHA256,
        "infer_failed": False,
        "frame_stale": False,
        "frames": 5,
        "mqtt_connected": True,
    }) as srv_ok:
        res_ok, apps_dir, conf_path, _ = _run_hook(
            rel, "after", act_name, old_env, tmp_path,
            shell_cmd=shell_cmd, init_script=init_ok, healthz_url=srv_ok.url,
        )
    assert res_ok.returncode == 0, res_ok.stderr
    orig_cfg = (apps_dir / "vision-edge.config.json").read_text(encoding="utf-8")
    orig_conf = conf_path.read_text(encoding="utf-8")

    # Rotate password via candidate file, but simulate degraded /healthz (mqtt_connected=False) -> full rollback!
    pw_cand = apps_dir / "vision-edge.mqtt.password.new"
    pw_cand.write_text("rotated-new-pw", encoding="utf-8")
    pw_cand.chmod(0o600)
    init_deg, deg_log = _make_mock_init(tmp_path, log_name="deg.log")
    with _HealthzServer({
        "status": "degraded",
        "device_id": "gate-new",
        "model_sha256": YOLOV8N_CVI_SHA256,
        "infer_failed": False,
        "frame_stale": False,
        "frames": 5,
        "mqtt_connected": False,
    }) as srv_deg:
        res_deg, _, _, _ = _run_hook(
            rel, "after", act_name, {**old_env, "VE_DEVICE_ID": "gate-new"}, tmp_path,
            shell_cmd=shell_cmd, init_script=init_deg, healthz_url=srv_deg.url,
        )
    assert res_deg.returncode != 0
    assert (apps_dir / "vision-edge.config.json").read_text(encoding="utf-8") == orig_cfg
    assert conf_path.read_text(encoding="utf-8") == orig_conf
    # M-R3-04: old live password restored and candidate file preserved for retry
    assert pw_live.read_text(encoding="utf-8") == "old-pw"
    assert pw_cand.read_text(encoding="utf-8") == "rotated-new-pw"
    # M-R3-05: failed activation explicitly stopped before restoring files and restarting old config
    assert deg_log.read_text(encoding="utf-8").splitlines() == ["restart", "status", "stop", "restart"]


@pytest.mark.parametrize("shell_cmd", SHELLS)
def test_sigterm_during_activation_stops_daemon_and_cleans_initial_deploy(tmp_path, shell_cmd):
    """M-R3-05: SIGTERM during initial activation triggers cleanup trap, stops daemon, removes new files."""
    rel = "solutions/edge_security/devices/recamera_2002_security.yaml"
    act_name = "Configure and validate vision-edge for Edge Security Shared Hub"
    act = _get_action(rel, "after", act_name)
    init_script, init_log = _make_mock_init(tmp_path, log_name="sig.log")
    apps_dir = tmp_path / "apps"
    conf_path = tmp_path / "etc" / "vision-edge.conf"
    secrets_path = tmp_path / "etc" / "vision-edge.secrets"
    with _HealthzServer({"status": "warming", "frames": 0}) as srv:
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "VE_APPS_DIR": str(apps_dir),
            "VE_CONF_PATH": str(conf_path),
            "VE_SECRETS_PATH": str(secrets_path),
            "VE_INIT_SCRIPT": str(init_script),
            "VE_HEALTHZ_URL": srv.url,
            "VE_HEALTHZ_TRIES": "50",
            "VE_HEALTHZ_SLEEP": "0.1",
            "VE_DEVICE_ID": "gate-init",
            "VE_STREAM_ID": "cam-0",
            "VE_CONFIDENCE": "0.35",
            "VE_MQTT_HOST": "192.168.10.20",
            "VE_MQTT_PORT": "1883",
            "VE_MQTT_USERNAME": "",
            "VE_PREVIEW_ADVERTISE_HOST": "",
            "VE_DEBUG_STREAM": "disabled",
        }
        proc = subprocess.Popen(
            shell_cmd + [act["run"]], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
        )
        # Wait until init status completes and script enters /healthz readiness loop
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            if init_log.exists() and "status" in init_log.read_text(encoding="utf-8"):
                time.sleep(0.15)
                break
            time.sleep(0.05)
        proc.send_signal(signal.SIGTERM)
        proc.communicate(timeout=5)
    assert proc.returncode == 143
    assert init_log.read_text(encoding="utf-8").splitlines() == ["restart", "status", "stop"]
    assert not (apps_dir / "vision-edge.config.json").exists()
    assert not conf_path.exists()


@pytest.mark.parametrize(
    "rel,pre_name,base",
    [
        (
            "solutions/fire_smoke_detection/devices/recamera_2002_fire_smoke.yaml",
            "Preflight inputs and on-device credentials for fire & smoke",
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
            "Preflight inputs and on-device credentials for Edge Security",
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
def test_preflight_rejects_bad_inputs_hostnames_and_non_0600_pw(tmp_path, rel, pre_name, base):
    """M-R3-03 + m-R3-01 + m-R3-03: preflight catches bad inputs, malformed DNS labels, and non-0600 password files."""
    for bad_overrides in (
        {"VE_DEVICE_ID": "cam1\ncam2"},
        {"VE_MQTT_HOST": "hub..local"},
        {"VE_MQTT_HOST": "hub-"},
        {"VE_MQTT_HOST": "999.999.999.999"},
        {"VE_CONFIDENCE": "1.0"},
        {"VE_MQTT_USERNAME": "missing_pw_user"},
    ):
        res, _, _, _ = _run_hook(rel, "before", pre_name, {**base, **bad_overrides}, tmp_path)
        assert res.returncode != 0

    # m-R3-01: exact 0600 required (0400 and 0700 rejected)
    apps_dir = tmp_path / "apps"
    apps_dir.mkdir(parents=True)
    pw_cand = apps_dir / "vision-edge.mqtt.password.new"
    pw_cand.write_text("pw-val", encoding="utf-8")
    for bad_mode in (0o400, 0o700, 0o644):
        pw_cand.chmod(bad_mode)
        res_m, _, _, _ = _run_hook(rel, "before", pre_name, {**base, "VE_MQTT_USERNAME": "u"}, tmp_path)
        assert res_m.returncode != 0, f"mode {oct(bad_mode)} must be rejected"


@pytest.mark.parametrize(
    "rel,act_name,base_env,model_sha",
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
                "VE_MQTT_USERNAME": "",
                "VE_DEBUG_STREAM": "disabled",
            },
            FIRE_SMOKE_CVI_SHA256,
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
                "VE_MQTT_USERNAME": "",
                "VE_PREVIEW_ADVERTISE_HOST": "",
                "VE_DEBUG_STREAM": "disabled",
            },
            YOLOV8N_CVI_SHA256,
        ),
    ],
)
def test_deterministic_restore_failure_preserves_backup_both_writers(tmp_path, rel, act_name, base_env, model_sha):
    """M-R3-05 + m-R3-04: deterministic mv failure injection works even as root on both writers."""
    init_ok, _ = _make_mock_init(tmp_path, log_name="ok.log")
    with _HealthzServer({
        "status": "ok",
        "device_id": base_env["VE_DEVICE_ID"],
        "model_sha256": model_sha,
        "infer_failed": False,
        "frame_stale": False,
        "frames": 4,
        "mqtt_connected": True,
    }) as srv_ok:
        res_ok, apps_dir, _, _ = _run_hook(
            rel, "after", act_name, base_env, tmp_path, init_script=init_ok, healthz_url=srv_ok.url
        )
    assert res_ok.returncode == 0, res_ok.stderr

    # Deterministic mv wrapper that fails ONLY when restoring `.ve_cfg_bak.*`
    real_mv = shutil.which("mv")
    assert real_mv
    bin_dir = tmp_path / "fakebin"
    bin_dir.mkdir()
    mv_wrap = bin_dir / "mv"
    mv_wrap.write_text(
        f"""#!/bin/sh
for arg in "$@"; do
  case "$arg" in
    *.ve_cfg_bak.*) echo "injected restore mv failure" >&2; exit 1 ;;
  esac
done
exec "{real_mv}" "$@"
""",
        encoding="utf-8",
    )
    mv_wrap.chmod(0o755)

    init_fail, _ = _make_mock_init(tmp_path, fail_on="status", log_name="fail.log")
    res_fail, _, _, _ = _run_hook(
        rel, "after", act_name, {**base_env, "VE_DEVICE_ID": "dev-new"}, tmp_path,
        init_script=init_fail, extra_path=bin_dir,
    )
    assert res_fail.returncode != 0
    assert "failed to restore" in res_fail.stderr
    assert "rollback incomplete" in res_fail.stderr
    backups = list(apps_dir.glob(".ve_cfg_bak.*"))
    assert len(backups) == 1
    assert json.loads(backups[0].read_text(encoding="utf-8"))["device_id"] == base_env["VE_DEVICE_ID"]


def test_filesystem_hardening_rejects_symlinks_and_dirs(tmp_path):
    """Ancestor symlink & directory-destination protection in preflight and writer."""
    rel = "solutions/edge_security/devices/recamera_2002_security.yaml"
    pre_name = "Preflight inputs and on-device credentials for Edge Security"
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


def test_config_writer_actions_do_not_interpolate_placeholders_in_shell():
    for rel in (
        "solutions/fire_smoke_detection/devices/recamera_2002_fire_smoke.yaml",
        "solutions/edge_security/devices/recamera_2002_security.yaml",
    ):
        doc = _load_yaml(rel)
        for hook in ("before", "after"):
            for act in (doc.get("actions") or {}).get(hook) or []:
                assert not re.search(r"\{\{", act.get("run", "")), f"Inline {{{{ in {rel}: {hook}/{act['name']}"
