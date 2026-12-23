"""Contract and behavioral tests for Step 3c expansion:
- ``parking-entry-exit-counting`` (ai_camera: reCamera Pro 0.1.1 + reCamera 2002 0.2.0)
- ``parking-space-occupancy-detection`` (ai_camera: reCamera Pro 0.1.1 + reCamera 2002 0.2.0)
- ``fire_smoke_detection`` (ai_camera: reCamera Pro 0.1.1 alongside existing reCamera 2002)
"""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path

import pytest
import yaml
from sensecraft_solution_spec import markdown_parser as mp

REPO_ROOT = Path(__file__).resolve().parents[3]
SPEC_DIR = REPO_ROOT / "spec"

VISION_EDGE_020_URL = (
    "https://sensecraft-statics.seeed.cc/solution-app/vision-edge/"
    "packages/vision-edge_0.2.0_riscv64.deb"
)
VISION_EDGE_020_SHA256 = (
    "954ab45da06e9524b79383bccea80114bf26c4aefb8c44ff28e9f0abd82ac3f0"
)
YOLO11N_COCO_CVI_URL = (
    "https://sensecraft-statics.seeed.cc/solution-app/recamera_ecosystem/"
    "packages/yolo11n_detection_cv181x_int8.cvimodel"
)
YOLO11N_COCO_CVI_SHA256 = (
    "bf8a6ffaec83c512c497384b922ba292f4005f2c7dc1424c905c683d01e3bb40"
)
PRO_FIRE_MODEL_SHA256 = (
    "64b1b194143e4cf4a424b9702eafe913e905ef82383fc1672424c049a036b294"
)
PRO_COCO_MODEL_SHA256 = (
    "5379721bb9b16fa3b9caceb8958175b2e8b0665d4ebcfe4e2524ad1db80d30da"
)

# All 35 config keys declared by vision-generic 0.1.1 manifest.json
VISION_GENERIC_011_KEYS = {
    "profile",
    "model_path",
    "labels_json",
    "analyzers_json",
    "vb_config_json",
    "classes_filter",
    "confidence",
    "iou",
    "tracker_enabled",
    "track_iou",
    "track_max_lost",
    "model_sha256",
    "max_fps",
    "window_size",
    "min_hits",
    "cooldown_s",
    "publish_hz",
    "site_id",
    "capacity",
    "initial_occupancy",
    "entry_direction",
    "unknown_after_s",
    "state_dir",
    "device_id",
    "stream_id",
    "topic_root",
    "mqtt_host",
    "mqtt_port",
    "mqtt_username",
    "mqtt_password",
    "status_interval",
    "preview_port",
    "preview_bind",
    "preview_token",
    "preview_advertise_host",
}

VISION_EDGE_COUNT_OUTPUT_KEYS = {
    "profile",
    "site_id",
    "camera_id",
    "entrance_id",
    "in_direction",
    "capacity",
    "initial_occupancy",
    "count_directions",
    "state_file",
}
VISION_EDGE_SLOT_OUTPUT_KEYS = {
    "profile",
    "site_id",
    "camera_id",
    "state_file",
    "publish_on_change",
    "heartbeat_s",
    "unknown_after_s",
}

SHELLS: list[list[str]] = [["/bin/sh", "-c"]]
_BUSYBOX = shutil.which("busybox")
if _BUSYBOX:
    SHELLS.append([_BUSYBOX, "ash", "-c"])


def _load_yaml(rel: str) -> dict:
    return yaml.safe_load((REPO_ROOT / rel).read_text(encoding="utf-8"))


def _get_action(rel: str, hook: str, name: str) -> dict:
    doc = _load_yaml(rel)
    for act in (doc.get("actions") or {}).get(hook) or []:
        if act.get("name") == name:
            return act
    raise AssertionError(f"Action {hook}/{name!r} not found in {rel}")


@pytest.fixture()
def work_root(tmp_path: Path):
    """M1: provide a fixture root traversable by uid 65534 when pytest itself runs as root."""
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="sc_ve_test_") as td:
            os.chmod(td, 0o755)
            os.chown(td, 65534, 65534)
            yield Path(td)
    else:
        yield tmp_path


def _run_hook(
    rel: str,
    hook: str,
    action_name: str,
    env_overrides: dict[str, str],
    tmp_path: Path,
    *,
    shell_cmd: list[str] | None = None,
    replace_path: str | None = None,
    script_prefix: str = "",
):
    act = _get_action(rel, hook, action_name)
    tmp_path.mkdir(parents=True, exist_ok=True)
    apps_dir = tmp_path / "apps"
    conf_path = tmp_path / "etc" / "vision-edge.conf"
    secrets_path = tmp_path / "etc" / "vision-edge.secrets"
    path_val = replace_path if replace_path is not None else os.environ.get("PATH", "/usr/bin:/bin")
    env = {
        "PATH": path_val,
        "VE_APPS_DIR": str(apps_dir),
        "VE_CONF_PATH": str(conf_path),
        "VE_SECRETS_PATH": str(secrets_path),
        **env_overrides,
    }
    cmd = (shell_cmd or ["/bin/sh", "-c"]) + [script_prefix + act["run"]]
    run_kwargs: dict = {"env": env, "capture_output": True, "text": True}
    # M1: keep production root ancestor checks intact while allowing root-run CI
    # (where /tmp is 1777) to exercise fixtures unprivileged inside a traversable dir.
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        unpriv = 65534
        os.chmod(tmp_path, 0o755)
        os.chown(tmp_path, unpriv, unpriv)
        for root_dir, dirs, files in os.walk(tmp_path):
            os.chown(root_dir, unpriv, unpriv)
            for name in dirs + files:
                p = os.path.join(root_dir, name)
                if not os.path.islink(p):
                    os.chown(p, unpriv, unpriv)
        run_kwargs["user"] = unpriv
    res = subprocess.run(cmd, **run_kwargs)
    return res, apps_dir, conf_path, secrets_path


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


