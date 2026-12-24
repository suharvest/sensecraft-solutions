"""Contract and behavioral regression tests for Face Analysis & Drowsiness Detection cross-platform expansion:
- recamera_face_analysis (ai_camera: reCamera Pro 0.3.0 + reCamera 2002; ip_camera_box: RK3576/RK3588 + Jetson J30/J40)
- recamera_drowsiness_detection (ai_camera: reCamera Pro 0.2.0 + reCamera 2002; ip_camera_box: RK3576/RK3588 + Jetson J30/J40)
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

EXPECTED_FACE_RKNN_IMAGE = (
    "sensecraft-missionpack.seeed.cn/solution/edge-face-rknn:0.1.0"
    "@sha256:2967868c02503c26b5713e2517d94440d482918a48164b413723a4891266df00"
)
EXPECTED_FACE_TRT_IMAGE = (
    "sensecraft-missionpack.seeed.cn/solution/edge-face-trt:0.1.0"
    "@sha256:715899a73f6591a378a7179dfb565865ce254972cb65a87a60ff510ecc473d5c"
)
EXPECTED_FACE_DMS_CDN_BASE = "https://sensecraft-statics.seeed.cc/solution-app/edge_face_dms/models"

EXPECTED_RKNN_SHAS = {
    "rk3576": {
        "yunet_face_640.rk3576.fp16.rknn": "df9f0fc4c93e74c9f7f2e22c015d79cf011a22751e3a14817c4bc5d26b8379f1",
        "fairface_r34_224.rk3576.fp16.rknn": "566ddbeb3ad483f69fcc953e5cf0dbd7ee9d85e5fc8e9c4d4f9661f55ca23741",
        "facemesh_468_192.rk3576.fp16.rknn": "40f24f25d138654a0db1a4be9e11d3fcd976b2f4a47b18f45d2936a4a0399793",
        "sixdrepnet_224.rk3576.fp16.rknn": "b3f3e7f8504b50a52d5f247f84e5cc1f2db7705bb823dca915f259200df90db0",
    },
    "rk3588": {
        "yunet_face_640.rk3588.fp16.rknn": "543beb3c58f2336027e5391b2e6d00da8fd7f089abfb619250c48e281a9a9881",
        "fairface_r34_224.rk3588.fp16.rknn": "0a4eee38a3b282ae055d2ddfdeaac0ef8e02d2fd10ffb178a8101ba6c22a23b2",
        "facemesh_468_192.rk3588.fp16.rknn": "e654c59b733cf0d2cd37cb8beefb28ac7d4a9a35a754451450025913b09e9410",
        "sixdrepnet_224.rk3588.fp16.rknn": "32e46dac011e88e1c39b6f01fe8cf331360b9393f76dde4fd1c8d5823d9911a3",
    },
}

EXPECTED_ONNX_SHAS = {
    "yunet_face_640.onnx": "76e08fcebdf2f67f270def5fdcbf947fb172c6d35a2929dcbdd1b73517e99b92",
    "fairface_r34_224.onnx": "72ad97549efb31f56017eca0bf2daa90bbe70dbeed8abf6b363a9e70c3b217c2",
    "facemesh_468_192.onnx": "969532f481b55d1c63252d933f1044bac40bd92391dd0b11d12fb2908bbdcef3",
    "sixdrepnet_224.onnx": "d0444a8d68ff29fbafde5b13cd5626812e77d64daf3780b1acc592475543ab99",
}

EXPECTED_JETSON_LD_PATH = (
    "/usr/lib/aarch64-linux-gnu:/lib/aarch64-linux-gnu:/opt/host-cuda-libs:"
    "/usr/local/cuda/lib64:/usr/lib/aarch64-linux-gnu/tegra:/opt/host-libs"
)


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


@pytest.mark.parametrize(
    "sol_id,svc_name,mode,pro_dev,pro_app_id,rk_suffix,jetson_dev,rk_models,onnx_models",
    [
        (
            "recamera_face_analysis",
            "face-analysis",
            "attributes",
            "recamera_pro_face_analysis.yaml",
            "face-analysis",
            "face_analysis",
            "jetson_face_analysis.yaml",
            ("yunet_face_640", "fairface_r34_224"),
            ("yunet_face_640.onnx", "fairface_r34_224.onnx"),
        ),
        (
            "recamera_drowsiness_detection",
            "drowsiness",
            "drowsiness",
            "recamera_pro_drowsiness.yaml",
            "facemesh-reader",
            "drowsiness",
            "jetson_drowsiness.yaml",
            ("yunet_face_640", "facemesh_468_192", "sixdrepnet_224"),
            ("yunet_face_640.onnx", "facemesh_468_192.onnx", "sixdrepnet_224.onnx"),
        ),
    ],
)
def test_face_dms_contracts_badges_compose_and_pro_apps(
    sol_id: str,
    svc_name: str,
    mode: str,
    pro_dev: str,
    pro_app_id: str,
    rk_suffix: str,
    jetson_dev: str,
    rk_models: tuple[str, ...],
    onnx_models: tuple[str, ...],
):
    sol_dir = REPO_ROOT / "solutions" / sol_id
    assert validate.run(str(sol_dir), spec_dir=str(SPEC_DIR)) == 0
    meta = yaml.safe_load((sol_dir / "solution.yaml").read_text(encoding="utf-8"))
    presets = {p["id"]: p for p in meta["intro"]["presets"]}
    assert list(presets.keys()) == ["ai_camera", "ip_camera_box"]

    # Hardware verification honesty: only RK3588 & J30 (smoke-tested on real boards); NEVER recamera_pro/rk3576/j40
    assert not presets["ai_camera"].get("verified")
    for g in presets["ai_camera"]["device_groups"]:
        for o in g["options"]:
            assert not o.get("verified"), (sol_id, "ai_camera", o["device_ref"])
    assert not presets["ip_camera_box"].get("verified")
    compute_opts = {
        o["device_ref"]: o.get("verified")
        for g in presets["ip_camera_box"]["device_groups"]
        if g["id"] == "compute"
        for o in g["options"]
    }
    assert compute_opts == {
        "recomputer_j40": None,
        "recomputer_j30": ["hardware"],
        "recomputer_rk3588": ["hardware"],
        "recomputer_rk3576": None,
    }, (sol_id, compute_opts)

    # HTTP 8080 commissioning interface
    http_8080 = [
        i for i in meta["intro"]["output_interfaces"]
        if i.get("type") == "http" and i.get("port") == 8080
    ]
    assert len(http_8080) == 1
    assert http_8080[0]["endpoint"] == "/healthz"
    assert http_8080[0]["schema_type"] == "json"

    # Pro app contract: require_installed=true, package omitted (no public .sig), per-device sClientId (M1/m3)
    pro_cfg = yaml.safe_load((sol_dir / "devices" / pro_dev).read_text(encoding="utf-8"))
    assert pro_cfg["type"] == "recamera_pro_app"
    assert pro_cfg["recamera_pro_app"]["app_id"] == pro_app_id
    assert pro_cfg["recamera_pro_app"]["require_installed"] is True
    assert "package" not in pro_cfg["recamera_pro_app"]
    assert pro_cfg["ssh"]["port"] == 443 and pro_cfg["ssh"]["default_user"] == "admin"
    mqtt_cfg = pro_cfg["recamera_pro_app"]["config_when"][0]["config"]["dMqtt"]
    client_tpl = mqtt_cfg["sClientId"]
    assert "{{device_name}}" in client_tpl
    cid_a = client_tpl.replace("{{device_name}}", "cam-north")
    cid_b = client_tpl.replace("{{device_name}}", "cam-south")
    assert cid_a != cid_b and cid_a.endswith("cam-north") and cid_b.endswith("cam-south")
    pro_dev_name_input = {i["id"]: i for i in pro_cfg["user_inputs"]}["device_name"]
    assert "unique" in pro_dev_name_input["description"].lower() and "client id" in pro_dev_name_input["description"].lower()
    assert "唯一" in pro_dev_name_input["description_i18n"]["zh"] and "客户端 ID" in pro_dev_name_input["description_i18n"]["zh"]

    # AI Camera Step 2 verification uses HTTPS for reCamera Pro and HTTP for reCamera 2002 (R2 M1)
    pro_verify_name = "verify_face_analysis_pro.yaml" if sol_id == "recamera_face_analysis" else "verify_drowsiness_pro.yaml"
    cam_verify_name = "verify_face_analysis.yaml" if sol_id == "recamera_face_analysis" else "verify_drowsiness.yaml"
    pro_verify_cfg = yaml.safe_load((sol_dir / "devices" / pro_verify_name).read_text(encoding="utf-8"))
    cam_verify_cfg = yaml.safe_load((sol_dir / "devices" / cam_verify_name).read_text(encoding="utf-8"))
    assert pro_verify_cfg["web_dashboard"]["url"] == "https://{{host}}/"
    assert cam_verify_cfg["web_dashboard"]["url"] == "http://{{host}}/"
    for gname in ("guide.md", "guide_zh.md"):
        gtxt = (sol_dir / gname).read_text(encoding="utf-8")
        assert f"config=devices/{pro_verify_name} default=true" in gtxt
        assert f"config=devices/{cam_verify_name}" in gtxt

    # Box verify dashboard defaults to loopback 127.0.0.1 without inherit_host_from (M2)
    verify_name = "verify_face_box.yaml" if sol_id == "recamera_face_analysis" else "verify_drowsiness_box.yaml"
    verify_cfg = yaml.safe_load((sol_dir / "devices" / verify_name).read_text(encoding="utf-8"))
    verify_host = {i["id"]: i for i in verify_cfg["user_inputs"]}["host"]
    assert verify_host["default"] == "127.0.0.1"
    assert "inherit_host_from" not in verify_host

    # Compose files: pinned digests, loopback mosquitto & HTTP 8080 (M2), Jetson LD_LIBRARY_PATH ends with /opt/host-libs
    for sub, expected_img, expected_backend in (
        ("rk", EXPECTED_FACE_RKNN_IMAGE, "rknn"),
        ("jetson", EXPECTED_FACE_TRT_IMAGE, "tensorrt"),
    ):
        cmp_data = yaml.safe_load((sol_dir / f"assets/{sub}/docker-compose.yml").read_text(encoding="utf-8"))
        svc = cmp_data["services"][svc_name]
        assert expected_img in svc["image"]
        assert "localhost/" not in svc["image"]
        assert svc["ports"] == ["${HTTP_BIND_HOST:-127.0.0.1}:8080:8080"]
        assert svc["command"] == ["--mode", mode, "--config", "/app/config/config.json"]
        assert cmp_data["services"]["mosquitto"]["ports"] == ["127.0.0.1:1883:1883"]
        hc = " ".join(svc["healthcheck"]["test"])
        assert expected_backend in hc and f"'{mode}'" in hc and "'ok'" in hc
        if sub == "jetson":
            assert svc["environment"]["LD_LIBRARY_PATH"] == EXPECTED_JETSON_LD_PATH
            assert svc["environment"]["LD_LIBRARY_PATH"].endswith(":/opt/host-libs")

    # Device YAMLs: exact SHA-256 pinning, no {{username}} in run scripts, no fabricated rtsp defaults
    url_re = re.compile(r"https?://[^\s'\"`<>\\)]+")
    for soc in ("rk3576", "rk3588"):
        dev_data = yaml.safe_load((sol_dir / f"devices/{soc}_{rk_suffix}.yaml").read_text(encoding="utf-8"))
        assert dev_data["device_class"] == soc
        rem_inputs = {i["id"]: i for i in dev_data["remote_overrides"]["user_inputs"]}
        assert "default" not in rem_inputs["rtsp_url"] and "default_template" not in rem_inputs["rtsp_url"]
        health_actions = 0
        for scope, phase, act in _iter_actions(dev_data):
            body = act.get("run") or ""
            assert "{{username}}" not in body
            for found_url in url_re.findall(body):
                assert found_url.startswith("http://127.0.0.1:") or found_url == EXPECTED_FACE_DMS_CDN_BASE, (sol_id, soc, found_url)
            if act.get("name", "").startswith(f"Verify {soc.upper()} "):
                for stem in rk_models:
                    fname = f"{stem}.{soc}.fp16.rknn"
                    assert f"{fname} {EXPECTED_RKNN_SHAS[soc][fname]}" in body
            if "127.0.0.1:8080/healthz" in body:
                health_actions += 1
                m_seq = re.search(r"\$\(seq 1 (\d+)\)", body)
                m_max = re.search(r"--connect-timeout (\d+) --max-time (\d+)", body)
                m_sleep = re.search(r"\bsleep (\d+)\b", body)
                assert m_seq and m_max and m_sleep, (sol_id, soc, scope)
                attempts = int(m_seq.group(1))
                max_time = int(m_max.group(2))
                sleep_s = int(m_sleep.group(1))
                assert attempts * (max_time + sleep_s) < act.get("timeout", 0), (sol_id, soc, scope)
        assert health_actions == 2, (sol_id, soc, health_actions)

    jetson_data = yaml.safe_load((sol_dir / "devices" / jetson_dev).read_text(encoding="utf-8"))
    assert jetson_data["device_class"] == "jetson"
    j_health_actions = 0
    for scope, phase, act in _iter_actions(jetson_data):
        body = act.get("run") or ""
        assert "{{username}}" not in body
        if "ONNX models and build TensorRT" in act.get("name", ""):
            for fname in onnx_models:
                assert fname in body and EXPECTED_ONNX_SHAS[fname] in body
        if "127.0.0.1:8080/healthz" in body:
            j_health_actions += 1
            m_seq = re.search(r"\$\(seq 1 (\d+)\)", body)
            m_max = re.search(r"--connect-timeout (\d+) --max-time (\d+)", body)
            m_sleep = re.search(r"\bsleep (\d+)\b", body)
            assert m_seq and m_max and m_sleep, (sol_id, "jetson", scope)
            attempts = int(m_seq.group(1))
            max_time = int(m_max.group(2))
            sleep_s = int(m_sleep.group(1))
            assert attempts * (max_time + sleep_s) < act.get("timeout", 0), (sol_id, "jetson", scope)
    assert j_health_actions == 2, (sol_id, "jetson", j_health_actions)


@pytest.mark.parametrize("soc", ["rk3576", "rk3588"])
def test_face_and_dms_rk_config_writers_and_security(tmp_path: Path, soc: str):
    fake_site = _make_fake_rknnlite(tmp_path)
    stub_bin = _make_stub_bin(
        tmp_path / "bin",
        {"docker": _strict_docker_stub([EXPECTED_FACE_RKNN_IMAGE])},
    )

    # 1. Face Analysis RK
    fa_work = tmp_path / f"fa_{soc}"
    shutil.copytree(REPO_ROOT / "solutions/recamera_face_analysis/assets/rk", fa_work)
    fa_act = _find_action(f"solutions/recamera_face_analysis/devices/{soc}_face_analysis.yaml", f"Configure and stage {soc.upper()} face analysis runtime", remote=False)
    fa_env = {
        **os.environ,
        "PATH": stub_bin,
        "PYTHONPATH": str(fake_site),
        "INPUT_DEVICE_NAME": f"{soc}-face",
        "INPUT_STREAM_ID": "cam1",
        "INPUT_RTSP_URL": "rtsp://admin:pass@192.168.1.64:554/stream1",
        "INPUT_FPS": "5",
        "INPUT_ENABLE_BLUR": "true",
        "INPUT_FACE_IMAGE": EXPECTED_FACE_RKNN_IMAGE,
    }
    res = subprocess.run(["/bin/sh", "-c", fa_act["run"]], cwd=fa_work, env=fa_env, capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    cfg = json.loads((fa_work / "config/config.json").read_text(encoding="utf-8"))
    assert cfg["model"]["accelerator"] == "rknn"
    assert cfg["model"]["yunet_path"] == f"/models/yunet_face_640.{soc}.fp16.rknn"
    assert cfg["model"]["fairface_path"] == f"/models/fairface_r34_224.{soc}.fp16.rknn"
    assert cfg["model"]["privacy_blur"] is True
    assert cfg["mqtt"]["topic"] == f"{soc}-face/attributes/cam1/results"
    assert stat.S_IMODE((fa_work / "config/config.json").stat().st_mode) == 0o600
    assert stat.S_IMODE((fa_work / ".env").stat().st_mode) == 0o600
    fa_env_txt = (fa_work / ".env").read_text(encoding="utf-8")
    assert f"COMPOSE_PROJECT_NAME=recamera_face_analysis_{soc}" in fa_env_txt
    assert "HTTP_BIND_HOST=127.0.0.1" in fa_env_txt

    # Reject non-canonical bool and ambient reserved env vars (including HTTP_BIND_HOST & COMPOSE_PROJECT_NAME)
    assert subprocess.run(["/bin/sh", "-c", fa_act["run"]], cwd=fa_work, env={**fa_env, "INPUT_ENABLE_BLUR": "yes"}, capture_output=True, text=True).returncode != 0
    for reserved in ("FACE_RKNN_IMAGE", "HTTP_BIND_HOST", "COMPOSE_PROJECT_NAME"):
        assert subprocess.run(["/bin/sh", "-c", fa_act["run"]], cwd=fa_work, env={**fa_env, reserved: "override"}, capture_output=True, text=True).returncode != 0

    # 2. Drowsiness RK
    dms_work = tmp_path / f"dms_{soc}"
    shutil.copytree(REPO_ROOT / "solutions/recamera_drowsiness_detection/assets/rk", dms_work)
    dms_act = _find_action(f"solutions/recamera_drowsiness_detection/devices/{soc}_drowsiness.yaml", f"Configure and stage {soc.upper()} drowsiness runtime", remote=False)
    dms_env = {
        **os.environ,
        "PATH": stub_bin,
        "PYTHONPATH": str(fake_site),
        "INPUT_DEVICE_NAME": f"{soc}-dms",
        "INPUT_STREAM_ID": "cab1",
        "INPUT_RTSP_URL": "rtsp://admin:pass@192.168.1.65:554/stream1",
        "INPUT_FPS": "6",
        "INPUT_EAR": "0.18",
        "INPUT_MAR": "0.55",
        "INPUT_DMS_IMAGE": EXPECTED_FACE_RKNN_IMAGE,
    }
    res2 = subprocess.run(["/bin/sh", "-c", dms_act["run"]], cwd=dms_work, env=dms_env, capture_output=True, text=True)
    assert res2.returncode == 0, res2.stderr
    cfg2 = json.loads((dms_work / "config/config.json").read_text(encoding="utf-8"))
    assert cfg2["model"]["accelerator"] == "rknn"
    assert cfg2["model"]["yunet_path"] == f"/models/yunet_face_640.{soc}.fp16.rknn"
    assert cfg2["model"]["facemesh_path"] == f"/models/facemesh_468_192.{soc}.fp16.rknn"
    assert cfg2["model"]["headpose_path"] == f"/models/sixdrepnet_224.{soc}.fp16.rknn"
    assert cfg2["model"]["drowsiness_thresholds"]["ear_threshold"] == pytest.approx(0.18)
    assert cfg2["model"]["drowsiness_thresholds"]["mar_threshold"] == pytest.approx(0.55)
    assert cfg2["mqtt"]["topic"] == f"{soc}-dms/drowsiness/cab1/results"
    assert stat.S_IMODE((dms_work / "config/config.json").stat().st_mode) == 0o600
    assert stat.S_IMODE((dms_work / ".env").stat().st_mode) == 0o600
    dms_env_txt = (dms_work / ".env").read_text(encoding="utf-8")
    assert f"COMPOSE_PROJECT_NAME=recamera_drowsiness_detection_{soc}" in dms_env_txt
    assert "HTTP_BIND_HOST=127.0.0.1" in dms_env_txt

    # Reject bad EAR/MAR and ambient reserved env vars
    assert subprocess.run(["/bin/sh", "-c", dms_act["run"]], cwd=dms_work, env={**dms_env, "INPUT_EAR": "0.99"}, capture_output=True, text=True).returncode != 0
    for reserved in ("DMS_RKNN_IMAGE", "HTTP_BIND_HOST", "COMPOSE_PROJECT_NAME"):
        assert subprocess.run(["/bin/sh", "-c", dms_act["run"]], cwd=dms_work, env={**dms_env, reserved: "override"}, capture_output=True, text=True).returncode != 0


def test_face_and_dms_jetson_config_writers_and_export_hygiene(tmp_path: Path):
    stub_bin = _make_stub_bin(
        tmp_path / "bin",
        {"docker": _strict_docker_stub([EXPECTED_FACE_TRT_IMAGE], allow_probe=False)},
    )

    # 1. Jetson Face Analysis config writer
    fa_work = tmp_path / "fa_jetson"
    shutil.copytree(REPO_ROOT / "solutions/recamera_face_analysis/assets/jetson", fa_work)
    fa_act = _find_action("solutions/recamera_face_analysis/devices/jetson_face_analysis.yaml", "Configure Jetson face analysis runtime", remote=False)
    fa_env = {
        **os.environ,
        "PATH": stub_bin,
        "INPUT_DEVICE_NAME": "j30-face",
        "INPUT_STREAM_ID": "cam1",
        "INPUT_RTSP_URL": "rtsp://admin:pass@192.168.1.64:554/stream1",
        "INPUT_FPS": "5",
        "INPUT_ENABLE_BLUR": "false",
        "INPUT_FACE_IMAGE": EXPECTED_FACE_TRT_IMAGE,
    }
    res = subprocess.run(["/bin/sh", "-c", fa_act["run"]], cwd=fa_work, env=fa_env, capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    cfg = json.loads((fa_work / "config/config.json").read_text(encoding="utf-8"))
    assert cfg["model"]["accelerator"] == "tensorrt"
    assert cfg["model"]["yunet_path"] == "/models/yunet_face_640.engine"
    assert cfg["model"]["fairface_path"] == "/models/fairface_r34_224.engine"
    assert cfg["model"]["privacy_blur"] is False
    assert stat.S_IMODE((fa_work / "config/config.json").stat().st_mode) == 0o600
    assert stat.S_IMODE((fa_work / ".env").stat().st_mode) == 0o600
    fa_j_env = (fa_work / ".env").read_text(encoding="utf-8")
    assert "COMPOSE_PROJECT_NAME=recamera_face_analysis_jetson" in fa_j_env
    assert "HTTP_BIND_HOST=127.0.0.1" in fa_j_env
    for reserved in ("FACE_TRT_IMAGE", "HTTP_BIND_HOST", "COMPOSE_PROJECT_NAME"):
        assert subprocess.run(["/bin/sh", "-c", fa_act["run"]], cwd=fa_work, env={**fa_env, reserved: "override"}, capture_output=True, text=True).returncode != 0

    # 2. Jetson Drowsiness config writer
    dms_work = tmp_path / "dms_jetson"
    shutil.copytree(REPO_ROOT / "solutions/recamera_drowsiness_detection/assets/jetson", dms_work)
    dms_act = _find_action("solutions/recamera_drowsiness_detection/devices/jetson_drowsiness.yaml", "Configure Jetson drowsiness runtime", remote=False)
    dms_env = {
        **os.environ,
        "PATH": stub_bin,
        "INPUT_DEVICE_NAME": "j30-dms",
        "INPUT_STREAM_ID": "cab1",
        "INPUT_RTSP_URL": "rtsp://admin:pass@192.168.1.65:554/stream1",
        "INPUT_FPS": "5",
        "INPUT_EAR": "0.25",
        "INPUT_MAR": "0.75",
        "INPUT_DMS_IMAGE": EXPECTED_FACE_TRT_IMAGE,
    }
    res2 = subprocess.run(["/bin/sh", "-c", dms_act["run"]], cwd=dms_work, env=dms_env, capture_output=True, text=True)
    assert res2.returncode == 0, res2.stderr
    cfg2 = json.loads((dms_work / "config/config.json").read_text(encoding="utf-8"))
    assert cfg2["model"]["accelerator"] == "tensorrt"
    assert cfg2["model"]["yunet_path"] == "/models/yunet_face_640.engine"
    assert cfg2["model"]["facemesh_path"] == "/models/facemesh_468_192.engine"
    assert cfg2["model"]["headpose_path"] == "/models/sixdrepnet_224.engine"
    assert cfg2["model"]["drowsiness_thresholds"]["ear_threshold"] == pytest.approx(0.25)
    assert cfg2["model"]["drowsiness_thresholds"]["mar_threshold"] == pytest.approx(0.75)
    dms_j_env = (dms_work / ".env").read_text(encoding="utf-8")
    assert "COMPOSE_PROJECT_NAME=recamera_drowsiness_detection_jetson" in dms_j_env
    assert "HTTP_BIND_HOST=127.0.0.1" in dms_j_env
    for reserved in ("DMS_TRT_IMAGE", "HTTP_BIND_HOST", "COMPOSE_PROJECT_NAME"):
        assert subprocess.run(["/bin/sh", "-c", dms_act["run"]], cwd=dms_work, env={**dms_env, reserved: "override"}, capture_output=True, text=True).returncode != 0

    # 3. solutionctl export excludes .env, config.json, .staged, and models/*
    for sol_id in ("recamera_face_analysis", "recamera_drowsiness_detection"):
        sol_copy = tmp_path / f"exp_{sol_id}"
        shutil.copytree(REPO_ROOT / "solutions" / sol_id, sol_copy)
        for sub in ("rk", "jetson"):
            (sol_copy / f"assets/{sub}/.env").write_text("SECRET=1\n", encoding="utf-8")
            (sol_copy / f"assets/{sub}/config/config.json").write_text('{"uri":"rtsp://secret"}\n', encoding="utf-8")
            (sol_copy / f"assets/{sub}/models").mkdir(exist_ok=True)
            (sol_copy / f"assets/{sub}/models/m.bin").write_bytes(b"bin")
        (sol_copy / "assets/rk/.staged/rknnsite-123").mkdir(parents=True)
        (sol_copy / "assets/rk/.staged/rknnsite-123/x.py").write_text("x\n", encoding="utf-8")
        out_zip = tmp_path / f"{sol_id}.zip"
        export_cmd._create_zip(sol_copy, out_zip)
        with zipfile.ZipFile(out_zip) as zf:
            names = set(zf.namelist())
        for sub in ("rk", "jetson"):
            assert f"assets/{sub}/.env" not in names
            assert f"assets/{sub}/config/config.json" not in names
            assert not any(n.startswith(f"assets/{sub}/models/") for n in names)
        assert not any(n.startswith("assets/rk/.staged/") for n in names)


def test_face_and_dms_model_base_url_rejects_bad_urls_without_cdn_fallback(tmp_path: Path):
    stub_bin = _make_stub_bin(
        tmp_path / "fail_curl",
        {"curl": 'echo "UNEXPECTED_CURL: $*" >&2; exit 99'},
    )
    bad_urls = (
        "/",
        "   ",
        "https://mirror.example:0/models",
        "ftp://mirror.example/models",
        "https://mirror.example/models?token=abc",
        "https://mirror.example/models#release",
        "https://mirror.example/models?",
        "https://mirror.example/models#",
    )
    cases = [
        ("solutions/recamera_face_analysis/devices/rk3576_face_analysis.yaml", "Verify RK3576 face analysis RKNN models", "solutions/recamera_face_analysis/assets/rk", "/home/$INPUT_USERNAME/recamera-face-rk3576/rk3576_face_analysis"),
        ("solutions/recamera_face_analysis/devices/rk3588_face_analysis.yaml", "Verify RK3588 face analysis RKNN models", "solutions/recamera_face_analysis/assets/rk", "/home/$INPUT_USERNAME/recamera-face-rk3588/rk3588_face_analysis"),
        ("solutions/recamera_face_analysis/devices/jetson_face_analysis.yaml", "Verify face analysis ONNX models and build TensorRT FP16 engines", "solutions/recamera_face_analysis/assets/jetson", "/home/$INPUT_USERNAME/recamera-face-jetson/jetson_face_analysis"),
        ("solutions/recamera_drowsiness_detection/devices/rk3576_drowsiness.yaml", "Verify RK3576 drowsiness RKNN models", "solutions/recamera_drowsiness_detection/assets/rk", "/home/$INPUT_USERNAME/recamera-dms-rk3576/rk3576_drowsiness"),
        ("solutions/recamera_drowsiness_detection/devices/rk3588_drowsiness.yaml", "Verify RK3588 drowsiness RKNN models", "solutions/recamera_drowsiness_detection/assets/rk", "/home/$INPUT_USERNAME/recamera-dms-rk3588/rk3588_drowsiness"),
        ("solutions/recamera_drowsiness_detection/devices/jetson_drowsiness.yaml", "Verify drowsiness ONNX models and build TensorRT FP16 engines", "solutions/recamera_drowsiness_detection/assets/jetson", "/home/$INPUT_USERNAME/recamera-dms-jetson/jetson_drowsiness"),
    ]
    for yaml_rel, act_name, assets_rel, remote_wd in cases:
        for remote_flag in (False, True):
            workdir = tmp_path / f"{Path(yaml_rel).stem}_{remote_flag}"
            shutil.copytree(REPO_ROOT / assets_rel, workdir)
            act = _find_action(yaml_rel, act_name, remote=remote_flag)
            script = act["run"].replace(remote_wd, str(workdir)) if remote_flag else act["run"]
            for bad in bad_urls:
                res = subprocess.run(
                    ["/bin/sh", "-c", script],
                    cwd=workdir,
                    env={**os.environ, "PATH": stub_bin, "INPUT_USERNAME": "recomputer", "INPUT_MODEL_BASE_URL": bad},
                    capture_output=True,
                    text=True,
                )
                assert res.returncode != 0, (yaml_rel, remote_flag, bad)
                assert "UNEXPECTED_CURL" not in res.stderr
                assert "model_base_url" in res.stderr.lower()


def test_face_and_dms_port_check_loopback_8080_and_1883(tmp_path: Path):
    """Verify M2: Face/DMS port check treats 8080 and 1883 as loopback-bound (LAN-only non-conflict, loopback conflict)."""
    for yaml_rel in (
        "solutions/recamera_face_analysis/devices/rk3588_face_analysis.yaml",
        "solutions/recamera_drowsiness_detection/devices/jetson_drowsiness.yaml",
    ):
        act = _find_action(yaml_rel, "Check ports 8080 and 1883 are free", remote=False)
        tcp4 = tmp_path / f"{Path(yaml_rel).stem}_tcp4"
        tcp6 = tmp_path / f"{Path(yaml_rel).stem}_tcp6"
        script = act["run"].replace("/proc/net/tcp6", str(tcp6)).replace("/proc/net/tcp", str(tcp4))
        stub_bin = _make_stub_bin(tmp_path / f"bin_{Path(yaml_rel).stem}", {"docker": "exit 0"})
        env = {**os.environ, "PATH": stub_bin}

        # LAN-only 192.168.1.60:8080 (1F90) and 192.168.1.60:1883 (075B) should NOT conflict with 127.0.0.1 bindings
        tcp4.write_text(
            "  sl  local_address rem_address   st\n"
            "   0: 3C01A8C0:1F90 00000000:0000 0A\n"
            "   1: 3C01A8C0:075B 00000000:0000 0A\n",
            encoding="utf-8",
        )
        tcp6.write_text("  sl  local_address rem_address   st\n", encoding="utf-8")
        assert subprocess.run(["/bin/sh", "-c", script], env=env, capture_output=True, text=True).returncode == 0

        # Loopback 127.0.0.1:8080 MUST conflict
        tcp4.write_text(
            "  sl  local_address rem_address   st\n"
            "   0: 0100007F:1F90 00000000:0000 0A\n",
            encoding="utf-8",
        )
        assert subprocess.run(["/bin/sh", "-c", script], env=env, capture_output=True, text=True).returncode != 0


def test_face_and_dms_remote_actions_username_and_reserved_env_guards(tmp_path: Path):
    """Verify m6: remote=True verify and configure actions enforce username regex and reserved env guards before writing files."""
    fake_site = _make_fake_rknnlite(tmp_path)
    stub_bin = _make_stub_bin(
        tmp_path / "remote_bin",
        {
            "docker": _strict_docker_stub([EXPECTED_FACE_RKNN_IMAGE, EXPECTED_FACE_TRT_IMAGE]),
            "curl": 'echo "UNEXPECTED_CURL: $*" >&2; exit 99',
        },
    )
    cases = [
        (
            "solutions/recamera_face_analysis/devices/rk3588_face_analysis.yaml",
            "Verify RK3588 face analysis RKNN models",
            "Configure and stage RK3588 face analysis runtime",
            "solutions/recamera_face_analysis/assets/rk",
            "/home/$INPUT_USERNAME/recamera-face-rk3588/rk3588_face_analysis",
            "FACE_RKNN_IMAGE",
            {
                "INPUT_DEVICE_NAME": "rk3588-face",
                "INPUT_STREAM_ID": "cam1",
                "INPUT_RTSP_URL": "rtsp://admin:pass@192.168.1.64:554/stream1",
                "INPUT_FPS": "5",
                "INPUT_ENABLE_BLUR": "true",
                "INPUT_FACE_IMAGE": EXPECTED_FACE_RKNN_IMAGE,
            },
        ),
        (
            "solutions/recamera_face_analysis/devices/jetson_face_analysis.yaml",
            "Verify face analysis ONNX models and build TensorRT FP16 engines",
            "Configure Jetson face analysis runtime",
            "solutions/recamera_face_analysis/assets/jetson",
            "/home/$INPUT_USERNAME/recamera-face-jetson/jetson_face_analysis",
            "FACE_TRT_IMAGE",
            {
                "INPUT_DEVICE_NAME": "j30-face",
                "INPUT_STREAM_ID": "cam1",
                "INPUT_RTSP_URL": "rtsp://admin:pass@192.168.1.64:554/stream1",
                "INPUT_FPS": "5",
                "INPUT_ENABLE_BLUR": "true",
                "INPUT_FACE_IMAGE": EXPECTED_FACE_TRT_IMAGE,
            },
        ),
        (
            "solutions/recamera_drowsiness_detection/devices/rk3576_drowsiness.yaml",
            "Verify RK3576 drowsiness RKNN models",
            "Configure and stage RK3576 drowsiness runtime",
            "solutions/recamera_drowsiness_detection/assets/rk",
            "/home/$INPUT_USERNAME/recamera-dms-rk3576/rk3576_drowsiness",
            "DMS_RKNN_IMAGE",
            {
                "INPUT_DEVICE_NAME": "rk3576-dms",
                "INPUT_STREAM_ID": "cab1",
                "INPUT_RTSP_URL": "rtsp://admin:pass@192.168.1.65:554/stream1",
                "INPUT_FPS": "5",
                "INPUT_EAR": "0.21",
                "INPUT_MAR": "0.65",
                "INPUT_DMS_IMAGE": EXPECTED_FACE_RKNN_IMAGE,
            },
        ),
        (
            "solutions/recamera_drowsiness_detection/devices/jetson_drowsiness.yaml",
            "Verify drowsiness ONNX models and build TensorRT FP16 engines",
            "Configure Jetson drowsiness runtime",
            "solutions/recamera_drowsiness_detection/assets/jetson",
            "/home/$INPUT_USERNAME/recamera-dms-jetson/jetson_drowsiness",
            "DMS_TRT_IMAGE",
            {
                "INPUT_DEVICE_NAME": "j30-dms",
                "INPUT_STREAM_ID": "cab1",
                "INPUT_RTSP_URL": "rtsp://admin:pass@192.168.1.65:554/stream1",
                "INPUT_FPS": "5",
                "INPUT_EAR": "0.21",
                "INPUT_MAR": "0.65",
                "INPUT_DMS_IMAGE": EXPECTED_FACE_TRT_IMAGE,
            },
        ),
    ]
    for yaml_rel, verify_name, cfg_name, assets_rel, remote_wd, img_var, extra_env in cases:
        workdir = tmp_path / f"rem_{Path(yaml_rel).stem}"
        shutil.copytree(REPO_ROOT / assets_rel, workdir)
        verify_script = _find_action(yaml_rel, verify_name, remote=True)["run"].replace(remote_wd, str(workdir))
        cfg_script = _find_action(yaml_rel, cfg_name, remote=True)["run"].replace(remote_wd, str(workdir))
        base_env = {**os.environ, "PATH": stub_bin, "PYTHONPATH": str(fake_site), "INPUT_USERNAME": "recomputer", **extra_env}

        for bad_user in ("bad;user", "..", ".hidden"):
            r_v = subprocess.run(["/bin/sh", "-c", verify_script], env={**base_env, "INPUT_USERNAME": bad_user}, capture_output=True, text=True)
            assert r_v.returncode != 0 and "username" in r_v.stderr.lower() and "invalid" in r_v.stderr.lower(), (yaml_rel, "verify", bad_user, r_v.stderr)
            r_c = subprocess.run(["/bin/sh", "-c", cfg_script], env={**base_env, "INPUT_USERNAME": bad_user}, capture_output=True, text=True)
            assert r_c.returncode != 0 and "username" in r_c.stderr.lower() and "invalid" in r_c.stderr.lower(), (yaml_rel, "cfg", bad_user, r_c.stderr)

        for reserved in (img_var, "HTTP_BIND_HOST", "COMPOSE_PROJECT_NAME"):
            r_res = subprocess.run(["/bin/sh", "-c", cfg_script], env={**base_env, reserved: "evil"}, capture_output=True, text=True)
            assert r_res.returncode != 0, (yaml_rel, reserved)

        assert not (workdir / ".env").exists()
        assert not (workdir / "config/config.json").exists()

        r_ok = subprocess.run(["/bin/sh", "-c", cfg_script], env=base_env, capture_output=True, text=True)
        assert r_ok.returncode == 0, (yaml_rel, r_ok.stderr)
        assert (workdir / ".env").is_file() and (workdir / "config/config.json").is_file()


@pytest.mark.parametrize(
    "yaml_rel,act_name,assets_rel,model_specs",
    [
        (
            "solutions/recamera_face_analysis/devices/jetson_face_analysis.yaml",
            "Verify face analysis ONNX models and build TensorRT FP16 engines",
            "solutions/recamera_face_analysis/assets/jetson",
            [
                ("yunet_face_640.onnx", "yunet_face_640.engine", EXPECTED_ONNX_SHAS["yunet_face_640.onnx"]),
                ("fairface_r34_224.onnx", "fairface_r34_224.engine", EXPECTED_ONNX_SHAS["fairface_r34_224.onnx"]),
            ],
        ),
        (
            "solutions/recamera_drowsiness_detection/devices/jetson_drowsiness.yaml",
            "Verify drowsiness ONNX models and build TensorRT FP16 engines",
            "solutions/recamera_drowsiness_detection/assets/jetson",
            [
                ("yunet_face_640.onnx", "yunet_face_640.engine", EXPECTED_ONNX_SHAS["yunet_face_640.onnx"]),
                ("facemesh_468_192.onnx", "facemesh_468_192.engine", EXPECTED_ONNX_SHAS["facemesh_468_192.onnx"]),
                ("sixdrepnet_224.onnx", "sixdrepnet_224.engine", EXPECTED_ONNX_SHAS["sixdrepnet_224.onnx"]),
            ],
        ),
    ],
)
def test_face_and_dms_jetson_engine_cache_provenance_and_rebuild(
    tmp_path: Path,
    yaml_rel: str,
    act_name: str,
    assets_rel: str,
    model_specs: list[tuple[str, str, str]],
):
    """Verify m7: Jetson TRT build/cache/deserialization/stale-metadata/failed-rebuild preservation for Face & DMS."""
    workdir = tmp_path / Path(yaml_rel).stem
    shutil.copytree(REPO_ROOT / assets_rel, workdir)
    models_dir = workdir / "models"
    models_dir.mkdir(exist_ok=True)

    tegra_file = tmp_path / "nv_tegra_release"
    tegra_file.write_text("# R36 (release), REVISION: 4.3\n", encoding="utf-8")

    host_trt_pkg = tmp_path / "host_dist_packages" / "tensorrt"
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

    rogue_trt_site = tmp_path / "rogue_site"
    (rogue_trt_site / "tensorrt").mkdir(parents=True)
    (rogue_trt_site / "tensorrt/__init__.py").write_text(
        "__version__ = '99.9.9'\n"
        "class Logger:\n"
        "    ERROR = 1\n"
        "    def __init__(self, level): pass\n"
        "class Runtime:\n"
        "    def __init__(self, logger): pass\n"
        "    def deserialize_cuda_engine(self, blob): return object()\n",
        encoding="utf-8",
    )

    build_log = tmp_path / f"{Path(yaml_rel).stem}_trtexec.log"
    fake_trtexec = tmp_path / f"{Path(yaml_rel).stem}_trtexec"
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

    script = (
        _find_action(yaml_rel, act_name, remote=False)["run"]
        .replace("/etc/nv_tegra_release", str(tegra_file))
        .replace("/usr/src/tensorrt/bin/trtexec", str(fake_trtexec))
        .replace("/usr/lib/python3.10/dist-packages/tensorrt", str(host_trt_pkg))
    )
    for onnx_name, _eng_name, real_sha in model_specs:
        raw = f"fake-onnx-{onnx_name}".encode("utf-8")
        (models_dir / onnx_name).write_bytes(raw)
        script = script.replace(real_sha, hashlib.sha256(raw).hexdigest())

    env = {**os.environ, "PYTHONPATH": str(rogue_trt_site), "INPUT_MODEL_BASE_URL": ""}
    first_eng = models_dir / model_specs[0][1]
    first_meta = models_dir / f"{model_specs[0][1]}.meta.json"

    # 1. Fresh build compiles every model and binds to host TRT 10.3.0
    r1 = subprocess.run(["/bin/sh", "-c", script], cwd=workdir, env=env, capture_output=True, text=True)
    assert r1.returncode == 0, r1.stderr
    assert len(build_log.read_text(encoding="utf-8").splitlines()) == len(model_specs)
    meta = json.loads(first_meta.read_text(encoding="utf-8"))
    assert meta["trt_version"] == "10.3.0"

    # 2. Cache hit skips trtexec
    build_log.write_text("", encoding="utf-8")
    r2 = subprocess.run(["/bin/sh", "-c", script], cwd=workdir, env=env, capture_output=True, text=True)
    assert r2.returncode == 0, r2.stderr
    assert build_log.read_text(encoding="utf-8") == ""

    # 3. Corrupted cached engine with matching digest triggers exactly 1 rebuild
    bad_blob = b"CORRUPT_ENGINE_WITH_MATCHING_SHA"
    first_eng.write_bytes(bad_blob)
    meta_bad = dict(meta)
    meta_bad["engine_sha256"] = hashlib.sha256(bad_blob).hexdigest()
    first_meta.write_text(json.dumps(meta_bad), encoding="utf-8")
    r3 = subprocess.run(["/bin/sh", "-c", script], cwd=workdir, env=env, capture_output=True, text=True)
    assert r3.returncode == 0, r3.stderr
    assert len(build_log.read_text(encoding="utf-8").splitlines()) == 1
    good_bytes = first_eng.read_bytes()
    assert good_bytes.startswith(b"VALID_TRT_10_3:")

    # 4. Stale metadata triggers rebuild; failed rebuild preserves existing good engine bytes
    meta_stale = json.loads(first_meta.read_text(encoding="utf-8"))
    meta_stale["trt_version"] = "8.5.2"
    first_meta.write_text(json.dumps(meta_stale), encoding="utf-8")
    r4 = subprocess.run(
        ["/bin/sh", "-c", script],
        cwd=workdir,
        env={**env, "FAKE_TRTEXEC_EMIT_BAD": "1"},
        capture_output=True,
        text=True,
    )
    assert r4.returncode != 0
    assert "deserialization" in r4.stderr.lower()
    assert first_eng.read_bytes() == good_bytes

    # 5. Missing engine + bad trtexec output fails and leaves no engine behind
    first_eng.unlink()
    r5 = subprocess.run(
        ["/bin/sh", "-c", script],
        cwd=workdir,
        env={**env, "FAKE_TRTEXEC_EMIT_BAD": "1"},
        capture_output=True,
        text=True,
    )
    assert r5.returncode != 0
    assert not first_eng.exists()


@pytest.mark.parametrize(
    "yaml_rel,act_name,good_payload",
    [
        (
            "solutions/recamera_face_analysis/devices/rk3576_face_analysis.yaml",
            "Verify face analysis commissioning service is healthy",
            {"status": "ok", "backend": "rknn", "mode": "attributes"},
        ),
        (
            "solutions/recamera_face_analysis/devices/rk3588_face_analysis.yaml",
            "Verify face analysis commissioning service is healthy",
            {"status": "ok", "backend": "rknn", "mode": "attributes"},
        ),
        (
            "solutions/recamera_face_analysis/devices/jetson_face_analysis.yaml",
            "Verify face analysis commissioning service is healthy",
            {"status": "ok", "backend": "tensorrt", "mode": "attributes"},
        ),
        (
            "solutions/recamera_drowsiness_detection/devices/rk3576_drowsiness.yaml",
            "Verify drowsiness commissioning service is healthy",
            {"status": "ok", "backend": "rknn", "mode": "drowsiness"},
        ),
        (
            "solutions/recamera_drowsiness_detection/devices/rk3588_drowsiness.yaml",
            "Verify drowsiness commissioning service is healthy",
            {"status": "ok", "backend": "rknn", "mode": "drowsiness"},
        ),
        (
            "solutions/recamera_drowsiness_detection/devices/jetson_drowsiness.yaml",
            "Verify drowsiness commissioning service is healthy",
            {"status": "ok", "backend": "tensorrt", "mode": "drowsiness"},
        ),
        (
            "solutions/recamera_ocr_reader/devices/rk3576_ocr.yaml",
            "Verify OCR commissioning service is healthy",
            {"status": "ok", "backend": "rknn"},
        ),
        (
            "solutions/recamera_ocr_reader/devices/rk3588_ocr.yaml",
            "Verify OCR commissioning service is healthy",
            {"status": "ok", "backend": "rknn"},
        ),
        (
            "solutions/recamera_ocr_reader/devices/jetson_ocr.yaml",
            "Verify OCR commissioning service is healthy",
            {"status": "ok", "backend": "tensorrt"},
        ),
    ],
)
def test_box_healthz_polling_rejects_partial_curl_error_and_retries_until_ready(
    tmp_path: Path,
    yaml_rel: str,
    act_name: str,
    good_payload: dict,
):
    """Verify R3 Major fix: curl exit-28 with valid JSON stdout MUST fail, and non-ready JSON retries until ready."""
    good_json = json.dumps(good_payload)
    starting_json = json.dumps({**good_payload, "status": "starting"})
    for remote_flag in (False, True):
        act = _find_action(yaml_rel, act_name, remote=remote_flag)

        # Case 1: curl writes valid JSON but exits 28 on every attempt -> MUST fail (no false success)
        stub_fail = _make_stub_bin(
            tmp_path / f"bin_fail_{Path(yaml_rel).stem}_{remote_flag}",
            {
                "curl": f"printf '%s' '{good_json}'; exit 28",
                "sleep": "exit 0",
            },
        )
        r_fail = subprocess.run(
            ["/bin/sh", "-c", act["run"]],
            env={**os.environ, "PATH": stub_fail},
            capture_output=True,
            text=True,
        )
        assert r_fail.returncode != 0, (yaml_rel, remote_flag, r_fail.stdout, r_fail.stderr)

        # Case 2: attempt 1 returns starting JSON (exit 0), attempt 2 returns ready JSON (exit 0) -> MUST retry and succeed
        counter = tmp_path / f"cnt_{Path(yaml_rel).stem}_{remote_flag}"
        counter.write_text("0", encoding="utf-8")
        stub_retry = _make_stub_bin(
            tmp_path / f"bin_retry_{Path(yaml_rel).stem}_{remote_flag}",
            {
                "curl": (
                    f'n=$(cat "{counter}"); n=$((n + 1)); echo "$n" > "{counter}"\n'
                    f'if [ "$n" -eq 1 ]; then printf \'%s\' \'{starting_json}\'; exit 0; fi\n'
                    f'printf \'%s\' \'{good_json}\'; exit 0'
                ),
                "sleep": "exit 0",
            },
        )
        r_retry = subprocess.run(
            ["/bin/sh", "-c", act["run"]],
            env={**os.environ, "PATH": stub_retry},
            capture_output=True,
            text=True,
        )
        assert r_retry.returncode == 0, (yaml_rel, remote_flag, r_retry.stdout, r_retry.stderr)
        assert int(counter.read_text(encoding="utf-8").strip()) == 2
