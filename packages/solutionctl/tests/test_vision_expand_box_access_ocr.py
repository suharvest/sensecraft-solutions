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
import subprocess
from pathlib import Path

import pytest
import yaml

from solutionctl.commands import validate

REPO_ROOT = Path(__file__).resolve().parents[3]
SPEC_DIR = REPO_ROOT / "spec"

EXPECTED_USA_MODEL_TAG = "insightface:scrfd500m+mbf512@onnx-fp32"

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
        "ppocr_det.rk3576.fp16.rknn": "e87cf1b5208dad964b53d9b6052e516b24b9ae34b5182429cf49670a5cc96dfd",
        "ppocr_rec_ch.rk3576.fp16.rknn": "4d132a86feed3527c5e858aa4585362b90778011d0b9e20fe4dbf2cef8bbe0da",
        "ppocr_rec_en.rk3576.fp16.rknn": "b6460bda91a3a5c21f5cc3ab8a5bc9d127120812cec3e8b6b6f008aa1b4facd6",
    },
    "rk3588": {
        "ppocr_det.rk3588.fp16.rknn": "6e909d1477ca9885a71e7aeda009a432a0ebe747cd5ccd8d0cd9e5c3a24db39f",
        "ppocr_rec_ch.rk3588.fp16.rknn": "21c79faa55d06e10c7f0dd96e85e5c6b2f85e7689a9c770c60417bc52b5f7aea",
        "ppocr_rec_en.rk3588.fp16.rknn": "b36d2ecba35ec337f40454c2b7b40968b29f474db290c8c37c93e891df20790e",
    },
}