@pytest.mark.parametrize(
    "rel,expected_profile,expected_sha,expected_tracker",
    [
        (
            "solutions/fire_smoke_detection/devices/recamera_pro_fire_smoke.yaml",
            "fire_smoke_v1",
            PRO_FIRE_MODEL_SHA256,
            False,
        ),
        (
            "solutions/parking-entry-exit-counting/devices/recamera_pro_counting.yaml",
            "parking_counting_v1",
            PRO_COCO_MODEL_SHA256,
            True,
        ),
        (
            "solutions/parking-space-occupancy-detection/devices/recamera_pro_occupancy.yaml",
            "parking_slots_v1",
            PRO_COCO_MODEL_SHA256,
            False,
        ),
    ],
)
def test_recamera_pro_configs_reset_all_manifest_keys_and_validate_inputs(
    rel, expected_profile, expected_sha, expected_tracker
):
    doc = _load_yaml(rel)
    assert doc["type"] == "recamera_pro_app"
    rpa = doc["recamera_pro_app"]
    assert rpa["app_id"] == "vision-generic"
    assert rpa["require_installed"] is True
    assert "package" not in rpa

    cfg = rpa["config"]
    assert set(cfg.keys()) == VISION_GENERIC_011_KEYS
    assert cfg["profile"] == expected_profile
    assert cfg["model_path"] == ""
    assert cfg["model_sha256"] == expected_sha
    assert cfg["tracker_enabled"] is expected_tracker
    assert cfg["mqtt_username"] == "" and cfg["mqtt_password"] == ""
    assert cfg["preview_port"] == 0 and cfg["preview_bind"] == "127.0.0.1"

    inputs_by_id = {i["id"]: i for i in doc["user_inputs"]}
    for inp in doc["user_inputs"]:
        assert inp["type"] != "string", f"{rel}: {inp['id']} must not use type: string"

    # Non-numeric MQTT credential guard across all 3 Pro profiles
    for cred_id in ("mqtt_username", "mqtt_password"):
        cred_re = re.compile(inputs_by_id[cred_id]["validation"]["pattern"])
        assert cred_re.fullmatch("") and cred_re.fullmatch("user123") and cred_re.fullmatch("p@ss001")
        for bad in ("12345", "+42", "-42", "3.14", "1e3", "1E-3", " 99 ", "\t009\t"):
            assert not cred_re.fullmatch(bad), f"{rel} {cred_id} accepted numeric/whitespace {bad!r}"

    # Hostname regex accepts multi-label RFC hostnames and rejects >63-char labels / malformed hosts
    host_re = re.compile(inputs_by_id["mqtt_host"]["validation"]["pattern"])
    for ok_host in ("192.168.1.50", "broker.site.region.floor.building.example.com", f"{'a' * 63}.local"):
        assert host_re.fullmatch(ok_host)
    for bad_host in ("12345", "999.1.1.1", "hub..local", "hub-", f"{'a' * 64}.local"):
        assert not host_re.fullmatch(bad_host)


def test_parking_solutions_ai_camera_contract_and_pro_analyzer_templates():
    for sol_id, pro_rel, c2002_rel, step_id in (
        (
            "parking-entry-exit-counting",
            "devices/recamera_pro_counting.yaml",
            "devices/recamera_2002_counting.yaml",
            "deploy_counting_ai_camera",
        ),
        (
            "parking-space-occupancy-detection",
            "devices/recamera_pro_occupancy.yaml",
            "devices/recamera_2002_occupancy.yaml",
            "deploy_occupancy_ai_camera",
        ),
    ):
        sol = _load_yaml(f"solutions/{sol_id}/solution.yaml")
        assert {"recamera_pro", "recamera_2002"} <= set(sol["intro"]["device_catalog"])
        presets = {p["id"]: p for p in sol["intro"]["presets"]}
        assert list(presets) == ["ip_camera_box", "ai_camera"]
        ai = presets["ai_camera"]
        assert not ai.get("verified")
        cam_group = ai["device_groups"][0]
        assert cam_group["default"] == "recamera_pro"
        assert [o["device_ref"] for o in cam_group["options"]] == ["recamera_pro", "recamera_2002"]
        cam_opts = {o["device_ref"]: o for o in cam_group["options"]}
        assert not cam_opts["recamera_pro"].get("verified")
        assert cam_opts["recamera_2002"].get("verified") == ["hardware"]

        en_g, zh_g, _, validation = _parse_guides(sol_id)
        assert not en_g.errors and not zh_g.errors and validation.valid
        for guide in (en_g, zh_g):
            pr = next(p for p in guide.presets if p.id == "ai_camera")
            assert len(pr.steps) == 2
            st0 = pr.steps[0]
            assert st0.id == step_id and st0.type == "recamera_pro_app" and st0.config_file == pro_rel
            m_by_id = {m.id: m for m in st0.modes}
            assert m_by_id["recamera_pro"].device == "recamera_pro" and m_by_id["recamera_pro"].default is True
            assert m_by_id["recamera_pro"].config_file == pro_rel
            assert m_by_id["recamera_2002"].device == "recamera_2002" and m_by_id["recamera_2002"].default is False
            assert m_by_id["recamera_2002"].config_file == c2002_rel
            assert pr.steps[1].type == "video_stream"

        c2002 = _load_yaml(f"solutions/{sol_id}/{c2002_rel}")
        assert c2002["binary"]["deb_package"]["path"] == VISION_EDGE_020_URL
        assert c2002["binary"]["deb_package"]["checksum"]["sha256"] == VISION_EDGE_020_SHA256
        assert c2002["binary"]["models"][0]["path"] == YOLO11N_COCO_CVI_URL
        assert c2002["binary"]["models"][0]["checksum"]["sha256"] == YOLO11N_COCO_CVI_SHA256
        assert c2002["binary"]["auto_start"] is True
        for inp in c2002["user_inputs"]:
            assert inp["type"] != "string"
        assert "mqtt_password" not in {i["id"] for i in c2002["user_inputs"]}
        for hook in ("before", "after"):
            for act in c2002["actions"][hook]:
                assert "VE_MQTT_PASSWORD" not in (act.get("env") or {})
                assert not re.search(r"\{\{", act.get("run", ""))

    # Render Pro counting analyzers_json with defaults
    pro_cnt = _load_yaml("solutions/parking-entry-exit-counting/devices/recamera_pro_counting.yaml")
    cnt_defaults = {i["id"]: i.get("default", "") for i in pro_cnt["user_inputs"]}
    cnt_an = pro_cnt["recamera_pro_app"]["config"]["analyzers_json"]
    for k in ("line_a_x", "line_a_y", "line_b_x", "line_b_y"):
        cnt_an = cnt_an.replace(f"{{{{{k}}}}}", cnt_defaults[k])
    parsed_cnt = json.loads(cnt_an)
    assert len(parsed_cnt) == 1 and parsed_cnt[0]["name"] == "line_cross"
    assert parsed_cnt[0]["config"]["classes"] == [2, 3, 5, 7]
    assert parsed_cnt[0]["config"]["lines"] == [{"id": "entrance", "a": [0.5, 0.2], "b": [0.5, 0.8]}]

    # Render Pro occupancy analyzers_json with defaults + M1 injection guard
    pro_occ = _load_yaml("solutions/parking-space-occupancy-detection/devices/recamera_pro_occupancy.yaml")
    occ_inputs = {i["id"]: i for i in pro_occ["user_inputs"]}
    occ_defaults = {k: v.get("default", "") for k, v in occ_inputs.items()}
    slots_re = re.compile(occ_inputs["slots_json"]["validation"]["pattern"])
    assert slots_re.fullmatch(occ_defaults["slots_json"])
    for bad_slots in (
        '[{"id":"A","polygon":[[0,0],[0,1],[1,0]]}],"classes":[7]',
        '[{"id":"A","polygon":[]},]',
        '[{"id":"A","polygon":[[0,0],[1,0]]}]',
        '[{"id":"P 01","polygon":[[0,0],[1,0],[0,1]]}]',
        '[{"id":"A","polygon":[[0,0],[1.2,0],[0,1]]}]',
        '[{"id":"A","polygon":[[0,0],[1,0],[0,1]],"extra":1}]',
        "[]",
    ):
        assert not slots_re.fullmatch(bad_slots), f"M1: Pro slots_json regex must reject {bad_slots!r}"
    occ_an = pro_occ["recamera_pro_app"]["config"]["analyzers_json"].replace(
        "{{slots_json}}", occ_defaults["slots_json"]
    )
    parsed_occ = json.loads(occ_an)
    assert len(parsed_occ) == 1 and parsed_occ[0]["name"] == "slot_coverage"
    assert parsed_occ[0]["config"]["classes"] == [2, 3, 5, 7]
    assert parsed_occ[0]["config"]["slots"][0]["id"] == "P-01"


