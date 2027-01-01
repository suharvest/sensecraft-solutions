"""Contract and behavioral regression tests for RK3576/RK3588/reCamera Pro vision expansions."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
from pathlib import Path

import yaml

from solutionctl.commands import validate

REPO_ROOT = Path(__file__).resolve().parents[3]
SPEC_DIR = REPO_ROOT / "spec"


def _iter_actions(dev_data: dict):
    for scope_name, container in (
        ("local", dev_data.get("actions") or {}),
        ("remote", (dev_data.get("remote_overrides") or {}).get("actions") or {}),
    ):
        for phase, items in container.items():
            for action in items or []:
                yield scope_name, phase, action


def _find_action(rel_path: str, action_name: str, remote: bool = False) -> dict:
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


def _make_stepping_date_script(tick_file: Path, step: int = 50) -> str:
    tick_file.parent.mkdir(parents=True, exist_ok=True)
    tick_file.write_text("1000\n", encoding="utf-8")
    return f'v=$(cat "{tick_file}"); echo $((v + {step})) > "{tick_file}"; echo "$v"'


def _make_fake_rknnlite(base: Path) -> Path:
    site = base / "fake_rknnlite_site"
    (site / "rknnlite").mkdir(parents=True, exist_ok=True)
    (site / "rknnlite/__init__.py").write_text("# stub rknnlite\n", encoding="utf-8")
    return site


def _make_fake_mpp_libs(base: Path) -> Path:
    root = base / "fake_mpp_libs"
    root.mkdir(parents=True, exist_ok=True)
    for lib_name in (
        "libgstrockchipmpp.so",
        "libgstvideoparsersbad.so",
        "librockchip_mpp.so.1",
        "libgstcodecparsers-1.0.so.0",
        "librga.so.2",
    ):
        (root / lib_name).write_bytes(b"ELF-stub")
    return root


def _copy_rk_assets(src: Path, dst: Path) -> None:
    """Copy immutable RK deployment assets while ignoring any local-deploy runtime files in a developer checkout."""
    shutil.copytree(
        src,
        dst,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(".env", ".staged", ".tmp.*", "config.json", "calibration.state.json", "deployment.state.json", "models", "data"),
    )
    # The shared tool: next to rk/ for a deployment on the same computer, sent into the folder over SSH.
    for folder in (dst.parent, dst):
        shutil.copy(src.parent / "station_config.py", folder)


def _compute_tree_digest(root: Path) -> str:
    h = hashlib.sha256()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        filenames.sort()
        h.update(os.path.relpath(dirpath, root).encode("utf-8") + b"\0")
        for fname in filenames:
            fpath = os.path.join(dirpath, fname)
            h.update(fname.encode("utf-8") + b"\0")
            if os.path.islink(fpath):
                h.update(b"L:" + os.readlink(fpath).encode("utf-8") + b"\0")
            else:
                with open(fpath, "rb") as fh:
                    h.update(fh.read())
                h.update(b"\0")
    return h.hexdigest()[:12]


def test_vision_expand_industrial_and_security_contract():
    """Verify RK3576/RK3588/reCamera Pro expansions enforce artifact, security, template, and runtime contracts."""
    checks = [
        (
            "edge_security",
            "single_box",
            "compute",
            {"recomputer_rk3576"},
            ["devices/rk3576_detector.yaml"],
        ),
        (
            "edge_inspection_assembly",
            "ip_camera_box",
            "compute",
            {"recomputer_rk3588", "recomputer_rk3576"},
            ["devices/rk3588_assembly.yaml", "devices/rk3576_assembly.yaml"],
        ),
        (
            "edge_inspection_surface",
            "ip_camera_box",
            "compute",
            {"recomputer_rk3588", "recomputer_rk3576"},
            ["devices/rk3588_inspection.yaml", "devices/rk3576_inspection.yaml"],
        ),
        (
            "edge_inspection_surface",
            "recamera_pro",
            "compute",
            {"recamera_pro"},
            ["devices/recamera_pro_inspection.yaml", "devices/verify_recamera_pro_inspection.yaml"],
        ),
    ]

    expected_rknn_image = (
        "sensecraft-missionpack.seeed.cn/solution/edge-inspection-rknn:0.2.3"
        "@sha256:a0d09635a12b124d70f1e833beb6eea3758559d355fdba39159add9b00195168"
    )
    expected_shas = {
        ("edge_inspection_assembly", "devices/rk3576_assembly.yaml"): (
            "95f6e7a94d488f86dc1182596efffb02a3b55d9a6db5f01368da41acedf01170",
            "https://sensecraft-statics.seeed.cc/solution-app/edge_inspection_assembly/models/yolox_tiny_deeppcb6.rk3576.int8.calib64.normal.rknn",
        ),
        ("edge_inspection_assembly", "devices/rk3588_assembly.yaml"): (
            "7a3128e24d7cc04ae69d296d71ad7f3e8ee12acf72e87061c13477da68689e60",
            "https://sensecraft-statics.seeed.cc/solution-app/edge_inspection_assembly/models/yolox_tiny_deeppcb6.rk3588.int8.calib64.normal.rknn",
        ),
        ("edge_inspection_surface", "devices/rk3576_inspection.yaml"): (
            "5cb9f4b39457298ca65ff819696c43a845b4b44c6899ca8f3f231f0d92499978",
            "https://sensecraft-statics.seeed.cc/solution-app/edge_inspection_surface/models/yolox_tiny_neu6.rk3576.int8.calib64.normal.rknn",
        ),
        ("edge_inspection_surface", "devices/rk3588_inspection.yaml"): (
            "a71ac7802f789e706e7ab4db2994fdb87c6e1570c5bb0c8c30242370ef0a18e4",
            "https://sensecraft-statics.seeed.cc/solution-app/edge_inspection_surface/models/yolox_tiny_neu6.rk3588.int8.calib64.normal.rknn",
        ),
    }

    url_re = re.compile(r"https?://[^\s'\"`<>)]+")

    for sol_id, preset_id, group_id, new_refs, dev_files in checks:
        sol_dir = REPO_ROOT / "solutions" / sol_id
        assert validate.run(str(sol_dir), spec_dir=str(SPEC_DIR)) == 0, sol_id
        meta = yaml.safe_load((sol_dir / "solution.yaml").read_text(encoding="utf-8"))
        presets = {p["id"]: p for p in meta["intro"]["presets"]}
        assert preset_id in presets, (sol_id, preset_id)
        pr = presets[preset_id]
        assert "hardware" not in (pr.get("verified") or []), (sol_id, preset_id)
        groups = {g["id"]: g for g in pr["device_groups"]}
        opts_by_ref = {o["device_ref"]: o for o in groups[group_id]["options"]}
        verified_hw_refs = {
            ("edge_security", "single_box"): {"recomputer_rk3576"},
            ("edge_inspection_assembly", "ip_camera_box"): {"recomputer_rk3588", "recomputer_rk3576"},
            ("edge_inspection_surface", "ip_camera_box"): {"recomputer_rk3588", "recomputer_rk3576"},
        }.get((sol_id, preset_id), set())
        for ref in new_refs:
            assert ref in opts_by_ref, (sol_id, preset_id, ref)
            if ref in verified_hw_refs:
                assert opts_by_ref[ref].get("verified") == ["hardware"], (sol_id, preset_id, ref)
            else:
                assert "hardware" not in (opts_by_ref[ref].get("verified") or []), (sol_id, preset_id, ref)

        for rel in dev_files:
            dev_path = sol_dir / rel
            assert dev_path.is_file(), dev_path
            dev_data = yaml.safe_load(dev_path.read_text(encoding="utf-8"))
            expected_meta = expected_shas.get((sol_id, rel))
            # Never declare unconditional `files:` SFTP fetch on RK targets: pre-staged air-gapped boards and
            # internal `model_url` mirrors must work even when the provisioning host cannot reach the public CDN.
            assert not dev_data.get("files"), (sol_id, rel, "must not declare unconditional files: fetch that blocks offline/mirror SSH deploy")

            sha_by_scope = {"local": False, "remote": False}
            for scope_name, phase, action in _iter_actions(dev_data):
                run_body = action.get("run") or ""
                allowed_urls = {"http://*", "https://*", "http://*|https://*"}
                if expected_meta:
                    allowed_urls.add(expected_meta[1])
                for found_url in url_re.findall(run_body):
                    assert found_url.startswith("http://127.0.0.1:") or found_url in allowed_urls, (
                        sol_id, rel, scope_name, phase, found_url,
                    )
                if expected_meta and expected_meta[0] in run_body and expected_meta[1] in run_body:
                    sha_by_scope[scope_name] = True
                if action.get("name", "").startswith(("Wait for ", "Verify the inspector", "Check ports ", "Confirm ")):
                    assert not action.get("ignore_error"), (sol_id, rel, scope_name, action.get("name"))

            if expected_meta:
                assert sha_by_scope["local"] and sha_by_scope["remote"], (sol_id, rel, sha_by_scope)

    # Published RKNN inspection Compose files pin the shared digest; RV1126B docs carry exact published CDN URL + SHA-256 and zero unpublished App Center package URLs
    for sol_id in ("edge_inspection_assembly", "edge_inspection_surface"):
        rk_compose = yaml.safe_load((REPO_ROOT / f"solutions/{sol_id}/assets/rk/docker-compose.yml").read_text(encoding="utf-8"))
        assert rk_compose["services"]["inspection"]["image"] == f"${{INSPECTION_RKNN_IMAGE:-{expected_rknn_image}}}"
    rv_url = "https://sensecraft-statics.seeed.cc/solution-app/edge_inspection_surface/models/yolox_tiny_neu6.rv1126b.int8.calib64.normal.rknn"
    rv_sha = "a0b5a9e90da377db565996a4afec400c18909dab0ddf8759bbe58e1d27c6223f"
    for gname in ("guide.md", "guide_zh.md", "devices/recamera_pro_inspection.yaml"):
        txt = (REPO_ROOT / f"solutions/edge_inspection_surface/{gname}").read_text(encoding="utf-8")
        assert rv_url in txt and rv_sha in txt, gname
        for found_url in url_re.findall(txt):
            assert not found_url.endswith(".tar.gz") and "app-center" not in found_url.lower() and "appcenter" not in found_url.lower(), (gname, found_url)

    # Security RK3576: digest-pinned image, read-only prerequisites (no sudo/apt/ln), non-disclosing credentials
    sec_compose = yaml.safe_load(
        (REPO_ROOT / "solutions/edge_security/assets/rk3576/docker-compose.yml").read_text(encoding="utf-8")
    )
    det_svc = sec_compose["services"]["detector"]
    assert det_svc["image"] == (
        "sensecraft-missionpack.seeed.cn/solution/edge-security-detector-rknpu2:0.2.0"
        "@sha256:18af288a97db7e4b3ecdb2ad3a02ec510a496e1acb3c834995d0016d2e6ef7ba"
    )
    assert det_svc["environment"]["PYTHONPATH"] == "/rknnsite:/app"
    assert "CONFIG_REV" in det_svc["environment"]
    for vol in (
        "${RKNNSITE_DIR:-./rknnsite}:/rknnsite:ro",
        "${GSTMPP_DIR:-./gstmpp}:/gstmpp:ro",
        "/usr/lib/librknnrt.so:/usr/lib/librknnrt.so:ro",
    ):
        assert vol in det_svc["volumes"], vol

    sec_dev_data = yaml.safe_load(
        (REPO_ROOT / "solutions/edge_security/devices/rk3576_detector.yaml").read_text(encoding="utf-8")
    )
    for _, _, act in _iter_actions(sec_dev_data):
        run_txt = act.get("run") or ""
        assert not act.get("sudo"), ("R10-M1: security prerequisites must not mutate system via sudo", act.get("name"))
        assert "apt-get" not in run_txt and "ln -sf" not in run_txt
        assert 'grep -iE "password"' not in run_txt
        for line in run_txt.splitlines():
            stripped = line.strip()
            if stripped.startswith("echo "):
                continue
            assert "cat /data/initial-password.txt" not in stripped

    # Surface MQTT topics & reCamera Pro port regex
    surf_meta = yaml.safe_load(
        (REPO_ROOT / "solutions/edge_inspection_surface/solution.yaml").read_text(encoding="utf-8")
    )
    mqtt_topics = {
        iface.get("topic")
        for iface in surf_meta["intro"]["output_interfaces"]
        if iface.get("type") == "mqtt"
    }
    assert mqtt_topics == {
        "<device-name>/inspection/<stream-id>/results",
        "inspection/<device-name>/results",
    }
    # R11-m2 / R12-m3: surface Modbus metadata distinguishes configurable RK unit ID from fixed reCamera Pro unit 1
    modbus_out = next(i for i in surf_meta["intro"]["output_interfaces"] if i.get("type") == "modbus")
    assert "default 1" in modbus_out["endpoint"] and "reCamera Pro" in modbus_out["endpoint"]
    modbus_in = next(i for i in surf_meta["intro"]["input_requirements"] if i.get("type") == "modbus")
    assert "configurable 1-247" in modbus_in["description"] and "fixed unit 1" in modbus_in["description"]
    assert "1–247" in modbus_in["description_i18n"]["zh"] and "固定为 unit 1" in modbus_in["description_i18n"]["zh"]
    pro_dev = yaml.safe_load(
        (REPO_ROOT / "solutions/edge_inspection_surface/devices/recamera_pro_inspection.yaml").read_text(encoding="utf-8")
    )
    port_inp = next(i for i in pro_dev["user_inputs"] if i["id"] == "mqtt_port")
    port_pat = re.compile(port_inp["validation"]["pattern"])
    for good_port in ("1", "1883", "8883", "65535"):
        assert port_pat.fullmatch(good_port), good_port
    for bad_port in ("0", "65536", "99999", "-1"):
        assert not port_pat.fullmatch(bad_port), bad_port

    # R10-B1 + R16-m3: Shared RKNN assets ship only immutable config.template.json (config.json is never Git-tracked or exported)
    from solutionctl.commands import export as export_cmd

    expected_rknn_image_expr = f"${{INSPECTION_RKNN_IMAGE:-{expected_rknn_image}}}"
    for sol_id, expected_mode in (
        ("edge_inspection_assembly", "assembly"),
        ("edge_inspection_surface", "surface"),
    ):
        sol_dir = REPO_ROOT / "solutions" / sol_id
        rk_dir = sol_dir / "assets/rk"
        tracked = subprocess.check_output(
            ["git", "ls-files", f"solutions/{sol_id}/assets/rk/config/config.json"],
            cwd=REPO_ROOT,
            text=True,
        ).strip()
        assert tracked == "", (sol_id, "must not track mutable config.json in repository")
        assert (rk_dir / "config/config.template.json").is_file(), sol_id
        assert not export_cmd._keep(rk_dir / "config/config.json", sol_dir), sol_id
        compose = yaml.safe_load((rk_dir / "docker-compose.yml").read_text(encoding="utf-8"))
        svc = compose["services"]["inspection"]
        assert svc["image"] == expected_rknn_image_expr, sol_id
        assert svc["environment"]["INSPECTION_MODE"] == expected_mode, sol_id
        assert svc["environment"]["PYTHONPATH"] == "/rknnsite:/app", sol_id
        assert "CONFIG_REV" in svc["environment"], sol_id
        for vol in (
            "./config/config.json:/app/config/config.json:ro",
            "./models:/models:ro",
            "./data:/data:ro",
            "${RKNNSITE_DIR:-./rknnsite}:/rknnsite:ro",
            "/usr/lib/librknnrt.so:/usr/lib/librknnrt.so:ro",
        ):
            assert vol in svc["volumes"], (sol_id, vol)
        mosq = (rk_dir / "config/mosquitto.conf").read_text(encoding="utf-8")
        assert "listener 1883" in mosq, sol_id
        assert "127.0.0.1:1883:1883" in compose["services"]["mosquitto"]["ports"], sol_id
        assert "502:502" in svc["ports"] and "8080:8080" in svc["ports"], sol_id
        assert "network_mode" not in svc and "network_mode" not in compose["services"]["mosquitto"], sol_id
        tpl = json.loads((rk_dir / "config/config.template.json").read_text(encoding="utf-8"))
        assert tpl["modbus"]["port"] == 502, sol_id
        assert tpl["mqtt"]["host"] == "mosquitto", sol_id
        assert tpl["mqtt"]["port"] == 1883, sol_id


def test_vision_expand_operator_config_and_remote_overlay(tmp_path):
    """Verify R10-B1 remote asset overlay preservation, R10-M3 .env image resolution, R10-M4 security merge, and R10-m1/m2."""
    fake_site = _make_fake_rknnlite(tmp_path)
    fake_mpp_root = _make_fake_mpp_libs(tmp_path)

    # Assembly across both boards & both local/remote with simulated remote asset re-upload overlay!
    for board in ("rk3576", "rk3588"):
        for is_remote in (False, True):
            act = _find_action(
                f"solutions/edge_inspection_assembly/devices/{board}_assembly.yaml",
                "Configure and stage RKNN inspection runtime",
                remote=is_remote,
            )
            workdir = tmp_path / f"asm_{board}_{'rem' if is_remote else 'loc'}"
            rk_wd = workdir / "assets/rk"
            _copy_rk_assets(REPO_ROOT / "solutions/edge_inspection_assembly/assets/rk", rk_wd)
            run_script = act["run"].replace(
                f"/home/{{{{username}}}}/edge-inspection-assembly-{board}/{board}_assembly",
                str(rk_wd),
            )
            cfg_path = rk_wd / "config/config.json"
            state_path = rk_wd / "config/calibration.state.json"
            env_path = rk_wd / ".env"
            docker_log = workdir / "docker.log"
            ok_bin = _make_stub_bin(workdir / "bin", {"docker": f'echo "$*" >> "{docker_log}"; exit 0'})

            env_dual = {
                **os.environ,
                "PATH": ok_bin,
                "PYTHONPATH": str(fake_site),
                "INPUT_DEVICE_NAME": "station1",
                "INPUT_STREAM_ID": "pcb-cam",
                "INPUT_SOURCE_URI": "rtsp://admin:secretpass@10.0.0.10/stream1",
                "INPUT_DIMENSION_SOURCE_URI": "/data/gauge.mp4",
            }
            env_dual.pop("INSPECTION_RKNN_IMAGE", None)
            env_single = {**env_dual, "INPUT_DIMENSION_SOURCE_URI": ""}

            # Seed .env with operator key + custom INSPECTION_RKNN_IMAGE with inline comment (tests R11-M2!)
            env_path.write_text(
                "# operator note\nCUSTOM_OPERATOR_FLAG=keep-me\nINSPECTION_RKNN_IMAGE=custom-rknn:9.9 # board override\n",
                encoding="utf-8",
            )
            assert not cfg_path.exists()

            # 1) First deploy creates config.json from config.template.json and probes custom-rknn:9.9 (stripping # comment)
            r1 = subprocess.run(["sh", "-c", run_script], cwd=workdir, env=env_dual, capture_output=True, text=True, timeout=15)
            assert r1.returncode == 0, r1.stderr
            assert stat.S_IMODE(cfg_path.stat().st_mode) == 0o600
            assert stat.S_IMODE(env_path.stat().st_mode) == 0o600
            d_log_txt = docker_log.read_text(encoding="utf-8")
            assert "image inspect custom-rknn:9.9\n" in d_log_txt
            assert "custom-rknn:9.9 -c" in d_log_txt
            c1 = json.loads(cfg_path.read_text(encoding="utf-8"))
            assert len(c1["sources"]) == 2

            # R11-M2: Empty INSPECTION_RKNN_IMAGE="" in process env MUST resolve to default published digest image (matching Compose!), NOT .env
            default_rknn_img = (
                "sensecraft-missionpack.seeed.cn/solution/edge-inspection-rknn:0.2.3"
                "@sha256:a0d09635a12b124d70f1e833beb6eea3758559d355fdba39159add9b00195168"
            )
            docker_log.write_text("", encoding="utf-8")
            r_empty_env = subprocess.run(
                ["sh", "-c", run_script],
                cwd=workdir,
                env={**env_dual, "INSPECTION_RKNN_IMAGE": ""},
                capture_output=True,
                text=True,
                timeout=15,
            )
            assert r_empty_env.returncode == 0, r_empty_env.stderr
            assert f"image inspect {default_rknn_img}\n" in docker_log.read_text(encoding="utf-8")

            # Missing locally -> automatically calls `docker pull <default_rknn_img>` and succeeds when pull returns 0
            pull_log = workdir / "docker_pull.log"
            pull_ok_bin = _make_stub_bin(
                workdir / "bin_pull_ok",
                {"docker": f'echo "$*" >> "{pull_log}"; if [ "$1" = "image" ]; then exit 1; else exit 0; fi'},
            )
            r_pull_ok = subprocess.run(
                ["sh", "-c", run_script],
                cwd=workdir,
                env={**env_dual, "PATH": pull_ok_bin, "INSPECTION_RKNN_IMAGE": ""},
                capture_output=True,
                text=True,
                timeout=15,
            )
            assert r_pull_ok.returncode == 0, r_pull_ok.stderr
            assert f"pull {default_rknn_img}\n" in pull_log.read_text(encoding="utf-8")

            # R11-M3 + R12-M3 + R12-M4 + R13-M4 + R13-m3: Reserved deployment env vars & Compose env-source overrides
            # MUST fail in the VERY FIRST action (before[0]), BEFORE any model download/directory creation!
            dev_yaml_data = yaml.safe_load(
                (REPO_ROOT / f"solutions/edge_inspection_assembly/devices/{board}_assembly.yaml").read_text(encoding="utf-8")
            )
            before_list = (dev_yaml_data["remote_overrides"]["actions"] if is_remote else dev_yaml_data["actions"])["before"]
            assert before_list[0]["name"] == "Validate the RKNN runtime and NPU device"
            preflight_act = before_list[0]
            for reserved_k in ("DEVICE_NAME", "RKNNSITE_DIR", "CONFIG_REV", "COMPOSE_DISABLE_ENV_FILE", "COMPOSE_ENV_FILES"):
                pf_dir = tmp_path / f"pf_{board}_{'r' if is_remote else 'l'}_{reserved_k}"
                pf_dir.mkdir(parents=True, exist_ok=True)
                before_entries = sorted(p.name for p in pf_dir.iterdir())
                r_pf = subprocess.run(
                    ["sh", "-c", preflight_act["run"]],
                    cwd=pf_dir,
                    env={**env_dual, reserved_k: "1"},
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                assert r_pf.returncode != 0 and reserved_k in r_pf.stderr
                assert sorted(p.name for p in pf_dir.iterdir()) == before_entries

                cfg_before_res = cfg_path.read_bytes()
                env_before_res = env_path.read_bytes()
                r_res = subprocess.run(
                    ["sh", "-c", run_script],
                    cwd=workdir,
                    env={**env_dual, reserved_k: "1"},
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                assert r_res.returncode != 0 and reserved_k in r_res.stderr
                assert cfg_path.read_bytes() == cfg_before_res
                assert env_path.read_bytes() == env_before_res

            # 2) Operator customizes calibration, dimension fps (R11-m3!), rejection rules, extra camera, and external MQTT (incl. custom topic R18-m3)
            c1["sources"][1]["dimension"]["calibration"]["ref_object_width_mm"] = 42.5
            c1["sources"][1]["fps"] = 5
            c1["sources"][1]["custom_dim_key"] = "keep-dim"
            c1["rules"]["ng_on_missing"] = False
            c1["rules"]["custom_rule_key"] = "keep-rule"
            c1["sources"].append({"stream_id": "aux-cam", "uri": "rtsp://10.0.0.55/aux", "kind": "rtsp"})
            c1["mqtt"]["host"] = "10.0.0.99"
            c1["mqtt"]["username"] = "mes-user"
            c1["mqtt"]["topic"] = "plant/mes/{stream_id}/verdict"
            cfg_path.write_text(json.dumps(c1), encoding="utf-8")

            # R11-M4: Primary stream_id colliding with operator camera "aux-cam" MUST be rejected without mutating files!
            cfg_snap = cfg_path.read_bytes()
            r_dup = subprocess.run(
                ["sh", "-c", run_script],
                cwd=workdir,
                env={**env_single, "INPUT_STREAM_ID": "aux-cam"},
                capture_output=True,
                text=True,
                timeout=15,
            )
            assert r_dup.returncode != 0 and "Duplicate stream_id" in r_dup.stderr
            assert cfg_path.read_bytes() == cfg_snap

            # 3) R10-B1 + R12-m2: Deploy credential-bearing dimension URI, then disable -> obsolete credentials MUST NOT persist in calibration.state.json!
            r_dim_cred = subprocess.run(
                ["sh", "-c", run_script],
                cwd=workdir,
                env={**env_dual, "INPUT_DIMENSION_SOURCE_URI": "rtsp://gauge:DIM_OBSOLETE_SECRET@10.0.0.22/g"},
                capture_output=True,
                text=True,
                timeout=15,
            )
            assert r_dim_cred.returncode == 0, r_dim_cred.stderr
            assert "DIM_OBSOLETE_SECRET" not in state_path.read_text(encoding="utf-8")

            _copy_rk_assets(REPO_ROOT / "solutions/edge_inspection_assembly/assets/rk", rk_wd)
            r2 = subprocess.run(["sh", "-c", run_script], cwd=workdir, env=env_single, capture_output=True, text=True, timeout=15)
            assert r2.returncode == 0, r2.stderr
            assert "DIM_OBSOLETE_SECRET" not in state_path.read_text(encoding="utf-8")
            c2 = json.loads(cfg_path.read_text(encoding="utf-8"))
            assert [s["stream_id"] for s in c2["sources"]] == ["pcb-cam", "aux-cam"]
            assert c2["rules"]["ng_on_missing"] is False
            assert c2["rules"]["custom_rule_key"] == "keep-rule"
            assert c2["mqtt"]["host"] == "10.0.0.99"
            assert c2["mqtt"]["username"] == "mes-user"
            assert c2["mqtt"]["topic"] == "plant/mes/{stream_id}/verdict"
            assert "CUSTOM_OPERATOR_FLAG=keep-me" in env_path.read_text(encoding="utf-8")

            # R12-M5: With managed dimension camera disabled, operator adds an independent dimension-capable camera
            # -> redeploying with empty dimension URI MUST preserve that independent camera!
            c2["sources"].append({
                "stream_id": "op-metrology",
                "uri": "rtsp://10.0.0.88/metro",
                "kind": "rtsp",
                "dimension": {"calibration": {"ref_object_width_mm": 99.0}},
            })
            cfg_path.write_text(json.dumps(c2), encoding="utf-8")
            r2b = subprocess.run(["sh", "-c", run_script], cwd=workdir, env=env_single, capture_output=True, text=True, timeout=15)
            assert r2b.returncode == 0, r2b.stderr
            c2b = json.loads(cfg_path.read_text(encoding="utf-8"))
            assert [s["stream_id"] for s in c2b["sources"]] == ["pcb-cam", "aux-cam", "op-metrology"]
            assert c2b["sources"][2]["dimension"]["calibration"]["ref_object_width_mm"] == 99.0

            # 4) Overlay again + re-enable managed dimension camera + legacy loopback reset -> BOTH managed calibration/fps AND op-metrology intact!
            c2b["mqtt"] = {"host": "127.0.0.1", "port": 1883, "topic": c2b["mqtt"]["topic"], "qos": 0, "retain": False}
            cfg_path.write_text(json.dumps(c2b), encoding="utf-8")
            _copy_rk_assets(REPO_ROOT / "solutions/edge_inspection_assembly/assets/rk", rk_wd)
            r3 = subprocess.run(["sh", "-c", run_script], cwd=workdir, env=env_dual, capture_output=True, text=True, timeout=15)
            assert r3.returncode == 0, r3.stderr
            c3 = json.loads(cfg_path.read_text(encoding="utf-8"))
            assert [s["stream_id"] for s in c3["sources"]] == ["pcb-cam", "pcb-cam-gauge", "aux-cam", "op-metrology"]
            assert c3["sources"][1]["dimension"]["calibration"]["ref_object_width_mm"] == 42.5
            assert c3["sources"][1]["fps"] == 5
            assert c3["sources"][1]["custom_dim_key"] == "keep-dim"
            assert c3["sources"][3]["dimension"]["calibration"]["ref_object_width_mm"] == 99.0
            assert c3["rules"]["ng_on_missing"] is False
            assert c3["mqtt"]["host"] == "mosquitto"
            assert "username" not in c3["mqtt"]

            # R11-M4: Generated <stream_id>-gauge colliding with an existing operator camera MUST fail without mutating files!
            c3["sources"].append({"stream_id": "line2-gauge", "uri": "rtsp://10.0.0.66/g", "kind": "rtsp"})
            cfg_path.write_text(json.dumps(c3), encoding="utf-8")
            c3_snap = cfg_path.read_bytes()
            r_dup_gauge = subprocess.run(
                ["sh", "-c", run_script],
                cwd=workdir,
                env={**env_dual, "INPUT_STREAM_ID": "line2"},
                capture_output=True,
                text=True,
                timeout=15,
            )
            assert r_dup_gauge.returncode != 0 and "Duplicate stream_id" in r_dup_gauge.stderr
            assert cfg_path.read_bytes() == c3_snap

            # 5) Reject bad URIs (whitespace/DEL/USB/traversal), malformed sources (R10-m1), and unsupported .env (R10-m2)
            state_before = state_path.read_bytes()
            cfg_before = cfg_path.read_bytes()
            env_before = env_path.read_bytes()
            for bad_uri in (
                "/dev/video0",
                "/etc/passwd",
                "/data/../etc/passwd",
                "rtsp://",
                "rtsps:///stream",
                "rtsp://   /live",
                "rtsp://bad host/live",
                " rtsp://10.0.0.1/h264",
                "rtsp://10.0.0.1/h264 ",
                "rtsp://bad\x7fhost/live",
                "rtsp://10.0.0.1:99999/stream",
                "http://user:top@secret@10.0.0.1/vid.mp4?token=secretquery",
            ):
                rb = subprocess.run(
                    ["sh", "-c", run_script],
                    cwd=workdir,
                    env={**env_single, "INPUT_DEVICE_NAME": "other", "INPUT_SOURCE_URI": bad_uri},
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                assert rb.returncode != 0 and "secret" not in rb.stderr and "token=" not in rb.stderr
                assert state_path.read_bytes() == state_before
                assert cfg_path.read_bytes() == cfg_before
                assert env_path.read_bytes() == env_before

            # R10-m1: malformed sources entry must fail explicitly without clobbering valid operator camera
            bad_src_cfg = json.loads(cfg_before.decode("utf-8"))
            bad_src_cfg["sources"] = ["not-a-dict", {"stream_id": "op-cam", "uri": "rtsp://10.0.0.8/op"}]
            cfg_path.write_text(json.dumps(bad_src_cfg), encoding="utf-8")
            assert subprocess.run(["sh", "-c", run_script], cwd=workdir, env=env_single, timeout=15).returncode != 0
            cfg_path.write_bytes(cfg_before)

            # R10-m2 + R11-M5 + R12-M1 + R12-M2 + R13-m1: unsupported .env syntax rejected across ALL quoting modes
            for bad_env in (
                b"export FOO=1\n",
                b'MULTI="unclosed\n',
                b'OTHER= "unclosed\n',
                b'OTHER="value"bad"\n',
                b'OTHER="abc${BAD"\n',
                b"OTHER='abc\\'\n",
                b"OTHER='has$dollar'\n",
                b"OTHER='has`tick`'\n",
                b"OTHER='has\ttab'\n",
                b'OTHER="has\ttab"\n',
                b'INSPECTION_RKNN_IMAGE="custom-rknn:${TAG:-9.9}"\n',
                b"OTHER=val\t#tab-comment\n",
                b"NO_EQUALS_LINE\n",
            ):
                env_path.write_bytes(bad_env)
                assert subprocess.run(["sh", "-c", run_script], cwd=workdir, env=env_single, timeout=15).returncode != 0, bad_env
                assert cfg_path.read_bytes() == cfg_before
            env_path.write_bytes(env_before)

            # R13-M1: Existing config.json with an operator-owned dimension camera named "quality-gauge" and NO
            # managed_dimension_stream_id in state MUST be rejected as ambiguous without mutating config.json!
            ambig_cfg = json.loads(cfg_before.decode("utf-8"))
            ambig_cfg["sources"] = [
                ambig_cfg["sources"][0],
                {"stream_id": "quality-gauge", "uri": "rtsp://10.0.0.44/q", "kind": "rtsp", "dimension": {"calibration": {"ref_object_width_mm": 15.0}}},
            ]
            cfg_path.write_text(json.dumps(ambig_cfg), encoding="utf-8")
            ambig_bytes = cfg_path.read_bytes()
            state_path.unlink(missing_ok=True)
            r_ambig = subprocess.run(["sh", "-c", run_script], cwd=workdir, env=env_single, capture_output=True, text=True, timeout=15)
            assert r_ambig.returncode != 0 and "Ambiguous" in r_ambig.stderr
            assert cfg_path.read_bytes() == ambig_bytes

            # R14-M2 + R15-M1: Combined assembly+dimension source at ANY index (first OR second with managed gauge ID)
            # MUST be rejected before mutation!
            combined_cfg = json.loads(cfg_before.decode("utf-8"))
            combined_cfg["sources"] = [
                {
                    "stream_id": "operator",
                    "uri": "/data/old.mp4",
                    "kind": "file",
                    "assembly": {"min_score": 0.4},
                    "dimension": {"calibration": {"ref_object_width_mm": 25.0}},
                }
            ]
            cfg_path.write_text(json.dumps(combined_cfg), encoding="utf-8")
            combined_bytes = cfg_path.read_bytes()
            state_path.unlink(missing_ok=True)
            r_comb = subprocess.run(["sh", "-c", run_script], cwd=workdir, env=env_single, capture_output=True, text=True, timeout=15)
            assert r_comb.returncode != 0 and "Combined assembly+dimension" in r_comb.stderr
            assert cfg_path.read_bytes() == combined_bytes

            # R15-M1: Second source is a combined assembly+dimension source matching managed_dimension_stream_id
            combined2_cfg = json.loads(cfg_before.decode("utf-8"))
            combined2_cfg["sources"] = [
                {"stream_id": "pcb-cam", "uri": "/data/a.mp4", "kind": "file", "assembly": {"min_score": 0.4}},
                {
                    "stream_id": "pcb-cam-gauge",
                    "uri": "/data/g.mp4",
                    "kind": "file",
                    "assembly": {"min_score": 0.5},
                    "dimension": {"calibration": {"ref_object_width_mm": 25.0}},
                },
            ]
            cfg_path.write_text(json.dumps(combined2_cfg), encoding="utf-8")
            combined2_bytes = cfg_path.read_bytes()
            state_path.write_text(json.dumps({"managed_dimension_stream_id": "pcb-cam-gauge"}), encoding="utf-8")
            r_comb2 = subprocess.run(["sh", "-c", run_script], cwd=workdir, env=env_single, capture_output=True, text=True, timeout=15)
            assert r_comb2.returncode != 0 and "Combined assembly+dimension" in r_comb2.stderr
            assert cfg_path.read_bytes() == combined2_bytes

            # R16-M1 + R17-M1: Operator repurposes managed gauge stream_id as a second OR sole/first assembly camera -> MUST reject before mutation!
            for rep_sources in (
                [
                    {"stream_id": "pcb-cam", "uri": "/data/a.mp4", "kind": "file", "assembly": {"min_score": 0.4}},
                    {"stream_id": "pcb-cam-gauge", "uri": "/data/b.mp4", "kind": "file", "assembly": {"min_score": 0.5}},
                ],
                [
                    {"stream_id": "pcb-cam-gauge", "uri": "/data/op.mp4", "kind": "file", "assembly": {"min_score": 0.5}},
                ],
            ):
                repurposed_cfg = json.loads(cfg_before.decode("utf-8"))
                repurposed_cfg["sources"] = rep_sources
                cfg_path.write_text(json.dumps(repurposed_cfg), encoding="utf-8")
                repurposed_bytes = cfg_path.read_bytes()
                state_path.write_text(json.dumps({"managed_dimension_stream_id": "pcb-cam-gauge"}), encoding="utf-8")
                r_repurp = subprocess.run(["sh", "-c", run_script], cwd=workdir, env=env_single, capture_output=True, text=True, timeout=15)
                assert r_repurp.returncode != 0 and "pure dimension role" in r_repurp.stderr
                assert cfg_path.read_bytes() == repurposed_bytes

            # R18-M1: Reordered operator assembly camera BEFORE managed primary -> MUST update managed primary only,
            # preserving operator camera and inheriting managed primary's calibration (NOT operator's)!
            reord_cfg = json.loads(cfg_before.decode("utf-8"))
            reord_cfg["sources"] = [
                {"stream_id": "operator-asm", "uri": "/data/op.mp4", "kind": "file", "assembly": {"min_score": 0.91, "owner": "op"}},
                {"stream_id": "old-managed", "uri": "/data/old.mp4", "kind": "file", "assembly": {"min_score": 0.42, "owner": "managed"}},
            ]
            cfg_path.write_text(json.dumps(reord_cfg), encoding="utf-8")
            state_path.write_text(json.dumps({"managed_primary_stream_id": "old-managed", "managed_dimension_stream_id": None}), encoding="utf-8")
            r_reord = subprocess.run(
                ["sh", "-c", run_script],
                cwd=workdir,
                env={**env_single, "INPUT_STREAM_ID": "new-managed"},
                capture_output=True,
                text=True,
                timeout=15,
            )
            assert r_reord.returncode == 0, r_reord.stderr
            c_reord = json.loads(cfg_path.read_text(encoding="utf-8"))
            by_sid = {s["stream_id"]: s for s in c_reord["sources"]}
            assert set(by_sid.keys()) == {"operator-asm", "new-managed"}
            assert by_sid["operator-asm"]["uri"] == "/data/op.mp4"
            assert by_sid["operator-asm"]["assembly"]["owner"] == "op"
            assert by_sid["new-managed"]["assembly"]["owner"] == "managed"
            assert json.loads(state_path.read_text(encoding="utf-8"))["managed_primary_stream_id"] == "new-managed"

            # R18-M1: Removed managed primary camera -> MUST reject without overwriting operator camera!
            rem_cfg = json.loads(cfg_before.decode("utf-8"))
            rem_cfg["sources"] = [
                {"stream_id": "operator-asm", "uri": "/data/op.mp4", "kind": "file", "assembly": {"min_score": 0.91}},
            ]
            cfg_path.write_text(json.dumps(rem_cfg), encoding="utf-8")
            rem_bytes = cfg_path.read_bytes()
            state_path.write_text(json.dumps({"managed_primary_stream_id": "old-managed", "managed_dimension_stream_id": None}), encoding="utf-8")
            r_rem = subprocess.run(["sh", "-c", run_script], cwd=workdir, env=env_single, capture_output=True, text=True, timeout=15)
            assert r_rem.returncode != 0 and "missing from config.json" in r_rem.stderr
            assert cfg_path.read_bytes() == rem_bytes

            # R18-M1: Ambiguous legacy assembly config without managed_primary_stream_id and non-matching stream_id -> MUST reject!
            state_path.unlink(missing_ok=True)
            r_leg_amb = subprocess.run(
                ["sh", "-c", run_script],
                cwd=workdir,
                env={**env_single, "INPUT_STREAM_ID": "new-managed"},
                capture_output=True,
                text=True,
                timeout=15,
            )
            assert r_leg_amb.returncode != 0 and "Ambiguous assembly-capable" in r_leg_amb.stderr
            assert cfg_path.read_bytes() == rem_bytes

            # R13-M2 + R13-M3: Lost config.json + legacy state containing assembly calibration + disabled dimension
            # + obsolete dimension_source.uri credentials -> recovers assembly calibration, does NOT resurrect
            # template's gauge-cam, AND scrubs obsolete URI credentials from calibration.state.json!
            cfg_path.unlink()
            state_path.write_text(
                json.dumps({
                    "assembly": {"custom_asm_marker": "recovered-asm"},
                    "managed_dimension_stream_id": None,
                    "dimension_source": {
                        "stream_id": "old-gauge",
                        "uri": "rtsp://u:LEGACY_DIM_SECRET@10.0.0.9/old",
                        "kind": "rtsp",
                        "fps": 4,
                        "dimension": {"calibration": {"ref_object_width_mm": 33.0}},
                    },
                }),
                encoding="utf-8",
            )
            r_rec = subprocess.run(["sh", "-c", run_script], cwd=workdir, env=env_single, capture_output=True, text=True, timeout=15)
            assert r_rec.returncode == 0, r_rec.stderr
            c_rec = json.loads(cfg_path.read_text(encoding="utf-8"))
            assert [s["stream_id"] for s in c_rec["sources"]] == ["pcb-cam"]
            assert c_rec["sources"][0]["assembly"]["custom_asm_marker"] == "recovered-asm"
            assert "LEGACY_DIM_SECRET" not in state_path.read_text(encoding="utf-8")
            assert json.loads(state_path.read_text(encoding="utf-8"))["dimension_source"]["fps"] == 4

    # Surface across both boards & both local/remote with simulated remote asset re-upload overlay + R10-M3 + R10-m1
    for board in ("rk3576", "rk3588"):
        for is_remote in (False, True):
            surf_act = _find_action(
                f"solutions/edge_inspection_surface/devices/{board}_inspection.yaml",
                "Configure and stage RKNN inspection runtime",
                remote=is_remote,
            )
            surf_dir = tmp_path / f"surf_{board}_{'rem' if is_remote else 'loc'}"
            rk_wd = surf_dir / "assets/rk"
            _copy_rk_assets(REPO_ROOT / "solutions/edge_inspection_surface/assets/rk", rk_wd)
            s_script = surf_act["run"].replace(
                f"/home/{{{{username}}}}/edge-inspection-surface-{board}/{board}_inspection",
                str(rk_wd),
            )
            cfg_path = rk_wd / "config/config.json"
            env_path = rk_wd / ".env"
            s_log = surf_dir / "docker.log"
            s_bin = _make_stub_bin(surf_dir / "bin", {"docker": f'echo "$*" >> "{s_log}"; exit 0'})
            base_env = {
                **os.environ,
                "PATH": s_bin,
                "PYTHONPATH": str(fake_site),
                "INPUT_DEVICE_NAME": board,
                "INPUT_STREAM_ID": "line1-cam1",
                "INPUT_SOURCE_URI": "rtsp://admin:s3cr3t@10.0.0.10/h264",
                "INPUT_SOURCE_FPS": "10",
                "INPUT_MODBUS_UNIT_ID": "7",
                "INPUT_MIN_SCORE": "0.35",
            }
            base_env.pop("INSPECTION_RKNN_IMAGE", None)
            env_path.write_text("CUSTOM_SURFACE_KEY=keep\nINSPECTION_RKNN_IMAGE='custom-surf:1.2'\n", encoding="utf-8")

            # R13-M4 + R13-m3: Verify before[0] preflight rejects reserved vars & Compose env-source overrides on Surface too!
            s_yaml = yaml.safe_load((REPO_ROOT / f"solutions/edge_inspection_surface/devices/{board}_inspection.yaml").read_text(encoding="utf-8"))
            s_before = (s_yaml["remote_overrides"]["actions"] if is_remote else s_yaml["actions"])["before"]
            assert s_before[0]["name"] == "Validate the RKNN runtime and NPU device"
            for reserved_k in ("DEVICE_NAME", "RKNNSITE_DIR", "CONFIG_REV", "COMPOSE_DISABLE_ENV_FILE", "COMPOSE_ENV_FILES"):
                r_spf = subprocess.run(["sh", "-c", s_before[0]["run"]], cwd=surf_dir, env={**base_env, reserved_k: "1"}, capture_output=True, text=True, timeout=15)
                assert r_spf.returncode != 0 and reserved_k in r_spf.stderr
                r_sst = subprocess.run(["sh", "-c", s_script], cwd=surf_dir, env={**base_env, reserved_k: "1"}, capture_output=True, text=True, timeout=15)
                assert r_sst.returncode != 0 and reserved_k in r_sst.stderr

            r_s1 = subprocess.run(["sh", "-c", s_script], cwd=surf_dir, env=base_env, capture_output=True, text=True, timeout=15)
            assert r_s1.returncode == 0, r_s1.stderr
            assert "image inspect custom-surf:1.2" in s_log.read_text(encoding="utf-8")
            sc = json.loads(cfg_path.read_text(encoding="utf-8"))
            sc["sources"].append({"stream_id": "extra-strip-cam", "uri": "rtsp://10.0.0.77/cam2", "kind": "rtsp", "fps": 5})
            sc["rules"]["custom_flag"] = True
            sc["mqtt"] = {"host": "10.0.0.99", "port": 8883, "topic": "plant/surface/{stream_id}/verdict"}
            cfg_path.write_text(json.dumps(sc), encoding="utf-8")

            # Simulate remote asset overlay before redeploy
            _copy_rk_assets(REPO_ROOT / "solutions/edge_inspection_surface/assets/rk", rk_wd)
            r_s2 = subprocess.run(["sh", "-c", s_script], cwd=surf_dir, env=base_env, capture_output=True, text=True, timeout=15)
            assert r_s2.returncode == 0, r_s2.stderr
            sc2 = json.loads(cfg_path.read_text(encoding="utf-8"))
            assert [s["stream_id"] for s in sc2["sources"]] == ["line1-cam1", "extra-strip-cam"]
            assert sc2["rules"]["custom_flag"] is True
            assert sc2["modbus"]["unit_id"] == 7
            assert sc2["mqtt"]["host"] == "10.0.0.99"
            assert sc2["mqtt"]["topic"] == "plant/surface/{stream_id}/verdict"
            assert "CUSTOM_SURFACE_KEY=keep" in env_path.read_text(encoding="utf-8")

            # R18-M1: Surface reordered sources [operator, old-managed] + rename to new-managed -> preserves operator at index 0!
            s_state_path = rk_wd / "config/deployment.state.json"
            assert json.loads(s_state_path.read_text(encoding="utf-8"))["managed_primary_stream_id"] == "line1-cam1"
            sc_reord = json.loads(cfg_path.read_text(encoding="utf-8"))
            sc_reord["sources"] = [
                {"stream_id": "operator-surf", "uri": "rtsp://10.0.0.80/op", "kind": "rtsp", "fps": 3, "custom_tag": "op-only"},
                {"stream_id": "line1-cam1", "uri": "rtsp://10.0.0.10/old", "kind": "rtsp", "fps": 10, "custom_tag": "managed-tag"},
            ]
            cfg_path.write_text(json.dumps(sc_reord), encoding="utf-8")
            r_s_reord = subprocess.run(
                ["sh", "-c", s_script],
                cwd=surf_dir,
                env={**base_env, "INPUT_STREAM_ID": "new-managed"},
                capture_output=True,
                text=True,
                timeout=15,
            )
            assert r_s_reord.returncode == 0, r_s_reord.stderr
            sc_after = json.loads(cfg_path.read_text(encoding="utf-8"))
            assert [s["stream_id"] for s in sc_after["sources"]] == ["operator-surf", "new-managed"]
            assert sc_after["sources"][0]["uri"] == "rtsp://10.0.0.80/op"
            assert sc_after["sources"][0]["custom_tag"] == "op-only"
            assert sc_after["sources"][1]["custom_tag"] == "managed-tag"
            assert json.loads(s_state_path.read_text(encoding="utf-8"))["managed_primary_stream_id"] == "new-managed"

            # R18-M1: Removed managed primary OR legacy ambiguous surface config without state -> MUST reject without mutation!
            sc_removed = json.loads(cfg_path.read_text(encoding="utf-8"))
            sc_removed["sources"] = [{"stream_id": "operator-surf", "uri": "rtsp://10.0.0.80/op", "kind": "rtsp", "fps": 3}]
            cfg_path.write_text(json.dumps(sc_removed), encoding="utf-8")
            sc_removed_bytes = cfg_path.read_bytes()
            r_s_rem = subprocess.run(["sh", "-c", s_script], cwd=surf_dir, env=base_env, capture_output=True, text=True, timeout=15)
            assert r_s_rem.returncode != 0 and "missing from config.json" in r_s_rem.stderr
            assert cfg_path.read_bytes() == sc_removed_bytes
            s_state_path.unlink()
            r_s_amb = subprocess.run(["sh", "-c", s_script], cwd=surf_dir, env=base_env, capture_output=True, text=True, timeout=15)
            assert r_s_amb.returncode != 0 and "Ambiguous source(s)" in r_s_amb.stderr
            assert cfg_path.read_bytes() == sc_removed_bytes

            # Restore sc2 and deployment state for remaining negative checks
            cfg_path.write_text(json.dumps(sc2), encoding="utf-8")
            s_state_path.write_text(json.dumps({"managed_primary_stream_id": "line1-cam1"}), encoding="utf-8")

            # Reject malformed sources, duplicate stream_id (R11-M4), bad FPS/unit_id, and DEL/space/secret URIs
            r_s_dup = subprocess.run(
                ["sh", "-c", s_script],
                cwd=surf_dir,
                env={**base_env, "INPUT_STREAM_ID": "extra-strip-cam"},
                capture_output=True,
                text=True,
                timeout=15,
            )
            assert r_s_dup.returncode != 0 and "Duplicate stream_id" in r_s_dup.stderr

            sc_bad = json.loads(cfg_path.read_text(encoding="utf-8"))
            sc_bad["sources"] = ["bad-entry", {"stream_id": "extra-strip-cam"}]
            cfg_path.write_text(json.dumps(sc_bad), encoding="utf-8")
            assert subprocess.run(["sh", "-c", s_script], cwd=surf_dir, env=base_env, timeout=15).returncode != 0
            cfg_path.write_text(json.dumps(sc2), encoding="utf-8")
            assert subprocess.run(["sh", "-c", s_script], cwd=surf_dir, env={**base_env, "INPUT_SOURCE_FPS": "0"}, timeout=15).returncode != 0
            assert subprocess.run(["sh", "-c", s_script], cwd=surf_dir, env={**base_env, "INPUT_MODBUS_UNIT_ID": "999"}, timeout=15).returncode != 0
            for bad_u in ("http://admin:leak@10.0.0.10/h264?key=secretval", "rtsp://", " rtsp://10.0.0.10/h264", "rtsp://bad\x7fhost/h264"):
                ru = subprocess.run(["sh", "-c", s_script], cwd=surf_dir, env={**base_env, "INPUT_SOURCE_URI": bad_u}, capture_output=True, text=True, timeout=15)
                assert ru.returncode != 0 and "leak" not in ru.stderr and "secretval" not in ru.stderr

    # R10-M4: Security RK3576 preserves operator-owned detector.yaml fields + .env across redeploy!
    sec_act = _find_action("solutions/edge_security/devices/rk3576_detector.yaml", "Configure and stage RK3576 security runtime", remote=True)
    sec_dir = tmp_path / "sec_preserve"
    sec_dir.mkdir()
    (sec_dir / "docker-compose.yml").write_text("services: {}\n", encoding="utf-8")
    (sec_dir / ".env").write_text("HUB_ADMIN_PASSWORD=keep-secret\n", encoding="utf-8")
    sec_script = (
        sec_act["run"]
        .replace("/home/{{username}}/edge-security-rk3576/rk3576_detector", str(sec_dir))
        .replace('("/usr/lib", "/lib")', f"({str(fake_mpp_root)!r},)")
        .replace('("/usr/lib",)', f"({str(fake_mpp_root)!r},)")
    )
    sec_env = {
        **os.environ,
        "PATH": _make_stub_bin(sec_dir / "bin", {"docker": "exit 0"}),
        "PYTHONPATH": str(fake_site),
        "INPUT_DEVICE_ID": "00123",
        "INPUT_STREAM_ID": "true",
        "INPUT_RTSP_URL": "rtsp://admin:p%40ss_word%231@10.0.0.5:554/h264?ch=1:main",
        "INPUT_HOST": "10.0.0.2",
    }
    assert subprocess.run(["sh", "-c", sec_script], env=sec_env, capture_output=True, text=True, timeout=15).returncode == 0
    det_path = sec_dir / "config/detector.yaml"
    parsed1 = yaml.safe_load(det_path.read_text(encoding="utf-8"))
    assert parsed1["device_id"] == "00123" and isinstance(parsed1["device_id"], str)
    assert parsed1["stream_id"] == "true" and isinstance(parsed1["stream_id"], str)
    assert stat.S_IMODE(det_path.stat().st_mode) == 0o600

    # Operator customizes detector thresholds, latency, external MQTT broker WITH PASSWORD + inline comments (R11-M1 + R11-m1 + R12-m1 + R13-m2)
    custom_det = (
        det_path.read_text(encoding="utf-8")
        .replace('device_id: "00123"', "device_id: 'O''Brien-01'  # prod-box")
        .replace(
            'source: "rtsp://admin:p%40ss_word%231@10.0.0.5:554/h264?ch=1:main"',
            "source: rtsp://operator:o'brien@camera/live  # north entrance",
        )
        .replace("conf_threshold: 0.35", "conf_threshold: 0.55")
        .replace("rtsp_latency_ms: 100", "rtsp_latency_ms: 250")
        .replace("mqtt_host: mosquitto", "mqtt_host: 10.0.0.88")
        + "mqtt_password: MQTT_SECRET_SENTINEL\n# comment: COMMENT_SECRET_SENTINEL\ncustom_option: keep-val\n"
    )
    det_path.write_text(custom_det, encoding="utf-8")
    # R11-M3 + R12-M3 + R13-M4 + R13-m3: conflicting reserved env vars rejected in security before[0] AND stage actions
    sec_yaml_data = yaml.safe_load((REPO_ROOT / "solutions/edge_security/devices/rk3576_detector.yaml").read_text(encoding="utf-8"))
    sec_before_list = sec_yaml_data["remote_overrides"]["actions"]["before"]
    assert sec_before_list[0]["name"] == "Validate the RKNN and MPP runtime"
    sec_pf_act = sec_before_list[0]
    for reserved_k in ("RKNNSITE_DIR", "GSTMPP_DIR", "CONFIG_REV", "COMPOSE_DISABLE_ENV_FILE", "COMPOSE_ENV_FILES"):
        r_spf = subprocess.run(["sh", "-c", sec_pf_act["run"]], env={**sec_env, reserved_k: "1"}, capture_output=True, text=True, timeout=15)
        assert r_spf.returncode != 0 and reserved_k in r_spf.stderr
        r_sres = subprocess.run(["sh", "-c", sec_script], env={**sec_env, reserved_k: "1"}, capture_output=True, text=True, timeout=15)
        assert r_sres.returncode != 0 and reserved_k in r_sres.stderr

    r_sec2 = subprocess.run(
        ["sh", "-c", sec_script],
        env={**sec_env, "INPUT_DEVICE_ID": "rk3576-02", "INPUT_RTSP_URL": "rtsp://10.0.0.6/h264"},
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert r_sec2.returncode == 0, r_sec2.stderr
    # R11-M1: preserved credentials and comments MUST NEVER be printed to deploy logs!
    assert "MQTT_SECRET_SENTINEL" not in (r_sec2.stdout + r_sec2.stderr)
    assert "COMMENT_SECRET_SENTINEL" not in (r_sec2.stdout + r_sec2.stderr)
    det_text2 = det_path.read_text(encoding="utf-8")
    assert 'device_id: "rk3576-02"  # prod-box' in det_text2  # R13-m2 single-quoted doubled apostrophe comment preserved!
    assert 'source: "rtsp://10.0.0.6/h264"  # north entrance' in det_text2  # R12-m1 plain scalar apostrophe comment preserved!
    parsed2 = yaml.safe_load(det_text2)
    assert parsed2["device_id"] == "rk3576-02"
    assert parsed2["source"] == "rtsp://10.0.0.6/h264"
    assert parsed2["conf_threshold"] == 0.55
    assert parsed2["rtsp_latency_ms"] == 250
    assert parsed2["mqtt_host"] == "10.0.0.88"
    assert parsed2["mqtt_password"] == "MQTT_SECRET_SENTINEL"
    assert parsed2["custom_option"] == "keep-val"
    assert "HUB_ADMIN_PASSWORD=keep-secret" in (sec_dir / ".env").read_text(encoding="utf-8")

    # R17-m2: Two-deployment round-trip with supplementary Unicode character in RTSP URL (ensure_ascii=False avoids surrogate pairs)
    r_uni1 = subprocess.run(
        ["sh", "-c", sec_script],
        env={**sec_env, "INPUT_DEVICE_ID": "rk3576-02", "INPUT_RTSP_URL": "rtsp://10.0.0.6/\U0001f4f7"},
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert r_uni1.returncode == 0, r_uni1.stderr
    r_uni2 = subprocess.run(
        ["sh", "-c", sec_script],
        env={**sec_env, "INPUT_DEVICE_ID": "rk3576-02", "INPUT_RTSP_URL": "rtsp://10.0.0.6/\U0001f4f7"},
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert r_uni2.returncode == 0, r_uni2.stderr
    assert yaml.safe_load(det_path.read_text(encoding="utf-8"))["source"] == "rtsp://10.0.0.6/\U0001f4f7"

    # R14-m1 + R15-M2 + R17-M2: Malformed YAML entries MUST fail before mutation BOTH with host PyYAML
    # AND via container-PyYAML fallback when host lacks PyYAML, without disclosing credential sentinels!
    import sys

    for bad_line in (
        'mqtt_password: "YAML_PASS_SENTINEL_UNCLOSED\n',
        'mqtt_password: "YAML_PASS_SENTINEL\\q"\n',
        'mqtt_password: "\\U00110000"\n',
        "mqtt_password: [YAML_PASS_SENTINEL\n",
        "mqtt_host: - invalid\n",
        "mqtt_host: ? invalid\n",
        "mqtt_host:broker\n",
    ):
        bad_det_bytes = (det_text2 + bad_line).encode("utf-8")
        det_path.write_bytes(bad_det_bytes)
        r_bad_yaml = subprocess.run(["sh", "-c", sec_script], env=sec_env, capture_output=True, text=True, timeout=15)
        assert r_bad_yaml.returncode != 0, bad_line
        assert "YAML_PASS_SENTINEL" not in (r_bad_yaml.stdout + r_bad_yaml.stderr), (bad_line, r_bad_yaml.stderr)
        assert det_path.read_bytes() == bad_det_bytes

    # Exercise container-PyYAML fallback directly with host PyYAML disabled (docker run -i executes actual PyYAML via sys.executable!)
    # R18-m1: shift 6 drops (run --rm -i --entrypoint python3 <image>) leaving (-c <code>) intact; verify BOTH valid pass AND invalid reject!
    sec_no_pyyaml = sec_script.replace('importlib.util.find_spec("yaml") is not None', "False")
    docker_pyyaml_bin = _make_stub_bin(
        sec_dir / "bin_pyyaml",
        {
            "docker": (
                'if [ "$1" = "run" ] && [ "$3" = "-i" ]; then '
                f'shift 6; exec {shlex.quote(sys.executable)} "$@"; '
                'else exit 0; fi'
            )
        },
    )
    det_path.write_text(det_text2, encoding="utf-8")
    r_fb_valid = subprocess.run(
        ["sh", "-c", sec_no_pyyaml],
        env={**sec_env, "PATH": docker_pyyaml_bin, "INPUT_DEVICE_ID": "rk3576-fb", "INPUT_RTSP_URL": "rtsp://10.0.0.6/h264"},
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert r_fb_valid.returncode == 0, r_fb_valid.stderr
    assert yaml.safe_load(det_path.read_text(encoding="utf-8"))["device_id"] == "rk3576-fb"
    for bad_fb_line in (
        'mqtt_password: "YAML_PASS_SENTINEL\\q"\n',
        'mqtt_password: "\\U00110000"\n',
        "mqtt_password: [YAML_PASS_SENTINEL\n",
        "mqtt_host: - invalid\n",
        "mqtt_host: ? invalid\n",
        "mqtt_host:broker\n",
    ):
        bad_esc_bytes = (det_text2 + bad_fb_line).encode("utf-8")
        det_path.write_bytes(bad_esc_bytes)
        r_no_yaml = subprocess.run(
            ["sh", "-c", sec_no_pyyaml],
            env={**sec_env, "PATH": docker_pyyaml_bin},
            capture_output=True,
            text=True,
            timeout=15,
        )
        assert r_no_yaml.returncode != 0, bad_fb_line
        assert "YAML_PASS_SENTINEL" not in (r_no_yaml.stdout + r_no_yaml.stderr)
        assert det_path.read_bytes() == bad_esc_bytes

    # R15-M3 + R16-M3 + R16-m2 + R17-M3 + R17-m3: solutionctl export MUST exclude generated runtime credentials/state/models/data
    # even when config.template.json is absent AND when checkout lives under a .tmp.* ancestor directory!
    import zipfile
    from solutionctl.commands import export as export_cmd

    exp_sols = tmp_path / ".tmp.checkout" / "export_solutions"
    exp_asm = exp_sols / "edge_inspection_assembly"
    shutil.copytree(
        REPO_ROOT / "solutions/edge_inspection_assembly",
        exp_asm,
        ignore=shutil.ignore_patterns(".env", ".staged", ".tmp.*", "config.json", "calibration.state.json", "deployment.state.json", "models", "data"),
    )
    rk_exp = exp_asm / "assets/rk"
    (rk_exp / ".env").write_text("DEVICE_NAME=station1\nRKNNSITE_DIR=./.staged/rknnsite-abc\n", encoding="utf-8")
    (rk_exp / "config/config.json").write_text('{"sources":[{"uri":"rtsp://u:EXPORT_SECRET@10.0.0.1/h264"}]}', encoding="utf-8")
    (rk_exp / "config/calibration.state.json").write_text('{"managed_dimension_stream_id":null}', encoding="utf-8")
    (rk_exp / "config/deployment.state.json").write_text('{"managed_primary_stream_id":"pcb-cam"}', encoding="utf-8")
    (rk_exp / ".staged/rknnsite-abc").mkdir(parents=True)
    (rk_exp / ".staged/rknnsite-abc/mod.py").write_text("# staged", encoding="utf-8")
    (rk_exp / "models").mkdir(exist_ok=True)
    (rk_exp / "models/local.rknn").write_bytes(b"rknn-bytes")
    (rk_exp / "models/private.onnx").write_bytes(b"onnx-bytes")
    (rk_exp / "data").mkdir(exist_ok=True)
    (rk_exp / "data/line.mp4").write_bytes(b"mp4-bytes")
    (exp_asm / "gallery/report.participant.md").write_text("legit", encoding="utf-8")
    (exp_asm / "gallery/diagram.parts.svg").write_text("<svg/>", encoding="utf-8")
    exp_out = tmp_path / "export_out"
    assert export_cmd.run("edge_inspection_assembly", solutions_dir=str(exp_sols), output_dir=str(exp_out)) == 0
    with zipfile.ZipFile(exp_out / "edge_inspection_assembly.zip") as zf:
        names = set(zf.namelist())
    assert "solution.yaml" in names  # R17-m3: ancestor .tmp.checkout did NOT exclude solution files!
    assert "assets/rk/config/config.template.json" in names
    assert "gallery/report.participant.md" in names
    assert "gallery/diagram.parts.svg" in names
    assert "assets/rk/.env" not in names
    assert "assets/rk/config/config.json" not in names
    assert "assets/rk/config/calibration.state.json" not in names
    assert "assets/rk/config/deployment.state.json" not in names
    assert "assets/rk/models/private.onnx" not in names
    assert "assets/rk/data/line.mp4" not in names
    assert not any(".staged/" in n or n.endswith(".rknn") for n in names)

    # R18-m2: Cross-solution export MUST preserve legitimate tracked assets like agri_env_monitor/assets/chirpstack/.env!
    agri_out = tmp_path / "export_agri"
    assert export_cmd.run("agri_env_monitor", solutions_dir=str(REPO_ROOT / "solutions"), output_dir=str(agri_out)) == 0
    with zipfile.ZipFile(agri_out / "agri_env_monitor.zip") as zf:
        agri_names = set(zf.namelist())
    assert "assets/chirpstack/.env" in agri_names

    # R17-M3: Even if config.template.json is removed, assets/rk/config/config.json MUST still be excluded for RK inspection!
    (rk_exp / "config/config.template.json").unlink()
    assert not export_cmd._keep(rk_exp / "config/config.json", exp_asm)

    # R12-m3 + R13-m4: Real Docker Compose v2 parity check (guarded by shutil.which("docker") for offline portability)
    if shutil.which("docker") and subprocess.run(["docker", "compose", "version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
        parity_dir = tmp_path / "compose_parity"
        _copy_rk_assets(REPO_ROOT / "solutions/edge_inspection_assembly/assets/rk", parity_dir)
        (parity_dir / ".env").write_text("INSPECTION_RKNN_IMAGE=custom-rknn:9.9 # board\n", encoding="utf-8")
        clean_env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("INSPECTION_RKNN_IMAGE", "DEVICE_NAME", "RKNNSITE_DIR", "CONFIG_REV", "COMPOSE_DISABLE_ENV_FILE", "COMPOSE_ENV_FILES")
        }
        out_env = subprocess.check_output(["docker", "compose", "config", "--format", "json"], cwd=parity_dir, env=clean_env, text=True)
        assert json.loads(out_env)["services"]["inspection"]["image"] == "custom-rknn:9.9"
        out_empty = subprocess.check_output(
            ["docker", "compose", "config", "--format", "json"],
            cwd=parity_dir,
            env={**clean_env, "INSPECTION_RKNN_IMAGE": ""},
            text=True,
        )
        assert json.loads(out_empty)["services"]["inspection"]["image"] == (
            "sensecraft-missionpack.seeed.cn/solution/edge-inspection-rknn:0.2.3"
            "@sha256:a0d09635a12b124d70f1e833beb6eea3758559d355fdba39159add9b00195168"
        )


def test_vision_expand_failure_matrix_all_9_paths(tmp_path):
    """Parameterize ALL 9 RK deployment paths across missing-image, failed-probe, corrupted-staged, transient/persistent ENOSPC, and blocked signals."""
    fake_site = _make_fake_rknnlite(tmp_path)
    fake_mpp_root = _make_fake_mpp_libs(tmp_path)

    # Precompute the exact digest that staging fake_site produces so we can test R10-M2 corrupted-staged mismatch!
    probe_tree = tmp_path / "digest_ref"
    shutil.copytree(fake_site / "rknnlite", probe_tree / "rknnlite")
    expected_rknn_hash = _compute_tree_digest(probe_tree)

    all_9_paths = [
        ("asm_rk3576_loc", "solutions/edge_inspection_assembly/devices/rk3576_assembly.yaml", "Configure and stage RKNN inspection runtime", False, "assembly"),
        ("asm_rk3576_rem", "solutions/edge_inspection_assembly/devices/rk3576_assembly.yaml", "Configure and stage RKNN inspection runtime", True, "assembly"),
        ("asm_rk3588_loc", "solutions/edge_inspection_assembly/devices/rk3588_assembly.yaml", "Configure and stage RKNN inspection runtime", False, "assembly"),
        ("asm_rk3588_rem", "solutions/edge_inspection_assembly/devices/rk3588_assembly.yaml", "Configure and stage RKNN inspection runtime", True, "assembly"),
        ("surf_rk3576_loc", "solutions/edge_inspection_surface/devices/rk3576_inspection.yaml", "Configure and stage RKNN inspection runtime", False, "surface"),
        ("surf_rk3576_rem", "solutions/edge_inspection_surface/devices/rk3576_inspection.yaml", "Configure and stage RKNN inspection runtime", True, "surface"),
        ("surf_rk3588_loc", "solutions/edge_inspection_surface/devices/rk3588_inspection.yaml", "Configure and stage RKNN inspection runtime", False, "surface"),
        ("surf_rk3588_rem", "solutions/edge_inspection_surface/devices/rk3588_inspection.yaml", "Configure and stage RKNN inspection runtime", True, "surface"),
        ("sec_rk3576_rem", "solutions/edge_security/devices/rk3576_detector.yaml", "Configure and stage RK3576 security runtime", True, "security"),
    ]
    assert len(all_9_paths) == 9

    for label, rel_yaml, act_name, is_remote, kind in all_9_paths:
        tx_act = _find_action(rel_yaml, act_name, remote=is_remote)
        tx_dir = tmp_path / f"m9_{label}"
        state_file: Path | None = None
        orig_state: bytes | None = None

        if kind == "security":
            wd = tx_dir / "rk3576_detector"
            (wd / "config").mkdir(parents=True)
            (wd / "docker-compose.yml").write_text("services: {}\n", encoding="utf-8")
            script = (
                tx_act["run"]
                .replace("/home/{{username}}/edge-security-rk3576/rk3576_detector", str(wd))
                .replace('("/usr/lib", "/lib")', f"({str(fake_mpp_root)!r},)")
                .replace('("/usr/lib",)', f"({str(fake_mpp_root)!r},)")
            )
            cfg_file = wd / "config/detector.yaml"
            orig_cfg = b'device_id: "old"\r\nsource: "rtsp://10.0.0.1/old"\r\n'
            base_env = {
                **os.environ,
                "PYTHONPATH": str(fake_site),
                "INPUT_DEVICE_ID": "new-id",
                "INPUT_STREAM_ID": "cam-1",
                "INPUT_RTSP_URL": "rtsp://10.0.0.9/live",
                "INPUT_HOST": "10.0.0.2",
            }
        else:
            sol_sub = "edge_inspection_assembly" if kind == "assembly" else "edge_inspection_surface"
            board = "rk3588" if "rk3588" in rel_yaml else "rk3576"
            dev_id = f"{board}_{'assembly' if kind == 'assembly' else 'inspection'}"
            wd = tx_dir / "assets/rk"
            _copy_rk_assets(REPO_ROOT / f"solutions/{sol_sub}/assets/rk", wd)
            remote_slug = f"edge-inspection-{kind}-{board}"
            script = tx_act["run"].replace(f"/home/{{{{username}}}}/{remote_slug}/{dev_id}", str(wd))
            cfg_file = wd / "config/config.json"
            orig_cfg = ((wd / "config/config.template.json").read_text(encoding="utf-8").replace("\n", "\r\n")).encode("utf-8")
            if kind == "assembly":
                state_file = wd / "config/calibration.state.json"
                orig_state = b'{\r\n  "assembly": {"min_score": 0.42},\r\n  "managed_primary_stream_id": "line1-pcb",\r\n  "managed_dimension_stream_id": "gauge-cam"\r\n}\r\n'
                state_file.write_bytes(orig_state)
                state_file.chmod(0o640)
            else:
                state_file = wd / "config/deployment.state.json"
                orig_state = b'{\r\n  "managed_primary_stream_id": "line1-cam1"\r\n}\r\n'
                state_file.write_bytes(orig_state)
                state_file.chmod(0o640)
            base_env = {
                **os.environ,
                "PYTHONPATH": str(fake_site),
                "INPUT_DEVICE_NAME": "new-station",
                "INPUT_STREAM_ID": "cam-1",
                "INPUT_SOURCE_URI": "rtsp://10.0.0.9/live",
                "INPUT_DIMENSION_SOURCE_URI": "",
                "INPUT_SOURCE_FPS": "10",
                "INPUT_MODBUS_UNIT_ID": "1",
                "INPUT_MIN_SCORE": "0.35",
            }
            base_env.pop("INSPECTION_RKNN_IMAGE", None)

        old_staged = wd / ".staged/rknnsite-existinglive"
        old_staged.mkdir(parents=True)
        (old_staged / "marker").write_text("live-mounted-immutable", encoding="utf-8")
        cfg_file.write_bytes(orig_cfg)
        cfg_file.chmod(0o640)
        env_file = wd / ".env"
        orig_env = b"CUSTOM_KEEP=1\r\nRKNNSITE_DIR=./.staged/rknnsite-existinglive\r\n"
        env_file.write_bytes(orig_env)
        env_file.chmod(0o600)

        def _assert_unmodified():
            assert cfg_file.read_bytes() == orig_cfg, label
            assert stat.S_IMODE(cfg_file.stat().st_mode) == 0o640, label
            assert env_file.read_bytes() == orig_env, label
            assert (old_staged / "marker").read_text(encoding="utf-8") == "live-mounted-immutable", label
            if state_file is not None and orig_state is not None:
                assert state_file.read_bytes() == orig_state, label
                assert stat.S_IMODE(state_file.stat().st_mode) == 0o640, label

        # (A) Missing image / pull failure
        log_miss = tx_dir / "miss.log"
        bin_miss = _make_stub_bin(tx_dir / "bin_miss", {"docker": f'echo "$*" >> "{log_miss}"; if [ "$1" = "image" ] || [ "$1" = "pull" ]; then exit 1; else exit 0; fi'})
        assert subprocess.run(["sh", "-c", script], cwd=tx_dir, env={**base_env, "PATH": bin_miss}, capture_output=True, text=True, timeout=15).returncode != 0
        _assert_unmodified()
        assert not any(ln.startswith("compose ") for ln in log_miss.read_text(encoding="utf-8").splitlines())

        # (B) R10-m6: Failed `docker run` container probe -> zero mutations, temp staging cleaned
        bin_probe_fail = _make_stub_bin(tx_dir / "bin_pfail", {"docker": 'if [ "$1" = "run" ]; then exit 1; else exit 0; fi'})
        assert subprocess.run(["sh", "-c", script], cwd=tx_dir, env={**base_env, "PATH": bin_probe_fail}, capture_output=True, text=True, timeout=15).returncode != 0
        _assert_unmodified()
        assert not list((wd / ".staged").glob(".tmp.*"))

        # (C) R10-M2: Corrupted pre-existing .staged/rknnsite-<hash> directory -> fails with integrity mismatch!
        corrupt_dir = wd / f".staged/rknnsite-{expected_rknn_hash}"
        corrupt_dir.mkdir(parents=True)
        (corrupt_dir / "tampered").write_text("bad", encoding="utf-8")
        bin_ok = _make_stub_bin(tx_dir / "bin_ok", {"docker": "exit 0"})
        r_corrupt = subprocess.run(["sh", "-c", script], cwd=tx_dir, env={**base_env, "PATH": bin_ok}, capture_output=True, text=True, timeout=15)
        assert r_corrupt.returncode != 0 and "integrity mismatch" in r_corrupt.stderr, (label, r_corrupt.stderr)
        _assert_unmodified()
        shutil.rmtree(corrupt_dir)

        # (C2) R11-m4: Independent GStreamer corruption check (valid rknnsite-<hash>, corrupted gstmpp-<hash>)
        if kind == "security":
            expected_mpp_hash = _compute_tree_digest(fake_mpp_root)
            valid_rknn = wd / f".staged/rknnsite-{expected_rknn_hash}"
            shutil.copytree(fake_site / "rknnlite", valid_rknn / "rknnlite")
            corrupt_mpp = wd / f".staged/gstmpp-{expected_mpp_hash}"
            corrupt_mpp.mkdir(parents=True)
            (corrupt_mpp / "tampered.so").write_text("bad", encoding="utf-8")
            r_corrupt_mpp = subprocess.run(["sh", "-c", script], cwd=tx_dir, env={**base_env, "PATH": bin_ok}, capture_output=True, text=True, timeout=15)
            assert r_corrupt_mpp.returncode != 0 and "integrity mismatch" in r_corrupt_mpp.stderr and "gstmpp-" in r_corrupt_mpp.stderr, r_corrupt_mpp.stderr
            _assert_unmodified()
            shutil.rmtree(valid_rknn)
            shutil.rmtree(corrupt_mpp)

        # Compute exact indentation for commit fault injection
        target_line = next(ln for ln in script.splitlines() if "write_secure_bytes(target, payload)" in ln)
        pad = target_line[: len(target_line) - len(target_line.lstrip())]

        # (D) Transient mid-commit OSError on .env -> restores config.json, calibration.state.json, .env (bytes + 0640 mode)
        s_transient = script.replace(
            "write_secure_bytes(target, payload)",
            f"if target == env_path:\n{pad}    raise OSError('transient ENOSPC')\n{pad}write_secure_bytes(target, payload)",
        )
        assert subprocess.run(["sh", "-c", s_transient], cwd=tx_dir, env={**base_env, "PATH": bin_ok}, capture_output=True, text=True, timeout=15).returncode != 0
        _assert_unmodified()

        # (E) R9-M1: Persistent ENOSPC on BOTH commit and restore -> explicitly reports "rollback incomplete"
        s_persist = s_transient.replace(
            "write_secure_bytes(target, orig_bytes, mode=orig_mode)",
            "raise OSError('persistent restore ENOSPC')",
        )
        r_pe = subprocess.run(["sh", "-c", s_persist], cwd=tx_dir, env={**base_env, "PATH": bin_ok}, capture_output=True, text=True, timeout=15)
        assert r_pe.returncode != 0 and "rollback incomplete" in r_pe.stderr and "rolled back cleanly" not in (r_pe.stdout + r_pe.stderr), (label, r_pe.stderr)
        cfg_file.write_bytes(orig_cfg)
        cfg_file.chmod(0o640)
        env_file.write_bytes(orig_env)
        if state_file is not None and orig_state is not None:
            state_file.write_bytes(orig_state)
            state_file.chmod(0o640)

        # (F) R10-M7: SIGTERM + SIGINT + SIGHUP queued during commit/restore critical section are kernel-blocked until restore finishes!
        s_sig = script.replace(
            "write_secure_bytes(target, payload)",
            f"if target == env_path:\n{pad}    os.kill(os.getpid(), signal.SIGTERM); os.kill(os.getpid(), signal.SIGHUP); os.kill(os.getpid(), signal.SIGINT); raise RuntimeError('fault under signal storm')\n{pad}write_secure_bytes(target, payload)",
        )
        r_sig = subprocess.run(["sh", "-c", s_sig], cwd=tx_dir, env={**base_env, "PATH": bin_ok}, capture_output=True, text=True, timeout=15)
        assert r_sig.returncode != 0, label
        _assert_unmodified()


def test_vision_expand_readiness_and_security_probes(tmp_path):
    """Verify R10-M5 per-stream external MQTT readiness, R10-M6 strict /debug/decode, R10-M1 read-only Compose check, ports, and model retry."""
    # R10-M5 + R9-M6 + R9-M7: inspection readiness across all 8 paths (including wrong-camera external MQTT rejection!)
    for sol_id, act_name, prefix in (
        ("edge_inspection_assembly", "Wait for the first verdict", "assembly"),
        ("edge_inspection_surface", "Verify the inspector is publishing", "inspection"),
    ):
        for board in ("rk3576", "rk3588"):
            for is_remote in (False, True):
                rel_path = f"solutions/{sol_id}/devices/{board}_{prefix}.yaml"
                wait_act = _find_action(rel_path, act_name, remote=is_remote)
                cases = [
                    ("zero_frames", 'printf \'{"frames_processed": 0}\'', 'printf \'{"stream_id":"pcb-cam","verdict":"OK"}\'', "mosquitto", False, 0, 2),
                    ("bool_frames", 'printf \'{"frames_processed": true}\'', 'printf \'{"stream_id":"pcb-cam","verdict":"OK"}\'', "mosquitto", False, 0, 2),
                    ("stagnant_frames", 'printf \'{"frames_processed": 5}\'', 'printf \'{"stream_id":"pcb-cam","verdict":"OK"}\'', "mosquitto", False, 0, 2),
                    ("curl_exit18_with_valid_json", "CURL_EXIT18", 'printf \'{"stream_id":"pcb-cam","verdict":"OK"}\'', "mosquitto", False, 0, 2),
                    ("empty_mqtt", None, "exit 0", "mosquitto", False, 1, 2),
                    ("failed_mqtt", None, "exit 1", "mosquitto", False, 1, 2),
                    ("mqtt_exit1_with_valid_json", None, 'printf \'{"stream_id":"pcb-cam","verdict":"OK"}\'; exit 1', "mosquitto", False, 1, 2),
                    ("wrong_stream_mqtt", None, 'printf \'{"stream_id":"other-cam","verdict":"OK"}\'', "mosquitto", False, 1, 2),
                    ("advancing_ok", None, 'printf \'{"stream_id":"pcb-cam","verdict":"OK"}\'', "mosquitto", True, 1, 2),
                    ("ext_mqtt_missing_telemetry", None, "exit 1", "10.0.0.99", False, 0, 2),
                    ("ext_mqtt_stagnant_pub", "EXT_STAGNANT_PUB", "exit 1", "10.0.0.99", False, 0, 2),
                    ("ext_mqtt_wrong_camera_advancing", "EXT_WRONG_CAM", "exit 1", "10.0.0.99", False, 0, 1),
                    ("ext_mqtt_multicam_ambiguous_primary_cap_only", "EXT_MULTICAM_AMBIG", "exit 1", "10.0.0.99", False, 0, 1),
                    ("ext_mqtt_cfg_two_reported_one_ambiguous", "EXT_CFG_TWO_REPORTED_ONE", "exit 1", "10.0.0.99", False, 0, 1),
                    ("ext_mqtt_multicam_processing_only_rejected", "EXT_MULTICAM_PROC_ONLY", "exit 1", "10.0.0.99", False, 0, 1),
                    ("ext_mqtt_multicam_counter_switch_rejected", "EXT_MULTICAM_COUNTER_SWITCH", "exit 1", "10.0.0.99", False, 0, 2),
                    ("ext_mqtt_multicam_per_stream_stalled", "EXT_MULTICAM_PER_STREAM_STALLED", "exit 1", "10.0.0.99", False, 0, 2),
                    ("ext_mqtt_multicam_per_stream_ok", "EXT_MULTICAM_PER_STREAM_OK", "exit 1", "10.0.0.99", True, 0, 2),
                    ("ext_mqtt_primary_down", "EXT_PRIMARY_DOWN", "exit 1", "10.0.0.99", False, 0, 2),
                    ("ext_mqtt_primary_and_pub_advancing", "EXT_OK", "exit 1", "10.0.0.99", True, 0, 2),
                ]
                for case_name, curl_body, docker_body, mqtt_host, should_pass, expected_mqtt_calls, expected_curl_calls in cases:
                    case_dir = tmp_path / f"r_{prefix}_{board}_{'r' if is_remote else 'l'}_{case_name}"
                    rk_wd = case_dir / "assets/rk"
                    (rk_wd / "config").mkdir(parents=True)
                    (rk_wd / "docker-compose.yml").write_text("services: {}\n", encoding="utf-8")
                    cfg_mqtt = {"host": mqtt_host}
                    if mqtt_host != "mosquitto":
                        cfg_mqtt["topic"] = "plant/\\camera/{stream_id}/verdict "
                    cfg_sources = (
                        [{"stream_id": "pcb-cam"}, {"stream_id": "aux-cam"}]
                        if case_name in (
                            "ext_mqtt_wrong_camera_advancing",
                            "ext_mqtt_multicam_ambiguous_primary_cap_only",
                            "ext_mqtt_cfg_two_reported_one_ambiguous",
                            "ext_mqtt_multicam_processing_only_rejected",
                            "ext_mqtt_multicam_counter_switch_rejected",
                            "ext_mqtt_multicam_per_stream_stalled",
                            "ext_mqtt_multicam_per_stream_ok",
                        )
                        else [{"stream_id": "pcb-cam"}]
                    )
                    (rk_wd / "config/config.json").write_text(
                        json.dumps({"mqtt": cfg_mqtt, "sources": cfg_sources}),
                        encoding="utf-8",
                    )

                    remote_slug = f"edge-inspection-{'assembly' if prefix == 'assembly' else 'surface'}-{board}"
                    run_script = wait_act["run"].replace(
                        f"/home/{{{{username}}}}/{remote_slug}/{board}_{prefix}", str(rk_wd)
                    )
                    curl_log = case_dir / "curl.calls"
                    docker_log = case_dir / "docker.calls"
                    frame_counter = case_dir / "frames"
                    frame_counter.write_text("5\n", encoding="utf-8")
                    if curl_body is None:
                        c_script = (
                            f'echo 1 >> "{curl_log}"; '
                            f'n=$(cat "{frame_counter}"); echo $((n + 1)) > "{frame_counter}"; '
                            f'printf \'{{"frames_processed": %s}}\' "$n"'
                        )
                    elif curl_body == "CURL_EXIT18":
                        c_script = (
                            f'echo 1 >> "{curl_log}"; '
                            f'n=$(cat "{frame_counter}"); echo $((n + 1)) > "{frame_counter}"; '
                            f'printf \'{{"frames_processed": %s}}\' "$n"; exit 18'
                        )
                    elif curl_body == "EXT_STAGNANT_PUB":
                        c_script = (
                            f'echo 1 >> "{curl_log}"; n=$(cat "{frame_counter}"); echo $((n + 1)) > "{frame_counter}"; '
                            f'printf \'{{"frames_processed": %s, "sources": [{{"stream_id": "pcb-cam", "frames_captured": %s, "down": false}}], '
                            f'"mqtt": {{"type": "MqttPublisher", "connected": true, "published": 1, "rejected": 0, "failed": 0}}}}\' "$n" "$n"'
                        )
                    elif curl_body == "EXT_WRONG_CAM":
                        c_script = (
                            f'echo 1 >> "{curl_log}"; n=$(cat "{frame_counter}"); echo $((n + 1)) > "{frame_counter}"; '
                            f'printf \'{{"frames_processed": %s, "sources": [{{"stream_id": "pcb-cam", "frames_captured": 1, "down": false}}, '
                            f'{{"stream_id": "aux-cam", "frames_captured": %s, "down": false}}], '
                            f'"mqtt": {{"type": "MqttPublisher", "connected": true, "published": %s, "rejected": 0, "failed": 0}}}}\' "$n" "$n" "$n"'
                        )
                    elif curl_body == "EXT_MULTICAM_AMBIG":
                        # R18-M4: Primary capture advances AND aux publishes, but no per-stream processed/published counter -> MUST NOT pass!
                        c_script = (
                            f'echo 1 >> "{curl_log}"; n=$(cat "{frame_counter}"); echo $((n + 1)) > "{frame_counter}"; '
                            f'printf \'{{"frames_processed": %s, "sources": [{{"stream_id": "pcb-cam", "frames_captured": %s, "down": false}}, '
                            f'{{"stream_id": "aux-cam", "frames_captured": %s, "down": false}}], '
                            f'"mqtt": {{"type": "MqttPublisher", "connected": true, "published": %s, "rejected": 0, "failed": 0}}}}\' "$n" "$n" "$n" "$n"'
                        )
                    elif curl_body == "EXT_CFG_TWO_REPORTED_ONE":
                        # R21-M1: config.json has 2 configured sources while /healthz.sources only reports 1 -> MUST NOT use single-source fallback!
                        c_script = (
                            f'echo 1 >> "{curl_log}"; n=$(cat "{frame_counter}"); echo $((n + 1)) > "{frame_counter}"; '
                            f'printf \'{{"frames_processed": %s, "sources": [{{"stream_id": "pcb-cam", "frames_captured": %s, "down": false}}], '
                            f'"mqtt": {{"type": "MqttPublisher", "connected": true, "published": %s, "rejected": 0, "failed": 0}}}}\' "$n" "$n" "$n"'
                        )
                    elif curl_body == "EXT_MULTICAM_PROC_ONLY":
                        # R20-M1: Primary frames_processed advances while only aux publishes (no primary publication counter) -> MUST reject as AMBIGUOUS!
                        c_script = (
                            f'echo 1 >> "{curl_log}"; n=$(cat "{frame_counter}"); echo $((n + 1)) > "{frame_counter}"; '
                            f'printf \'{{"frames_processed": %s, "sources": [{{"stream_id": "pcb-cam", "frames_captured": %s, "frames_processed": %s, "down": false}}, '
                            f'{{"stream_id": "aux-cam", "frames_captured": %s, "verdicts_published": %s, "down": false}}], '
                            f'"mqtt": {{"type": "MqttPublisher", "connected": true, "published": %s, "rejected": 0, "failed": 0}}}}\' "$n" "$n" "$n" "$n" "$n" "$n"'
                        )
                    elif curl_body == "EXT_MULTICAM_COUNTER_SWITCH":
                        # R19-M1 + R20-M1: Poll 1 has verdicts_published=2 & mqtt_published=50; poll 2 drops verdicts_published & keeps mqtt_published=50 -> MUST NOT pass!
                        c_script = (
                            f'echo 1 >> "{curl_log}"; n=$(cat "{frame_counter}"); echo $((n + 1)) > "{frame_counter}"; '
                            'if [ "$n" -eq 5 ]; then '
                            'printf \'{"frames_processed": 100, "sources": [{"stream_id": "pcb-cam", "frames_captured": 100, "verdicts_published": 2, "mqtt_published": 50, "down": false}, '
                            '{"stream_id": "aux-cam", "frames_captured": 100, "verdicts_published": 86, "down": false}], '
                            '"mqtt": {"type": "MqttPublisher", "connected": true, "published": 88, "rejected": 0, "failed": 0}}\'; '
                            'else '
                            'printf \'{"frames_processed": 101, "sources": [{"stream_id": "pcb-cam", "frames_captured": 101, "mqtt_published": 50, "down": false}, '
                            '{"stream_id": "aux-cam", "frames_captured": 101, "verdicts_published": 87, "down": false}], '
                            '"mqtt": {"type": "MqttPublisher", "connected": true, "published": 89, "rejected": 0, "failed": 0}}\'; '
                            'fi'
                        )
                    elif curl_body == "EXT_MULTICAM_PER_STREAM_STALLED":
                        c_script = (
                            f'echo 1 >> "{curl_log}"; n=$(cat "{frame_counter}"); echo $((n + 1)) > "{frame_counter}"; '
                            f'printf \'{{"frames_processed": %s, "sources": [{{"stream_id": "pcb-cam", "frames_captured": %s, "verdicts_published": 1, "down": false}}, '
                            f'{{"stream_id": "aux-cam", "frames_captured": %s, "verdicts_published": %s, "down": false}}], '
                            f'"mqtt": {{"type": "MqttPublisher", "connected": true, "published": %s, "rejected": 0, "failed": 0}}}}\' "$n" "$n" "$n" "$n" "$n"'
                        )
                    elif curl_body == "EXT_MULTICAM_PER_STREAM_OK":
                        c_script = (
                            f'echo 1 >> "{curl_log}"; n=$(cat "{frame_counter}"); echo $((n + 1)) > "{frame_counter}"; '
                            f'printf \'{{"frames_processed": %s, "sources": [{{"stream_id": "pcb-cam", "frames_captured": %s, "verdicts_published": %s, "down": false}}, '
                            f'{{"stream_id": "aux-cam", "frames_captured": %s, "verdicts_published": %s, "down": false}}], '
                            f'"mqtt": {{"type": "MqttPublisher", "connected": true, "published": %s, "rejected": 0, "failed": 0}}}}\' "$n" "$n" "$n" "$n" "$n" "$n"'
                        )
                    elif curl_body == "EXT_PRIMARY_DOWN":
                        c_script = (
                            f'echo 1 >> "{curl_log}"; n=$(cat "{frame_counter}"); echo $((n + 1)) > "{frame_counter}"; '
                            f'printf \'{{"frames_processed": %s, "sources": [{{"stream_id": "pcb-cam", "frames_captured": %s, "down": true}}], '
                            f'"mqtt": {{"type": "MqttPublisher", "connected": true, "published": %s, "rejected": 0, "failed": 0}}}}\' "$n" "$n" "$n"'
                        )
                    elif curl_body == "EXT_OK":
                        c_script = (
                            f'echo 1 >> "{curl_log}"; n=$(cat "{frame_counter}"); echo $((n + 1)) > "{frame_counter}"; '
                            f'printf \'{{"frames_processed": %s, "sources": [{{"stream_id": "pcb-cam", "frames_captured": %s, "down": false}}], '
                            f'"mqtt": {{"type": "MqttPublisher", "connected": true, "published": %s, "rejected": 0, "failed": 0}}}}\' "$n" "$n" "$n"'
                        )
                    else:
                        c_script = f'echo 1 >> "{curl_log}"; {curl_body}'
                    d_script = (
                        f'echo "$*" >> "{docker_log}"; '
                        'if [ "$1" = "logs" ]; then echo "rtsp://cam:RTSP_CRED_SENTINEL@10.0.0.5/h264?token=TOK_SENTINEL"; exit 0; fi; '
                        f'{docker_body}'
                    )
                    stub_path = _make_stub_bin(
                        case_dir / "bin",
                        {
                            "date": _make_stepping_date_script(case_dir / "tick", step=50),
                            "sleep": "exit 0",
                            "curl": c_script,
                            "docker": d_script,
                        },
                    )
                    res = subprocess.run(
                        ["sh", "-c", run_script],
                        cwd=case_dir,
                        env={**os.environ, "PATH": stub_path, "INPUT_DEVICE_NAME": "line1", "INPUT_STREAM_ID": "pcb-cam"},
                        capture_output=True,
                        text=True,
                        timeout=15,
                    )
                    calls = len(curl_log.read_text(encoding="utf-8").splitlines()) if curl_log.exists() else 0
                    assert calls == expected_curl_calls, (rel_path, is_remote, case_name, calls, expected_curl_calls)
                    d_lines = docker_log.read_text(encoding="utf-8").splitlines() if docker_log.exists() else []
                    sub_calls = sum(1 for ln in d_lines if "mosquitto_sub" in ln)
                    assert sub_calls == expected_mqtt_calls, (rel_path, is_remote, case_name, sub_calls, expected_mqtt_calls)
                    assert "RTSP_CRED_SENTINEL" not in (res.stdout + res.stderr)
                    assert "TOK_SENTINEL" not in (res.stdout + res.stderr)
                    if case_name in (
                        "ext_mqtt_multicam_ambiguous_primary_cap_only",
                        "ext_mqtt_cfg_two_reported_one_ambiguous",
                        "ext_mqtt_multicam_processing_only_rejected",
                    ):
                        assert "'plant/\\camera/pcb-cam/verdict ' on 10.0.0.99" in res.stderr
                    assert (res.returncode == 0) is should_pass, (rel_path, is_remote, case_name, res.stdout, res.stderr)

    # R10-M1 + R9-m1: BOTH inspection AND security Compose prerequisites fail when only legacy docker-compose exists
    for rel_yaml, remote_flag in (
        ("solutions/edge_inspection_assembly/devices/rk3576_assembly.yaml", False),
        ("solutions/edge_security/devices/rk3576_detector.yaml", True),
    ):
        comp_act = _find_action(rel_yaml, "Ensure docker compose command", remote=remote_flag)
        stub_legacy = _make_stub_bin(
            tmp_path / f"comp_{Path(rel_yaml).stem}",
            {
                "docker": 'if [ "$1" = "info" ]; then exit 0; else exit 1; fi',
                "docker-compose": "echo 'docker-compose version 1.29.2'; exit 0",
            },
        )
        assert subprocess.run(["sh", "-c", comp_act["run"]], env={**os.environ, "PATH": stub_legacy}, capture_output=True, text=True, timeout=15).returncode != 0

    # Security hub readiness (non-disclosing + strict HTTP 200 + ok:true)
    sec_wait = _find_action("solutions/edge_security/devices/rk3576_detector.yaml", "Wait for the hub to answer", remote=True)
    for case_name, curl_body, should_pass in (
        ("unreachable", "exit 7", False),
        ("non_json_200", 'out=""; while [ "$#" -gt 0 ]; do if [ "$1" = "-o" ]; then out="$2"; shift 2; else shift; fi; done; printf "not-json" > "$out"; printf "200"', False),
        ("ok_false_200", 'out=""; while [ "$#" -gt 0 ]; do if [ "$1" = "-o" ]; then out="$2"; shift 2; else shift; fi; done; printf \'{"ok": false}\' > "$out"; printf "200"', False),
        ("curl_fail_with_ok_json", 'out=""; while [ "$#" -gt 0 ]; do if [ "$1" = "-o" ]; then out="$2"; shift 2; else shift; fi; done; printf \'{"ok": true}\' > "$out"; printf "200"; exit 18', False),
        ("http_503_with_ok_json", 'out=""; while [ "$#" -gt 0 ]; do if [ "$1" = "-o" ]; then out="$2"; shift 2; else shift; fi; done; printf \'{"ok": true}\' > "$out"; printf "503"', False),
        ("ok_true_200", 'out=""; while [ "$#" -gt 0 ]; do if [ "$1" = "-o" ]; then out="$2"; shift 2; else shift; fi; done; printf \'{"ok": true}\' > "$out"; printf "200"', True),
    ):
        case_dir = tmp_path / f"hub_{case_name}"
        curl_log = case_dir / "curl.calls"
        stub_path = _make_stub_bin(
            case_dir / "bin",
            {
                "date": _make_stepping_date_script(case_dir / "tick", step=50),
                "sleep": "exit 0",
                "curl": f'echo 1 >> "{curl_log}"; {curl_body}',
                "docker": 'echo "ADMIN_PASSWORD_SENTINEL_12345"',
            },
        )
        res = subprocess.run(["sh", "-c", sec_wait["run"]], env={**os.environ, "PATH": stub_path}, capture_output=True, text=True, timeout=15)
        assert "ADMIN_PASSWORD_SENTINEL_12345" not in (res.stdout + res.stderr)
        assert (res.returncode == 0) is should_pass, (case_name, res.stdout, res.stderr)

    # Security credential check
    cred_act = _find_action("solutions/edge_security/devices/rk3576_detector.yaml", "Confirm initial admin credential file exists", remote=True)
    for c_name, d_body, should_pass in (
        ("hub_not_running", 'if [ "$1" = "inspect" ]; then echo "false"; else exit 1; fi', False),
        ("neither_file_exists", 'if [ "$1" = "inspect" ]; then echo "true"; else exit 1; fi', False),
        ("initial_password_present", 'if [ "$1" = "inspect" ]; then echo "true"; elif [ "$*" = "exec edge_security_rk3576-hub-1 test -s /data/initial-password.txt" ]; then exit 0; else exit 1; fi', True),
        ("existing_hub_db", 'if [ "$1" = "inspect" ]; then echo "true"; elif [ "$*" = "exec edge_security_rk3576-hub-1 test -s /data/hub.db" ]; then exit 0; else exit 1; fi', True),
    ):
        stub_c = _make_stub_bin(tmp_path / f"cred_{c_name}/bin", {"docker": d_body})
        r_c = subprocess.run(["sh", "-c", cred_act["run"]], env={**os.environ, "PATH": stub_c}, capture_output=True, text=True, timeout=15)
        assert (r_c.returncode == 0) is should_pass, c_name

    # R10-M6 + R18-M2 + R21-m1: Security /debug/decode requires decode=='hw' AND decoder_factory=='mppvideodec',
    # preview.jpg requires curl exit 0 AND a structurally valid decodable JPEG (rejecting 6-byte magic-only stub),
    # and NEVER interpolates response fields!
    valid_1x1_jpg = bytes.fromhex(
        "ffd8ffe000104a46494600010101004800480000"
        "ffdb004300030202030202030303030403030405"
        "0805050404050a070706080c0a0c0c0b0a0b0b0d"
        "0e12100d0e110e0b0b1016101113141515150c0f"
        "171816141812141514ffc0000b08000100010101"
        "1100ffc400140001000000000000000000000000"
        "00000009ffc40014100100000000000000000000"
        "000000000000ffda0008010100003f00401fffd9"
    )
    det_act = _find_action("solutions/edge_security/devices/rk3576_detector.yaml", "Confirm the detector reached the accelerator", remote=True)
    for d_name, decode_payload, preview_bytes, preview_rc, should_pass in (
        ("sw_with_mpp_factory_rejected", '{"decode":"sw","decoder_factory":"mppvideodec"}', valid_1x1_jpg, 0, False),
        ("nested_sentinel_in_decode_rejected_and_hidden", '{"decode":{"url":"rtsp://u:RTSP_CRED_SENTINEL@10.0.0.5/h264"},"decoder_factory":"mppvideodec"}', valid_1x1_jpg, 0, False),
        ("substring_in_error_rejected", '{"decode":"sw","decoder_factory":"avdec_h264","available":["mppvideodec"],"error":"rtsp://u:RTSP_CRED_SENTINEL@10.0.0.5/h264"}', valid_1x1_jpg, 0, False),
        ("malformed_json_with_token_rejected", 'not-json "mppvideodec" rtsp://u:RTSP_CRED_SENTINEL@10.0.0.5/h264', valid_1x1_jpg, 0, False),
        ("preview_curl_exit18_with_valid_jpeg_rejected", '{"decode":"hw","decoder_factory":"mppvideodec"}', valid_1x1_jpg, 18, False),
        ("preview_invalid_6byte_jpeg_rejected", '{"decode":"hw","decoder_factory":"mppvideodec"}', b"\xff\xd8\xff\xe0\xff\xd9", 0, False),
        ("preview_empty_entropy_jpeg_rejected", '{"decode":"hw","decoder_factory":"mppvideodec"}', bytes.fromhex("ffd8ffc00008080001000101ffda0002ffd9"), 0, False),
        ("exact_hw_and_mppvideodec_ok", '{"decode":"hw","decoder_factory":"mppvideodec"}', valid_1x1_jpg, 0, True),
    ):
        d_dir = tmp_path / f"det_dec_{d_name}"
        d_dir.mkdir(parents=True, exist_ok=True)
        jpg_fixture = d_dir / "fixture.jpg"
        jpg_fixture.write_bytes(preview_bytes)
        stub_d = _make_stub_bin(
            d_dir / "bin",
            {
                "date": _make_stepping_date_script(d_dir / "tick", step=50),
                "sleep": "exit 0",
                "curl": (
                    'case "$*" in '
                    f'*debug/decode*) printf %s {json.dumps(decode_payload)} ;; '
                    '*preview.jpg*) out=""; while [ "$#" -gt 0 ]; do if [ "$1" = "-o" ]; then out="$2"; shift 2; else shift; fi; done; '
                    f'cp "{jpg_fixture}" "$out"; printf "200"; exit {preview_rc} ;; '
                    'esac'
                ),
                "docker": (
                    'if [ "$1" = "logs" ]; then echo "rtsp://u:RTSP_CRED_SENTINEL@10.0.0.5/h264"; exit 0; '
                    'elif [ "$1" = "inspect" ]; then case "$*" in *RestartCount*) echo "0" ;; *) echo "true/false" ;; esac; '
                    'else exit 0; fi'
                ),
            },
        )
        r_d = subprocess.run(["sh", "-c", det_act["run"]], env={**os.environ, "PATH": stub_d}, capture_output=True, text=True, timeout=15)
        assert "RTSP_CRED_SENTINEL" not in (r_d.stdout + r_d.stderr), (d_name, r_d.stdout, r_d.stderr)
        assert (r_d.returncode == 0) is should_pass, (d_name, r_d.stdout, r_d.stderr)

    # R4-M2 + R14-M1: Bridge-network port ownership check with MULTI-ROW docker ps output in BOTH row orders across all 9 paths!
    # Port 502 = 0x01F6, Port 1883 = 0x075B, Port 8080 = 0x1F90, Port 8090 = 0x1F9A, Port 8099 = 0x1FA3
    fake_proc = tmp_path / "fake_proc_tcp"
    fake_proc_insp_all = (
        "  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode\n"
        "   0: 00000000:01F6 00000000:0000 0A 00000000:00000000 00:00000000 00:00000000     0        0 10001 1 0\n"
        "   1: 00000000:1F90 00000000:0000 0A 00000000:00000000 00:00000000 00:00000000     0        0 10002 1 0\n"
        "   2: 0100007F:075B 00000000:0000 0A 00000000:00000000 00:00000000 00:00000000   100        0 10003 1 0\n"
    )
    fake_proc_sec_all = (
        "  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode\n"
        "   0: 00000000:1F9A 00000000:0000 0A 00000000:00000000 00:00000000 00:00000000     0        0 20001 1 0\n"
        "   1: 00000000:1FA3 00000000:0000 0A 00000000:00000000 00:00000000 00:00000000     0        0 20002 1 0\n"
        "   2: 0100007F:075B 00000000:0000 0A 00000000:00000000 00:00000000 00:00000000   100        0 20003 1 0\n"
    )
    port_targets = [
        ("asm_3576_l", "solutions/edge_inspection_assembly/devices/rk3576_assembly.yaml", "Check ports 502, 8080 and 1883 are free", False, False),
        ("asm_3576_r", "solutions/edge_inspection_assembly/devices/rk3576_assembly.yaml", "Check ports 502, 8080 and 1883 are free", True, False),
        ("asm_3588_l", "solutions/edge_inspection_assembly/devices/rk3588_assembly.yaml", "Check ports 502, 8080 and 1883 are free", False, False),
        ("asm_3588_r", "solutions/edge_inspection_assembly/devices/rk3588_assembly.yaml", "Check ports 502, 8080 and 1883 are free", True, False),
        ("surf_3576_l", "solutions/edge_inspection_surface/devices/rk3576_inspection.yaml", "Check ports 502, 8080 and 1883 are free", False, False),
        ("surf_3576_r", "solutions/edge_inspection_surface/devices/rk3576_inspection.yaml", "Check ports 502, 8080 and 1883 are free", True, False),
        ("surf_3588_l", "solutions/edge_inspection_surface/devices/rk3588_inspection.yaml", "Check ports 502, 8080 and 1883 are free", False, False),
        ("surf_3588_r", "solutions/edge_inspection_surface/devices/rk3588_inspection.yaml", "Check ports 502, 8080 and 1883 are free", True, False),
        ("sec_3576_r", "solutions/edge_security/devices/rk3576_detector.yaml", "Check ports 8090, 8099 and 1883 are free", True, True),
    ]
    for p_label, p_yaml, p_act_name, p_rem, is_sec in port_targets:
        port_act = _find_action(p_yaml, p_act_name, remote=p_rem)
        proc_all = fake_proc_sec_all if is_sec else fake_proc_insp_all
        if is_sec:
            port_cases = [
                ("multirow_order_a", "0.0.0.0:8090->8090/tcp\n0.0.0.0:8099->8099/tcp\n127.0.0.1:1883->1883/tcp\n", True),
                ("multirow_order_b", "127.0.0.1:1883->1883/tcp\n0.0.0.0:8099->8099/tcp\n0.0.0.0:8090->8090/tcp\n", True),
                ("missing_1883_conflict", "0.0.0.0:8090->8090/tcp\n0.0.0.0:8099->8099/tcp\n", False),
            ]
        else:
            port_cases = [
                ("multirow_order_a", "0.0.0.0:502->502/tcp, 0.0.0.0:8080->8080/tcp\n127.0.0.1:1883->1883/tcp\n", True),
                ("multirow_order_b", "127.0.0.1:1883->1883/tcp\n0.0.0.0:502->502/tcp, 0.0.0.0:8080->8080/tcp\n", True),
                ("missing_8080_conflict", "0.0.0.0:502->502/tcp\n127.0.0.1:1883->1883/tcp\n", False),
            ]
        for p_case, docker_ports_out, should_pass in port_cases:
            p_dir = tmp_path / f"port_{p_label}_{p_case}"
            fake_proc.write_text(proc_all, encoding="utf-8")
            stub_proc = _make_stub_bin(p_dir / "bin", {"docker": f"printf %s {shlex.quote(docker_ports_out)}"})
            p_script = port_act["run"].replace('("/proc/net/tcp", "/proc/net/tcp6")', f"({str(fake_proc)!r},)")
            r_p = subprocess.run(["sh", "-c", p_script], env={**os.environ, "PATH": stub_proc}, capture_output=True, text=True, timeout=15)
            assert (r_p.returncode == 0) is should_pass, (p_label, p_case, r_p.stdout, r_p.stderr)

    # R3-m5: Model checksum & clean retry across ALL 8 inspection model-verification actions
    good_bytes = b"valid-rknn-fixture"
    good_sha = hashlib.sha256(good_bytes).hexdigest()
    model_specs = [
        ("edge_inspection_assembly", "rk3576", "assembly", "yolox_tiny_deeppcb6.rk3576.int8.calib64.normal.rknn", "95f6e7a94d488f86dc1182596efffb02a3b55d9a6db5f01368da41acedf01170"),
        ("edge_inspection_assembly", "rk3588", "assembly", "yolox_tiny_deeppcb6.rk3588.int8.calib64.normal.rknn", "7a3128e24d7cc04ae69d296d71ad7f3e8ee12acf72e87061c13477da68689e60"),
        ("edge_inspection_surface", "rk3576", "inspection", "yolox_tiny_neu6.rk3576.int8.calib64.normal.rknn", "5cb9f4b39457298ca65ff819696c43a845b4b44c6899ca8f3f231f0d92499978"),
        ("edge_inspection_surface", "rk3588", "inspection", "yolox_tiny_neu6.rk3588.int8.calib64.normal.rknn", "a71ac7802f789e706e7ab4db2994fdb87c6e1570c5bb0c8c30242370ef0a18e4"),
    ]
    for sol_id, board, prefix, model_name, orig_sha in model_specs:
        for is_remote in (False, True):
            verify_act = _find_action(f"solutions/{sol_id}/devices/{board}_{prefix}.yaml", "Verify the RKNN model file", remote=is_remote)
            dl_dir = tmp_path / f"dl_{prefix}_{board}_{'r' if is_remote else 'l'}"
            rk_wd = dl_dir / "assets/rk"
            _copy_rk_assets(REPO_ROOT / f"solutions/{sol_id}/assets/rk", rk_wd)
            remote_slug = f"edge-inspection-{'assembly' if prefix == 'assembly' else 'surface'}-{board}"
            v_script = verify_act["run"].replace(orig_sha, good_sha).replace(
                f"/home/{{{{username}}}}/{remote_slug}/{board}_{prefix}", str(rk_wd)
            )
            model_dest = rk_wd / "models" / model_name

            # R15-m3: Directory at expected model destination MUST be rejected before downloading
            model_dest.parent.mkdir(parents=True, exist_ok=True)
            model_dest.mkdir()
            curl_never = _make_stub_bin(dl_dir / "bin_never", {"curl": "exit 99"})
            r_dir_dest = subprocess.run(
                ["sh", "-c", v_script],
                cwd=dl_dir,
                env={**os.environ, "PATH": curl_never, "INPUT_MODEL_URL": "https://example.invalid/model.rknn"},
                capture_output=True,
                text=True,
                timeout=15,
            )
            assert r_dir_dest.returncode != 0 and "directory" in r_dir_dest.stderr
            model_dest.rmdir()

            # Valid existing model passes without calling curl
            model_dest.write_bytes(good_bytes)
            assert subprocess.run(["sh", "-c", v_script], cwd=dl_dir, env={**os.environ, "PATH": curl_never, "INPUT_MODEL_URL": ""}, timeout=15).returncode == 0

            # Empty model_url with missing local model falls back to the published Seeed CDN URL
            model_dest.unlink()
            cdn_args_log = dl_dir / "curl_cdn.args"
            curl_cdn = _make_stub_bin(
                dl_dir / "bin_cdn",
                {
                    "curl": (
                        f'printf "%s\\n" "$*" > "{cdn_args_log}"; '
                        'out=""; while [ "$#" -gt 0 ]; do if [ "$1" = "-o" ]; then out="$2"; shift 2; else shift; fi; done; '
                        'printf "valid-rknn-fixture" > "$out"'
                    )
                },
            )
            r_cdn = subprocess.run(["sh", "-c", v_script], cwd=dl_dir, env={**os.environ, "PATH": curl_cdn, "INPUT_MODEL_URL": ""}, capture_output=True, text=True, timeout=15)
            assert r_cdn.returncode == 0, r_cdn.stderr
            assert f"https://sensecraft-statics.seeed.cc/solution-app/{sol_id}/models/{model_name}" in cdn_args_log.read_text(encoding="utf-8")
            assert model_dest.read_bytes() == good_bytes

            # R18-M3: Model download passes --globoff and suppresses raw curl stderr containing signed URL tokens!
            model_dest.write_bytes(b"corrupt-existing")
            curl_args_log = dl_dir / "curl_secret.args"
            curl_leak = _make_stub_bin(
                dl_dir / "bin_leak",
                {
                    "curl": (
                        f'printf "%s\\n" "$*" > "{curl_args_log}"; '
                        'echo "curl: (3) bad range in URL: https://example.invalid/m?token=R18_TOKEN_SENTINEL&x=[bad]" >&2; '
                        'exit 3'
                    )
                },
            )
            r_leak = subprocess.run(
                ["sh", "-c", v_script],
                cwd=dl_dir,
                env={**os.environ, "PATH": curl_leak, "INPUT_MODEL_URL": "https://example.invalid/m?token=R18_TOKEN_SENTINEL&x=[bad]"},
                capture_output=True,
                text=True,
                timeout=15,
            )
            assert r_leak.returncode != 0
            assert "--globoff" in curl_args_log.read_text(encoding="utf-8")
            assert "R18_TOKEN_SENTINEL" not in (r_leak.stdout + r_leak.stderr)
            assert "curl exit 3" in r_leak.stderr
            assert model_dest.read_bytes() == b"corrupt-existing"

            # Repeated corrupt download preserves existing file and cleans .part
            model_dest.write_bytes(b"corrupt-existing")
            curl_bad = _make_stub_bin(
                dl_dir / "bin_bad",
                {"curl": 'out=""; while [ "$#" -gt 0 ]; do if [ "$1" = "-o" ]; then out="$2"; shift 2; else shift; fi; done; printf "corrupt" > "$out"'},
            )
            assert subprocess.run(["sh", "-c", v_script], cwd=dl_dir, env={**os.environ, "PATH": curl_bad, "INPUT_MODEL_URL": "https://example.invalid/model.rknn"}, timeout=15).returncode != 0
            assert model_dest.read_bytes() == b"corrupt-existing"
            assert not list(model_dest.parent.glob("*.part*"))

            # First download corrupt, clean retry succeeds
            attempt_file = dl_dir / "attempts"
            attempt_file.write_text("0\n", encoding="utf-8")
            curl_retry = _make_stub_bin(
                dl_dir / "bin_retry",
                {
                    "curl": (
                        f'n=$(cat "{attempt_file}"); n=$((n + 1)); echo "$n" > "{attempt_file}"; '
                        'out=""; while [ "$#" -gt 0 ]; do if [ "$1" = "-o" ]; then out="$2"; shift 2; else shift; fi; done; '
                        'if [ "$n" -eq 1 ]; then printf "corrupt" > "$out"; else printf "valid-rknn-fixture" > "$out"; fi'
                    )
                },
            )
            assert subprocess.run(["sh", "-c", v_script], cwd=dl_dir, env={**os.environ, "PATH": curl_retry, "INPUT_MODEL_URL": "https://example.invalid/model.rknn"}, timeout=15).returncode == 0
            assert model_dest.read_bytes() == good_bytes
            assert not list(model_dest.parent.glob("*.part*"))
            assert int(attempt_file.read_text(encoding="utf-8").strip()) == 2
