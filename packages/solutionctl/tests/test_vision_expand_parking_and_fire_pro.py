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
    res = subprocess.run(cmd, env=env, capture_output=True, text=True)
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
        assert all(not o.get("verified") for o in cam_group["options"])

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

    # Render Pro occupancy analyzers_json with defaults
    pro_occ = _load_yaml("solutions/parking-space-occupancy-detection/devices/recamera_pro_occupancy.yaml")
    occ_defaults = {i["id"]: i.get("default", "") for i in pro_occ["user_inputs"]}
    occ_an = pro_occ["recamera_pro_app"]["config"]["analyzers_json"].replace(
        "{{slots_json}}", occ_defaults["slots_json"]
    )
    parsed_occ = json.loads(occ_an)
    assert len(parsed_occ) == 1 and parsed_occ[0]["name"] == "slot_coverage"
    assert parsed_occ[0]["config"]["classes"] == [2, 3, 5, 7]
    assert parsed_occ[0]["config"]["slots"][0]["id"] == "P-01"


@pytest.mark.parametrize("shell_cmd", SHELLS)
def test_recamera_2002_counting_writer_and_validation(tmp_path, shell_cmd):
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
    assert set(out_cfg.keys()) <= VISION_EDGE_COUNT_OUTPUT_KEYS
    assert out_cfg["profile"] == "parking_counting_v1"
    assert out_cfg["site_id"] == "demo-lot" and out_cfg["entrance_id"] == "gate-a"
    assert out_cfg["in_direction"] == "backward" and out_cfg["capacity"] == 120 and out_cfg["initial_occupancy"] == 5
    assert out_cfg["state_file"] == str(apps_dir / "parking-state" / "counting-demo-lot-gate-a.json")
    assert stat.S_IMODE((apps_dir / "parking-state").stat().st_mode) == 0o700
    assert not pw_cand.exists()
    assert (apps_dir / "vision-edge.mqtt.password").read_text(encoding="utf-8") == "secret-gate"
    assert "VE_MQTT_PASSWORD=" not in secrets_path.read_text(encoding="utf-8")
    assert "VE_RTSP_USER=admin" in secrets_path.read_text(encoding="utf-8")
    assert "STREAM_MODE=none" in conf_path.read_text(encoding="utf-8")

    # Negative validation cases
    for bad in (
        {"VE_SITE_ID": "DemoLot"},
        {"VE_SITE_ID": "123lot"},
        {"VE_ENTRANCE_ID": "gate_1"},
        {"VE_LINE_AX": "0.5", "VE_LINE_AY": "0.5", "VE_LINE_BX": "0.5", "VE_LINE_BY": "0.5"},
        {"VE_MQTT_HOST": ""},
        {"VE_ENTRY_DIRECTION": "sideways"},
        {"VE_CAPACITY": "100001"},
        {"VE_INITIAL_OCCUPANCY": "200001"},
    ):
        res_bad, _, _, _ = _run_hook(rel, "before", pre_name, {**env, **bad}, tmp_path, shell_cmd=shell_cmd)
        assert res_bad.returncode != 0, f"Expected preflight rejection for {bad}"


@pytest.mark.parametrize("shell_cmd", SHELLS)
def test_recamera_2002_occupancy_writer_and_validation(tmp_path, shell_cmd):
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
    assert set(out_cfg.keys()) <= VISION_EDGE_SLOT_OUTPUT_KEYS
    assert out_cfg["profile"] == "parking_slots_v1"
    assert out_cfg["site_id"] == "my-lot" and out_cfg["camera_id"] == "cam-01"
    assert out_cfg["unknown_after_s"] == 12.5
    assert out_cfg["state_file"] == str(apps_dir / "parking-state" / "slots-my-lot-cam-01.json")
    assert "STREAM_MODE=none" in conf_path.read_text(encoding="utf-8")

    # Negative polygon / geometry / parameter validation cases
    non_convex = '[{"id":"BAD","polygon":[[0.1,0.1],[0.9,0.1],[0.5,0.4],[0.9,0.9],[0.1,0.9]]}]'
    degenerate = '[{"id":"BAD","polygon":[[0.1,0.1],[0.5,0.5],[0.9,0.9]]}]'
    dup_ids = (
        '[{"id":"P-01","polygon":[[0.1,0.1],[0.3,0.1],[0.3,0.3],[0.1,0.3]]},'
        '{"id":"P-01","polygon":[[0.4,0.4],[0.6,0.4],[0.6,0.6],[0.4,0.6]]}]'
    )
    out_of_range = '[{"id":"P-01","polygon":[[0.1,0.1],[1.2,0.1],[0.3,0.3],[0.1,0.3]]}]'
    for bad in (
        {"VE_SLOTS_JSON": non_convex},
        {"VE_SLOTS_JSON": degenerate},
        {"VE_SLOTS_JSON": dup_ids},
        {"VE_SLOTS_JSON": out_of_range},
        {"VE_SLOTS_JSON": "[]"},
        {"VE_UNKNOWN_AFTER_S": "0.4"},
        {"VE_UNKNOWN_AFTER_S": "3600.1"},
        {"VE_MQTT_HOST": ""},
        {"VE_CAMERA_ID": "Cam01"},
    ):
        res_bad, _, _, _ = _run_hook(rel, "before", pre_name, {**env, **bad}, tmp_path, shell_cmd=shell_cmd)
        assert res_bad.returncode != 0, f"Expected preflight rejection for {bad}"

    # Pure POSIX fallback when python3 is absent from PATH
    nopy_bin = tmp_path / "nopy_bin"
    nopy_bin.mkdir()
    for tool in ("awk", "chmod", "cmp", "cp", "dirname", "grep", "id", "ls", "mkdir", "mktemp", "mv", "rm", "tr", "wc"):
        src = shutil.which(tool)
        if src:
            (nopy_bin / tool).symlink_to(src)
    nopy_tmp = tmp_path / "nopy_case"
    res_nopy, nopy_apps, _, _ = _run_hook(
        rel, "after", act_name, env, nopy_tmp, shell_cmd=shell_cmd, replace_path=str(nopy_bin)
    )
    assert res_nopy.returncode == 0, res_nopy.stderr
    assert json.loads((nopy_apps / "vision-edge.config.json").read_text(encoding="utf-8"))["device_id"] == "cam-01"

    res_nopy_bad, _, _, _ = _run_hook(
        rel,
        "before",
        pre_name,
        {**env, "VE_SLOTS_JSON": '[{"id":"P-01","polygon":[[0.1,0.1],[0.2,0.2]'},
        nopy_tmp,
        shell_cmd=shell_cmd,
        replace_path=str(nopy_bin),
    )
    assert res_nopy_bad.returncode != 0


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
    tmp_path, shell_cmd, initial_state, rel, act_name, old_env, new_env
):
    """Both rename failure and candidate removal failure roll back all live files cleanly."""
    real_mv = shutil.which("mv")
    real_rm = shutil.which("rm")
    assert real_mv and real_rm

    for mode in ("mv_conf", "rm_cand"):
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
        else:
            prefix = f"""rm() {{
  for _arg in "$@"; do
    case "$_arg" in */vision-edge.mqtt.password.new) echo "injected rm failure" >&2; return 1 ;; esac
  done
  "{real_rm}" "$@"
}}
"""

        res_fail, _, _, _ = _run_hook(rel, "after", act_name, new_env, case_dir, shell_cmd=shell_cmd, script_prefix=prefix)
        assert res_fail.returncode != 0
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