@pytest.mark.parametrize("shell_cmd", SHELLS)
def test_recamera_2002_counting_writer_and_validation(work_root, shell_cmd):
    tmp_path = work_root
    rel = "solutions/parking-entry-exit-counting/devices/recamera_2002_counting.yaml"
    pre_name = "Preflight inputs and device prerequisites for parking counting"
    act_name = "Write vision-edge configuration for parking vehicle counting"
    env = {
        "VE_SITE_ID": "demo-lot",
        "VE_ENTRANCE_ID": "gate-a",
        "VE_CAPACITY": "120",
        "VE_INITIAL_OCCUPANCY": "5",
        "VE_ENTRY_DIRECTION": "backward",
        "VE_LINE_AX": "0.25",
        "VE_LINE_AY": "0.1",
        "VE_LINE_BX": "0.75",
        "VE_LINE_BY": "0.9",
        "VE_CONFIDENCE": "0.4",
        "VE_MQTT_HOST": "192.168.1.50",
        "VE_MQTT_PORT": "1883",
        "VE_MQTT_USERNAME": "cam-gate-a",
        "VE_DEBUG_STREAM": "disabled",
    }

    apps_dir = tmp_path / "apps"
    etc_dir = tmp_path / "etc"
    apps_dir.mkdir(parents=True)
    etc_dir.mkdir(parents=True)
    pw_cand = apps_dir / "vision-edge.mqtt.password.new"
    pw_cand.write_text("secret-gate", encoding="utf-8")
    pw_cand.chmod(0o600)
    sec_file = etc_dir / "vision-edge.secrets"
    sec_file.write_text("VE_RTSP_USER=admin\nVE_MQTT_PASSWORD=stale\n", encoding="utf-8")
    sec_file.chmod(0o600)

    res_pre, _, _, _ = _run_hook(rel, "before", pre_name, env, tmp_path, shell_cmd=shell_cmd)
    assert res_pre.returncode == 0, res_pre.stderr
    res, apps_dir, conf_path, secrets_path = _run_hook(rel, "after", act_name, env, tmp_path, shell_cmd=shell_cmd)
    assert res.returncode == 0, res.stderr

    cfg = json.loads((apps_dir / "vision-edge.config.json").read_text(encoding="utf-8"))
    assert cfg["schema"] == "vb.config/1"
    assert cfg["device_id"] == "gate-a"
    assert cfg["backend"]["model_sha256"] == YOLO11N_COCO_CVI_SHA256
    assert cfg["backend"]["decoder"]["num_classes"] == 80
    assert cfg["tracker"]["enabled"] is True and cfg["tracker"]["anchor"] == "bottom_center"
    assert cfg["mqtt"]["enabled"] is True and cfg["mqtt"]["queue_limit"] >= 16
    assert cfg["mqtt"]["topic_root"] == "demo-lot/parking/gate-a"
    assert cfg["mqtt"]["username"] == "cam-gate-a"
    assert cfg["mqtt"]["password_file"] == str(apps_dir / "vision-edge.mqtt.password")
    assert "password" not in cfg["mqtt"]

    an = cfg["streams"][0]["options"]["analyzers"][0]
    assert an["name"] == "line_cross"
    assert an["config"]["lines"] == [{"id": "entrance", "a": [0.25, 0.1], "b": [0.75, 0.9]}]
    assert an["config"]["classes"] == [2, 3, 5, 7]

    out_cfg = cfg["app"]["options"]["output"]
    assert set(out_cfg.keys()) == VISION_EDGE_COUNT_OUTPUT_KEYS
    assert out_cfg["profile"] == "parking_counting_v1"
    assert out_cfg["site_id"] == "demo-lot" and out_cfg["entrance_id"] == "gate-a"
    assert out_cfg["in_direction"] == "backward" and out_cfg["capacity"] == 120 and out_cfg["initial_occupancy"] == 5
    assert out_cfg["state_file"] == str(apps_dir / "parking-state" / "counting_demo-lot_gate-a.json")
    assert stat.S_IMODE((apps_dir / "parking-state").stat().st_mode) == 0o700
    assert not pw_cand.exists()
    assert (apps_dir / "vision-edge.mqtt.password").read_text(encoding="utf-8") == "secret-gate"
    # B1 + m7: assert exact filtered secrets content (zero stray byte-count lines)
    assert secrets_path.read_text(encoding="utf-8") == "VE_RTSP_USER=admin\n"
    assert "STREAM_MODE=none" in conf_path.read_text(encoding="utf-8")

    # B1 + m1: unrelated-only secrets file stays byte-for-byte identical, and unterminated final kept line preserves absence of trailing LF
    secrets_path.write_bytes(b"VE_RTSP_USER=admin\nVE_RTSP_PASS=keepme\n")
    secrets_path.chmod(0o600)
    res_clean, _, _, _ = _run_hook(rel, "after", act_name, {**env, "VE_MQTT_USERNAME": ""}, tmp_path, shell_cmd=shell_cmd)
    assert res_clean.returncode == 0, res_clean.stderr
    assert secrets_path.read_bytes() == b"VE_RTSP_USER=admin\nVE_RTSP_PASS=keepme\n"

    secrets_path.write_bytes(b"VE_MQTT_PASSWORD=drop\nVE_RTSP_PASS=keep")
    secrets_path.chmod(0o600)
    res_unterm, _, _, _ = _run_hook(rel, "after", act_name, {**env, "VE_MQTT_USERNAME": ""}, tmp_path, shell_cmd=shell_cmd)
    assert res_unterm.returncode == 0, res_unterm.stderr
    assert secrets_path.read_bytes() == b"VE_RTSP_PASS=keep"

    # M3: unambiguous '_' separator prevents ("lot-a", "b") vs ("lot", "a-b") collision
    res_c1, apps_c1, _, _ = _run_hook(
        rel, "after", act_name, {**env, "VE_SITE_ID": "lot-a", "VE_ENTRANCE_ID": "b", "VE_MQTT_USERNAME": ""}, tmp_path / "m3_1", shell_cmd=shell_cmd
    )
    res_c2, apps_c2, _, _ = _run_hook(
        rel, "after", act_name, {**env, "VE_SITE_ID": "lot", "VE_ENTRANCE_ID": "a-b", "VE_MQTT_USERNAME": ""}, tmp_path / "m3_2", shell_cmd=shell_cmd
    )
    assert res_c1.returncode == 0 and res_c2.returncode == 0
    sf1 = Path(json.loads((apps_c1 / "vision-edge.config.json").read_text())["app"]["options"]["output"]["state_file"]).name
    sf2 = Path(json.loads((apps_c2 / "vision-edge.config.json").read_text())["app"]["options"]["output"]["state_file"]).name
    assert sf1 == "counting_lot-a_b.json" and sf2 == "counting_lot_a-b.json" and sf1 != sf2

    # m3 + m6: clean isolated negative fixture with positive control (including distinct 0.0001 endpoints)
    neg_dir = tmp_path / "neg_cnt"
    anon_env = {**env, "VE_MQTT_USERNAME": ""}
    res_ctrl, _, _, _ = _run_hook(rel, "before", pre_name, anon_env, neg_dir, shell_cmd=shell_cmd)
    assert res_ctrl.returncode == 0, res_ctrl.stderr
    res_tiny, _, _, _ = _run_hook(
        rel,
        "before",
        pre_name,
        {**anon_env, "VE_LINE_AX": "0", "VE_LINE_AY": "0", "VE_LINE_BX": "0.0001", "VE_LINE_BY": "0"},
        neg_dir,
        shell_cmd=shell_cmd,
    )
    assert res_tiny.returncode == 0, res_tiny.stderr

    for bad, expected_err in (
        ({"VE_SITE_ID": "DemoLot"}, "Invalid site_id"),
        ({"VE_SITE_ID": "123lot"}, "Invalid site_id"),
        ({"VE_ENTRANCE_ID": "gate_1"}, "Invalid entrance_id"),
        ({"VE_LINE_AX": "0.5", "VE_LINE_AY": "0.5", "VE_LINE_BX": "0.5", "VE_LINE_BY": "0.5"}, "endpoints A and B must not coincide"),
        ({"VE_MQTT_HOST": ""}, "mqtt_host is required"),
        ({"VE_ENTRY_DIRECTION": "sideways"}, "Invalid entry_direction"),
        ({"VE_CAPACITY": "100001"}, "Invalid capacity"),
        ({"VE_INITIAL_OCCUPANCY": "200001"}, "Invalid initial_occupancy"),
    ):
        res_bad, _, _, _ = _run_hook(rel, "before", pre_name, {**anon_env, **bad}, neg_dir, shell_cmd=shell_cmd)
        assert res_bad.returncode != 0, f"Expected preflight rejection for {bad}"
        assert expected_err in res_bad.stderr, f"Expected {expected_err!r} in stderr for {bad}: {res_bad.stderr!r}"


