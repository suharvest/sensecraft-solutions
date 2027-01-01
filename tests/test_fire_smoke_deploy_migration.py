"""Offline zero-skip tests for W1-4 fire_smoke_detection decoupled deploy draft,
Route C RK models, Jetson immutable TRT cache, external dual-branch rollback, and fail-closed security.
"""
from __future__ import annotations
import ast, concurrent.futures, errno, hashlib, importlib.util, json, os, re, shutil, stat, subprocess
from pathlib import Path
import pytest, yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
SOL_DIR = REPO_ROOT / "solutions" / "fire_smoke_detection"
RK3576_YAML, RK3588_YAML, JETSON_YAML = (SOL_DIR / "devices" / n for n in ("rk3576_fire_smoke.yaml", "rk3588_fire_smoke.yaml", "jetson_fire_smoke.yaml"))
RK_COMPOSE, JETSON_COMPOSE = SOL_DIR / "assets" / "rk" / "docker-compose.yml", SOL_DIR / "assets" / "jetson" / "docker-compose.yml"
RK_CFG, JETSON_CFG, DEPLOY_TOOL = SOL_DIR / "assets" / "rk" / "config" / "config.yaml", SOL_DIR / "assets" / "jetson" / "config" / "config.yaml", SOL_DIR / "assets" / "fs_deploy_tool.py"
FORBIDDEN_HOST_PY_RE = re.compile(r"(?:^|/)(?:rknnlite|ruamel|psutil|host-python)(?:/|$)|dist-packages/tensorrt(?:_dispatch|_lean)?(?:/|$)|/usr/lib/python[0-9.]*/dist-packages(?:/|$)")
FORBIDDEN_OS_PATH_RE = re.compile(r"os\.path\.(exists|isfile|isdir)\b")
PUBLISHED = {"rk": "2ef5882ca0d9a525d2a83c8d38e99c2b219311bb311ff76c3307e141879039dd", "jetson": "fb786bd46df19b347dbba78c953539f1899ecd45d5fd7e9fc96eeec67b91793c"}
ROUTE_C_SHAS = {"rk3576": "c205a7f5ddc11f305386c697d53997fe16126ac975bc166b2bd472bafed0ab47", "rk3588": "81213930534cbd2641e287f6cebac2c43ffa6341ed50b606f050eca09d09650a"}

def _load_tool(name: str = "fs_deploy_tool"):
    spec = importlib.util.spec_from_file_location(name, DEPLOY_TOOL); assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); return mod

def _git_show(ref_path: str) -> str:
    return subprocess.check_output(["git", "show", ref_path], cwd=REPO_ROOT, text=True)