EXPECTED_OCR_ONNX_SHAS = {
    "ppocr_det_sim.onnx": "74d619d49535f5b84b5131cad38f89f35abf181e9fe5d4a73555db892de9a6cf",
    "ppocr_rec_sim.onnx": "bca6787b5a6bdb21516436e51575c2d693177251c96385a76a258874dcc95f0f",
    "ppocr_rec_en_sim.onnx": "4a53afba057a034d9598bcf29f8fcb908bc5578e71462432bd65ff565e2c0e36",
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


def _make_fake_rknnlite(base: Path) -> Path:
    site = base / "fake_rknnlite_site"
    (site / "rknnlite").mkdir(parents=True, exist_ok=True)
    (site / "rknnlite/__init__.py").write_text("# stub\n", encoding="utf-8")
    return site


def test_track_a_solutions_contract_and_no_fabricated_artifacts():
    """Verify schema validity, hardware verification honesty, no fabricated OSS/registry refs, and SHA-256 pinning."""
    url_re = re.compile(r"https?://[^\s'\"`<>)]+")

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
        assert "hardware" not in (compute_opts[ref].get("verified") or [])

    # Check RK compose does not fabricate a non-existent remote registry image
    usa_rk_compose = yaml.safe_load((usa_dir / "assets/edge-rk/docker-compose.yml").read_text(encoding="utf-8"))
    face_img = usa_rk_compose["services"]["face-rec-api"]["image"]
    assert "localhost/usa-face-rec-rknn:0.1.0" in face_img
    assert usa_rk_compose["services"]["face-rec-api"]["environment"]["MODEL_TAG"] == EXPECTED_USA_MODEL_TAG
    assert usa_rk_compose["services"]["face-rec-api"]["environment"]["LIVENESS_ENABLED"] == "true"

    # Check cloud_facedb signs the exact same MODEL_TAG for ai_host
    cloud_text = (usa_dir / "devices/cloud_facedb.yaml").read_text(encoding="utf-8")
    assert f"MODEL_TAG='{EXPECTED_USA_MODEL_TAG}'" in cloud_text

    for soc in ("rk3576", "rk3588"):
        dev_path = usa_dir / f"devices/p2_{soc}.yaml"
        dev_data = yaml.safe_load(dev_path.read_text(encoding="utf-8"))
        assert dev_data["device_class"] == soc
        assert not dev_data.get("files")
        raw_text = dev_path.read_text(encoding="utf-8")
        for fname, sha in EXPECTED_USA_RKNN_SHAS[soc].items():
            assert fname in raw_text and sha in raw_text
        for scope, phase, act in _iter_actions(dev_data):
            body = act.get("run") or ""
            for found_url in url_re.findall(body):
                assert found_url.startswith("http://127.0.0.1:") or found_url in ("http://*", "https://*", "http://*|https://*"), (
                    soc, scope, phase, found_url
                )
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
    for ref in ("recomputer_j40", "recomputer_j30", "recomputer_rk3588", "recomputer_rk3576"):
        assert ref in ocr_compute
        assert "hardware" not in (ocr_compute[ref].get("verified") or [])

    # Check both RK and Jetson compose files use localhost default tags and loopback-bound mosquitto
    for sub, expected_img in (("rk", "localhost/edge-ocr-rknn:0.1.0"), ("jetson", "localhost/edge-ocr-trt:0.1.0")):
        cmp_data = yaml.safe_load((ocr_dir / f"assets/{sub}/docker-compose.yml").read_text(encoding="utf-8"))
        assert expected_img in cmp_data["services"]["ocr"]["image"]
        assert cmp_data["services"]["mosquitto"]["ports"] == ["127.0.0.1:1883:1883"]

    for soc in ("rk3576", "rk3588"):
        dev_path = ocr_dir / f"devices/{soc}_ocr.yaml"
        dev_data = yaml.safe_load(dev_path.read_text(encoding="utf-8"))
        assert dev_data["device_class"] == soc
        assert not dev_data.get("files")
        raw_text = dev_path.read_text(encoding="utf-8")
        for fname, sha in EXPECTED_OCR_RKNN_SHAS[soc].items():
            assert fname in raw_text and sha in raw_text
        for scope, phase, act in _iter_actions(dev_data):
            body = act.get("run") or ""
            for found_url in url_re.findall(body):
                assert found_url.startswith("http://127.0.0.1:") or found_url in ("http://*", "https://*", "http://*|https://*"), (
                    soc, scope, phase, found_url
                )
            if act.get("name", "").startswith(("Verify OCR", "Check ports")):
                assert not act.get("ignore_error")

    jetson_dev_path = ocr_dir / "devices/jetson_ocr.yaml"
    jetson_data = yaml.safe_load(jetson_dev_path.read_text(encoding="utf-8"))
    assert jetson_data["device_class"] == "jetson"
    jetson_raw = jetson_dev_path.read_text(encoding="utf-8")
    for fname, sha in EXPECTED_OCR_ONNX_SHAS.items():
        assert fname in jetson_raw and sha in jetson_raw
    for scope, phase, act in _iter_actions(jetson_data):
        body = act.get("run") or ""
        for found_url in url_re.findall(body):
            assert found_url.startswith("http://127.0.0.1:") or found_url in ("http://*", "https://*", "http://*|https://*")


@pytest.mark.parametrize("soc", ["rk3576", "rk3588"])
def test_usa_rk_config_writer_enforces_model_tag_and_signing_gate(tmp_path: Path, soc: str):
    """Execute the real RK door config writer and verify MODEL_TAG lock, liveness gate, and plaintext rejection."""
    workdir = tmp_path / "work"
    shutil.copytree(REPO_ROOT / "solutions/unmanned_store_access/assets/edge-rk", workdir)
    stub_bin = _make_stub_bin(
        tmp_path / "bin",
        {"docker": 'if [ "$1" = "image" ] && [ "$2" = "inspect" ]; then exit 0; fi\nif [ "$1" = "run" ]; then echo "RKNNLite probe OK: RKNNLite"; exit 0; fi\nexit 0'},
    )
    fake_site = _make_fake_rknnlite(tmp_path)
    act = _find_action(f"solutions/unmanned_store_access/devices/p2_{soc}.yaml", "Write the door configuration and stage RKNN runtime", remote=True)
    script = act["run"].replace(f"/home/{{{{username}}}}/unmanned-store-access-{soc}/p2_{soc}", str(workdir))

    base_env = {
        **os.environ,
        "PATH": stub_bin,
        "PYTHONPATH": str(fake_site),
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
        "INPUT_FACE_REC_IMAGE": "localhost/usa-face-rec-rknn:0.1.0",
        "INPUT_ACCESS_NODE_IMAGE": "sensecraft-missionpack.seeed.cn/solution/unmanned-store-access-node:0.1.1",
    }

    res = subprocess.run(["/bin/sh", "-c", script], env=base_env, capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    cfg = json.loads((workdir / "config/access-node.json").read_text(encoding="utf-8"))
    assert cfg["facedb"]["model_tag"] == EXPECTED_USA_MODEL_TAG
    assert cfg["recognition"]["require_liveness_loaded"] is True
    assert cfg["policy"]["require_liveness"] is True
    assert cfg["camera"]["rtsp_url"] == base_env["INPUT_RTSP_URL"]
    assert cfg["facedb"]["signature_key"] == base_env["INPUT_FACEDB_SIGNING_KEY"]

    env_txt = (workdir / ".env").read_text(encoding="utf-8")
    assert f"SCRFD_MODEL=scrfd_500m.{soc}.fp16.rknn" in env_txt
    assert f"ARCFACE_MODEL=arcface_mbf512.{soc}.fp16.rknn" in env_txt
    assert f"LIVENESS_MODEL=liveness_minifasnet.{soc}.fp16.rknn" in env_txt

    # Plaintext http:// facedb_url with empty signing key MUST fail
    bad_env = {**base_env, "INPUT_FACEDB_SIGNING_KEY": ""}
    res_bad = subprocess.run(["/bin/sh", "-c", script], env=bad_env, capture_output=True, text=True)
    assert res_bad.returncode != 0


@pytest.mark.parametrize("soc", ["rk3576", "rk3588"])
def test_usa_rk_health_gate_rejects_mismatched_model_tag_or_disabled_liveness(tmp_path: Path, soc: str):
    """Verify post-deploy health gate rejects missing liveness and cross-model model_tag."""
    act = _find_action(f"solutions/unmanned_store_access/devices/p2_{soc}.yaml", "Confirm liveness loaded and model_tag aligned", remote=True)

    def _run_with_health(payload: dict) -> subprocess.CompletedProcess:
        stub_bin = _make_stub_bin(
            tmp_path / f"bin_{payload.get('liveness')}_{payload.get('model_tag', '').replace(':', '_')}",
            {
                "curl": f"printf '%s' '{json.dumps(payload)}'",
                "docker": "exit 0",
            },
        )
        return subprocess.run(["/bin/sh", "-c", act["run"]], env={**os.environ, "PATH": stub_bin}, capture_output=True, text=True)

    ok = _run_with_health({"status": "healthy", "backend": "rknn", "liveness": "loaded", "model_tag": EXPECTED_USA_MODEL_TAG})
    assert ok.returncode == 0, ok.stderr

    bad_live = _run_with_health({"status": "healthy", "backend": "rknn", "liveness": "disabled", "model_tag": EXPECTED_USA_MODEL_TAG})
    assert bad_live.returncode != 0

    bad_tag = _run_with_health({"status": "healthy", "backend": "rknn", "liveness": "loaded", "model_tag": "rv1126b:scrfd500m+mbf512@fp16"})
    assert bad_tag.returncode != 0


@pytest.mark.parametrize("soc", ["rk3576", "rk3588"])
def test_ocr_rk_config_writer_language_and_enhance(tmp_path: Path, soc: str):
    """Execute RK OCR config writer for both Chinese and English and confirm dict/model selection."""
    workdir = tmp_path / "work"
    shutil.copytree(REPO_ROOT / "solutions/recamera_ocr_reader/assets/rk", workdir)
    stub_bin = _make_stub_bin(
        tmp_path / "bin",
        {"docker": 'if [ "$1" = "image" ] && [ "$2" = "inspect" ]; then exit 0; fi\nif [ "$1" = "run" ]; then echo "RKNNLite probe OK: RKNNLite"; exit 0; fi\nexit 0'},
    )
    fake_site = _make_fake_rknnlite(tmp_path)
    act = _find_action(f"solutions/recamera_ocr_reader/devices/{soc}_ocr.yaml", f"Configure and stage {soc.upper()} OCR runtime", remote=False)

    for lang, exp_rec, exp_dict in (
        ("chinese", f"/models/ppocr_rec_ch.{soc}.fp16.rknn", "/app/dicts/ppocr_keys_v1.txt"),
        ("english", f"/models/ppocr_rec_en.{soc}.fp16.rknn", "/app/dicts/en_dict.txt"),
    ):
        env = {
            **os.environ,
            "PATH": stub_bin,
            "PYTHONPATH": str(fake_site),
            "INPUT_DEVICE_NAME": f"{soc}-ocr",
            "INPUT_STREAM_ID": "line1-cam1",
            "INPUT_RTSP_URL": "rtsp://admin:pass@192.168.1.64:554/stream1",
            "INPUT_FPS": "4",
            "INPUT_LANGUAGE": lang,
            "INPUT_ENHANCE": "clahe",
            "INPUT_OCR_IMAGE": "localhost/edge-ocr-rknn:0.1.0",
        }
        res = subprocess.run(["/bin/sh", "-c", act["run"]], cwd=workdir, env=env, capture_output=True, text=True)
        assert res.returncode == 0, res.stderr
        cfg = json.loads((workdir / "config/config.json").read_text(encoding="utf-8"))
        assert cfg["model"]["accelerator"] == "rknn"
        assert cfg["model"]["det_path"] == f"/models/ppocr_det.{soc}.fp16.rknn"
        assert cfg["model"]["rec_path"] == exp_rec
        assert cfg["model"]["dict_path"] == exp_dict
        assert cfg["model"]["enhance"] == "clahe"
        assert cfg["mqtt"]["topic"] == f"{soc}-ocr/ocr/line1-cam1/results"


def test_ocr_jetson_config_writer_and_validation(tmp_path: Path):
    """Execute Jetson OCR config writer and confirm TensorRT paths and input validation."""
    workdir = tmp_path / "work"
    shutil.copytree(REPO_ROOT / "solutions/recamera_ocr_reader/assets/jetson", workdir)
    stub_bin = _make_stub_bin(
        tmp_path / "bin",
        {"docker": 'if [ "$1" = "image" ] && [ "$2" = "inspect" ]; then exit 0; fi\nexit 0'},
    )
    act = _find_action("solutions/recamera_ocr_reader/devices/jetson_ocr.yaml", "Configure Jetson OCR runtime", remote=False)
    env = {
        **os.environ,
        "PATH": stub_bin,
        "INPUT_DEVICE_NAME": "j40-ocr",
        "INPUT_STREAM_ID": "cam1",
        "INPUT_RTSP_URL": "rtsp://admin:pass@192.168.1.64:554/stream1",
        "INPUT_FPS": "5",
        "INPUT_LANGUAGE": "english",
        "INPUT_ENHANCE": "adaptive",
        "INPUT_OCR_IMAGE": "localhost/edge-ocr-trt:0.1.0",
    }
    res = subprocess.run(["/bin/sh", "-c", act["run"]], cwd=workdir, env=env, capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    cfg = json.loads((workdir / "config/config.json").read_text(encoding="utf-8"))
    assert cfg["model"]["accelerator"] == "tensorrt"
    assert cfg["model"]["det_path"] == "/models/ppocr_det.engine"
    assert cfg["model"]["rec_path"] == "/models/ppocr_rec_en.engine"
    assert cfg["model"]["dict_path"] == "/app/dicts/en_dict.txt"
    assert cfg["model"]["enhance"] == "adaptive"

    bad_env = {**env, "INPUT_RTSP_URL": "http://not-rtsp.local/feed"}
    res_bad = subprocess.run(["/bin/sh", "-c", act["run"]], cwd=workdir, env=bad_env, capture_output=True, text=True)
    assert res_bad.returncode != 0