@pytest.mark.parametrize("shell_cmd", SHELLS)
def test_recamera_2002_occupancy_writer_and_validation(work_root, shell_cmd):
    tmp_path = work_root
    rel = "solutions/parking-space-occupancy-detection/devices/recamera_2002_occupancy.yaml"
    pre_name = "Preflight inputs and device prerequisites for parking bay occupancy"
    act_name = "Write vision-edge configuration for parking bay occupancy"
    slots_val = (
        '[{"id":"B1-01","polygon":[[0.1,0.5],[0.4,0.5],[0.4,0.9],[0.1,0.9]]},'
        '{"id":"B1-02","polygon":[[0.5,0.5],[0.8,0.5],[0.8,0.9],[0.5,0.9]]}]'
    )
    env = {
        "VE_SITE_ID": "my-lot",
        "VE_CAMERA_ID": "cam-01",
        "VE_SLOTS_JSON": slots_val,
        "VE_UNKNOWN_AFTER_S": "12.5",
        "VE_CONFIDENCE": "0.30",
        "VE_MQTT_HOST": "192.168.1.50",
        "VE_MQTT_PORT": "1883",
        "VE_MQTT_USERNAME": "",
        "VE_DEBUG_STREAM": "disabled",
    }

    res_pre, _, _, _ = _run_hook(rel, "before", pre_name, env, tmp_path, shell_cmd=shell_cmd)
    assert res_pre.returncode == 0, res_pre.stderr
    res, apps_dir, conf_path, _ = _run_hook(rel, "after", act_name, env, tmp_path, shell_cmd=shell_cmd)
    assert res.returncode == 0, res.stderr

    cfg = json.loads((apps_dir / "vision-edge.config.json").read_text(encoding="utf-8"))
    assert cfg["schema"] == "vb.config/1"
    assert cfg["device_id"] == "cam-01"
    assert cfg["streams"][0]["stream_id"] == "cam-01"
    assert cfg["tracker"] == {"enabled": False}
    assert cfg["mqtt"]["enabled"] is True and cfg["mqtt"]["queue_limit"] >= 16
    assert cfg["mqtt"]["topic_root"] == "my-lot/parking/cam-01"

    an = cfg["streams"][0]["options"]["analyzers"][0]
    assert an["name"] == "slot_coverage"
    assert an["config"]["occupied_ratio"] == 0.30 and an["config"]["free_ratio"] == 0.15
    assert [s["id"] for s in an["config"]["slots"]] == ["B1-01", "B1-02"]

    out_cfg = cfg["app"]["options"]["output"]
    assert set(out_cfg.keys()) == (VISION_EDGE_SLOT_OUTPUT_KEYS - {"heartbeat_s"})
    assert out_cfg["profile"] == "parking_slots_v1"
    assert out_cfg["site_id"] == "my-lot" and out_cfg["camera_id"] == "cam-01"
    assert out_cfg["unknown_after_s"] == 12.5
    assert out_cfg["state_file"] == str(apps_dir / "parking-state" / "slots_my-lot_cam-01.json")
    assert "STREAM_MODE=none" in conf_path.read_text(encoding="utf-8")

    # B1 + m1: verify exact secrets filtering + unterminated final kept line preservation
    sec_path = tmp_path / "etc" / "vision-edge.secrets"
    sec_path.write_bytes(b"VE_RTSP_USER=admin\nVE_MQTT_PASSWORD=legacy\n")
    sec_path.chmod(0o600)
    res_sec, _, _, _ = _run_hook(rel, "after", act_name, env, tmp_path, shell_cmd=shell_cmd)
    assert res_sec.returncode == 0, res_sec.stderr
    assert sec_path.read_bytes() == b"VE_RTSP_USER=admin\n"

    sec_path.write_bytes(b"VE_MQTT_PASSWORD=drop\nVE_RTSP_PASS=keep")
    sec_path.chmod(0o600)
    res_sec2, _, _, _ = _run_hook(rel, "after", act_name, env, tmp_path, shell_cmd=shell_cmd)
    assert res_sec2.returncode == 0, res_sec2.stderr
    assert sec_path.read_bytes() == b"VE_RTSP_PASS=keep"

    # M3: non-colliding slot state filenames
    res_s1, apps_s1, _, _ = _run_hook(
        rel, "after", act_name, {**env, "VE_SITE_ID": "lot-a", "VE_CAMERA_ID": "b"}, tmp_path / "m3_s1", shell_cmd=shell_cmd
    )
    res_s2, apps_s2, _, _ = _run_hook(
        rel, "after", act_name, {**env, "VE_SITE_ID": "lot", "VE_CAMERA_ID": "a-b"}, tmp_path / "m3_s2", shell_cmd=shell_cmd
    )
    assert res_s1.returncode == 0 and res_s2.returncode == 0
    sf1 = Path(json.loads((apps_s1 / "vision-edge.config.json").read_text())["app"]["options"]["output"]["state_file"]).name
    sf2 = Path(json.loads((apps_s2 / "vision-edge.config.json").read_text())["app"]["options"]["output"]["state_file"]).name
    assert sf1 == "slots_lot-a_b.json" and sf2 == "slots_lot_a-b.json" and sf1 != sf2

    # Negative polygon / geometry / injection / parameter validation cases (M1, M2, m1, m2, m3)
    non_convex = '[{"id":"BAD","polygon":[[0.1,0.1],[0.9,0.1],[0.5,0.4],[0.9,0.9],[0.1,0.9]]}]'
    micro_concave = '[{"id":"A","polygon":[[0,0],[0.000001,0.000001],[0.000002,0.000001],[1,1],[0,1]]}]'
    pentagram = '[{"id":"STAR","polygon":[[0.5,0],[0.8,1],[0,0.35],[1,0.35],[0.2,1]]}]'
    bowtie = '[{"id":"BOW","polygon":[[0.1,0.1],[0.9,0.9],[0.9,0.1],[0.1,0.9]]}]'
    backtrack = '[{"id":"BT","polygon":[[0,0],[0.5,0],[0.2,0],[0,1]]}]'
    dup_vertex = '[{"id":"DV","polygon":[[0.1,0.1],[0.5,0.1],[0.5,0.5],[0.1,0.1]]}]'
    degenerate = '[{"id":"BAD","polygon":[[0.1,0.1],[0.5,0.5],[0.9,0.9]]}]'
    dup_ids = (
        '[{"id":"P-01","polygon":[[0.1,0.1],[0.3,0.1],[0.3,0.3],[0.1,0.3]]},'
        '{"id":"P-01","polygon":[[0.4,0.4],[0.6,0.4],[0.6,0.6],[0.4,0.6]]}]'
    )
    out_of_range = '[{"id":"P-01","polygon":[[0.1,0.1],[1.2,0.1],[0.3,0.3],[0.1,0.3]]}]'
    sibling_inject = '[{"id":"A","polygon":[[0,0],[0,1],[1,0]]}],"classes":[7]'
    malformed_balanced = '[{"id":"A","polygon":[]},]'
    neg_occ_dir = tmp_path / "neg_occ"
    res_occ_ctrl, _, _, _ = _run_hook(rel, "before", pre_name, env, neg_occ_dir, shell_cmd=shell_cmd)
    assert res_occ_ctrl.returncode == 0, res_occ_ctrl.stderr
    for bad, expected_err in (
        ({"VE_SLOTS_JSON": non_convex}, "non-convex"),
        ({"VE_SLOTS_JSON": micro_concave}, "non-convex"),
        ({"VE_SLOTS_JSON": pentagram}, "self-intersecting"),
        ({"VE_SLOTS_JSON": bowtie}, "degenerate area"),
        ({"VE_SLOTS_JSON": backtrack}, "backtracking"),
        ({"VE_SLOTS_JSON": dup_vertex}, "duplicate vertex"),
        ({"VE_SLOTS_JSON": degenerate}, "degenerate"),
        ({"VE_SLOTS_JSON": dup_ids}, "duplicate slot id"),
        ({"VE_SLOTS_JSON": out_of_range}, "Invalid slots_json"),
        ({"VE_SLOTS_JSON": sibling_inject}, "Invalid slots_json"),
        ({"VE_SLOTS_JSON": malformed_balanced}, "Invalid slots_json"),
        ({"VE_SLOTS_JSON": "[]"}, "Invalid slots_json"),
        ({"VE_UNKNOWN_AFTER_S": "0.4"}, "Invalid unknown_after_s"),
        ({"VE_UNKNOWN_AFTER_S": "3600.1"}, "Invalid unknown_after_s"),
        ({"VE_MQTT_HOST": ""}, "mqtt_host is required"),
        ({"VE_CAMERA_ID": "Cam01"}, "Invalid camera_id"),
    ):
        res_bad, _, _, _ = _run_hook(rel, "before", pre_name, {**env, **bad}, neg_occ_dir, shell_cmd=shell_cmd)
        assert res_bad.returncode != 0, f"Expected preflight rejection for {bad}"
        assert expected_err in res_bad.stderr, f"Expected {expected_err!r} in stderr for {bad}: {res_bad.stderr!r}"

    # Pure POSIX path without python3 on PATH enforces IDENTICAL strict grammar & exact convexity (M2 + m2 + m3)
    nopy_bin = tmp_path / "nopy_bin"
    nopy_bin.mkdir()
    for tool in ("awk", "chmod", "cmp", "cp", "dirname", "grep", "id", "ls", "mkdir", "mktemp", "mv", "rm", "tail", "tr", "wc"):
        src = shutil.which(tool)
        if src:
            (nopy_bin / tool).symlink_to(src)
    nopy_tmp = tmp_path / "nopy_case"
    res_nopy, nopy_apps, _, _ = _run_hook(
        rel, "after", act_name, env, nopy_tmp, shell_cmd=shell_cmd, replace_path=str(nopy_bin)
    )
    assert res_nopy.returncode == 0, res_nopy.stderr
    assert json.loads((nopy_apps / "vision-edge.config.json").read_text(encoding="utf-8"))["device_id"] == "cam-01"

    # Fresh clean dir with NO existing config.json so postinst python3 preflight is not triggered (m3)
    nopy_neg = tmp_path / "nopy_neg"
    res_nopy_ctrl, _, _, _ = _run_hook(
        rel, "before", pre_name, env, nopy_neg, shell_cmd=shell_cmd, replace_path=str(nopy_bin)
    )
    assert res_nopy_ctrl.returncode == 0, res_nopy_ctrl.stderr
    for bad_nopy, expected_err in (
        (malformed_balanced, "Invalid slots_json"),
        (sibling_inject, "Invalid slots_json"),
        (pentagram, "self-intersecting"),
        (micro_concave, "non-convex"),
        (non_convex, "non-convex"),
    ):
        res_nopy_bad, _, _, _ = _run_hook(
            rel,
            "before",
            pre_name,
            {**env, "VE_SLOTS_JSON": bad_nopy},
            nopy_neg,
            shell_cmd=shell_cmd,
            replace_path=str(nopy_bin),
        )
        assert res_nopy_bad.returncode != 0, f"Python-free path must reject {bad_nopy!r}"
        assert expected_err in res_nopy_bad.stderr, f"Expected {expected_err!r} in stderr: {res_nopy_bad.stderr!r}"