def _run_before_action(yaml_path: Path, scope: str, workdir: Path, backup_dir: Path, *, timeout: float | None = None, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    doc = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    acts = doc["actions"]["before"] if scope == "local" else doc["remote_overrides"]["actions"]["before"]
    act = next(a for a in acts if a.get("name", "").startswith("Preserve existing config"))
    env = {**os.environ, "FIRE_SMOKE_BACKUP_DIR": str(backup_dir), "INPUT_RTSP_URL": (extra_env or {}).get("INPUT_RTSP_URL", ""), **(extra_env or {})}
    if scope == "local":
        sub = "rk" if yaml_path != JETSON_YAML else "jetson"
        (workdir / "assets" / sub).mkdir(parents=True, exist_ok=True); shutil.copy2(DEPLOY_TOOL, workdir / "assets" / "fs_deploy_tool.py")
        return subprocess.run(["sh", "-c", act["run"]], cwd=workdir, env=env, text=True, capture_output=True, timeout=timeout)
    staged = backup_dir.parent.parent / ".fire-smoke-deploy-tool.py"
    staged.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(DEPLOY_TOOL, staged); staged.chmod(0o700); env["FIRE_SMOKE_DEPLOY_TOOL"] = str(staged)
    patched = act["run"].replace("/home/{{username}}/fire-smoke-vision", str(workdir)).replace("/home/{{username}}", str(backup_dir.parent.parent))
    return subprocess.run(["sh", "-c", patched], env=env, text=True, capture_output=True, timeout=timeout)

def _seed_legacy(workdir: Path, compose_txt: str, cfg_txt: str, *, rtsp: str | None = "rtsp://u:p@192.0.2.1/s", with_json: bool = True, model: tuple[str, bytes] | None = None) -> None:
    (workdir / "config").mkdir(parents=True, exist_ok=True); (workdir / "data").mkdir(parents=True, exist_ok=True)
    (workdir / "docker-compose.yml").write_text(compose_txt, encoding="utf-8"); (workdir / "config" / "config.yaml").write_text(cfg_txt, encoding="utf-8")
    (workdir / "config" / "mosquitto.conf").write_text("# Development/PoC local broker config; use authenticated ACLs in production.\nlistener 1883\nallow_anonymous true\n", encoding="utf-8")
    if rtsp is not None: (workdir / ".env").write_text(f"RTSP_URL={rtsp}\n", encoding="utf-8")
    if with_json and rtsp is not None: (workdir / "data" / "rtsp_source.json").write_text(json.dumps({"rtsp_url": rtsp}), encoding="utf-8")
    if model is not None: (workdir / "models").mkdir(exist_ok=True); (workdir / "models" / model[0]).write_bytes(model[1])

def _make_fake_trtexec(tmp_path: Path, version_out: str = "[I] [TensorRT v100300]", fail_ver: bool = False, ver_rc: int = 0) -> tuple[Path, Path]:
    log, exe = tmp_path / "trtexec.log", tmp_path / ("trtexec_fv" if fail_ver else f"trtexec{ver_rc or ''}")
    ver_cmd = "exit 1" if fail_ver else f"printf '%s\\n' '{version_out}'; exit {ver_rc}"
    exe.write_text(f"#!/bin/sh\nset -eu\nif [ \"${{1:-}}\" = \"--version\" ]; then {ver_cmd}; fi\nprintf '%s\\n' \"$*\" >> {log}\nfor a in \"$@\"; do case \"$a\" in --saveEngine=*) printf 'ENG-%s' \"$$\" > \"${{a#--saveEngine=}}\" ;; esac; done\n", encoding="utf-8")
    exe.chmod(0o755); return exe, log

def test_decoupled_compose_route_c_rk_no_web_rtsp_and_d663a157_logging_parity(tmp_path: Path) -> None:
    mod, secret_url = _load_tool("fs_meta"), "rtsp://cam:s3cr3t$pw@192.0.2.9/stream1"
    for p, plat in ((RK_COMPOSE, "rk"), (JETSON_COMPOSE, "jetson")):
        doc = yaml.safe_load(p.read_text(encoding="utf-8"))
        assert set(doc["services"]) == {"mosquitto", "fire-smoke-vision", "fire-smoke-web"}
        be, web = doc["services"]["fire-smoke-vision"], doc["services"]["fire-smoke-web"]
        assert be["image"] == web["image"] == f"sensecraft-missionpack.seeed.cn/solution/fire-smoke-vision-{plat}:0.2.0-f01e0ba8@sha256:{PUBLISHED[plat]}"
        assert be["network_mode"] == web["network_mode"] == doc["services"]["mosquitto"]["network_mode"] == "host"
        assert be["entrypoint"] == ["python3", "-m", "fire_smoke_app.launcher"] and "127.0.0.1:8099/healthz" in " ".join(be["healthcheck"]["test"])
        assert "fire-smoke-ipc:/run/fire-smoke-ipc" in be["volumes"] and any("/run/fire-smoke-private:size=4m,mode=0700" in t for t in be["tmpfs"])
        assert all(not FORBIDDEN_HOST_PY_RE.search(v) and not v.startswith("/usr/lib/aarch64-linux-gnu:/") for v in be["volumes"])
        assert web["user"] == "10001:10001" and not web.get("privileged") and "runtime" not in web and "devices" not in web
        assert "RTSP_URL" not in (web.get("environment") or {}) and "RTSP_URL" in be["environment"]
        assert web["volumes"] == ["./config/config.yaml:/app/config.yaml:ro", "fire-smoke-ipc:/run/fire-smoke-ipc"] and web["entrypoint"] == ["python3", "-m", "fire_smoke_web.server"]
        if plat == "jetson": assert web["environment"]["NVIDIA_VISIBLE_DEVICES"] == "void" and web["environment"]["NVIDIA_DRIVER_CAPABILITIES"] == "" and "./models:/app/models:ro" in be["volumes"]
        else: assert "/dev/dri:/dev/dri" in be["devices"]
        assert doc["volumes"]["fire-smoke-ipc"] == {"driver": "local", "driver_opts": {"type": "tmpfs", "device": "tmpfs", "o": "size=16m,mode=0755"}}
        rdir = tmp_path / f"render_{plat}"; rdir.mkdir(); shutil.copy2(p, rdir / "docker-compose.yml")
        (rdir / ".env").write_text(f"RTSP_URL={mod.format_dotenv_value(secret_url)}\n", encoding="utf-8")
        rendered = json.loads(subprocess.check_output(["docker", "compose", "config", "--format", "json"], cwd=rdir, text=True))
        assert "RTSP_URL" not in (rendered["services"]["fire-smoke-web"].get("environment") or {}) and "s3cr3t" not in json.dumps(rendered["services"]["fire-smoke-web"])
        assert rendered["services"]["fire-smoke-vision"]["environment"]["RTSP_URL"].replace("$$", "$") == secret_url
    rk_c, jt_c = yaml.safe_load(RK_CFG.read_text(encoding="utf-8")), yaml.safe_load(JETSON_CFG.read_text(encoding="utf-8"))
    for soc, sha in ROUTE_C_SHAS.items():
        assert rk_c["models"][soc] == {"path": f"/app/models/fire_smoke_yolo11n_fp16_dfl6.{soc}.rknn", "sha256": sha, "decoder": {"type": "yolov8_dfl", "num_classes": 2, "reg_max": 16, "strides": [8, 16, 32]}}
    assert jt_c["backend"] == "trt" and jt_c["model_path"] == "/app/models/current/fire_smoke_yolo11n.engine" and jt_c["decoder"] == {"type": "yolov8", "num_classes": 2}
    for yp, soc in ((RK3576_YAML, "rk3576"), (RK3588_YAML, "rk3588"), (JETSON_YAML, None)):
        yd = yaml.safe_load(yp.read_text(encoding="utf-8"))
        assert {s["name"] for s in yd["docker"]["services"]} == {"fire-smoke-vision", "fire-smoke-web", "mosquitto"}
        assert yd["remote_overrides"]["actions"]["before"][0]["copy"] == {"src": "assets/fs_deploy_tool.py", "dest": "/home/{{username}}/.fire-smoke-deploy-tool.py", "mode": "0700"}
        if soc: assert yd["files"][0]["url"].endswith(f"/fire_smoke_yolo11n_fp16_dfl6.{soc}.rknn") and yd["files"][0]["checksum"]["sha256"] == ROUTE_C_SHAS[soc]
    assert yaml.safe_load(mod.LEGACY_RK_COMPOSE) == yaml.safe_load(_git_show("d663a157:solutions/fire_smoke_detection/assets/rk/docker-compose.yml"))  # Minor 1: Branch B legacy templates match d663a157 exactly (incl. json-file 10m/3 logging)
    assert yaml.safe_load(mod.LEGACY_JETSON_COMPOSE) == yaml.safe_load(_git_show("d663a157:solutions/fire_smoke_detection/assets/jetson/docker-compose.yml"))
    assert yaml.safe_load(mod._legacy_rk_config("rk3576")) == yaml.safe_load(_git_show("d663a157:solutions/fire_smoke_detection/assets/rk/config/config.yaml"))
    assert yaml.safe_load(mod._legacy_rk_config("rk3588"))["model_path"] == "/app/models/fire_smoke_yolo11n.rk3588.rknn"
    assert yaml.safe_load(mod.LEGACY_JETSON_CONFIG) == yaml.safe_load(_git_show("d663a157:solutions/fire_smoke_detection/assets/jetson/config/config.yaml"))
    for src in (DEPLOY_TOOL, RK3576_YAML, RK3588_YAML, JETSON_YAML): assert not FORBIDDEN_OS_PATH_RE.search(src.read_text(encoding="utf-8"))

@pytest.mark.parametrize("board", ["rk3576", "rk3588"])
def test_b1_real_d663a157_rk_history_before_migrate_and_conflict_rejection(tmp_path: Path, monkeypatch, board: str) -> None:
    mod, wd, bdir = _load_tool(f"fs_b1_{board}"), tmp_path / "wd", tmp_path / "root" / f"{board}_fire_smoke"
    hist_cmp, hist_cfg = _git_show("d663a157:solutions/fire_smoke_detection/assets/rk/docker-compose.yml"), _git_show("d663a157:solutions/fire_smoke_detection/assets/rk/config/config.yaml")
    assert "fire_smoke_yolo11n.rk3576.rknn" in hist_cfg
    _seed_legacy(wd, hist_cmp, hist_cfg); fp16 = f"real-legacy-{board}".encode(); fp16_sha = hashlib.sha256(fp16).hexdigest()
    monkeypatch.setitem(mod.LEGACY_RK_MODELS[board], "sha256", fp16_sha); (wd / "models").mkdir(); (wd / "models" / mod.LEGACY_RK_MODELS[board]["filename"]).write_bytes(fp16)
    pres = mod.cmd_preserve(f"{board}_fire_smoke", board, str(wd), str(bdir))
    assert pres["board"] == board and pres["bundle_ready"] and mod.LEGACY_RK_MODELS[board]["filename"] in pres["models"]
    shutil.rmtree(wd); monkeypatch.setattr(mod, "_download_verified", lambda u, d, s: (_ for _ in ()).throw(OSError("offline")))  # Breakpoint BEFORE migrate: wipe workdir + go offline -> rollback restores exact board & offline model!
    rb = mod.cmd_rollback(str(wd), str(bdir))
    assert rb["branch"] == "branch_a_restored_archive" and rb["board"] == board and rb["project_name"] == f"fire_smoke_{board}"
    assert rb["legacy_model"]["restored"] == "restored_offline_archive" and f"/app/models/{mod.LEGACY_RK_MODELS[board]['filename']}" in (wd / "config" / "config.yaml").read_text(encoding="utf-8")
    for idx, (tgt, bd, cfg_mod, extra_m) in enumerate([  # Explicit board conflicts MUST fail closed
        ("rk3576_fire_smoke", "rk3576", hist_cfg.replace("rk3576", "rk3588"), None),
        ("rk3588_fire_smoke", "rk3588", hist_cfg.replace("rk-fire-smoke", "rk3576-node"), None),
        ("rk3588_fire_smoke", "rk3588", hist_cfg.replace("fire_smoke_yolo11n.rk3576.rknn", "custom_rk3576.rknn"), None),
        ("rk3588_fire_smoke", "rk3588", hist_cfg, "fire_smoke_yolo11n.rk3576.rknn"),
    ]):
        wc = tmp_path / f"cf_{idx}"; _seed_legacy(wc, hist_cmp, cfg_mod)
        if extra_m: (wc / "models").mkdir(); (wc / "models" / extra_m).write_bytes(b"m")
        with pytest.raises(ValueError, match="Board conflict"): mod.cmd_preserve(tgt, bd, str(wc), str(tmp_path / f"bc_{idx}" / tgt))

def test_b2_offline_external_bundle_before_upload_wipe_and_jetson_dep_preflight(tmp_path: Path, monkeypatch) -> None:
    mod = _load_tool("fs_b2")
    b_fresh = tmp_path / "home" / ".fire-smoke-backup" / "jetson_fire_smoke"  # 1. Branch B fresh install: before creates standalone rollback_to_legacy.py & deploy_inputs.json BEFORE upload!
    res = _run_before_action(JETSON_YAML, "remote", tmp_path / "absent_wd", b_fresh, extra_env={"INPUT_RTSP_URL": "rtsp://u:p@192.0.2.3/s"})
    assert res.returncode == 0 and stat.S_IMODE((b_fresh / "rollback_to_legacy.py").stat().st_mode) == 0o700 and stat.S_IMODE((b_fresh / "deploy_inputs.json").stat().st_mode) == 0o600
    jwd, jb = tmp_path / "jwd", tmp_path / "jroot" / "jetson_fire_smoke"  # 2. B2: Legacy stack missing model OR wrong SHA MUST abort preserve (no partial legacy committed), and fixing + retry succeeds!
    _seed_legacy(jwd, mod.LEGACY_JETSON_COMPOSE, mod.LEGACY_JETSON_CONFIG)
    with pytest.raises(ValueError, match="missing valid offline legacy model"): mod.cmd_preserve("jetson_fire_smoke", "jetson", str(jwd), str(jb))
    assert not (jb / "legacy").exists()
    rwd, rb_rk = tmp_path / "rwd", tmp_path / "rkroot" / "rk3576_fire_smoke"
    _seed_legacy(rwd, mod.LEGACY_RK_COMPOSE, mod._legacy_rk_config("rk3576").decode(), model=("fire_smoke_yolo11n.rk3576.rknn", b"WRONG-SHA"))
    with pytest.raises(ValueError, match="missing valid offline legacy model"): mod.cmd_preserve("rk3576_fire_smoke", "rk3576", str(rwd), str(rb_rk))
    assert not (rb_rk / "legacy").exists()
    (jwd / "models").mkdir(); (jwd / "models" / "fire_smoke_yolo11n.engine").write_bytes(b"LEG-ENG-V1")  # Fix Jetson engine -> preserve succeeds -> corrupt workdir engine to 1-byte b"X" -> rollback MUST overwrite b"X" with verified archived engine!
    eng, load_ok = jwd / "models" / "fire_smoke_yolo11n.engine", lambda p: Path(p).read_bytes().startswith(b"LEG-ENG")  # B2: 1-byte X without ONNX is refused (default check has no trtexec; injected check sees X); source changed after verification is refused too
    eng.write_bytes(b"X")
    for vfn in (None, load_ok):
        with pytest.raises(ValueError, match="missing valid offline legacy model"): mod.cmd_preserve("jetson_fire_smoke", "jetson", str(jwd), str(jb), verify_engine_fn=vfn)
    eng.write_bytes(b"LEG-ENG-V1")
    with pytest.raises(ValueError, match="SHA256 mismatch copying"): mod.cmd_preserve("jetson_fire_smoke", "jetson", str(jwd), str(jb), verify_engine_fn=lambda p: Path(p).write_bytes(b"X"))
    assert not (jb / "legacy").exists() and not (jb / "pre-upload").exists(); eng.write_bytes(b"LEG-ENG-V1")
    assert "fire_smoke_yolo11n.engine" in mod.cmd_preserve("jetson_fire_smoke", "jetson", str(jwd), str(jb), verify_engine_fn=load_ok)["models"]
    (jwd / "models" / "fire_smoke_yolo11n.engine").write_bytes(b"X")
    shutil.copy2(JETSON_COMPOSE, jwd / "docker-compose.yml"); orig_cmp = (jwd / "docker-compose.yml").read_bytes(); calls: list[list[str]] = []
    with pytest.raises(FileNotFoundError, match="TensorRT Python dir"): mod.cmd_rollback(str(jwd), str(jb), docker_runner=calls.append, legacy_trt_py_dir=str(tmp_path / "missing_trt"))
    assert calls == [] and (jwd / "docker-compose.yml").read_bytes() == orig_cmp
    trt_py = tmp_path / "trt_py"; trt_py.mkdir(); monkeypatch.setattr(mod, "_download_verified", lambda u, d, s: (_ for _ in ()).throw(OSError("offline")))
    rb1 = mod.cmd_rollback(str(jwd), str(jb), legacy_trt_py_dir=str(trt_py))
    assert rb1["legacy_model"]["restored"] == "restored_offline_engine" and (jwd / "models" / "fire_smoke_yolo11n.engine").read_bytes() == b"LEG-ENG-V1"
    ow, ob, onnx_b = tmp_path / "ow", tmp_path / "oroot" / "jetson_fire_smoke", b"LEG-ONNX"  # B2: ONNX-only archive + leftover X -> X is quarantined; a later failure puts X back
    monkeypatch.setitem(mod.LEGACY_JETSON_ONNX, "sha256", hashlib.sha256(onnx_b).hexdigest())
    _seed_legacy(ow, mod.LEGACY_JETSON_COMPOSE, mod.LEGACY_JETSON_CONFIG, model=("fire_smoke_yolo11n.onnx", onnx_b)); ox = ow / "models" / "fire_smoke_yolo11n.engine"; ox.write_bytes(b"X")
    assert mod.cmd_preserve("jetson_fire_smoke", "jetson", str(ow), str(ob), verify_engine_fn=load_ok)["models"] == ["fire_smoke_yolo11n.onnx"]
    def _up_boom(c):
        if "up" in c: assert not ox.exists(); ox.write_bytes(b"PARTIAL"); raise RuntimeError("up boom")
    with pytest.raises(RuntimeError, match="up boom"): mod.cmd_rollback(str(ow), str(ob), docker_runner=_up_boom, legacy_trt_py_dir=str(trt_py))
    assert ox.read_bytes() == b"X"
    rb_o = mod.cmd_rollback(str(ow), str(ob), legacy_trt_py_dir=str(trt_py)); assert "3-4 minutes" in rb_o["notice"] and rb1["notice"] is None
    assert rb_o["legacy_model"]["restored"] == "verified_existing_onnx" and rb_o["quarantined"] == ["fire_smoke_yolo11n.engine"] and not ox.exists()
    shutil.rmtree(rwd); fp16 = b"RK88-CLI-FP16"; fp16_sha = hashlib.sha256(fp16).hexdigest()  # 3. Wipe entire upload dir + offline standalone CLI execution of external rollback_to_legacy.py (RK3588 with fake docker in PATH)
    monkeypatch.setitem(mod.LEGACY_RK_MODELS["rk3588"], "sha256", fp16_sha)
    _seed_legacy(rwd, mod.LEGACY_RK_COMPOSE, mod._legacy_rk_config("rk3588").decode(), model=("fire_smoke_yolo11n.rk3588.rknn", fp16))
    rb_cli = tmp_path / "clihome" / "rk3588_fire_smoke"; mod.cmd_preserve("rk3588_fire_smoke", "rk3588", str(rwd), str(rb_cli)); shutil.rmtree(rwd)
    fbin = tmp_path / "fbin"; fbin.mkdir(); dlog = tmp_path / "docker.log"
    (fbin / "docker").write_text(f"#!/bin/sh\nprintf '%s\\n' \"$*\" >> {dlog}\ncase \"$*\" in *--services*) printf 'mosquitto\\nfire-smoke-vision\\n' ;; esac\n", encoding="utf-8"); (fbin / "docker").chmod(0o755)
    cli_py = rb_cli / "rollback_to_legacy.py"  # Patch archived script's expected RK3588 legacy sha to test fixture sha, then execute standalone external CLI!
    cli_py.write_text(cli_py.read_text(encoding="utf-8").replace("db1db39d56cfeaae75620e90238a7f16292a627746e83806f4d86293eb680f79", fp16_sha), encoding="utf-8"); cli_py.chmod(0o700)
    cp = subprocess.run([os.sys.executable, str(cli_py), "rollback", "--workdir", str(rwd), "--backup-dir", str(rb_cli), "--apply-docker"], env={**os.environ, "PATH": f"{fbin}:{os.environ['PATH']}"}, text=True, capture_output=True)
    assert cp.returncode == 0, cp.stderr
    assert json.loads(cp.stdout)["legacy_model"]["restored"] == "restored_offline_archive" and (rwd / "models" / "fire_smoke_yolo11n.rk3588.rknn").read_bytes() == fp16 and "down --remove-orphans" in dlog.read_text()
    b2, w2 = tmp_path / "jb2" / "jetson_fire_smoke", tmp_path / "w2"; w2.mkdir(); (w2 / "docker-compose.yml").write_bytes(orig_cmp)  # Branch B offline with no ONNX aborts without stopping services
    mod.cmd_preserve("jetson_fire_smoke", "jetson", str(tmp_path / "absent2"), str(b2))
    with pytest.raises(OSError, match="offline"): mod.cmd_rollback(str(w2), str(b2), docker_runner=calls.append, legacy_trt_py_dir=str(trt_py))
    far, lwd, lmd, dl = tmp_path / "far", tmp_path / "lwd", tmp_path / "lmd", []; far.mkdir(); lmd.mkdir(); os.symlink(far, lwd); os.symlink(far, lmd / "models"); monkeypatch.setattr(mod, "_download_verified", lambda *a: dl.append(a))
    for linked in (lwd, lmd):  # Branch B with a symlinked workdir or models/: refused before any download or write
        with pytest.raises(ValueError, match="Expected real directory"): mod.cmd_rollback(str(linked), str(b2), docker_runner=calls.append, legacy_trt_py_dir=str(trt_py))
    monkeypatch.setattr(mod.subprocess, "check_output", lambda *a, **k: calls.append(a)); tb = ["--target", "jetson_fire_smoke", "--backup-dir", str(b2)]
    for raw in [f"{lwd}{tail}" for tail in ("", "/", "//", "/.", "//./.", "/./")] + [f"{far}/../w2"]:  # raw strings: Path() would hide the trailing "/" and "/."
        for argv in (["preserve", *tb], ["migrate", *tb], ["jetson-cache"], ["rollback", "--backup-dir", str(b2), "--apply-docker"]):
            with pytest.raises(ValueError, match="Expected real directory|contain '[.][.]'"): mod.main([*argv, "--workdir", raw])
        cp = subprocess.run([os.sys.executable, str(b2 / "rollback_to_legacy.py"), raw], text=True, capture_output=True); assert cp.returncode != 0 and re.search("Expected real directory|contain '[.][.]'", cp.stderr), raw
    with pytest.raises(ValueError, match="Expected real directory"): mod.main(["jetson-cache", "--workdir", str(lmd)])
    assert dl == [] and os.listdir(far) == [] and os.listdir(lmd) == ["models"] and mod._clean_workdir("//") == mod._clean_workdir("/.") == "/"
    assert calls == [] and (w2 / "docker-compose.yml").read_bytes() == orig_cmp

def test_m1_m2_atomic_generation_flock_concurrency_perms_and_fd_reads(tmp_path: Path, monkeypatch) -> None:
    mod, old_u = _load_tool("fs_m1m2"), os.umask(0o022)
    fp16 = b"fp16-m1m2"; monkeypatch.setitem(mod.LEGACY_RK_MODELS["rk3576"], "sha256", hashlib.sha256(fp16).hexdigest())
    m_rk = ("fire_smoke_yolo11n.rk3576.rknn", fp16)
    try:
        wd, bdir = tmp_path / "wd", tmp_path / "home" / ".fire-smoke-backup" / "rk3576_fire_smoke"
        _seed_legacy(wd, mod.LEGACY_RK_COMPOSE, mod._legacy_rk_config("rk3576").decode(), model=m_rk)
        for miss in ("config/mosquitto.conf", "config/config.yaml"):  # M1: Incomplete stack missing mosquitto.conf or config.yaml MUST fail closed (never commit unusable legacy!)
            wm = tmp_path / f"miss_{miss.replace('/', '_')}"; _seed_legacy(wm, mod.LEGACY_RK_COMPOSE, mod._legacy_rk_config("rk3576").decode(), model=m_rk); (wm / miss).unlink()
            with pytest.raises(ValueError, match="Incomplete stack"): mod.cmd_preserve("rk3576_fire_smoke", "rk3576", str(wm), str(tmp_path / f"bm_{miss.replace('/', '_')}" / "rk3576_fire_smoke"))
        cnt = {"n": 0}
        def _fail2(p, data, mode=0o600):
            cnt["n"] += 1
            if cnt["n"] == 2: raise OSError(errno.EIO, "2nd write boom")
            mod.write_atomic(p, data, mode)
        with pytest.raises(OSError, match="2nd write boom"): mod.cmd_preserve("rk3576_fire_smoke", "rk3576", str(wd), str(bdir), write_file_fn=_fail2)
        assert not (bdir / "legacy").exists() and not (bdir / "pre-upload").exists()
        assert mod.cmd_preserve("rk3576_fire_smoke", "rk3576", str(wd), str(bdir))["preserved"]
        assert stat.S_IMODE(bdir.parent.stat().st_mode) == 0o700 and stat.S_IMODE(bdir.stat().st_mode) == 0o700 and stat.S_IMODE((bdir / "legacy" / "docker-compose.yml").stat().st_mode) == 0o600
        prev = os.readlink(bdir / "pre-upload")
        with pytest.raises(OSError, match="replace boom"): mod.cmd_preserve("rk3576_fire_smoke", "rk3576", str(wd), str(bdir), replace_fn=lambda a, b: (_ for _ in ()).throw(OSError("replace boom")))
        assert os.readlink(bdir / "pre-upload") == prev
        (bdir / "legacy" / "config.yaml").chmod(0o644)
        with pytest.raises(PermissionError): mod.cmd_preserve("rk3576_fire_smoke", "rk3576", str(wd), str(bdir))
        (bdir / "legacy" / "config.yaml").chmod(0o600); (bdir / "legacy" / "docker-compose.yml").write_bytes(b"")
        with pytest.raises(ValueError, match="Digest/size|Empty"): mod.cmd_preserve("rk3576_fire_smoke", "rk3576", str(wd), str(bdir))
        wa, wb, bc = tmp_path / "wa", tmp_path / "wb", tmp_path / "cr" / "rk3576_fire_smoke"  # Concurrent preserve with 2 distinct snapshots -> flock serializes, legacy stays coherent!
        for w, url in ((wa, "rtsp://a/1"), (wb, "rtsp://b/2")): _seed_legacy(w, mod.LEGACY_RK_COMPOSE, mod._legacy_rk_config("rk3576").decode(), rtsp=url, model=m_rk)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
            f1, f2 = ex.submit(mod.cmd_preserve, "rk3576_fire_smoke", "rk3576", str(wa), str(bc)), ex.submit(mod.cmd_preserve, "rk3576_fire_smoke", "rk3576", str(wb), str(bc))
            assert f1.result()["preserved"] and f2.result()["preserved"]
        _, pl = mod._validate_archive_dir(str(bc / "legacy"), require_legacy=True, expected_board="rk3576")
        assert (pl[".env"].decode().strip(), json.loads(pl["rtsp_source.json"])["rtsp_url"]) in {("RTSP_URL=rtsp://a/1", "rtsp://a/1"), ("RTSP_URL=rtsp://b/2", "rtsp://b/2")}
        for kind in ("fifo", "symlink", "dangling", "dir", "unreadable"):  # M2: FIFO, symlink, dangling symlink, dir replacement, unreadable file (EACCES), 000 dir, symlink backup root
            wt, bt = tmp_path / f"w_{kind}", tmp_path / f"br_{kind}" / "rk3576_fire_smoke"
            _seed_legacy(wt, mod.LEGACY_RK_COMPOSE, mod._legacy_rk_config("rk3576").decode(), model=m_rk)
            tgt = wt / "data" / "rtsp_source.json"; kind == "unreadable" or tgt.unlink()
            {"fifo": os.mkfifo, "symlink": lambda t: os.symlink(wt / ".env", t), "dangling": lambda t: os.symlink(tmp_path / "missing_tgt", t), "dir": Path.mkdir, "unreadable": lambda t: t.chmod(0o000)}[kind](tgt)
            with pytest.raises((OSError, ValueError)): mod.cmd_preserve("rk3576_fire_smoke", "rk3576", str(wt), str(bt))
        b0 = tmp_path / "b0" / "rk3576_fire_smoke"; b0.parent.mkdir(mode=0o700); b0.mkdir(mode=0o700); b0.chmod(0o000)
        try:
            with pytest.raises(PermissionError): mod.cmd_preserve("rk3576_fire_smoke", "rk3576", str(wd), str(b0))
            assert stat.S_IMODE(b0.stat().st_mode) == 0o000
        finally: b0.chmod(0o700)
        rr = tmp_path / "rr"; rr.mkdir(mode=0o700); sr = tmp_path / "sr"; os.symlink(rr, sr)
        with pytest.raises(ValueError, match="real directory"): mod.cmd_preserve("rk3576_fire_smoke", "rk3576", str(wd), str(sr / "rk3576_fire_smoke"))
    finally: os.umask(old_u)

def test_m3_presence_restoration_and_compose_dotenv_dollar_escaping(tmp_path: Path, monkeypatch) -> None:
    mod, fp16 = _load_tool("fs_m3"), b"fp16-m3"; monkeypatch.setitem(mod.LEGACY_RK_MODELS["rk3576"], "sha256", hashlib.sha256(fp16).hexdigest())
    wd, bdir = tmp_path / "wd_a", tmp_path / "ba" / "rk3576_fire_smoke"
    _seed_legacy(wd, mod.LEGACY_RK_COMPOSE, mod._legacy_rk_config("rk3576").decode(), rtsp=None, with_json=False, model=("fire_smoke_yolo11n.rk3576.rknn", fp16))
    mod.cmd_preserve("rk3576_fire_smoke", "rk3576", str(wd), str(bdir))
    def _rtsp(d: Path) -> str: return json.loads(subprocess.check_output(["docker", "compose", "config", "--format", "json"], cwd=d, text=True))["services"]["fire-smoke-vision"]["environment"].get("RTSP_URL", "")  # M3: export prefix, spaces around '=', and duplicate RTSP_URL lines MUST all be stripped while preserving unrelated keys!
    cases = (("  export RTSP_URL = rtsp://temp/1\nRTSP_URL=rtsp://temp/dup\n", "rtsp://temp/dup"), ("RTSP_URL: rtsp://temp/1\n", "rtsp://temp/1"), ("RTSP_URL=rtsp://temp/1\nexport RTSP_URL : rtsp://temp/2\n RTSP_URL: rtsp://temp/3\n", "rtsp://temp/3"))
    for tmp_env, last in [(bom + e, v) for bom in ("", "\ufeff") for e, v in cases]:
        (wd / ".env").write_text(tmp_env + "FIRE_SMOKE_MODEL_PATH: /x\nexport OTHER_KEEP=ok\nOTHER=ok\n", encoding="utf-8")
        assert _rtsp(wd) == mod._parse_dotenv_map(tmp_env)["RTSP_URL"] == last  # Compose really honours this syntax
        (wd / "data" / "rtsp_source.json").write_text('{"rtsp_url":"rtsp://temp/1"}', encoding="utf-8")
        mod.cmd_rollback(str(wd), str(bdir))
        assert not (wd / "data" / "rtsp_source.json").exists() and (wd / ".env").read_text(encoding="utf-8").strip() == "export OTHER_KEEP=ok\nOTHER=ok" and _rtsp(wd) == ""
    (wd / ".env").write_text("export RTSP_URL=rtsp://temp/only\n", encoding="utf-8")
    mod.cmd_rollback(str(wd), str(bdir)); assert not (wd / ".env").exists()
    wd_b, bb = tmp_path / "wd_b", tmp_path / "bb" / "rk3576_fire_smoke"
    monkeypatch.setenv("INPUT_RTSP_URL", ""); mod.cmd_preserve("rk3576_fire_smoke", "rk3576", str(tmp_path / "empty_wd"), str(bb))
    (wd_b / "models").mkdir(parents=True); (wd_b / "models" / mod.LEGACY_RK_MODELS["rk3576"]["filename"]).write_bytes(fp16); (wd_b / ".env").write_text("export RTSP_URL=rtsp://stale\n", encoding="utf-8")
    mod.cmd_rollback(str(wd_b), str(bb)); assert not (wd_b / ".env").exists()
    tricky = "rtsp://u:p$FOO'q\"w\\x@192.0.2.1/live"
    monkeypatch.setenv("INPUT_RTSP_URL", tricky); mod.cmd_preserve("rk3576_fire_smoke", "rk3576", str(tmp_path / "empty_wd"), str(bb))
    (wd_b / ".env").write_text("FOO=INJECTED\n", encoding="utf-8"); mod.cmd_rollback(str(wd_b), str(bb))
    assert _rtsp(wd_b).replace("$$", "$") == tricky

def test_m4_rollback_order_stop_before_swap_and_failure_recovery(tmp_path: Path) -> None:
    mod, jwd, jb, trt_py = _load_tool("fs_m4"), tmp_path / "jwd", tmp_path / "jb" / "jetson_fire_smoke", tmp_path / "trt_py"
    trt_py.mkdir(); _seed_legacy(jwd, mod.LEGACY_JETSON_COMPOSE, mod.LEGACY_JETSON_CONFIG, model=("fire_smoke_yolo11n.engine", b"LEG-ENG"))
    mod.cmd_preserve("jetson_fire_smoke", "jetson", str(jwd), str(jb), verify_engine_fn=lambda p: True)
    shutil.copy2(JETSON_COMPOSE, jwd / "docker-compose.yml")
    (jwd / "models" / "builds" / "b1").mkdir(parents=True); os.symlink("builds/b1", jwd / "models" / "current")
    new_cmp = (jwd / "docker-compose.yml").read_bytes()
    state = {"running": {"mosquitto", "fire-smoke-vision", "fire-smoke-web"}, "events": []}
    def _sim(cmd: list[str], *, fail_ps: bool = False, fail_up: bool = False, partial_up: bool = False, fail_comp_up: bool = False, partial_down: bool = False) -> str:
        is_new = "fire-smoke-web:" in (jwd / "docker-compose.yml").read_text(encoding="utf-8")
        state["events"].append((cmd[3:], is_new))
        if "down" in cmd and partial_down: state["running"].discard("fire-smoke-web"); raise RuntimeError("down partial")
        if "down" in cmd: state["running"].clear(); return ""
        if cmd[-1] == "-q":
            if fail_ps: raise RuntimeError("ps -q boom")
            return "\n".join(sorted(state["running"]))
        if "up" in cmd:
            if fail_comp_up and is_new: raise RuntimeError("comp up boom")
            if fail_up and not is_new: raise RuntimeError("legacy up boom")
            state["running"] = {"mosquitto"} if (partial_up and not is_new) else set(yaml.safe_load((jwd / "docker-compose.yml").read_text(encoding="utf-8"))["services"])
            return ""
        return "\n".join(sorted(state["running"])) if "--services" in cmd else ""
    rtsp_f, cmp_f = jwd / "data" / "rtsp_source.json", jwd / "docker-compose.yml"  # M4: config written by the live service during a failing ps / partial down / full down MUST survive; untouched files are never rewritten
    for trig, sim_kw, msg, verbs in (("--services", None, "^ps failed$", ["ps"]), ("down", {"partial_down": True}, "^down partial$", ["ps", "down", "up", "ps"]), ("down", {"fail_up": True}, "^legacy up boom$", None)):
        def _live(c: list[str]) -> str:
            if trig in c: rtsp_f.write_text('{"revision":2}', encoding="utf-8")
            if sim_kw is None: state["events"].append((c[3:], True)); raise RuntimeError("ps failed")
            return _sim(c, **sim_kw)
        rtsp_f.write_text('{"revision":1}', encoding="utf-8"); state["events"].clear(); ino = cmp_f.stat().st_ino
        with pytest.raises(RuntimeError, match=msg): mod.cmd_rollback(str(jwd), str(jb), legacy_trt_py_dir=str(trt_py), docker_runner=_live)
        assert rtsp_f.read_text(encoding="utf-8") == '{"revision":2}' and cmp_f.read_bytes() == new_cmp and (jwd / "models" / "current").is_symlink() and len(state["running"]) == 3
        if verbs: assert cmp_f.stat().st_ino == ino and [e[0][1] for e in state["events"]] == verbs
    with pytest.raises(RuntimeError, match="^down partial$"): mod.cmd_rollback(str(jwd), str(jb), legacy_trt_py_dir=str(trt_py), docker_runner=lambda c: _sim(c, partial_down=True))  # M4: down that stops web and then fails MUST bring the original stack back; a failing restart MUST be reported
    assert (["up", "-d", "--remove-orphans"], True) in [(e[0][1:], e[1]) for e in state["events"]] and state["running"] == {"mosquitto", "fire-smoke-vision", "fire-smoke-web"}
    with pytest.raises(RuntimeError, match="down partial.*restart-original: comp up boom"): mod.cmd_rollback(str(jwd), str(jb), legacy_trt_py_dir=str(trt_py), docker_runner=lambda c: _sim(c, partial_down=True, fail_comp_up=True))
    state["running"].add("fire-smoke-web")
    with pytest.raises(RuntimeError, match="ps -q boom"): mod.cmd_rollback(str(jwd), str(jb), legacy_trt_py_dir=str(trt_py), docker_runner=lambda c: _sim(c, fail_ps=True))  # M4: ps -q failure AFTER down MUST compensate by restarting original stack!
    assert state["running"] == {"mosquitto", "fire-smoke-vision", "fire-smoke-web"} and (jwd / "docker-compose.yml").read_bytes() == new_cmp
    state["events"].clear()  # M4: Partial legacy up -> stops partial legacy, restores files + un-quarantines, restarts original!
    with pytest.raises(RuntimeError, match="Legacy verify failed"): mod.cmd_rollback(str(jwd), str(jb), legacy_trt_py_dir=str(trt_py), docker_runner=lambda c: _sim(c, partial_up=True))
    assert any("down" in ev[0] and ev[1] is False for ev in state["events"]) and state["running"] == {"mosquitto", "fire-smoke-vision", "fire-smoke-web"}
    with pytest.raises(RuntimeError, match="compensation errors:.*restart-original: comp up boom"): mod.cmd_rollback(str(jwd), str(jb), legacy_trt_py_dir=str(trt_py), docker_runner=lambda c: _sim(c, fail_up=True, fail_comp_up=True))  # M4: Compensation failure MUST NOT be swallowed (reports structured error + idempotent retry guidance)
    assert (jwd / "docker-compose.yml").read_bytes() == new_cmp and (jwd / "models" / "current").is_symlink()
    with pytest.raises(OSError, match="q boom"): mod.cmd_rollback(str(jwd), str(jb), legacy_trt_py_dir=str(trt_py), docker_runner=_sim, quarantine_hook=lambda n: (_ for _ in ()).throw(OSError("q boom")) if n == "builds" else None)  # Quarantine failure on 2nd entry (builds) restores files AND un-quarantines current!
    assert (jwd / "docker-compose.yml").read_bytes() == new_cmp and (jwd / "models" / "current").is_symlink() and "fire-smoke-web" in state["running"]
    state["events"].clear(); verified = []
    rb = mod.cmd_rollback(str(jwd), str(jb), legacy_trt_py_dir=str(trt_py), docker_runner=_sim, verify_fn=lambda p, w: verified.append(p))
    assert state["events"][0][1] is True and state["running"] == {"mosquitto", "fire-smoke-vision"} and verified == ["fire_smoke_jetson"] and rb["quarantined"] == ["current", "builds"]

def test_m5_m6_m7_jetson_cache_real_probes_eacces_rel_link_fsync_and_interrupt(tmp_path: Path, monkeypatch) -> None:
    mod, wd = _load_tool("fs_m567"), tmp_path / "jwd"; (wd / "models").mkdir(parents=True)
    onnx = wd / "models" / "fire_smoke_yolo11n.onnx"; onnx.write_bytes(b"onnx-v1")
    exe, log = _make_fake_trtexec(tmp_path); exe_fv, _ = _make_fake_trtexec(tmp_path, fail_ver=True)
    cv1, cv2, bad_cv, bad_ver, tegra = tmp_path / "v1.json", tmp_path / "v2.json", tmp_path / "bad.json", tmp_path / "bad_ver.json", tmp_path / "tegra"
    cv1.write_text('{\n  "cuda": {"version": "12.6.1"}\n}\n', encoding="utf-8"); cv2.write_text('{\n  "cuda": {"version": "12.8.0"}\n}\n', encoding="utf-8")
    bad_cv.write_text("{corrupt", encoding="utf-8"); bad_ver.write_text('{"cuda":{"version":"corrupt"}}', encoding="utf-8"); tegra.write_text("# R36 (release), REVISION: 4.3, GCID: 1\n", encoding="utf-8")
    dt1, dt2 = tmp_path / "dt1", tmp_path / "dt2"
    dt1.write_bytes(b"nvidia,p3768-0000+p3767-0000\x00nvidia,tegra234\x00"); dt2.write_bytes(b"nvidia,p3737-0000+p3701-0005\x00nvidia,tegra234\x00")
    p1, p2, p3 = (mod._probe_versions(str(exe), cuda_version_json=str(c), device_compat_path=str(d), nvidia_smi="/nonexistent") for c, d in ((cv1, dt1), (cv2, dt1), (cv1, dt2)))
    assert p1[2] == "12.6.1" and p2[2] == "12.8.0" and p1[1] == "100300" and p1[0] != p3[0] and mod._probe_l4t(str(tegra)) == "R36.4.3"
    kw = {"onnx_path": str(onnx), "trtexec": str(exe), "cuda_version_json": str(cv1), "tegra_release": str(tegra), "device_compat_path": str(dt1), "nvidia_smi": "/nonexistent"}
    r1 = mod.cmd_jetson_cache(str(wd), **kw); cur1 = os.readlink(wd / "models" / "current")
    assert r1["action"] == "rebuilt" and r1["l4t_release"] == "R36.4.3" and cur1.startswith("builds/") and mod.cmd_jetson_cache(str(wd), **kw)["action"] == "reused" and len(log.read_text().splitlines()) == 2
    for bad_cuda in (str(tmp_path / "missing_cuda.json"), str(bad_cv), str(bad_ver)):  # M5: Missing OR corrupt CUDA version.json MUST stay unknown & prohibit reuse even when tegra_release is present!
        assert all((x["reuse_allowed"], x["action"]) == (False, "rebuilt") for x in (mod.cmd_jetson_cache(str(wd), **{**kw, "cuda_version_json": bad_cuda}) for _ in range(2)))
    assert mod.cmd_jetson_cache(str(wd), **{**kw, "trtexec": str(exe_fv)})["reuse_allowed"] is False
    exe1, _ = _make_fake_trtexec(tmp_path, ver_rc=1); kw1 = {**kw, "trtexec": str(exe1)}  # TensorRT 10.3 prints its banner plus help and exits 1 on --version: still a usable version; no banner / no binary / timeout stay unknown
    for good in ("[TensorRT v10.3]", "&&&& RUNNING TensorRT.trtexec [TensorRT v100300] # trtexec --version\n  --getPlanVersionOnly Print TensorRT version"):
        _make_fake_trtexec(tmp_path, good, ver_rc=1); first, again = mod.cmd_jetson_cache(str(wd), **kw1), mod.cmd_jetson_cache(str(wd), **kw1)
        assert first["action"] == "rebuilt" and again["action"] == "reused" and again["reuse_allowed"] and f"v{again['tensorrt_version']}]" in good and again["current"] == first["current"]
    for bad in ("[TensorRT v10.3.0bad]", "[TensorRT v10.3..4]", "TensorRT v100300.7", "[TensorRT v100300-rc1]", "[TensorRT v100300] [TensorRT v10.3]", "[TensorRT v100300] TensorRT v.3", "[TensorRT v100300] [TensorRT vBAD]", "[TensorRT v100300] [TensorRT V10.3]"):  # the 100300 engine is cached here
        res = mod.cmd_jetson_cache(str(wd), **{**kw, "trtexec": str(_make_fake_trtexec(tmp_path, bad, ver_rc=3)[0])}); assert (res["tensorrt_version"], res["reuse_allowed"], res["action"]) == ("unknown", False, "rebuilt"), bad
    probe = {"cuda_version_json": str(cv1), "device_compat_path": str(dt1), "nvidia_smi": "/nonexistent"}
    exe2, _ = _make_fake_trtexec(tmp_path, "Unknown option --version; CUDA version 12.6, TensorRT version", ver_rc=2)
    assert mod._probe_versions(str(exe2), **probe)[1] == mod._probe_versions("/nonexistent", **probe)[1] == "unknown"
    with monkeypatch.context() as mp:
        mp.setattr(mod.subprocess, "run", lambda c, **k: (_ for _ in ()).throw(subprocess.TimeoutExpired(c, 15))); assert mod._probe_versions(str(exe1), **probe)[1] == "unknown"
    abs_t = (wd / "models" / cur1).resolve(); os.unlink(wd / "models" / "current"); os.symlink(str(abs_t), wd / "models" / "current")  # M6: Absolute symlink MUST NOT reuse; builds symlink to external dir MUST abort both hit & build; EACCES -> 0 trtexec calls!
    r_rel = mod.cmd_jetson_cache(str(wd), **kw); cur_rel = os.readlink(wd / "models" / "current")
    assert r_rel["action"] == "rebuilt" and not os.path.isabs(cur_rel) and cur_rel.startswith("builds/")
    ext_builds = tmp_path / "ext_builds"; shutil.move(str(wd / "models" / "builds"), str(ext_builds)); os.symlink(str(ext_builds), wd / "models" / "builds")
    calls_b = len(log.read_text().splitlines())
    with pytest.raises(OSError): mod.cmd_jetson_cache(str(wd), **kw)
    os.unlink(wd / "models" / "current")
    with pytest.raises(OSError): mod.cmd_jetson_cache(str(wd), **kw)
    assert len(log.read_text().splitlines()) == calls_b
    os.unlink(wd / "models" / "builds"); shutil.move(str(ext_builds), str(wd / "models" / "builds")); os.symlink(cur_rel, wd / "models" / "current")
    mp = wd / "models" / cur_rel / "meta.json"; mp.chmod(0o000)
    try:
        with pytest.raises(PermissionError): mod.cmd_jetson_cache(str(wd), **kw)
        assert len(log.read_text().splitlines()) == calls_b and os.readlink(wd / "models" / "current") == cur_rel
    finally: mp.chmod(0o644)
    bb = sorted(p.name for p in (wd / "models" / "builds").iterdir())  # M7: Per-layer fsync failure preserves old current; real os.replace + KeyboardInterrupt keeps published build!
    with pytest.raises(OSError, match="eng fsync"): mod.cmd_jetson_cache(str(wd), **{**kw, "cuda_version_json": str(cv2)}, fsync_file_fn=lambda p: (_ for _ in ()).throw(OSError("eng fsync")))
    with pytest.raises(OSError, match="dir fsync"): mod.cmd_jetson_cache(str(wd), **{**kw, "cuda_version_json": str(cv2)}, fsync_dir_fn=lambda p: (_ for _ in ()).throw(OSError("dir fsync")))
    assert os.readlink(wd / "models" / "current") == cur_rel and sorted(p.name for p in (wd / "models" / "builds").iterdir()) == bb
    def _rep_kbint(a, b): os.replace(a, b); raise KeyboardInterrupt("after replace")
    with pytest.raises(KeyboardInterrupt): mod.cmd_jetson_cache(str(wd), **{**kw, "cuda_version_json": str(cv2)}, replace_fn=_rep_kbint)
    cur_after = os.readlink(wd / "models" / "current")
    assert cur_after != cur_rel and (wd / "models" / cur_after / "fire_smoke_yolo11n.engine").is_file()
    pruned = mod.prune_unreferenced_builds(str(wd / "models"))
    assert os.path.basename(cur_after) not in pruned and (wd / "models" / cur_after).is_dir()
    mut_exe = tmp_path / "mut_trtexec"; mut_exe.write_text(f"#!/bin/sh\nfor a in \"$@\"; do case \"$a\" in --saveEngine=*) printf 'E' > \"${{a#--saveEngine=}}\"; printf 'MUTATED' > {onnx} ;; esac; done\n", encoding="utf-8"); mut_exe.chmod(0o755)
    with pytest.raises(RuntimeError, match="ONNX input changed"): mod.cmd_jetson_cache(str(wd), **{**kw, "trtexec": str(mut_exe), "device_arch": "a", "tensorrt_version": "10.3", "cuda_version": "12.9"})
    assert os.readlink(wd / "models" / "current") == cur_after
    r_warn = mod.cmd_jetson_cache(str(wd), **{**kw, "device_arch": "a", "tensorrt_version": "10.3", "cuda_version": "12.9"}, fsync_dir_fn=lambda d: (_ for _ in ()).throw(OSError("post dir EIO")) if d == str(wd / "models") else mod.fsync_dir(d))
    assert r_warn["action"] == "rebuilt" and "post_replace_dir_fsync_warning" in r_warn and os.readlink(wd / "models" / "current") == r_warn["current"]

def test_root_owned_rtsp_source_survives_upgrade_and_rollback_as_plain_user(tmp_path: Path, monkeypatch, capfd) -> None:
    """data/rtsp_source.json left root:root 0600 by the legacy container: only this path may use the helper container, and every failure is fail-closed."""
    mod, fp16 = _load_tool("fs_root"), b"fp16-root"; monkeypatch.setitem(mod.LEGACY_RK_MODELS["rk3588"], "sha256", hashlib.sha256(fp16).hexdigest())
    wd, bdir, fbin, dlog, other = (tmp_path / n for n in ("wd", "b/rk3588_fire_smoke", "fbin", "docker.log", "other")); mname = "fire_smoke_yolo11n.rk3588.rknn"
    _seed_legacy(wd, mod.LEGACY_RK_COMPOSE, mod._legacy_rk_config("rk3588").decode(), rtsp="rtsp://u:s3cr3t@192.0.2.1/s", model=(mname, fp16))
    data, src = wd / "data", wd / "data" / "rtsp_source.json"; orig = src.read_bytes(); other.mkdir(); (other / src.name).write_bytes(b"{}")
    def _lock(left: bytes | None = orig) -> None:
        data.chmod(0o755); src.unlink(missing_ok=True)
        if left is not None: src.write_bytes(left); src.chmod(0o000)
        data.chmod(0o555)
    def _peek() -> tuple[bytes | None, list[str]]:
        data.chmod(0o755); got = (src.chmod(0o600) or src.read_bytes()) if src.exists() else None; names = sorted(os.listdir(data)); _lock(got); return got, names
    def _ops() -> list[str]: return [ast.literal_eval(ln)[0][0] for ln in dlog.read_text().splitlines()] if dlog.exists() else []
    # docker stand-in: gains access like root would, runs the real helper source against the mounted directory; `mode` injects one fault
    fbin.mkdir(); mode = fbin / "mode"; mode.write_text(""); (fbin / "docker").write_text(f"""#!{os.sys.executable}
import os,subprocess,sys,time
a=sys.argv[1:]; m=open({str(mode)!r}).read(); open({str(dlog)!r},"a").write(repr((a,dict(os.environ)))+"\\n")
if m=="down": sys.exit("Cannot connect to the Docker daemon")
if m=="stuck" and a[0] in ("rm","ps"): sys.exit("daemon not responding")
if a[0]!="run": sys.exit("no such image / registry unreachable" if m=="noimage" and a[0] in ("image","pull") else 0)
d=a[a.index("--mount")+1].split("src=")[1].split(",")[0]; f=d+"/rtsp_source.json"; i=a.index("-c"); s=a[i+1].replace('"/d"',repr({str(other)!r} if m=="swap" else d))
s=s.replace("os.fsync(dfd)","raise OSError(5,'dir fsync boom')") if m=="fsync" else s.replace("f.write(data);","f.write(data); raise OSError(28,'disk full')\\n           ") if m=="full" else s
os.chmod(d,0o755); os.path.lexists(f) and os.chmod(f,0o600)
if m=="stuck": open(f,"w").write("MID")
if m in ("hang","stuck"): m=="hang" and os.chmod(d,0o555); time.sleep(30)
r=subprocess.run([sys.executable,"-c",s,*a[i+2:]]).returncode; os.path.lexists(f) and os.chmod(f,0o000); os.chmod(d,0o555); sys.exit(r)
"""); (fbin / "docker").chmod(0o755); monkeypatch.setenv("PATH", f"{fbin}:{os.environ['PATH']}"); monkeypatch.setenv("INPUT_RTSP_URL", "rtsp://x:s3cr3t@h/1"); _lock()
    args, cmp_f = ("rk3588_fire_smoke", "rk3588", str(wd), str(bdir)), wd / "docker-compose.yml"
    try:
        with pytest.raises(PermissionError, match="not left by the legacy root container"): mod.cmd_preserve(*args)  # the file belongs to a normal user
        monkeypatch.setattr(mod, "ROOT_UID", os.geteuid())  # from here the locked files count as root-owned
        for rel in (".env", "docker-compose.yml", "config/config.yaml", f"models/{mname}", "data/other.json"):  # read, write, remove and compensation of anything else never reach Docker
            d, f = (wd / rel).parent, wd / rel; d.chmod(0o755); f.touch(); f.chmod(0o000); d.chmod(0o555)
            for call in (lambda: mod._put_deployed(str(wd), rel, b"x", 0o600, "rk3588"), lambda: mod._root_io("read", str(wd), rel, "rk3588"), lambda: mod._put_deployed(str(wd), rel, None, 0, "rk3588"), lambda: mod._read_deployed(str(wd), rel, "rk3588")):
                with pytest.raises(PermissionError): call()
            d.chmod(0o755); f.chmod(0o644)
        assert _ops() == []; (data / "other.json").unlink(); _lock()
        assert "rtsp_source.json" in mod.cmd_preserve(*args)["files"] and (bdir / "legacy" / src.name).read_bytes() == orig and stat.S_IMODE((bdir / "legacy" / src.name).stat().st_mode) == 0o600
        def _up_boom(c):
            if "up" in c and "fire-smoke-web:" not in cmp_f.read_text(encoding="utf-8"): raise RuntimeError("up boom")
        for left in (b'{"rtsp_url":"rtsp://new/1"}', None):  # the new stack changed it / removed it
            _lock(left); shutil.copy2(RK_COMPOSE, cmp_f)
            with pytest.raises(RuntimeError, match="^up boom$"): mod.cmd_rollback(str(wd), str(bdir), docker_runner=_up_boom)
            assert _peek()[0] == left  # compensation puts the current state back
            mod.cmd_rollback(str(wd), str(bdir)); assert _peek() == (orig, [src.name])
        new, put = b'{"rtsp_url":"rtsp://new/2"}', lambda b: mod._put_deployed(str(wd), mod.RTSP_REL, b, 0o600, "rk3588"); monkeypatch.setattr(mod, "ROOT_IO_TIMEOUT_S", 1)
        for fault, msg, after in (("swap", "not the one that was checked", orig), ("full", "disk full", orig), ("fsync", "dir fsync boom", new), ("noimage", "docker pull sensecraft-.*@sha256:8d6aebcd", orig), ("down", "Cannot connect", orig), ("hang", "timed out after 1s.*8d6aebcd.*was removed", orig)):
            mode.write_text(fault); n = len(_ops())
            with pytest.raises(PermissionError, match=f"(?s){msg}") as ei: put(new)
            assert "FileNotFoundError" not in str(ei.value) and _peek() == (after, [src.name]) and (other / src.name).read_bytes() == b"{}", fault; _lock()
        assert _ops()[n:] == ["image", "run", "rm", "ps"] and mod._stuck_helpers == []  # killed and confirmed gone before the caller can compensate
        mode.write_text(""); read = lambda: mod._read_deployed(str(wd), mod.RTSP_REL, "rk3588"); _lock(b"x" * 65536); assert read()[0] == b"x" * 65536; _lock(b"x" * 65537)
        with pytest.raises(PermissionError, match="larger than 65536"): read()
        pfd = os.open("/proc/self", os.O_RDONLY)  # smaps reports size 0 but is longer: the read itself is bounded too
        with pytest.raises(ValueError, match="larger than 64 bytes"): mod._file_op(pfd, "read", "smaps", 0, b"", 64)
        os.close(pfd); _lock(); tried = []
        with monkeypatch.context() as mp:
            mp.setattr(mod.subprocess, "run", lambda c, **k: tried.append(c[:2]) or (_ for _ in ()).throw(FileNotFoundError("docker")))
            with pytest.raises(PermissionError, match="(?s)Install or restore the Docker CLI.*@sha256:8d6aebcd"): put(new)
        assert tried == [["docker", "image"]]  # no docker CLI: no pull attempt either
        mode.write_text(""); shutil.copy2(RK_COMPOSE, cmp_f); new_cmp, seq = cmp_f.read_bytes(), []  # the helper hangs after an intermediate write, data/ becomes writable and nobody can confirm the helper is gone: no read, no restore, no compose up
        def _runner(c): seq.append(next(v for v in ("down", "up", "ps") if v in c)); "-q" in c and mode.write_text("stuck"); return "fire-smoke-web\n" if "--services" in c else ""
        with pytest.raises(RuntimeError, match="(?s)nothing was restored or restarted.*fs-root-io-[0-9a-f]+ may still be running: first confirm"): mod.cmd_rollback(str(wd), str(bdir), docker_runner=_runner)
        n = len(_ops()); assert seq == ["ps", "down", "ps"] and src.read_bytes() == b"MID" and cmp_f.read_bytes() == new_cmp and _ops()[-4:] == ["image", "run", "rm", "ps"]
        for call in (read, lambda: put(new), lambda: put(None), lambda: mod._root_io("read", str(wd), mod.RTSP_REL, "rk3588")):
            with pytest.raises(PermissionError, match="Refusing to .*First confirm it is gone"): call()
        assert len(_ops()) == n and src.read_bytes() == b"MID"; mod._stuck_helpers.clear(); mode.write_text(""); _lock(); seq, real_put = [], mod._put_deployed
        with monkeypatch.context() as mp:  # a helper that turns out to be unconfirmed only after the last RTSP operation also blocks the normal compose up
            mp.setattr(mod, "_put_deployed", lambda *a: (real_put(*a), a[1] == mod.RTSP_REL and mod._stuck_helpers.append("fs-root-io-late")))
            with pytest.raises(RuntimeError, match="(?s)Refusing to run docker compose up.*nothing was restored or restarted"): mod.cmd_rollback(str(wd), str(bdir), docker_runner=lambda c: seq.append(next(v for v in ("down", "up", "ps") if v in c)))
        assert seq == ["ps", "down", "ps"]; mod._stuck_helpers.clear(); _lock(); log, seen = dlog.read_text(), capfd.readouterr(); assert "s3cr3t" not in log + seen.out + seen.err and "INPUT_RTSP_URL" not in log
        assert all(all(x in ln for x in ("'--network', 'none'", "'--log-driver', 'none'", "'--cap-drop', 'ALL'", "'--read-only'", "'--pull=missing'")) for ln in log.splitlines() if ln.startswith("(['run'"))
        n = len(_ops()); data.chmod(0o755); src.unlink(); os.symlink("/etc/passwd", src); data.chmod(0o555)
        for call in (lambda: mod.cmd_rollback(str(wd), str(bdir)), lambda: mod._root_io("write", str(wd), mod.RTSP_REL, "rk3588", b"x")):
            with pytest.raises((OSError, ValueError)): call()
        data.chmod(0o755); data.rename(wd / "moved"); os.symlink(other, data)  # a symlinked parent directory is refused on both paths
        for call in (lambda: mod.cmd_preserve(*args), lambda: mod.cmd_rollback(str(wd), str(bdir)), lambda: put(new), lambda: mod._root_io("write", str(wd), mod.RTSP_REL, "rk3588", b"x")):
            with pytest.raises((OSError, ValueError)): call()
        assert len(_ops()) == n and (other / src.name).read_bytes() == b"{}"
    finally: data.chmod(0o755)
