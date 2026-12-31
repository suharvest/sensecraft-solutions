"""Offline rendering tests for RK3588 ANPR 3-core configuration.

Verifies that solutions/edge-anpr-plate-recognition/assets/rk3588/config/plate.json
configures all three RK3588 NPU cores (core_masks=[1, 2, 4], max_contexts=3,
contexts_per_worker=3) and that both local and remote_overrides after_upload
config-writer scripts in devices/rk3588_plate.yaml preserve these settings across
all plate_region variants (cn, global, global_s) without altering expected model
or OCR fields.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
ANPR_DIR = REPO_ROOT / "solutions" / "edge-anpr-plate-recognition"
RK3588_PRESET = ANPR_DIR / "assets" / "rk3588" / "config" / "plate.json"
RK3576_PRESET = ANPR_DIR / "assets" / "rk3576" / "config" / "plate.json"
RK3588_DEVICE_YAML = ANPR_DIR / "devices" / "rk3588_plate.yaml"

ACTION_NAME = "Write the plate recognition config"


def _load_writer_actions() -> dict[str, dict]:
    doc = yaml.safe_load(RK3588_DEVICE_YAML.read_text(encoding="utf-8"))
    local_actions = doc["actions"]["after_upload"]
    remote_actions = doc["remote_overrides"]["actions"]["after_upload"]
    local = next(a for a in local_actions if a.get("name") == ACTION_NAME)
    remote = next(a for a in remote_actions if a.get("name") == ACTION_NAME)
    return {"local": local, "remote": remote}


def _extract_python_heredoc(run_script: str) -> str:
    match = re.search(
        r"python3 - [^\n]*<<'(\w+)'\n(.*?)(?:\n\1\n|\n?\Z)",
        run_script,
        re.S,
    )
    assert match, "expected python3 heredoc in config writer action"
    return match.group(2)


def _render_variant(tmp_path: Path, scope: str, region: str) -> dict:
    actions = _load_writer_actions()
    action = actions[scope]
    body = _extract_python_heredoc(action["run"])
    assert "{{" not in body, "unexpected unrendered placeholder in Python body"

    cfg_path = tmp_path / f"plate_{scope}_{region}.json"
    shutil.copyfile(RK3588_PRESET, cfg_path)

    env = {
        **os.environ,
        "PYTHONIOENCODING": "utf-8",
        "PYTHONUTF8": "1",
        "PLATE_REGION": region,
        "SITE_ID": "test-lot",
        "CAMERA_ID": "lane-1",
        "RTSP_URL": "rtsp://192.0.2.10:554/stream1",
        "MQTT_HOST": "192.0.2.20",
        "MQTT_PORT": "1883",
        "MQTT_USERNAME": "edge",
        "MQTT_PASSWORD": "secret",
        "HTTP_PORT": "8080",
    }
    for key in (
        "PLATE_REGION",
        "SITE_ID",
        "CAMERA_ID",
        "RTSP_URL",
        "MQTT_HOST",
        "MQTT_PORT",
        "MQTT_USERNAME",
        "MQTT_PASSWORD",
        "HTTP_PORT",
    ):
        assert key in action.get("env", {}), f"{key} missing from {scope} action env"

    proc = subprocess.run(
        [sys.executable, "-", str(cfg_path)],
        input=body,
        text=True,
        encoding="utf-8",
        capture_output=True,
        env=env,
        check=True,
    )
    assert f"({region})" in proc.stdout
    return json.loads(cfg_path.read_text(encoding="utf-8"))


def test_rk3588_preset_enables_three_npu_cores_and_keeps_rk3576_two_cores() -> None:
    rk3588 = json.loads(RK3588_PRESET.read_text(encoding="utf-8"))
    assert rk3588["backend"]["core_masks"] == [1, 2, 4]
    assert rk3588["backend"]["max_contexts"] == 3
    assert rk3588["runtime"]["contexts_per_worker"] == 3
    assert rk3588["runtime"]["workers"] == 1
    assert rk3588["runtime"]["max_streams_per_worker"] == 0
    # Default preset stage2 remains unchanged.
    assert rk3588["app"]["options"]["plate"]["stage2"]["model_path"] == (
        "/models/plate_rec_cn_96x32.rk3588.int8.rknn"
    )

    rk3576 = json.loads(RK3576_PRESET.read_text(encoding="utf-8"))
    assert rk3576["backend"]["core_masks"] == [1, 2]
    assert rk3576["backend"]["max_contexts"] == 2
    assert rk3576["runtime"]["contexts_per_worker"] == 2


def test_local_and_remote_writer_python_scripts_match() -> None:
    actions = _load_writer_actions()
    assert _extract_python_heredoc(actions["local"]["run"]) == _extract_python_heredoc(
        actions["remote"]["run"]
    )


@pytest.mark.parametrize("scope", ["local", "remote"])
@pytest.mark.parametrize(
    "region,expected_region,expected_det,expected_det_sha,expected_ocr,expected_hw,is_global",
    [
        (
            "cn",
            "cn",
            "/models/plate_det_yolox_tiny_640_w8a8.rk3588.rknn",
            "32a4544aebb92dae6a1f76cad68cd74f18ce62d5705ee72fe261915a1534f6cb",
            "/models/plate_rec_cn_96x32.rk3588.int8.rknn",
            [32, 96],
            False,
        ),
        (
            "global",
            "global",
            "/models/plate_det_yolox_tiny_global_640.rk3588.int8.rknn",
            "86c78eed31d8462f5fcf09ee5d6d51a190be1e9685f539e3e8d3d85bfc23758f",
            "/models/cct_xs_v2_global.rk3588.fp16.rknn",
            [64, 128],
            True,
        ),
        (
            "global_s",
            "global",
            "/models/plate_det_yolox_tiny_global_640.rk3588.int8.rknn",
            "86c78eed31d8462f5fcf09ee5d6d51a190be1e9685f539e3e8d3d85bfc23758f",
            "/models/cct_s_v2_global.rk3588.fp16.rknn",
            [64, 128],
            True,
        ),
    ],
)
def test_rk3588_after_upload_preserves_three_core_config_for_all_variants(
    tmp_path: Path,
    scope: str,
    region: str,
    expected_region: str,
    expected_det: str,
    expected_det_sha: str,
    expected_ocr: str,
    expected_hw: list[int],
    is_global: bool,
) -> None:
    cfg = _render_variant(tmp_path, scope, region)

    # Core scaling settings survive after_upload rendering untouched.
    assert cfg["backend"]["core_masks"] == [1, 2, 4]
    assert cfg["backend"]["max_contexts"] == 3
    assert cfg["runtime"]["contexts_per_worker"] == 3
    assert cfg["runtime"]["workers"] == 1
    assert cfg["runtime"]["max_streams_per_worker"] == 0

    # Variant-specific detector and OCR stage2 fields remain exact.
    assert cfg["backend"]["model_path"] == expected_det
    assert cfg["backend"]["model_sha256"] == expected_det_sha
    plate = cfg["app"]["options"]["plate"]
    assert plate["region"] == expected_region
    stage2 = plate["stage2"]
    assert stage2["model_path"] == expected_ocr
    assert stage2["input_hw"] == expected_hw
    if is_global:
        assert stage2["decoder"] == "slot_argmax"
        assert stage2["ctc_layout"] == "tc"
        assert stage2["pad_char"] == "_"
        assert stage2["prob_output"] is True
        assert stage2["expand"] == 0.04
    else:
        assert "decoder" not in stage2
        assert stage2["expand"] == 0.08

    # Site/stream/broker/http rendering works as expected.
    assert cfg["device_id"] == "test-lot-lane-1"
    assert cfg["app"]["options"]["site_id"] == "test-lot"
    assert cfg["app"]["options"]["http"]["port"] == 8080
    assert cfg["mqtt"]["host"] == "192.0.2.20"
    assert cfg["mqtt"]["topic_root"] == "test-lot/parking/test-lot-lane-1"
    assert cfg["streams"][0]["stream_id"] == "lane-1"
    assert cfg["streams"][0]["url"] == "rtsp://192.0.2.10:554/stream1"