@pytest.mark.parametrize("shell_cmd", SHELLS)
@pytest.mark.parametrize("initial_state", ["existing", "first_install"])
@pytest.mark.parametrize(
    "rel,act_name,old_env,new_env",
    [
        (
            "solutions/parking-entry-exit-counting/devices/recamera_2002_counting.yaml",
            "Write vision-edge configuration for parking vehicle counting",
            {
                "VE_SITE_ID": "demo-lot",
                "VE_ENTRANCE_ID": "gate-a",
                "VE_CAPACITY": "50",
                "VE_INITIAL_OCCUPANCY": "0",
                "VE_ENTRY_DIRECTION": "forward",
                "VE_LINE_AX": "0.5",
                "VE_LINE_AY": "0.2",
                "VE_LINE_BX": "0.5",
                "VE_LINE_BY": "0.8",
                "VE_CONFIDENCE": "0.35",
                "VE_MQTT_HOST": "192.168.1.50",
                "VE_MQTT_PORT": "1883",
                "VE_MQTT_USERNAME": "u1",
                "VE_DEBUG_STREAM": "disabled",
            },
            {
                "VE_SITE_ID": "demo-lot",
                "VE_ENTRANCE_ID": "gate-b",
                "VE_CAPACITY": "100",
                "VE_INITIAL_OCCUPANCY": "2",
                "VE_ENTRY_DIRECTION": "backward",
                "VE_LINE_AX": "0.2",
                "VE_LINE_AY": "0.5",
                "VE_LINE_BX": "0.8",
                "VE_LINE_BY": "0.5",
                "VE_CONFIDENCE": "0.45",
                "VE_MQTT_HOST": "192.168.1.51",
                "VE_MQTT_PORT": "1883",
                "VE_MQTT_USERNAME": "u2",
                "VE_DEBUG_STREAM": "ws_lan",
            },
        ),
        (
            "solutions/parking-space-occupancy-detection/devices/recamera_2002_occupancy.yaml",
            "Write vision-edge configuration for parking bay occupancy",
            {
                "VE_SITE_ID": "my-lot",
                "VE_CAMERA_ID": "cam-01",
                "VE_SLOTS_JSON": '[{"id":"P-01","polygon":[[0.35,0.55],[0.65,0.55],[0.65,0.90],[0.35,0.90]]}]',
                "VE_UNKNOWN_AFTER_S": "10.0",
                "VE_CONFIDENCE": "0.30",
                "VE_MQTT_HOST": "192.168.1.50",
                "VE_MQTT_PORT": "1883",
                "VE_MQTT_USERNAME": "u1",
                "VE_DEBUG_STREAM": "disabled",
            },
            {
                "VE_SITE_ID": "my-lot",
                "VE_CAMERA_ID": "cam-02",
                "VE_SLOTS_JSON": '[{"id":"P-02","polygon":[[0.15,0.45],[0.45,0.45],[0.45,0.85],[0.15,0.85]]}]',
                "VE_UNKNOWN_AFTER_S": "15.0",
                "VE_CONFIDENCE": "0.40",
                "VE_MQTT_HOST": "192.168.1.51",
                "VE_MQTT_PORT": "1883",
                "VE_MQTT_USERNAME": "u2",
                "VE_DEBUG_STREAM": "ws_lan",
            },
        ),
    ],
)
def test_parking_2002_commit_rollback_on_rename_and_candidate_rm_failure(
    work_root, shell_cmd, initial_state, rel, act_name, old_env, new_env
):
    """Both rename failure and candidate removal failure roll back all live files cleanly."""
    tmp_path = work_root
    real_mv = shutil.which("mv")
    real_rm = shutil.which("rm")
    assert real_mv and real_rm

    for mode, expected_marker in (
        ("mv_conf", "injected mv failure"),
        ("rm_cand", "injected rm failure"),
        ("post_rm_sig", "injected post-rm interrupt"),
    ):
        case_dir = tmp_path / mode
        apps_dir = case_dir / "apps"
        etc_dir = case_dir / "etc"
        apps_dir.mkdir(parents=True)
        etc_dir.mkdir(parents=True)
        pw_live = apps_dir / "vision-edge.mqtt.password"
        cfg_file = apps_dir / "vision-edge.config.json"
        conf_path = etc_dir / "vision-edge.conf"
        secrets_path = etc_dir / "vision-edge.secrets"
        orig_cfg = orig_conf = None
        if initial_state == "existing":
            pw_live.write_text("old-pw", encoding="utf-8")
            pw_live.chmod(0o600)
            res_ok, _, _, _ = _run_hook(rel, "after", act_name, old_env, case_dir, shell_cmd=shell_cmd)
            assert res_ok.returncode == 0, res_ok.stderr
            orig_cfg = cfg_file.read_text(encoding="utf-8")
            orig_conf = conf_path.read_text(encoding="utf-8")

        pw_cand = apps_dir / "vision-edge.mqtt.password.new"
        pw_cand.write_text("new-pw", encoding="utf-8")
        pw_cand.chmod(0o600)
        secrets_path.write_text("VE_RTSP_USER=admin\nVE_MQTT_PASSWORD=legacy\n", encoding="utf-8")
        secrets_path.chmod(0o600)
        orig_sec = secrets_path.read_text(encoding="utf-8")

        if mode == "mv_conf":
            prefix = f"""mv() {{
  _src=""; _dst=""
  for _arg in "$@"; do
    case "$_arg" in -*) ;; *) if [ -z "$_src" ]; then _src="$_arg"; else _dst="$_arg"; fi ;; esac
  done
  case "$_src" in *.ve_*_bak.*) "{real_mv}" "$@"; return $? ;; esac
  case "$_dst" in */vision-edge.conf) echo "injected mv failure" >&2; return 1 ;; esac
  "{real_mv}" "$@"
}}
"""
        elif mode == "rm_cand":
            prefix = f"""rm() {{
  for _arg in "$@"; do
    case "$_arg" in */vision-edge.mqtt.password.new) echo "injected rm failure" >&2; return 1 ;; esac
  done
  "{real_rm}" "$@"
}}
"""
        else:
            # m2: candidate rm succeeds, then a termination happens before COMMIT_ACTIVE=0
            prefix = f"""rm() {{
  for _arg in "$@"; do
    case "$_arg" in
      */vision-edge.mqtt.password.new)
        "{real_rm}" "$@"
        echo "injected post-rm interrupt" >&2
        exit 143
        ;;
    esac
  done
  "{real_rm}" "$@"
}}
"""

        res_fail, _, _, _ = _run_hook(rel, "after", act_name, new_env, case_dir, shell_cmd=shell_cmd, script_prefix=prefix)
        assert res_fail.returncode != 0
        assert expected_marker in res_fail.stderr, f"Expected {expected_marker!r} in stderr: {res_fail.stderr!r}"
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


