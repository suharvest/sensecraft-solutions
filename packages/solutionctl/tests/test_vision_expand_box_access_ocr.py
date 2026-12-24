"""Contract and behavioral regression tests for Track A box expansions:
- unmanned_store_access (recomputer_rk3576 / recomputer_rk3588 in b_ai_host)
- recamera_ocr_reader (ip_camera_box preset for RK3576 / RK3588 / J30 / J40)
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import zipfile
from pathlib import Path

import pytest
import yaml

from solutionctl.commands import export as export_cmd
from solutionctl.commands import validate

REPO_ROOT = Path(__file__).resolve().parents[3]
SPEC_DIR = REPO_ROOT / "spec"

EXPECTED_USA_MODEL_TAG = "insightface:scrfd500m+mbf512@onnx-fp32"
EXPECTED_USA_RKNN_IMAGE = (
    "sensecraft-missionpack.seeed.cn/solution/usa-face-rec-rknn:0.1.0"
    "@sha256:a5cb04ff9be872b15d4a9856bbb6dc6f9a11f0296ed4416a228d1f105b452c5d"
)
EXPECTED_OCR_RKNN_IMAGE = (
    "sensecraft-missionpack.seeed.cn/solution/edge-ocr-rknn:0.2.0"
    "@sha256:e5cea1570a8a6581725b7155607091e9203b4ab0f980957f4b4b3c9e56cf7cbf"
)
EXPECTED_OCR_TRT_IMAGE = (
    "sensecraft-missionpack.seeed.cn/solution/edge-ocr-trt:0.2.0"
    "@sha256:719faa62728f601f5710047ade6781be34c981828eb21a3108820f31cf17849f"
)
EXPECTED_USA_CDN_BASE = "https://sensecraft-statics.seeed.cc/solution-app/unmanned_store_access/models"
EXPECTED_OCR_CDN_BASE = "https://sensecraft-statics.seeed.cc/solution-app/recamera_ocr_reader/models/v2"

EXPECTED_USA_RKNN_SHAS = {
    "rk3576": {
        "scrfd_500m.rk3576.fp16.rknn": "8dd24188980e0f3eddd14bb5ba1d6878b5a158ca199ed07d6a2a75d57264bf57",
        "arcface_mbf512.rk3576.fp16.rknn": "7b5ec08064559e039023a0f5446288534f3fa422ca0cd0732486612692f3efd5",
        "liveness_minifasnet.rk3576.fp16.rknn": "a57f2da93ac48dfe4ebcbde5218f7d6fa4575f97fe56607ca32b58fd85271bf7",
    },
    "rk3588": {
        "scrfd_500m.rk3588.fp16.rknn": "2ee54dd9d691c97b085f5a8d75e32ebc9a7140e7766270da6909db0058cab5ba",
        "arcface_mbf512.rk3588.fp16.rknn": "e7e5b5118f75b99c2be3112c69080bc7cf0b77dc89d229db072ec6f1b9834313",
        "liveness_minifasnet.rk3588.fp16.rknn": "639b3c48cdd35f4914b6fa8997273ca908fdc875daf2ded61ee03870de027f40",
    },
}

EXPECTED_OCR_RKNN_SHAS = {
    "rk3576": {
        "ppocrv4_det_640.rk3576.fp16.rknn": "cf0001ddda493c21625e9d7958c84656288a0cc8f2841bbeeff00b7d54a4c8d9",
        "ppocrv4_rec_ch_320.rk3576.fp16.rknn": "daf632019d88d3d3c71092ae668a025843581a4944ce72484b9ebd76845a5fe2",
        "ppocrv4_rec_en_320.rk3576.fp16.rknn": "b82abba0c6ae5581b72a890154da7d496288d84b7b49df441b3c6ad299e0b779",
    },
    "rk3588": {
        "ppocrv4_det_640.rk3588.fp16.rknn": "a59153424cf0633ebfb87461ee4fdc2324822bddb369e6d67ed50a4b937623ac",
        "ppocrv4_rec_ch_320.rk3588.fp16.rknn": "6358a6107b5e20e26300bed6328a6ac911aebc36df1ded0e82179684cbc18221",
        "ppocrv4_rec_en_320.rk3588.fp16.rknn": "1cedf6b15b4ce9ac56b51701a951ba51e1da6ad906ecd4f7b2c4ce96c0180b53",
    },
}

EXPECTED_OCR_ONNX_SHAS = {
    "ppocrv5_server_det_960.onnx": "851a2bd24fa36c9f7c3efa6eb5869c17c4cae16b33974c4f043eb4c0a3434cca",
    "ppocrv5_server_rec_640.onnx": "42e626ed91046f37057c913cc44669d12641f787ae800a347bcd7c08770e3fa6",
}


def _iter_actions(dev_data: dict):
    for scope_name, container in (
        ("local", dev_data.get("actions") or {}),
        ("remote", (dev_data.get("remote_overrides") or {}).get("actions") or {}),
    ):
        for phase, items in container.items():
            for action in items or []:
                yield scope_name, phase, action


def _find_action(rel_path: str, action_name: str, *, remote: bool = False) -> dict:
    data = yaml.safe_load((REPO_ROOT / rel_path).read_text(encoding="utf-8"))
    actions_map = data["remote_overrides"]["actions"] if remote else data["actions"]
    for phase_items in actions_map.values():
        for act in phase_items or []:
            if act.get("name") == action_name:
                return act
    raise AssertionError(f"Action {action_name!r} not found in {rel_path} (remote={remote})")


def _make_stub_bin(stub_dir: Path, scripts: dict[str, str]) -> str:
    stub_dir.mkdir(parents=True, exist_ok=True)
    for name, body in scripts.items():
        p = stub_dir / name
        p.write_text("#!/bin/sh\n" + body + "\n", encoding="utf-8")
        p.chmod(0o755)
    return f"{stub_dir}:{os.environ['PATH']}"


def _strict_docker_stub(expected_images: list[str], *, allow_probe: bool = True) -> str:
    img_cases = " | ".join(f'"{img}"' for img in expected_images)
    probe_branch = (
        'if [ "$1" = "run" ] && [ "$2" = "--rm" ] && [ "$3" = "--entrypoint" ] && [ "$4" = "python3" ]; then\n'
        '  echo "RKNNLite probe OK: RKNNLite"\n'
        "  exit 0\n"
        "fi\n"
        if allow_probe
        else ""
    )
    return (
        'if [ "$1" = "image" ] && [ "$2" = "inspect" ]; then\n'
        f'  case "$3" in {img_cases}) exit 0 ;; *) echo "unexpected image inspect: $3" >&2; exit 1 ;; esac\n'
        "fi\n"
        + probe_branch
        + 'echo "unexpected docker invocation: $*" >&2\nexit 1'
    )


def _make_fake_rknnlite(base: Path) -> Path:
    site = base / "fake_rknnlite_site"
    (site / "rknnlite").mkdir(parents=True, exist_ok=True)
    (site / "rknnlite/__init__.py").write_text("# stub\n", encoding="utf-8")
    return site


def test_track_a_solutions_contract_and_no_fabricated_artifacts():
    """Verify schema validity, hardware verification honesty, no fabricated OSS/registry refs, and executable SHA-256 pinning."""
    url_re = re.compile(r"https?://[^\s'\"`<>\\)]+")

    # 1. unmanned_store_access
    usa_dir = REPO_ROOT / "solutions/unmanned_store_access"
    assert validate.run(str(usa_dir), spec_dir=str(SPEC_DIR)) == 0
    usa_meta = yaml.safe_load((usa_dir / "solution.yaml").read_text(encoding="utf-8"))
    usa_presets = {p["id"]: p for p in usa_meta["intro"]["presets"]}
    b_ai_host = usa_presets["b_ai_host"]
    assert "hardware" not in (b_ai_host.get("verified") or [])
    compute_opts = {
        o["device_ref"]: o
        for g in b_ai_host["device_groups"]
        if g["id"] == "compute"
        for o in g["options"]
    }
    for ref in ("recomputer_rk3576", "recomputer_rk3588"):
        assert ref in compute_opts
        assert compute_opts[ref].get("verified") == ["hardware"]
    for ref in ("recomputer_j30", "recomputer_j40"):
        assert ref in compute_opts
        assert "hardware" not in (compute_opts[ref].get("verified") or [])

    usa_rk_compose = yaml.safe_load((usa_dir / "assets/edge-rk/docker-compose.yml").read_text(encoding="utf-8"))
    face_img = usa_rk_compose["services"]["face-rec-api"]["image"]
    assert EXPECTED_USA_RKNN_IMAGE in face_img
    assert "localhost/" not in face_img
    assert usa_rk_compose["services"]["face-rec-api"]["environment"]["MODEL_TAG"] == EXPECTED_USA_MODEL_TAG
    assert usa_rk_compose["services"]["face-rec-api"]["environment"]["LIVENESS_ENABLED"] == "true"
    hc_cmd = " ".join(usa_rk_compose["services"]["face-rec-api"]["healthcheck"]["test"])
    assert "healthy" in hc_cmd and "rknn" in hc_cmd and "loaded" in hc_cmd and EXPECTED_USA_MODEL_TAG in hc_cmd

    cloud_text = (usa_dir / "devices/cloud_facedb.yaml").read_text(encoding="utf-8")
    assert f"MODEL_TAG='{EXPECTED_USA_MODEL_TAG}'" in cloud_text

    for soc in ("rk3576", "rk3588"):
        dev_path = usa_dir / f"devices/p2_{soc}.yaml"
        dev_data = yaml.safe_load(dev_path.read_text(encoding="utf-8"))
        assert dev_data["device_class"] == soc
        assert not dev_data.get("files")
        # M1: pulse_ms must not carry a default; M2: rtsp_url/facedb_url must not carry fabricated defaults; m1: username regex rejects '.' and '..'
        rem_inputs = {i["id"]: i for i in dev_data["remote_overrides"]["user_inputs"]}
        assert "default" not in rem_inputs["pulse_ms"]
        assert rem_inputs["pulse_ms"]["required"] is True
        assert "default" not in rem_inputs["rtsp_url"] and "default_template" not in rem_inputs["rtsp_url"]
        assert "default" not in rem_inputs["facedb_url"] and "default_template" not in rem_inputs["facedb_url"]
        assert rem_inputs["face_rec_api_image"]["default"] == EXPECTED_USA_RKNN_IMAGE
        user_pat = re.compile(rem_inputs["username"]["validation"]["pattern"])
        assert not user_pat.fullmatch(".") and not user_pat.fullmatch("..") and not user_pat.fullmatch("-bad")
        assert user_pat.fullmatch("recomputer") and user_pat.fullmatch("seeed_user.1")
        # Verify SHAs and published CDN base inside executable action run scripts (not comments)
        verify_act = _find_action(f"solutions/unmanned_store_access/devices/p2_{soc}.yaml", f"Verify {soc.upper()} RKNN face models", remote=True)
        assert EXPECTED_USA_CDN_BASE in verify_act["run"]
        for fname, sha in EXPECTED_USA_RKNN_SHAS[soc].items():
            assert f"{fname} {sha}" in verify_act["run"]
        for scope, phase, act in _iter_actions(dev_data):
            body = act.get("run") or ""
            assert "{{username}}" not in body, (soc, scope, phase, act.get("name"))
            for found_url in url_re.findall(body):
                assert found_url.startswith("http://127.0.0.1:") or found_url in (
                    EXPECTED_USA_CDN_BASE,
                    "http://*",
                    "https://*",
                    "http://*|https://*",
                    "http://*|https://*|HTTP://*|HTTPS://*",
                ), (soc, scope, phase, found_url)
            if act.get("name", "").startswith("Confirm "):
                assert not act.get("ignore_error")

    # 2. recamera_ocr_reader
    ocr_dir = REPO_ROOT / "solutions/recamera_ocr_reader"
    assert validate.run(str(ocr_dir), spec_dir=str(SPEC_DIR)) == 0
    ocr_meta = yaml.safe_load((ocr_dir / "solution.yaml").read_text(encoding="utf-8"))
    ocr_presets = {p["id"]: p for p in ocr_meta["intro"]["presets"]}
    box_preset = ocr_presets["ip_camera_box"]
    assert "hardware" not in (box_preset.get("verified") or [])
    ocr_compute = {
        o["device_ref"]: o
        for g in box_preset["device_groups"]
        if g["id"] == "compute"
        for o in g["options"]
    }
    assert "recomputer_rk3588" in ocr_compute
    assert ocr_compute["recomputer_rk3588"].get("verified") == ["hardware"]
    for ref in ("recomputer_j40", "recomputer_j30", "recomputer_rk3576"):
        assert ref in ocr_compute
        assert "hardware" not in (ocr_compute[ref].get("verified") or [])
    ai_cam = ocr_presets["ai_camera"]
    assert not ai_cam.get("verified")
    for g in ai_cam["device_groups"]:
        for o in g["options"]:
            assert not o.get("verified")
    # Verify AI Camera Step 2 verification uses HTTPS for reCamera Pro and HTTP for reCamera 2002
    ocr_pro_verify = yaml.safe_load((ocr_dir / "devices/verify_ocr_camera_pro.yaml").read_text(encoding="utf-8"))
    ocr_cam_verify = yaml.safe_load((ocr_dir / "devices/verify_ocr_camera.yaml").read_text(encoding="utf-8"))
    assert ocr_pro_verify["web_dashboard"]["url"] == "https://{{host}}/"
    assert ocr_cam_verify["web_dashboard"]["url"] == "http://{{host}}/"
    for gname in ("guide.md", "guide_zh.md"):
        gtxt = (ocr_dir / gname).read_text(encoding="utf-8")
        assert "config=devices/verify_ocr_camera_pro.yaml default=true" in gtxt
        assert "config=devices/verify_ocr_camera.yaml" in gtxt

    # Verify HTTP port 8080 endpoint metadata points strictly to JSON /healthz
    http_ifaces = [
        i for i in ocr_meta["intro"].get("output_interfaces") or []
        if i.get("type") == "http" and i.get("port") == 8080
    ]
    assert len(http_ifaces) == 1
    assert http_ifaces[0]["endpoint"] == "/healthz"
    assert http_ifaces[0]["schema_type"] == "json"

    for sub, expected_img, expected_backend in (
        ("rk", EXPECTED_OCR_RKNN_IMAGE, "rknn"),
        ("jetson", EXPECTED_OCR_TRT_IMAGE, "tensorrt"),
    ):
        cmp_data = yaml.safe_load((ocr_dir / f"assets/{sub}/docker-compose.yml").read_text(encoding="utf-8"))
        assert expected_img in cmp_data["services"]["ocr"]["image"]
        assert "localhost/" not in cmp_data["services"]["ocr"]["image"]
        assert cmp_data["services"]["mosquitto"]["ports"] == ["127.0.0.1:1883:1883"]
        ocr_hc = " ".join(cmp_data["services"]["ocr"]["healthcheck"]["test"])
        assert expected_backend in ocr_hc and "'ok'" in ocr_hc

    for soc in ("rk3576", "rk3588"):
        dev_path = ocr_dir / f"devices/{soc}_ocr.yaml"
        dev_data = yaml.safe_load(dev_path.read_text(encoding="utf-8"))
        assert dev_data["device_class"] == soc
        assert not dev_data.get("files")
        loc_inputs = {i["id"]: i for i in dev_data["user_inputs"]}
        rem_inputs = {i["id"]: i for i in dev_data["remote_overrides"]["user_inputs"]}
        assert "default" not in loc_inputs["rtsp_url"] and "default_template" not in loc_inputs["rtsp_url"]
        assert "default" not in rem_inputs["rtsp_url"] and "default_template" not in rem_inputs["rtsp_url"]
        assert loc_inputs["ocr_image"]["default"] == EXPECTED_OCR_RKNN_IMAGE
        assert rem_inputs["ocr_image"]["default"] == EXPECTED_OCR_RKNN_IMAGE
        user_pat = re.compile(rem_inputs["username"]["validation"]["pattern"])
        assert not user_pat.fullmatch(".") and not user_pat.fullmatch("..") and not user_pat.fullmatch("-bad")
        assert user_pat.fullmatch("recomputer")
        for remote_flag in (False, True):
            verify_act = _find_action(f"solutions/recamera_ocr_reader/devices/{soc}_ocr.yaml", f"Verify {soc.upper()} PP-OCRv4 RKNN models", remote=remote_flag)
            assert EXPECTED_OCR_CDN_BASE in verify_act["run"]
            for fname, sha in EXPECTED_OCR_RKNN_SHAS[soc].items():
                assert f"{fname} {sha}" in verify_act["run"]
        ocr_rk_health = 0
        for scope, phase, act in _iter_actions(dev_data):
            body = act.get("run") or ""
            assert "{{username}}" not in body, (soc, scope, phase, act.get("name"))
            for found_url in url_re.findall(body):
                assert found_url.startswith("http://127.0.0.1:") or found_url in (
                    EXPECTED_OCR_CDN_BASE,
                    "http://*",
                    "https://*",
                    "http://*|https://*",
                    "http://*|https://*|HTTP://*|HTTPS://*",
                ), (soc, scope, phase, found_url)
            if act.get("name", "").startswith(("Verify OCR", "Check ports")):
                assert not act.get("ignore_error")
            if "127.0.0.1:8080/healthz" in body:
                ocr_rk_health += 1
                m_seq = re.search(r"\$\(seq 1 (\d+)\)", body)
                m_max = re.search(r"--connect-timeout (\d+) --max-time (\d+)", body)
                m_sleep = re.search(r"\bsleep (\d+)\b", body)
                assert m_seq and m_max and m_sleep, (soc, scope)
                assert int(m_seq.group(1)) * (int(m_max.group(2)) + int(m_sleep.group(1))) < act.get("timeout", 0)
        assert ocr_rk_health == 2, (soc, ocr_rk_health)

    jetson_dev_path = ocr_dir / "devices/jetson_ocr.yaml"
    jetson_data = yaml.safe_load(jetson_dev_path.read_text(encoding="utf-8"))
    assert jetson_data["device_class"] == "jetson"
    j_loc_inputs = {i["id"]: i for i in jetson_data["user_inputs"]}
    j_rem_inputs = {i["id"]: i for i in jetson_data["remote_overrides"]["user_inputs"]}
    assert "default" not in j_loc_inputs["rtsp_url"] and "default_template" not in j_loc_inputs["rtsp_url"]
    assert "default" not in j_rem_inputs["rtsp_url"] and "default_template" not in j_rem_inputs["rtsp_url"]
    assert j_loc_inputs["ocr_image"]["default"] == EXPECTED_OCR_TRT_IMAGE
    assert j_rem_inputs["ocr_image"]["default"] == EXPECTED_OCR_TRT_IMAGE
    j_user_pat = re.compile(j_rem_inputs["username"]["validation"]["pattern"])
    assert not j_user_pat.fullmatch(".") and not j_user_pat.fullmatch("..") and not j_user_pat.fullmatch("-bad")
    assert j_user_pat.fullmatch("recomputer")
    for remote_flag in (False, True):
        verify_act = _find_action("solutions/recamera_ocr_reader/devices/jetson_ocr.yaml", "Verify PP-OCRv5 ONNX models and build TensorRT FP16 engines", remote=remote_flag)
        assert EXPECTED_OCR_CDN_BASE in verify_act["run"]
        for fname, sha in EXPECTED_OCR_ONNX_SHAS.items():
            assert fname in verify_act["run"] and sha in verify_act["run"]
    ocr_j_health = 0
    for scope, phase, act in _iter_actions(jetson_data):
        body = act.get("run") or ""
        assert "{{username}}" not in body, ("jetson", scope, phase, act.get("name"))
        if "127.0.0.1:8080/healthz" in body:
            ocr_j_health += 1
            m_seq = re.search(r"\$\(seq 1 (\d+)\)", body)
            m_max = re.search(r"--connect-timeout (\d+) --max-time (\d+)", body)
            m_sleep = re.search(r"\bsleep (\d+)\b", body)
            assert m_seq and m_max and m_sleep, ("jetson", scope)
            assert int(m_seq.group(1)) * (int(m_max.group(2)) + int(m_sleep.group(1))) < act.get("timeout", 0)
        for found_url in url_re.findall(body):
            assert found_url.startswith("http://127.0.0.1:") or found_url in (
                EXPECTED_OCR_CDN_BASE,
                "http://*",
                "https://*",
                "http://*|https://*",
            )
    assert ocr_j_health == 2, ocr_j_health


@pytest.mark.parametrize("soc", ["rk3576", "rk3588"])
def test_usa_rk_config_writer_interlocks_validation_and_hygiene(tmp_path: Path, soc: str):
    """Verify MODEL_TAG lock, GPIO interlocks (M1), ambient env rejection (M2), secure 0600 writes (M4), input validation (M6), and username guard (M7)."""
    workdir = tmp_path / "work"
    shutil.copytree(REPO_ROOT / "solutions/unmanned_store_access/assets/edge-rk", workdir)
    # Controlled fake sysfs & libgpiod hardware probe directories (m2, m3)
    fake_sysfs = tmp_path / "fake_sysfs_gpio"
    (fake_sysfs / "gpiochip450").mkdir(parents=True)
    (fake_sysfs / "gpiochip450/base").write_text("450\n", encoding="utf-8")
    (fake_sysfs / "gpiochip450/ngpio").write_text("32\n", encoding="utf-8")
    fake_dev = tmp_path / "fake_dev"
    fake_dev.mkdir()
    (fake_dev / "gpiochip0").write_text("", encoding="utf-8")
    fake_bus_gpio = tmp_path / "fake_bus_gpio"
    (fake_bus_gpio / "gpiochip0").mkdir(parents=True)
    (fake_bus_gpio / "gpiochip0/ngpio").write_text("32\n", encoding="utf-8")

    stub_bin = _make_stub_bin(
        tmp_path / "bin",
        {
            "docker": _strict_docker_stub(
                [
                    EXPECTED_USA_RKNN_IMAGE,
                    "sensecraft-missionpack.seeed.cn/solution/unmanned-store-access-node:0.1.1",
                ]
            )
        },
    )
    fake_site = _make_fake_rknnlite(tmp_path)
    act = _find_action(f"solutions/unmanned_store_access/devices/p2_{soc}.yaml", "Write the door configuration and stage RKNN runtime", remote=True)
    script = (
        act["run"]
        .replace(f"/home/$INPUT_USERNAME/unmanned-store-access-{soc}/p2_{soc}", str(workdir))
        .replace('gpio_sysfs_dir = "/sys/class/gpio"', f'gpio_sysfs_dir = "{fake_sysfs}"')
        .replace('chardev = f"/dev/{gpiochip}"', f'chardev = f"{fake_dev}/{{gpiochip}}"')
        .replace('ngpio_path = f"/sys/bus/gpio/devices/{gpiochip}/ngpio"', f'ngpio_path = f"{fake_bus_gpio}/{{gpiochip}}/ngpio"')
    )

    base_env = {
        **os.environ,
        "PATH": stub_bin,
        "PYTHONPATH": str(fake_site),
        "INPUT_USERNAME": "recomputer",
        "INPUT_DEVICE_ID": "door-rk-01",
        "INPUT_DOOR_ID": "front",
        "INPUT_RTSP_URL": 'rtsp://user:p$ss"w&rd@192.168.1.64:554/stream',
        "INPUT_FACEDB_URL": "http://192.168.1.50:8080",
        "INPUT_FACEDB_SIGNING_KEY": "deadbeef" * 8,
        "INPUT_FACEDB_POLL_S": "30",
        "INPUT_THRESHOLD": "0.40",
        "INPUT_MQTT_HOST": "192.168.1.50",
        "INPUT_MQTT_PORT": "1883",
        "INPUT_MQTT_TLS": "false",
        "INPUT_GPIO_BACKEND": "sysfs",
        "INPUT_GPIOCHIP": "gpiochip0",
        "INPUT_GPIO_LINE": "",
        "INPUT_DO_GPIO": "463",
        "INPUT_ACTIVE_HIGH": "true",
        "INPUT_PULSE_MS": "1500",
        "INPUT_RELAY_CONTACT": "NO",
        "INPUT_FAIL_MODE": "fail_secure",
        "INPUT_FACE_REC_IMAGE": EXPECTED_USA_RKNN_IMAGE,
        "INPUT_ACCESS_NODE_IMAGE": "sensecraft-missionpack.seeed.cn/solution/unmanned-store-access-node:0.1.1",
    }

    res = subprocess.run(["/bin/sh", "-c", script], env=base_env, capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    cfg_file = workdir / "config/access-node.json"
    env_file = workdir / ".env"
    cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
    assert cfg["facedb"]["model_tag"] == EXPECTED_USA_MODEL_TAG
    assert cfg["recognition"]["require_liveness_loaded"] is True
    assert cfg["policy"]["require_liveness"] is True
    assert cfg["camera"]["rtsp_url"] == base_env["INPUT_RTSP_URL"]
    assert cfg["facedb"]["signature_key"] == base_env["INPUT_FACEDB_SIGNING_KEY"]
    # M4: strict 0600 permissions and no leftover temp files
    assert stat.S_IMODE(cfg_file.stat().st_mode) == 0o600
    assert stat.S_IMODE(env_file.stat().st_mode) == 0o600
    assert not list(workdir.rglob(".tmp.*"))
    assert not list(workdir.rglob("*.tmp"))

    env_txt = env_file.read_text(encoding="utf-8")
    assert f"SCRFD_MODEL=scrfd_500m.{soc}.fp16.rknn" in env_txt
    assert f"ARCFACE_MODEL=arcface_mbf512.{soc}.fp16.rknn" in env_txt
    assert f"LIVENESS_MODEL=liveness_minifasnet.{soc}.fp16.rknn" in env_txt

    # Valid NC + fail_safe pairing succeeds
    ok_nc = subprocess.run(
        ["/bin/sh", "-c", script],
        env={**base_env, "INPUT_RELAY_CONTACT": "NC", "INPUT_FAIL_MODE": "fail_safe"},
        capture_output=True,
        text=True,
    )
    assert ok_nc.returncode == 0, ok_nc.stderr

    # Positive libgpiod case with controlled device probe (m3)
    ok_libgpiod = subprocess.run(
        ["/bin/sh", "-c", script],
        env={**base_env, "INPUT_GPIO_BACKEND": "libgpiod", "INPUT_GPIOCHIP": "gpiochip0", "INPUT_GPIO_LINE": "12", "INPUT_DO_GPIO": ""},
        capture_output=True,
        text=True,
    )
    assert ok_libgpiod.returncode == 0, ok_libgpiod.stderr
    cfg_gpiod = json.loads(cfg_file.read_text(encoding="utf-8"))
    assert cfg_gpiod["actuator"]["backend"] == "libgpiod"
    assert cfg_gpiod["actuator"]["gpiochip"] == "gpiochip0"
    assert cfg_gpiod["actuator"]["line"] == 12

    # Negative security & safety cases (M1, M2, M6, M7, m2, m3)
    bad_cases = [
        ("M1_non_canonical_bool", {"INPUT_ACTIVE_HIGH": "yes"}, "active_high"),
        ("M1_non_canonical_tls_bool", {"INPUT_MQTT_TLS": "1"}, "mqtt_tls"),
        ("M1_empty_pulse_ms", {"INPUT_PULSE_MS": ""}, "pulse_ms"),
        ("M1_negative_sysfs_gpio", {"INPUT_DO_GPIO": "-1"}, "non-negative integer"),
        ("M1_m3_negative_libgpiod_line", {"INPUT_GPIO_BACKEND": "libgpiod", "INPUT_GPIO_LINE": "-2", "INPUT_DO_GPIO": ""}, "gpio_line must be a non-negative integer"),
        ("m2_libgpiod_line_out_of_range", {"INPUT_GPIO_BACKEND": "libgpiod", "INPUT_GPIO_LINE": "99", "INPUT_DO_GPIO": ""}, "out of range"),
        ("m2_sysfs_gpio_out_of_range", {"INPUT_DO_GPIO": "999"}, "not within any available sysfs gpiochip range"),
        ("M1_unsafe_no_fail_safe", {"INPUT_RELAY_CONTACT": "NO", "INPUT_FAIL_MODE": "fail_safe"}, "Unsafe relay_contact/fail_mode"),
        ("M1_unsafe_nc_fail_secure", {"INPUT_RELAY_CONTACT": "NC", "INPUT_FAIL_MODE": "fail_secure"}, "Unsafe relay_contact/fail_mode"),
        ("M2_ambient_image_var", {"FACE_REC_RKNN_IMAGE": "evil/image:latest"}, "FACE_REC_RKNN_IMAGE"),
        ("M2_ambient_model_var", {"SCRFD_MODEL": "wrong.rknn"}, "SCRFD_MODEL"),
        ("M2_ambient_compose_env_files", {"COMPOSE_ENV_FILES": "/tmp/evil.env"}, "COMPOSE_ENV_FILES"),
        ("M6_uppercase_http_whitespace_key", {"INPUT_FACEDB_URL": "HTTP://192.168.1.50:8080", "INPUT_FACEDB_SIGNING_KEY": "   "}, "facedb_signing_key"),
        ("M6_uppercase_http_empty_key", {"INPUT_FACEDB_URL": "HTTP://192.168.1.50:8080", "INPUT_FACEDB_SIGNING_KEY": ""}, "plaintext facedb_url without signing key"),
        ("m1_zero_rtsp_port", {"INPUT_RTSP_URL": "rtsp://camera:0/stream"}, "invalid port"),
        ("m1_zero_facedb_port", {"INPUT_FACEDB_URL": "https://192.168.1.50:0"}, "invalid port"),
        ("M6_bad_mqtt_port", {"INPUT_MQTT_PORT": "70000"}, "mqtt_port"),
        ("M6_zero_poll_interval", {"INPUT_FACEDB_POLL_S": "0"}, "facedb_poll_s"),
        ("M6_short_pulse", {"INPUT_PULSE_MS": "100"}, "pulse_ms"),
        ("M6_nan_threshold", {"INPUT_THRESHOLD": "nan"}, "threshold"),
        ("M6_inf_threshold", {"INPUT_THRESHOLD": "inf"}, "threshold"),
        ("M7_bad_username_injection", {"INPUT_USERNAME": "recomputer;id"}, "Invalid username"),
        ("M7_bad_username_dotdot", {"INPUT_USERNAME": ".."}, "Invalid username"),
        ("m1_bad_username_dot_prefix", {"INPUT_USERNAME": ".hidden"}, "Invalid username"),
    ]
    for label, overrides, expected_err in bad_cases:
        res_bad = subprocess.run(["/bin/sh", "-c", script], env={**base_env, **overrides}, capture_output=True, text=True)
        assert res_bad.returncode != 0, f"Expected failure for {label}"
        assert expected_err.lower() in res_bad.stderr.lower(), f"{label}: expected {expected_err!r} in stderr {res_bad.stderr!r}"

    # M1 fail-closed GPIO metadata checks: missing, malformed, and zero/empty board metadata MUST fail
    # 1. libgpiod missing ngpio
    (fake_bus_gpio / "gpiochip0/ngpio").unlink()
    r_missing_ngpio = subprocess.run(
        ["/bin/sh", "-c", script],
        env={**base_env, "INPUT_GPIO_BACKEND": "libgpiod", "INPUT_GPIOCHIP": "gpiochip0", "INPUT_GPIO_LINE": "12", "INPUT_DO_GPIO": ""},
        capture_output=True,
        text=True,
    )
    assert r_missing_ngpio.returncode != 0 and "cannot determine valid line count" in r_missing_ngpio.stderr.lower()

    # 2. libgpiod malformed ngpio
    (fake_bus_gpio / "gpiochip0/ngpio").write_text("not-an-int\n", encoding="utf-8")
    r_bad_ngpio = subprocess.run(
        ["/bin/sh", "-c", script],
        env={**base_env, "INPUT_GPIO_BACKEND": "libgpiod", "INPUT_GPIOCHIP": "gpiochip0", "INPUT_GPIO_LINE": "12", "INPUT_DO_GPIO": ""},
        capture_output=True,
        text=True,
    )
    assert r_bad_ngpio.returncode != 0 and "cannot determine valid line count" in r_bad_ngpio.stderr.lower()

    # 3. sysfs empty / unreadable gpiochip ranges MUST fail closed
    shutil.rmtree(fake_sysfs / "gpiochip450")
    r_no_sysfs = subprocess.run(["/bin/sh", "-c", script], env=base_env, capture_output=True, text=True)
    assert r_no_sysfs.returncode != 0 and "cannot determine valid sysfs gpio ranges" in r_no_sysfs.stderr.lower()

    # 4. sysfs malformed ngpio MUST fail closed
    (fake_sysfs / "gpiochip450").mkdir()
    (fake_sysfs / "gpiochip450/base").write_text("450\n", encoding="utf-8")
    (fake_sysfs / "gpiochip450/ngpio").write_text("bad\n", encoding="utf-8")
    r_bad_sysfs = subprocess.run(["/bin/sh", "-c", script], env=base_env, capture_output=True, text=True)
    assert r_bad_sysfs.returncode != 0 and "cannot determine valid sysfs gpio ranges" in r_bad_sysfs.stderr.lower()


@pytest.mark.parametrize("soc", ["rk3576", "rk3588"])
def test_usa_rk_health_gate_rejects_degraded_or_unready_stack(tmp_path: Path, soc: str):
    """Verify M5: post-deploy gate checks status/backend/liveness/model_tag, running containers, and access-node /readyz."""
    act = _find_action(f"solutions/unmanned_store_access/devices/p2_{soc}.yaml", "Confirm liveness loaded and model_tag aligned", remote=True)

    def _run_gate(name: str, payload: dict, *, access_running: bool = True, readyz_ok: bool = True) -> subprocess.CompletedProcess:
        docker_script = (
            'if [ "$1" = "inspect" ] && [ "$2" = "-f" ] && [ "$3" = "{{.State.Status}}" ]; then\n'
            '  if [ "$4" = "usa-face-rec-api" ]; then echo "running"; exit 0; fi\n'
            f'  if [ "$4" = "usa-access-node" ]; then echo "{"running" if access_running else "exited"}"; exit 0; fi\n'
            "fi\n"
            'if [ "$1" = "exec" ] && [ "$2" = "usa-access-node" ] && [ "$3" = "access-node" ] && [ "$4" = "healthcheck" ] && [ "$5" = "--url" ] && [ "$6" = "http://127.0.0.1:8099/readyz" ]; then\n'
            f'  exit {0 if readyz_ok else 1}\n'
            "fi\n"
            'echo "unexpected docker call: $*" >&2\nexit 1'
        )
        stub_bin = _make_stub_bin(
            tmp_path / f"bin_{name}",
            {
                "curl": f"printf '%s' '{json.dumps(payload)}'",
                "docker": docker_script,
                "sleep": "exit 0",
            },
        )
        return subprocess.run(["/bin/sh", "-c", act["run"]], env={**os.environ, "PATH": stub_bin}, capture_output=True, text=True)

    good = {"status": "healthy", "backend": "rknn", "liveness": "loaded", "model_tag": EXPECTED_USA_MODEL_TAG}
    assert _run_gate("ok", good).returncode == 0
    assert _run_gate("unhealthy", {**good, "status": "unhealthy"}).returncode != 0
    assert _run_gate("cpu_fallback", {**good, "backend": "cpu"}).returncode != 0
    assert _run_gate("liveness_off", {**good, "liveness": "disabled"}).returncode != 0
    assert _run_gate("wrong_tag", {**good, "model_tag": "rv1126b:scrfd500m+mbf512@fp16"}).returncode != 0
    assert _run_gate("access_stopped", good, access_running=False).returncode != 0
    assert _run_gate("readyz_fail", good, readyz_ok=False).returncode != 0


@pytest.mark.parametrize("soc", ["rk3576", "rk3588"])
def test_ocr_rk_config_writer_language_enhance_and_external_mqtt_topic(tmp_path: Path, soc: str):
    """Execute RK OCR config writer for Chinese/English, ambient env rejection (M2), 0600 writes (M4), and external MQTT topic refresh (m4)."""
    workdir = tmp_path / "work"
    shutil.copytree(REPO_ROOT / "solutions/recamera_ocr_reader/assets/rk", workdir)
    stub_bin = _make_stub_bin(
        tmp_path / "bin",
        {"docker": _strict_docker_stub([EXPECTED_OCR_RKNN_IMAGE])},
    )
    fake_site = _make_fake_rknnlite(tmp_path)
    act = _find_action(f"solutions/recamera_ocr_reader/devices/{soc}_ocr.yaml", f"Configure and stage {soc.upper()} OCR runtime", remote=False)

    base_env = {
        **os.environ,
        "PATH": stub_bin,
        "PYTHONPATH": str(fake_site),
        "INPUT_DEVICE_NAME": f"{soc}-ocr",
        "INPUT_STREAM_ID": "line1-cam1",
        "INPUT_RTSP_URL": "rtsp://admin:pass@192.168.1.64:554/stream1",
        "INPUT_FPS": "4",
        "INPUT_LANGUAGE": "chinese",
        "INPUT_ENHANCE": "clahe",
        "INPUT_OCR_IMAGE": EXPECTED_OCR_RKNN_IMAGE,
    }

    for lang, exp_rec, exp_dict in (
        ("chinese", f"/models/ppocrv4_rec_ch_320.{soc}.fp16.rknn", "/app/dicts/ppocr_keys_v1.txt"),
        ("english", f"/models/ppocrv4_rec_en_320.{soc}.fp16.rknn", "/app/dicts/en_dict.txt"),
    ):
        res = subprocess.run(["/bin/sh", "-c", act["run"]], cwd=workdir, env={**base_env, "INPUT_LANGUAGE": lang}, capture_output=True, text=True)
        assert res.returncode == 0, res.stderr
        cfg_file = workdir / "config/config.json"
        env_file = workdir / ".env"
        cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
        assert cfg["model"]["accelerator"] == "rknn"
        assert cfg["model"]["det_path"] == f"/models/ppocrv4_det_640.{soc}.fp16.rknn"
        assert cfg["model"]["rec_path"] == exp_rec
        assert cfg["model"]["dict_path"] == exp_dict
        assert cfg["model"]["det_input_size"] == [640, 640]
        assert cfg["model"]["rec_input_size"] == [320, 48]
        assert cfg["model"]["enhance"] == "clahe"
        assert cfg["mqtt"]["topic"] == f"{soc}-ocr/ocr/line1-cam1/results"
        assert stat.S_IMODE(cfg_file.stat().st_mode) == 0o600
        assert stat.S_IMODE(env_file.stat().st_mode) == 0o600
        assert f"COMPOSE_PROJECT_NAME=recamera_ocr_reader_{soc}" in env_file.read_text(encoding="utf-8")

    # m4: External MQTT broker updates auto-derived topic on device_name/stream_id rename, preserves custom topic
    cfg_file = workdir / "config/config.json"
    cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
    cfg["mqtt"]["host"] = "192.168.1.99"
    cfg["mqtt"]["port"] = 8883
    cfg_file.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

    res_rename = subprocess.run(
        ["/bin/sh", "-c", act["run"]],
        cwd=workdir,
        env={**base_env, "INPUT_DEVICE_NAME": f"{soc}-line2", "INPUT_STREAM_ID": "cam2"},
        capture_output=True,
        text=True,
    )
    assert res_rename.returncode == 0, res_rename.stderr
    cfg2 = json.loads(cfg_file.read_text(encoding="utf-8"))
    assert cfg2["mqtt"]["host"] == "192.168.1.99"
    assert cfg2["mqtt"]["port"] == 8883
    assert cfg2["mqtt"]["topic"] == f"{soc}-line2/ocr/cam2/results"

    cfg2["mqtt"]["topic"] = "custom/factory/topic"
    cfg_file.write_text(json.dumps(cfg2, indent=2), encoding="utf-8")
    res_custom = subprocess.run(
        ["/bin/sh", "-c", act["run"]],
        cwd=workdir,
        env={**base_env, "INPUT_DEVICE_NAME": f"{soc}-line3", "INPUT_STREAM_ID": "cam3"},
        capture_output=True,
        text=True,
    )
    assert res_custom.returncode == 0, res_custom.stderr
    cfg3 = json.loads(cfg_file.read_text(encoding="utf-8"))
    assert cfg3["mqtt"]["topic"] == "custom/factory/topic"

    # M2: ambient Compose vars rejected; m1: malformed RTSP ports/whitespace rejected
    for bad_rtsp in ("rtsp://camera:bad/live", "rtsp://camera:65536/live", "rtsp://camera:0/live", "rtsp://camera:554/live stream"):
        bad_url = subprocess.run(["/bin/sh", "-c", act["run"]], cwd=workdir, env={**base_env, "INPUT_RTSP_URL": bad_rtsp}, capture_output=True, text=True)
        assert bad_url.returncode != 0, bad_rtsp
    for var in ("OCR_RKNN_IMAGE", "RKNNSITE_DIR", "CONFIG_REV", "COMPOSE_PROJECT_NAME", "COMPOSE_ENV_FILES"):
        bad = subprocess.run(["/bin/sh", "-c", act["run"]], cwd=workdir, env={**base_env, var: "override"}, capture_output=True, text=True)
        assert bad.returncode != 0, var

    # M7: remote username guard
    rem_act = _find_action(f"solutions/recamera_ocr_reader/devices/{soc}_ocr.yaml", f"Configure and stage {soc.upper()} OCR runtime", remote=True)
    bad_user = subprocess.run(
        ["/bin/sh", "-c", rem_act["run"]],
        env={**base_env, "INPUT_USERNAME": "bad;user"},
        capture_output=True,
        text=True,
    )
    assert bad_user.returncode != 0


def test_ocr_jetson_config_writer_and_validation(tmp_path: Path):
    """Execute Jetson OCR config writer and confirm TensorRT paths, M2 ambient env rejection, M4 0600 perms, and M7 username guard."""
    workdir = tmp_path / "work"
    shutil.copytree(REPO_ROOT / "solutions/recamera_ocr_reader/assets/jetson", workdir)
    stub_bin = _make_stub_bin(
        tmp_path / "bin",
        {"docker": _strict_docker_stub([EXPECTED_OCR_TRT_IMAGE], allow_probe=False)},
    )
    act = _find_action("solutions/recamera_ocr_reader/devices/jetson_ocr.yaml", "Configure Jetson OCR runtime", remote=False)
    env = {
        **os.environ,
        "PATH": stub_bin,
        "INPUT_DEVICE_NAME": "j40-ocr",
        "INPUT_STREAM_ID": "cam1",
        "INPUT_RTSP_URL": "rtsp://admin:pass@192.168.1.64:554/stream1",
        "INPUT_FPS": "5",
        "INPUT_ENHANCE": "adaptive",
        "INPUT_OCR_IMAGE": EXPECTED_OCR_TRT_IMAGE,
    }
    res = subprocess.run(["/bin/sh", "-c", act["run"]], cwd=workdir, env=env, capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    cfg_file = workdir / "config/config.json"
    env_file = workdir / ".env"
    cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
    assert cfg["model"]["accelerator"] == "tensorrt"
    assert cfg["model"]["language"] == "multilingual"
    assert cfg["model"]["det_path"] == "/models/ppocrv5_server_det_960.engine"
    assert cfg["model"]["rec_path"] == "/models/ppocrv5_server_rec_640.engine"
    assert cfg["model"]["dict_path"] == "/app/dicts/ppocrv5_dict.txt"
    assert cfg["model"]["det_input_size"] == [960, 960]
    assert cfg["model"]["rec_input_size"] == [640, 48]
    assert cfg["model"]["enhance"] == "adaptive"
    assert stat.S_IMODE(cfg_file.stat().st_mode) == 0o600
    assert stat.S_IMODE(env_file.stat().st_mode) == 0o600
    assert "COMPOSE_PROJECT_NAME=recamera_ocr_reader_jetson" in env_file.read_text(encoding="utf-8")

    for bad_rtsp in ("http://not-rtsp.local/feed", "rtsp://camera:bad/live", "rtsp://camera:65536/live", "rtsp://camera:0/live", "rtsp://camera:554/a b"):
        assert subprocess.run(["/bin/sh", "-c", act["run"]], cwd=workdir, env={**env, "INPUT_RTSP_URL": bad_rtsp}, capture_output=True, text=True).returncode != 0

    for var in ("OCR_TRT_IMAGE", "TRT_PYTHON_DIR", "CUDA_TARGET_LIB", "CONFIG_REV", "COMPOSE_PROJECT_NAME"):
        assert subprocess.run(["/bin/sh", "-c", act["run"]], cwd=workdir, env={**env, var: "override"}, capture_output=True, text=True).returncode != 0

    rem_act = _find_action("solutions/recamera_ocr_reader/devices/jetson_ocr.yaml", "Configure Jetson OCR runtime", remote=True)
    assert subprocess.run(["/bin/sh", "-c", rem_act["run"]], env={**env, "INPUT_USERNAME": "../root"}, capture_output=True, text=True).returncode != 0


def test_ocr_jetson_engine_cache_provenance_and_rebuild(tmp_path: Path):
    """Verify M2/M3/m3/m4: Jetson engine cache verifies host binding origin, metadata, digest, and independent TRT deserialization."""
    workdir = tmp_path / "work"
    shutil.copytree(REPO_ROOT / "solutions/recamera_ocr_reader/assets/jetson", workdir)
    models_dir = workdir / "models"
    models_dir.mkdir(exist_ok=True)

    det_bytes = b"fake-det-onnx-v1"
    rec_bytes = b"fake-rec-en-onnx-v1"
    det_sha = hashlib.sha256(det_bytes).hexdigest()
    rec_sha = hashlib.sha256(rec_bytes).hexdigest()
    (models_dir / "ppocrv5_server_det_960.onnx").write_bytes(det_bytes)
    (models_dir / "ppocrv5_server_rec_640.onnx").write_bytes(rec_bytes)

    tegra_file = tmp_path / "nv_tegra_release"
    tegra_file.write_text("# R36 (release), REVISION: 4.3\n", encoding="utf-8")

    # Genuine mounted host JetPack tensorrt package
    host_trt_site = tmp_path / "host_dist_packages"
    host_trt_pkg = host_trt_site / "tensorrt"
    host_trt_pkg.mkdir(parents=True)
    (host_trt_pkg / "__init__.py").write_text(
        "__version__ = '10.3.0'\n"
        "class Logger:\n"
        "    ERROR = 1\n"
        "    def __init__(self, level): pass\n"
        "class Runtime:\n"
        "    def __init__(self, logger): pass\n"
        "    def deserialize_cuda_engine(self, blob):\n"
        "        return object() if blob.startswith(b'VALID_TRT_10_3:') else None\n",
        encoding="utf-8",
    )

    # Conflicting rogue tensorrt package on PYTHONPATH (M2 regression fixture)
    rogue_trt_site = tmp_path / "rogue_site"
    (rogue_trt_site / "tensorrt").mkdir(parents=True)
    (rogue_trt_site / "tensorrt/__init__.py").write_text(
        "__version__ = '99.9.9'\n"
        "class Logger:\n"
        "    ERROR = 1\n"
        "    def __init__(self, level): pass\n"
        "class Runtime:\n"
        "    def __init__(self, logger): pass\n"
        "    def deserialize_cuda_engine(self, blob):\n"
        "        return object()\n",
        encoding="utf-8",
    )

    build_log = tmp_path / "trtexec.log"
    fake_trtexec = tmp_path / "trtexec"
    fake_trtexec.write_text(
        "#!/bin/sh\n"
        f'echo "$*" >> "{build_log}"\n'
        'for arg in "$@"; do\n'
        '  case "$arg" in\n'
        '    --saveEngine=*) out="${arg#--saveEngine=}" ;;\n'
        '    --onnx=*) src="${arg#--onnx=}" ;;\n'
        "  esac\n"
        "done\n"
        'if [ "${FAKE_TRTEXEC_EMIT_BAD:-0}" = "1" ]; then\n'
        '  printf "BAD_ENGINE_BYTES" > "$out"\n'
        "else\n"
        '  printf "VALID_TRT_10_3:%s" "$(basename "$src")" > "$out"\n'
        "fi\n",
        encoding="utf-8",
    )
    fake_trtexec.chmod(0o755)

    act = _find_action("solutions/recamera_ocr_reader/devices/jetson_ocr.yaml", "Verify PP-OCRv5 ONNX models and build TensorRT FP16 engines", remote=False)
    script = (
        act["run"]
        .replace(EXPECTED_OCR_ONNX_SHAS["ppocrv5_server_det_960.onnx"], det_sha)
        .replace(EXPECTED_OCR_ONNX_SHAS["ppocrv5_server_rec_640.onnx"], rec_sha)
        .replace("/etc/nv_tegra_release", str(tegra_file))
        .replace("/usr/src/tensorrt/bin/trtexec", str(fake_trtexec))
        .replace("/usr/lib/python3.10/dist-packages/tensorrt", str(host_trt_pkg))
    )
    # Include rogue_trt_site in PYTHONPATH to prove host JetPack bindings take precedence (M2)
    env = {
        **os.environ,
        "PYTHONPATH": str(rogue_trt_site),
        "INPUT_MODEL_BASE_URL": "",
    }

    # 1. Fresh build runs trtexec twice and binds to host 10.3.0 (not rogue 99.9.9)
    r1 = subprocess.run(["/bin/sh", "-c", script], cwd=workdir, env=env, capture_output=True, text=True)
    assert r1.returncode == 0, r1.stderr
    build_lines = build_log.read_text(encoding="utf-8").splitlines()
    assert len(build_lines) == 2
    assert all("--builderOptimizationLevel=2" in ln and "--memPoolSize=workspace:1024MiB" in ln for ln in build_lines)
    meta = json.loads((models_dir / "ppocrv5_server_det_960.engine.meta.json").read_text(encoding="utf-8"))
    assert meta["onnx_sha256"] == det_sha
    assert meta["trt_version"] == "10.3.0"
    assert meta["workspace_mb"] == 1024
    assert meta["builder_opt_level"] == 2

    # 2. Re-run with valid cache skips trtexec completely
    build_log.write_text("", encoding="utf-8")
    r2 = subprocess.run(["/bin/sh", "-c", script], cwd=workdir, env=env, capture_output=True, text=True)
    assert r2.returncode == 0, r2.stderr
    assert build_log.read_text(encoding="utf-8") == ""

    # 3. M2 origin mismatch: empty host binding dir + rogue PYTHONPATH tensorrt MUST fail
    empty_host_binding = tmp_path / "empty_host_trt" / "tensorrt"
    empty_host_binding.mkdir(parents=True)
    script_origin_mismatch = script.replace(str(host_trt_pkg), str(empty_host_binding))
    r_mismatch = subprocess.run(["/bin/sh", "-c", script_origin_mismatch], cwd=workdir, env=env, capture_output=True, text=True)
    assert r_mismatch.returncode != 0
    assert "does not match mounted host jetpack bindings" in r_mismatch.stderr.lower()

    # 4. m4 independent cached-engine deserialization failure: matching digest + metadata, invalid TRT blob -> exactly 1 rebuild
    build_log.write_text("", encoding="utf-8")
    bad_blob = b"UNLOADABLE_TRT_BLOB_WITH_MATCHING_DIGEST"
    (models_dir / "ppocrv5_server_det_960.engine").write_bytes(bad_blob)
    meta_matching_sha = dict(meta)
    meta_matching_sha["engine_sha256"] = hashlib.sha256(bad_blob).hexdigest()
    (models_dir / "ppocrv5_server_det_960.engine.meta.json").write_text(json.dumps(meta_matching_sha), encoding="utf-8")
    r_deser = subprocess.run(["/bin/sh", "-c", script], cwd=workdir, env=env, capture_output=True, text=True)
    assert r_deser.returncode == 0, r_deser.stderr
    assert len(build_log.read_text(encoding="utf-8").splitlines()) == 1
    assert (models_dir / "ppocrv5_server_det_960.engine").read_bytes().startswith(b"VALID_TRT_10_3:")

    # 5. Stale JetPack / TensorRT metadata triggers rebuild
    build_log.write_text("", encoding="utf-8")
    meta_stale = json.loads((models_dir / "ppocrv5_server_det_960.engine.meta.json").read_text(encoding="utf-8"))
    meta_stale["trt_version"] = "8.5.2"
    (models_dir / "ppocrv5_server_det_960.engine.meta.json").write_text(json.dumps(meta_stale), encoding="utf-8")
    r_stale = subprocess.run(["/bin/sh", "-c", script], cwd=workdir, env=env, capture_output=True, text=True)
    assert r_stale.returncode == 0, r_stale.stderr
    assert len(build_log.read_text(encoding="utf-8").splitlines()) == 1

    # 6a. m4/m8 freshly built engine failing deserialization MUST fail and preserve existing good engine bytes
    good_det_bytes = (models_dir / "ppocrv5_server_det_960.engine").read_bytes()
    meta_invalid = json.loads((models_dir / "ppocrv5_server_det_960.engine.meta.json").read_text(encoding="utf-8"))
    meta_invalid["trt_version"] = "8.5.2"
    (models_dir / "ppocrv5_server_det_960.engine.meta.json").write_text(json.dumps(meta_invalid), encoding="utf-8")
    r_bad_rebuild = subprocess.run(
        ["/bin/sh", "-c", script],
        cwd=workdir,
        env={**env, "FAKE_TRTEXEC_EMIT_BAD": "1"},
        capture_output=True,
        text=True,
    )
    assert r_bad_rebuild.returncode != 0
    assert "deserialization" in r_bad_rebuild.stderr.lower()
    assert (models_dir / "ppocrv5_server_det_960.engine").read_bytes() == good_det_bytes

    # 6b. Missing engine + failing deserialization MUST fail and leave no bad engine behind
    (models_dir / "ppocrv5_server_det_960.engine").unlink()
    r_bad_build = subprocess.run(
        ["/bin/sh", "-c", script],
        cwd=workdir,
        env={**env, "FAKE_TRTEXEC_EMIT_BAD": "1"},
        capture_output=True,
        text=True,
    )
    assert r_bad_build.returncode != 0
    assert "deserialization" in r_bad_build.stderr.lower()
    assert not (models_dir / "ppocrv5_server_det_960.engine").exists()

    # 7. Directory at engine path is rejected (m3)
    (models_dir / "ppocrv5_server_det_960.engine").mkdir()
    r_dir = subprocess.run(["/bin/sh", "-c", script], cwd=workdir, env=env, capture_output=True, text=True)
    assert r_dir.returncode != 0


def test_ocr_port_check_loopback_semantics_and_missing_inspector(tmp_path: Path):
    """Verify m1: non-loopback 1883 does not conflict with 127.0.0.1:1883, loopback 1883 conflicts, and missing proc/ss fails."""
    act = _find_action("solutions/recamera_ocr_reader/devices/rk3576_ocr.yaml", "Check ports 8080 and 1883 are free", remote=False)
    # Redirect /proc/net/tcp* to temp paths so we test exact parsing
    tcp4 = tmp_path / "tcp4"
    tcp6 = tmp_path / "tcp6"
    script = act["run"].replace("/proc/net/tcp6", str(tcp6)).replace("/proc/net/tcp", str(tcp4))
    stub_bin = _make_stub_bin(tmp_path / "bin", {"docker": "exit 0"})
    env = {**os.environ, "PATH": stub_bin}

    # Case 1: LAN-only 192.168.1.60:1883 (0x3C01A8C0:075B) should NOT conflict
    tcp4.write_text(
        "  sl  local_address rem_address   st\n"
        "   0: 3C01A8C0:075B 00000000:0000 0A\n",
        encoding="utf-8",
    )
    tcp6.write_text("  sl  local_address rem_address   st\n", encoding="utf-8")
    r_lan = subprocess.run(["/bin/sh", "-c", script], env=env, capture_output=True, text=True)
    assert r_lan.returncode == 0, r_lan.stderr

    # Case 2: Loopback 127.0.0.1:1883 (0x0100007F:075B) MUST conflict
    tcp4.write_text(
        "  sl  local_address rem_address   st\n"
        "   0: 0100007F:075B 00000000:0000 0A\n",
        encoding="utf-8",
    )
    r_lo = subprocess.run(["/bin/sh", "-c", script], env=env, capture_output=True, text=True)
    assert r_lo.returncode != 0

    # Case 3: Neither /proc/net/tcp* nor ss available MUST fail (not silently pass)
    tcp4.unlink()
    tcp6.unlink()
    script_no_ss = script.replace('shutil.which("ss")', "None")
    r_missing = subprocess.run(["/bin/sh", "-c", script_no_ss], env=env, capture_output=True, text=True)
    assert r_missing.returncode != 0


def test_export_excludes_track_a_runtime_secrets_and_artifacts(tmp_path: Path):
    """Verify solutionctl export never leaks .env, runtime configs, .staged, .tmp.*, or staged weights."""
    # 1. unmanned_store_access
    usa_copy = tmp_path / "unmanned_store_access"
    shutil.copytree(REPO_ROOT / "solutions/unmanned_store_access", usa_copy)
    (usa_copy / "assets/edge-rk/.env").write_text("SECRET=1\n", encoding="utf-8")
    (usa_copy / "assets/edge-rk/config/access-node.json").write_text('{"signature_key":"leak"}\n', encoding="utf-8")
    (usa_copy / "assets/edge-rk/config/.tmp.abc").write_text("tmp\n", encoding="utf-8")
    (usa_copy / "assets/edge-rk/.staged/rknnsite-abc").mkdir(parents=True)
    (usa_copy / "assets/edge-rk/.staged/rknnsite-abc/x.py").write_text("x\n", encoding="utf-8")
    (usa_copy / "assets/edge-rk/models").mkdir(exist_ok=True)
    (usa_copy / "assets/edge-rk/models/scrfd_500m.rk3576.fp16.rknn").write_bytes(b"rknn")

    usa_zip = tmp_path / "usa.zip"
    export_cmd._create_zip(usa_copy, usa_zip)
    with zipfile.ZipFile(usa_zip) as zf:
        names = set(zf.namelist())
    assert "assets/edge-rk/config/access-node.template.json" in names
    assert "assets/edge-rk/.env" not in names
    assert "assets/edge-rk/config/access-node.json" not in names
    assert "assets/edge-rk/config/.tmp.abc" not in names
    assert not any(n.startswith("assets/edge-rk/.staged/") for n in names)
    assert not any(n.startswith("assets/edge-rk/models/") for n in names)

    # B1 regression: extract exported archive and verify both RK config writers succeed from the template
    extracted = tmp_path / "usa_extracted"
    with zipfile.ZipFile(usa_zip) as zf:
        zf.extractall(extracted)
    fake_sysfs = tmp_path / "export_sysfs"
    (fake_sysfs / "gpiochip450").mkdir(parents=True)
    (fake_sysfs / "gpiochip450/base").write_text("450\n", encoding="utf-8")
    (fake_sysfs / "gpiochip450/ngpio").write_text("32\n", encoding="utf-8")
    stub_bin = _make_stub_bin(
        tmp_path / "export_bin",
        {
            "docker": _strict_docker_stub(
                [
                    EXPECTED_USA_RKNN_IMAGE,
                    "sensecraft-missionpack.seeed.cn/solution/unmanned-store-access-node:0.1.1",
                ]
            )
        },
    )
    fake_site = _make_fake_rknnlite(tmp_path)
    for soc in ("rk3576", "rk3588"):
        soc_work = tmp_path / f"deploy_{soc}"
        shutil.copytree(extracted / "assets/edge-rk", soc_work)
        # m3: load deployment action directly from the extracted archive (not REPO_ROOT)
        ext_dev_data = yaml.safe_load((extracted / f"devices/p2_{soc}.yaml").read_text(encoding="utf-8"))
        act = next(
            a
            for phase_items in ext_dev_data["remote_overrides"]["actions"].values()
            for a in (phase_items or [])
            if a.get("name") == "Write the door configuration and stage RKNN runtime"
        )
        script = (
            act["run"]
            .replace(f"/home/$INPUT_USERNAME/unmanned-store-access-{soc}/p2_{soc}", str(soc_work))
            .replace('gpio_sysfs_dir = "/sys/class/gpio"', f'gpio_sysfs_dir = "{fake_sysfs}"')
        )
        res = subprocess.run(
            ["/bin/sh", "-c", script],
            env={
                **os.environ,
                "PATH": stub_bin,
                "PYTHONPATH": str(fake_site),
                "INPUT_USERNAME": "recomputer",
                "INPUT_DEVICE_ID": f"door-{soc}",
                "INPUT_DOOR_ID": "front",
                "INPUT_RTSP_URL": "rtsp://admin:pass@192.168.1.64:554/stream",
                "INPUT_FACEDB_URL": "https://facedb.example.com",
                "INPUT_FACEDB_SIGNING_KEY": "",
                "INPUT_FACEDB_POLL_S": "30",
                "INPUT_THRESHOLD": "0.40",
                "INPUT_MQTT_HOST": "192.168.1.50",
                "INPUT_MQTT_PORT": "1883",
                "INPUT_MQTT_TLS": "false",
                "INPUT_GPIO_BACKEND": "sysfs",
                "INPUT_GPIOCHIP": "gpiochip0",
                "INPUT_GPIO_LINE": "",
                "INPUT_DO_GPIO": "463",
                "INPUT_ACTIVE_HIGH": "true",
                "INPUT_PULSE_MS": "1500",
                "INPUT_RELAY_CONTACT": "NO",
                "INPUT_FAIL_MODE": "fail_secure",
                "INPUT_FACE_REC_IMAGE": EXPECTED_USA_RKNN_IMAGE,
                "INPUT_ACCESS_NODE_IMAGE": "sensecraft-missionpack.seeed.cn/solution/unmanned-store-access-node:0.1.1",
            },
            capture_output=True,
            text=True,
        )
        assert res.returncode == 0, res.stderr
        assert (soc_work / "config/access-node.json").is_file()
        assert (soc_work / ".env").is_file()

    # 2. recamera_ocr_reader
    ocr_copy = tmp_path / "recamera_ocr_reader"
    shutil.copytree(REPO_ROOT / "solutions/recamera_ocr_reader", ocr_copy)
    for sub in ("rk", "jetson"):
        (ocr_copy / f"assets/{sub}/.env").write_text("SECRET=1\n", encoding="utf-8")
        (ocr_copy / f"assets/{sub}/config/config.json").write_text('{"uri":"rtsp://secret"}\n', encoding="utf-8")
        (ocr_copy / f"assets/{sub}/config/.tmp.xyz").write_text("tmp\n", encoding="utf-8")
        (ocr_copy / f"assets/{sub}/models").mkdir(exist_ok=True)
        (ocr_copy / f"assets/{sub}/models/model.bin").write_bytes(b"bin")
    (ocr_copy / "assets/rk/.staged/rknnsite-123").mkdir(parents=True)
    (ocr_copy / "assets/rk/.staged/rknnsite-123/y.py").write_text("y\n", encoding="utf-8")

    ocr_zip = tmp_path / "ocr.zip"
    export_cmd._create_zip(ocr_copy, ocr_zip)
    with zipfile.ZipFile(ocr_zip) as zf:
        names = set(zf.namelist())
    for sub in ("rk", "jetson"):
        assert f"assets/{sub}/.env" not in names
        assert f"assets/{sub}/config/config.json" not in names
        assert f"assets/{sub}/config/.tmp.xyz" not in names
        assert not any(n.startswith(f"assets/{sub}/models/") for n in names)
    assert not any(n.startswith("assets/rk/.staged/") for n in names)


def test_model_base_url_rejects_port_zero_and_slash_without_cdn_fallback(tmp_path: Path):
    """Verify invalid model_base_url ('/' or port 0) fails validation across all local & remote model-download actions without falling back to CDN."""
    stub_bin = _make_stub_bin(
        tmp_path / "fail_curl_bin",
        {"curl": 'echo "UNEXPECTED_CURL_INVOCATION: $*" >&2; exit 99'},
    )
    bad_urls = (
        "/",
        "   ",
        "\t",
        " https://mirror.example/models ",
        "https://mirror.example:0/models",
        "http://mirror.example:65536/models",
        "ftp://mirror.example/models",
    )

    # 1. unmanned_store_access remote RK actions
    for soc in ("rk3576", "rk3588"):
        workdir = tmp_path / f"usa_{soc}"
        workdir.mkdir()
        act = _find_action(f"solutions/unmanned_store_access/devices/p2_{soc}.yaml", f"Verify {soc.upper()} RKNN face models", remote=True)
        script = act["run"].replace(f"/home/$INPUT_USERNAME/unmanned-store-access-{soc}/p2_{soc}", str(workdir))
        for bad_url in bad_urls:
            res = subprocess.run(
                ["/bin/sh", "-c", script],
                env={**os.environ, "PATH": stub_bin, "INPUT_USERNAME": "recomputer", "INPUT_MODEL_BASE_URL": bad_url},
                capture_output=True,
                text=True,
            )
            assert res.returncode != 0, (soc, bad_url)
            assert "UNEXPECTED_CURL_INVOCATION" not in res.stderr, (soc, bad_url, res.stderr)
            assert "model_base_url" in res.stderr.lower(), (soc, bad_url, res.stderr)

    # 2. recamera_ocr_reader RK local & remote actions
    ocr_bad_urls = bad_urls + (
        "https://mirror.example/models?token=abc",
        "https://mirror.example/models#release",
        "https://mirror.example/models?",
        "https://mirror.example/models#",
    )
    for soc in ("rk3576", "rk3588"):
        for remote_flag in (False, True):
            workdir = tmp_path / f"ocr_{soc}_{remote_flag}"
            shutil.copytree(REPO_ROOT / "solutions/recamera_ocr_reader/assets/rk", workdir)
            act = _find_action(f"solutions/recamera_ocr_reader/devices/{soc}_ocr.yaml", f"Verify {soc.upper()} PP-OCRv4 RKNN models", remote=remote_flag)
            script = act["run"]
            if remote_flag:
                script = script.replace(f"/home/$INPUT_USERNAME/recamera-ocr-{soc}/{soc}_ocr", str(workdir))
            for bad_url in ocr_bad_urls:
                res = subprocess.run(
                    ["/bin/sh", "-c", script],
                    cwd=workdir,
                    env={
                        **os.environ,
                        "PATH": stub_bin,
                        "INPUT_USERNAME": "recomputer",
                        "INPUT_LANGUAGE": "english",
                        "INPUT_MODEL_BASE_URL": bad_url,
                    },
                    capture_output=True,
                    text=True,
                )
                assert res.returncode != 0, (soc, remote_flag, bad_url)
                assert "UNEXPECTED_CURL_INVOCATION" not in res.stderr, (soc, remote_flag, bad_url, res.stderr)
                assert "model_base_url" in res.stderr.lower(), (soc, remote_flag, bad_url, res.stderr)

    # 3. recamera_ocr_reader Jetson local & remote actions
    for remote_flag in (False, True):
        workdir = tmp_path / f"ocr_jetson_{remote_flag}"
        shutil.copytree(REPO_ROOT / "solutions/recamera_ocr_reader/assets/jetson", workdir)
        act = _find_action("solutions/recamera_ocr_reader/devices/jetson_ocr.yaml", "Verify PP-OCRv5 ONNX models and build TensorRT FP16 engines", remote=remote_flag)
        script = act["run"]
        if remote_flag:
            script = script.replace("/home/$INPUT_USERNAME/recamera-ocr-jetson/jetson_ocr", str(workdir))
        for bad_url in ocr_bad_urls:
            res = subprocess.run(
                ["/bin/sh", "-c", script],
                cwd=workdir,
                env={
                    **os.environ,
                    "PATH": stub_bin,
                    "INPUT_USERNAME": "recomputer",
                    "INPUT_LANGUAGE": "english",
                    "INPUT_MODEL_BASE_URL": bad_url,
                },
                capture_output=True,
                text=True,
            )
            assert res.returncode != 0, ("jetson", remote_flag, bad_url)
            assert "UNEXPECTED_CURL_INVOCATION" not in res.stderr, ("jetson", remote_flag, bad_url, res.stderr)
            assert "model_base_url" in res.stderr.lower(), ("jetson", remote_flag, bad_url, res.stderr)


def test_fixed_jetson_compose_files_order_container_syslibs_before_host_arch_libs():
    """Regression guard for the 3 fixed Jetson Compose services: exact LD_LIBRARY_PATH and host arch mounts."""
    expected_services = [
        (
            "solutions/recamera_ocr_reader/assets/jetson/docker-compose.yml",
            "ocr",
            "/usr/lib/aarch64-linux-gnu:/lib/aarch64-linux-gnu:/opt/host-cuda-libs:/usr/local/cuda/lib64:/usr/lib/aarch64-linux-gnu/tegra:/opt/host-libs",
            [
                "./config/config.json:/app/config/config.json:ro",
                "./models:/models:ro",
                "${TRT_PYTHON_DIR:-/usr/lib/python3.10/dist-packages/tensorrt}:/usr/local/lib/python3.10/dist-packages/tensorrt:ro",
                "/usr/lib/aarch64-linux-gnu:/opt/host-libs:ro",
                "${CUDA_TARGET_LIB:-/usr/local/cuda/targets/aarch64-linux/lib}:/opt/host-cuda-libs:ro",
            ],
        ),
        (
            "solutions/unmanned_store_access/assets/edge/docker-compose.yml",
            "face-rec-api",
            "/usr/lib/aarch64-linux-gnu:/lib/aarch64-linux-gnu:/opt/host-cuda-libs:/usr/local/cuda/lib64:/usr/lib/aarch64-linux-gnu/tegra:/opt/host-libs",
            [
                "${MODELS_DIR:-/opt/usa/models}:/models",
                "${TRT_PYTHON_DIR:-/usr/lib/python3.10/dist-packages/tensorrt}:/usr/local/lib/python3.10/dist-packages/tensorrt:ro",
                "/usr/lib/aarch64-linux-gnu:/opt/host-libs:ro",
                "${CUDA_TARGET_LIB:-/usr/local/cuda/targets/aarch64-linux/lib}:/opt/host-cuda-libs:ro",
            ],
        ),
        (
            "solutions/depth_anything_v3/assets/jetson/docker-compose.yml",
            "depth-anything-v3",
            "/opt/ros/humble/lib:/usr/local/lib:/usr/lib/aarch64-linux-gnu:/lib/aarch64-linux-gnu:/usr/lib:/host-cuda:/usr/lib/aarch64-linux-gnu/nvidia:/host-libs:/host-syslibs",
            [
                "/tmp/.X11-unix:/tmp/.X11-unix",
                "${HOST_XAUTHORITY_FILE:-/tmp/depth_anything_v3.xauth}:/root/.Xauthority:ro",
                "./run_camera_depth_rtsp.sh:/workspace/ros2-depth-anything-v3-trt/run_camera_depth_rtsp.sh:ro",
                "/dev:/dev",
                "/etc/localtime:/etc/localtime:ro",
                "/run/jtop.sock:/run/jtop.sock",
                "/tmp/argus_socket:/tmp/argus_socket",
                "/etc/enctune.conf:/etc/enctune.conf:ro",
                "depth-anything-v3-engines:/workspace/ros2-depth-anything-v3-trt/onnx",
                "/usr/lib/aarch64-linux-gnu:/host-libs:ro",
                "/usr/lib/aarch64-linux-gnu/nvidia:/usr/lib/aarch64-linux-gnu/nvidia:ro",
                "/usr/local/cuda/lib64:/host-cuda:ro",
                "/lib/aarch64-linux-gnu:/host-syslibs:ro",
            ],
        ),
    ]
    for rel_path, svc_name, expected_ld, expected_vols in expected_services:
        doc = yaml.safe_load((REPO_ROOT / rel_path).read_text(encoding="utf-8"))
        svc = doc["services"][svc_name]
        env = svc["environment"]
        if isinstance(env, dict):
            actual_ld = env["LD_LIBRARY_PATH"]
        else:
            ld_items = [
                x for x in env
                if isinstance(x, str) and (x == "LD_LIBRARY_PATH" or x.startswith("LD_LIBRARY_PATH="))
            ]
            assert len(ld_items) == 1 and "=" in ld_items[0], (rel_path, svc_name, ld_items)
            actual_ld = ld_items[0].split("=", 1)[1]
        assert actual_ld == expected_ld, (rel_path, svc_name, actual_ld)
        assert svc["volumes"] == expected_vols, (rel_path, svc_name, svc["volumes"])


def test_inspection_hardware_verified_options_are_precise():
    """Confirm RK3588/RK3576 option-level hardware badges on inspection solutions without over-claiming untested targets."""
    for sol_id in ("edge_inspection_assembly", "edge_inspection_surface"):
        meta = yaml.safe_load((REPO_ROOT / "solutions" / sol_id / "solution.yaml").read_text(encoding="utf-8"))
        presets = {p["id"]: p for p in meta["intro"]["presets"]}
        assert not presets["ip_camera_box"].get("verified")
        assert not presets["recamera_pro"].get("verified")
        for g in presets["recamera_pro"]["device_groups"]:
            for o in g["options"]:
                assert not o.get("verified"), (sol_id, "recamera_pro", o["device_ref"])
        compute_opts = {
            o["device_ref"]: o.get("verified")
            for g in presets["ip_camera_box"]["device_groups"]
            if g["id"] == "compute"
            for o in g["options"]
            if o.get("verified")
        }
        assert compute_opts == {
            "recomputer_rk3588": ["hardware"],
            "recomputer_rk3576": ["hardware"],
        }, (sol_id, compute_opts)