def _fake_root_ls_prefix(meta_by_path: dict[str, tuple[str, str]]) -> str:
    real_ls = shutil.which("ls")
    assert real_ls
    cases = [
        f'      "{p}") printf "%s 2 %s %s 4096 Jan 1 00:00 %s\\n" "{m}" "{o}" "{o}" "$2"; return 0 ;;'
        for p, (m, o) in meta_by_path.items()
    ]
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
            "solutions/parking-entry-exit-counting/devices/recamera_2002_counting.yaml",
            "Preflight inputs and device prerequisites for parking counting",
            "Write vision-edge configuration for parking vehicle counting",
            {
                "VE_SITE_ID": "demo-lot",
                "VE_ENTRANCE_ID": "gate-a",
                "VE_CAPACITY": "50",
                "VE_INITIAL_OCCUPANCY": "0",
                "VE_ENTRY_DIRECTION": "forward",
                "VE_LINE_AX": "0.5",
                "VE_LINE_AY": "0.2",
                "VE_LINE_BX": "0.5",
                "VE_LINE_BY": "0.8",
                "VE_CONFIDENCE": "0.35",
                "VE_MQTT_HOST": "192.168.1.50",
                "VE_MQTT_PORT": "1883",
                "VE_MQTT_USERNAME": "",
                "VE_DEBUG_STREAM": "disabled",
            },
        ),
        (
            "solutions/parking-space-occupancy-detection/devices/recamera_2002_occupancy.yaml",
            "Preflight inputs and device prerequisites for parking bay occupancy",
            "Write vision-edge configuration for parking bay occupancy",
            {
                "VE_SITE_ID": "my-lot",
                "VE_CAMERA_ID": "cam-01",
                "VE_SLOTS_JSON": '[{"id":"P-01","polygon":[[0.35,0.55],[0.65,0.55],[0.65,0.90],[0.35,0.90]]}]',
                "VE_UNKNOWN_AFTER_S": "10.0",
                "VE_CONFIDENCE": "0.30",
                "VE_MQTT_HOST": "192.168.1.50",
                "VE_MQTT_PORT": "1883",
                "VE_MQTT_USERNAME": "",
                "VE_DEBUG_STREAM": "disabled",
            },
        ),
    ],
)
def test_parking_2002_userdata_owner_allowance_and_strict_boundaries(work_root, shell_cmd, rel, pre_name, act_name, base):
    """Allow recamera owner ONLY on exact /userdata ancestor (0755, non-symlink); enforce root everywhere else."""
    tmp_path = work_root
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
        run_kwargs: dict = {"env": env, "capture_output": True, "text": True}
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            unpriv = 65534
            os.chmod(tmp_path, 0o755)
            os.chown(tmp_path, unpriv, unpriv)
            for root_dir, dirs, files in os.walk(tmp_path):
                os.chown(root_dir, unpriv, unpriv)
                for fn in dirs + files:
                    p = os.path.join(root_dir, fn)
                    if not os.path.islink(p):
                        os.chown(p, unpriv, unpriv)
            run_kwargs["user"] = unpriv
        return subprocess.run(shell_cmd + [prefix + body], **run_kwargs)

    stock_meta = {
        str(fake_ud): ("drwxr-xr-x", "recamera"),
        str(fake_local): ("drwx------", "root"),
        str(fake_apps): ("drwx------", "root"),
    }
    for hook, name in (("before", pre_name), ("after", act_name)):
        res = _run_mapped(hook, name, fake_apps, stock_meta, remap_exact=True)
        assert res.returncode == 0, f"{hook} failed on stock layout: {res.stderr}"

    # Unmodified script rejects non-exact */userdata owned by recamera
    for hook, name in (("before", pre_name), ("after", act_name)):
        res = _run_mapped(hook, name, fake_apps, stock_meta, remap_exact=False)
        assert res.returncode != 0 and "Untrusted owner (recamera)" in res.stderr

    # Group/world-writable /userdata -> REJECT
    for bad_mode in ("drwxrwxr-x", "drwxr-xrwx"):
        bad_meta = {**stock_meta, str(fake_ud): (bad_mode, "recamera")}
        for hook, name in (("before", pre_name), ("after", act_name)):
            res = _run_mapped(hook, name, fake_apps, bad_meta, remap_exact=True)
            assert res.returncode != 0 and "Untrusted writable permissions" in res.stderr

    # Untrusted owner on /userdata -> REJECT
    nobody_meta = {**stock_meta, str(fake_ud): ("drwxr-xr-x", "nobody")}
    for hook, name in (("before", pre_name), ("after", act_name)):
        res = _run_mapped(hook, name, fake_apps, nobody_meta, remap_exact=True)
        assert res.returncode != 0 and "Untrusted owner (nobody)" in res.stderr

    # /userdata/local owned by recamera -> REJECT
    local_recam = {**stock_meta, str(fake_local): ("drwxr-xr-x", "recamera")}
    for hook, name in (("before", pre_name), ("after", act_name)):
        res = _run_mapped(hook, name, fake_apps, local_recam, remap_exact=True)
        assert res.returncode != 0 and f"Untrusted owner (recamera) for {fake_local}" in res.stderr

    # Leaf VE_APPS_DIR=/userdata owned by recamera -> REJECT
    for hook, name in (("before", pre_name), ("after", act_name)):
        res = _run_mapped(hook, name, fake_ud, stock_meta, remap_exact=True)
        assert res.returncode != 0 and f"Untrusted owner (recamera) for {fake_ud}" in res.stderr

    # Symlink /userdata -> REJECT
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
