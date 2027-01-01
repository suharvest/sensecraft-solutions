"""Offline unit tests for W1-3 recamera_heatmap_grafana vision-base migration,
compose hardening, security boundaries, and dual-branch rollback.
"""
from __future__ import annotations
import hashlib, importlib.util, json, os, re, shutil, stat, subprocess, sys
from pathlib import Path
import pytest, yaml
REPO_ROOT = Path(__file__).resolve().parents[1]
SOL_DIR = REPO_ROOT / "solutions" / "recamera_heatmap_grafana"
RK_YAML, JETSON_YAML = SOL_DIR / "devices" / "rk_deploy.yaml", SOL_DIR / "devices" / "jetson_deploy.yaml"
RK_COMPOSE, JETSON_COMPOSE = SOL_DIR / "docker" / "docker-compose.rknn.yml", SOL_DIR / "docker" / "docker-compose.jetson.yml"
TOOL_PATH = SOL_DIR / "docker" / "vb_migration_tool.py"
COMPLIANT_REGISTRY = REPO_ROOT / "scripts" / "ci" / "vision_base_compliant_registry.json"
LEGACY_ALLOWLIST = REPO_ROOT / "scripts" / "ci" / "vision_base_legacy_allowlist.json"
RK_DIGEST = "sha256:5c0be4ef9a98def84ad7640c2f939cd1123403bbe3126fbefef2363579e756af"
JETSON_DIGEST = "sha256:db8102ac00233acc79d88f8ddccfe8a0a6da6035e62717406d7aaef03ad63f9b"
RK_IMAGE = f"sensecraft-missionpack.seeed.cn/solution/app-retail-rk:w1-3-b7252074@{RK_DIGEST}"
JETSON_IMAGE = f"sensecraft-missionpack.seeed.cn/solution/app-retail-jetson:0.2.1-856f12c5@{JETSON_DIGEST}"
OLD_JETSON_DIGEST = "sha256:6a0b5b137f372acc9f5b4ed81e3dd276b10c311e9667a16728e9746af54d6ef1"  # kept in the registry for history
RK_HYBRID_SHA = {"rk3588": "8ad20c8f95f74c6c0291549965d360753a86f7839f9f2ecd7297f64111271b3f", "rk3576": "93481030260c6a7c655cdea719cdf3014dfff7f93ef720580b58736b2eab9de7"}
FORBIDDEN_HOST_PY_RE = re.compile(r"(?:^|/)(?:rknnlite|ruamel|psutil|host-python)(?:/|$)|dist-packages/tensorrt(?:_dispatch|_lean)?(?:/|$)|site-packages/(?:rknnlite|ruamel|psutil)(?:/|$)|/usr/lib/python[0-9.]*/dist-packages(?:/|$)")
def _load_tool():
    spec = importlib.util.spec_from_file_location("vb_migration_tool", TOOL_PATH)
    mod = importlib.util.module_from_spec(spec); assert spec and spec.loader
    spec.loader.exec_module(mod); return mod
def _get_action(yaml_path: Path, scope: str, phase: str, name: str) -> dict:
    doc = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    acts = doc["actions"][phase] if scope == "local" else doc["remote_overrides"]["actions"][phase]
    return next(a for a in acts if a.get("name") == name)
def _run_before_shell(target: str, scope: str, root_dir: Path, backup_dir: Path, *, timeout: float | None = None, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    script = _get_action(RK_YAML if target == "rk" else JETSON_YAML, scope, "before", "Preserve existing config before upload")["run"]
    env = {**os.environ, "RETAIL_BACKUP_DIR": str(backup_dir), **(extra_env or {})}
    if scope == "local":
        (root_dir / "docker").mkdir(parents=True, exist_ok=True); shutil.copy2(TOOL_PATH, root_dir / "docker" / "vb_migration_tool.py")
        return subprocess.run(["sh", "-c", script], cwd=root_dir, env=env, text=True, capture_output=True, timeout=timeout)
    patched = script.replace(f"/home/{{{{username}}}}/retail-vision-{'rknn' if target == 'rk' else 'jetson'}", str(root_dir)).replace("/home/{{username}}", str(backup_dir.parent))
    return subprocess.run(["sh", "-c", patched], env=env, text=True, capture_output=True, timeout=timeout)
def _run_migrate(target: str, workdir: Path, backup_dir: Path, *, board: str = "rk3588", device_name: str = "store-01", stream_id: str = "cam-01", rtsp_url: str = 'rtsp://user:p$ss"1@192.0.2.10:554/stream', mqtt_host: str = "192.0.2.20", mqtt_port: str = "1883", rknnrt_probe: str | None = None) -> subprocess.CompletedProcess:
    workdir.mkdir(parents=True, exist_ok=True)
    tool_dst = workdir / "vb_migration_tool.py"; shutil.copy2(TOOL_PATH, tool_dst)
    env = {**os.environ, "INPUT_BOARD": board, "INPUT_DEVICE_NAME": device_name, "INPUT_STREAM_ID": stream_id, "INPUT_RTSP_URL": rtsp_url, "INPUT_MQTT_HOST": mqtt_host, "INPUT_MQTT_PORT": mqtt_port}
    cmd = [sys.executable, "-O", str(tool_dst), "migrate", "--target", target, "--workdir", str(workdir), "--backup-dir", str(backup_dir)]
    if rknnrt_probe is not None: cmd.extend(["--rknnrt-probe", rknnrt_probe])
    return subprocess.run(cmd, env=env, text=True, capture_output=True)
def test_compose_hardening_verified_digests_and_ci_policies() -> None:
    placeholder = "__PENDING_" + "VERIFIED_DIGEST__"
    for p in SOL_DIR.rglob("*"):
        if p.is_file() and p.suffix in {".yml", ".yaml", ".json", ".sh", ".py", ".md"}: assert placeholder not in p.read_text(encoding="utf-8")
    rk_svc = yaml.safe_load(RK_COMPOSE.read_text(encoding="utf-8"))["services"]["retail-vision"]
    assert rk_svc["image"] == RK_IMAGE and "/dev/dri:/dev/dri" in rk_svc["devices"] and all(not FORBIDDEN_HOST_PY_RE.search(v) and "/opt/vb/py" not in v for v in rk_svc["volumes"])
    jt = yaml.safe_load(JETSON_COMPOSE.read_text(encoding="utf-8"))
    assert jt["services"]["retail-vision"]["image"] == JETSON_IMAGE and jt["volumes"]["jetson-models"]["name"] == "retail-vision-jetson-models"
    assert all(not FORBIDDEN_HOST_PY_RE.search(v) and not v.startswith("/usr/lib/aarch64-linux-gnu:/") and "/opt/vb/py" not in v for v in jt["services"]["retail-vision"]["volumes"])
    reg = json.loads(COMPLIANT_REGISTRY.read_text(encoding="utf-8"))
    assert reg["images"][RK_DIGEST]["provenance_status"] == "verified" and reg["images"][JETSON_DIGEST]["provenance_status"] == "verified"
    svcs = {s["device_id"]: s for s in reg["services"] if s["solution"] == "recamera_heatmap_grafana"}
    assert svcs["rk_deploy"]["status"] == "active" and svcs["rk_deploy"]["pinned_digest"] == RK_DIGEST and svcs["jetson_deploy"]["status"] == "active" and svcs["jetson_deploy"]["pinned_digest"] == JETSON_DIGEST
    assert {e["device_id"] for e in json.loads(LEGACY_ALLOWLIST.read_text(encoding="utf-8"))["entries"] if e["solution"] == "recamera_heatmap_grafana"} == {"hailo_deploy"}
    files = {f["when"]["value"]: f for f in yaml.safe_load(RK_YAML.read_text(encoding="utf-8"))["files"]}
    for b, sha in RK_HYBRID_SHA.items(): assert files[b]["checksum"]["sha256"] == sha
def test_jetson_image_is_the_same_in_compose_device_yaml_and_registry() -> None:
    compose = yaml.safe_load(JETSON_COMPOSE.read_text(encoding="utf-8"))["services"]["retail-vision"]["image"]
    builders = [re.findall(r'^IMAGE="([^"]+)"$', _get_action(JETSON_YAML, scope, "before", "Build the TensorRT engine for this board")["run"], re.M) for scope in ("local", "remote")]
    reg = json.loads(COMPLIANT_REGISTRY.read_text(encoding="utf-8"))
    svc, = (s for s in reg["services"] if (s["solution"], s["device_id"]) == ("recamera_heatmap_grafana", "jetson_deploy"))
    image = reg["images"][svc["pinned_digest"]]
    assert compose == f"{svc['image_repo']}:{image['tag']}@{svc['pinned_digest']}" == JETSON_IMAGE and builders == [[JETSON_IMAGE], [JETSON_IMAGE]]
    assert image["image_repo"] == svc["image_repo"] and image["base_provenance"]["base_repo"] == "Seeed-Solution/vision-base"
    # No other reference may be left behind anywhere in the solution.
    refs = [m for p in SOL_DIR.rglob("*") if p.suffix in {".yml", ".yaml", ".json", ".sh", ".py", ".md"} for m in re.findall(r"[\w./-]*app-retail-jetson[\w.:@-]*", p.read_text(encoding="utf-8"))]
    assert refs == [JETSON_IMAGE] * 3
    old = reg["images"][OLD_JETSON_DIGEST]
    assert old["tag"] == "w1-3-b7252074" and old["base_provenance"]["base_repo"] == "Seeed-Solution/retail-vision"
@pytest.mark.parametrize("scope", ["local", "remote"])
def test_jetson_builder_pins_verified_image_even_with_env_override(tmp_path: Path, scope: str) -> None:
    log_file, fake_bin = tmp_path / "docker.log", tmp_path / "bin"; fake_bin.mkdir(); fd = fake_bin / "docker"
    fd.write_text(f"#!/bin/sh\nprintf '%s\\n' \"$*\" >> {log_file}\nexit 0\n", encoding="utf-8"); fd.chmod(0o755)
    script = _get_action(JETSON_YAML, scope, "before", "Build the TensorRT engine for this board")["run"]
    assert "RETAIL_JETSON_IMAGE" not in script
    res = subprocess.run(["sh", "-c", script], env={**os.environ, "PATH": f"{fake_bin}:{os.environ['PATH']}", "RETAIL_JETSON_IMAGE": "evil.example/pwn:latest"}, text=True, capture_output=True)
    assert res.returncode == 0 and JETSON_IMAGE in log_file.read_text(encoding="utf-8") and "evil.example/pwn:latest" not in log_file.read_text(encoding="utf-8")
@pytest.mark.parametrize("target", ["rk", "jetson"])
def test_remote_before_strict_find_and_parent_eacces(tmp_path: Path, target: str) -> None:
    cfg_sub, bdir = ("rknn-config" if target == "rk" else "jetson-config"), tmp_path / "bak"
    assert _run_before_shell(target, "remote", tmp_path / "missing_root", bdir).returncode == 0
    parent_locked = tmp_path / "parent_locked"
    nested = parent_locked / "root" / "docker" / cfg_sub / "config.json"; nested.parent.mkdir(parents=True); nested.write_text('{"config_version": 2, "installation": "p1"}', encoding="utf-8")
    parent_locked.chmod(0o000)
    try: assert _run_before_shell(target, "remote", parent_locked / "root", tmp_path / "bak_p").returncode != 0
    finally: parent_locked.chmod(0o755)
    assert _run_before_shell(target, "remote", parent_locked / "root", tmp_path / "bak_p").returncode == 0 and (tmp_path / "bak_p" / "config.pre-vb.legacy.json").read_text(encoding="utf-8") == '{"config_version": 2, "installation": "p1"}'
    locked = tmp_path / "unreadable_root" / "locked"; locked.mkdir(parents=True); locked.chmod(0o000)
    try: assert _run_before_shell(target, "remote", locked.parent, bdir).returncode != 0
    finally: locked.chmod(0o755)
    multi = tmp_path / "multi_root"
    for sub in ("a", "b"):
        p = multi / sub / cfg_sub / "config.json"; p.parent.mkdir(parents=True); p.write_text('{"installation": "s1"}', encoding="utf-8")
    assert _run_before_shell(target, "remote", multi, bdir).returncode != 0
    ok = tmp_path / "ok_root" / "docker" / cfg_sub / "config.json"; ok.parent.mkdir(parents=True); ok.write_text('{"config_version": 2, "installation": "s1"}', encoding="utf-8")
    assert _run_before_shell(target, "remote", ok.parents[2], bdir).returncode == 0 and (bdir / "config.pre-vb.legacy.json").read_text(encoding="utf-8") == '{"config_version": 2, "installation": "s1"}'
@pytest.mark.parametrize(("target", "scope"), [("rk", "local"), ("rk", "remote"), ("jetson", "local"), ("jetson", "remote")])
@pytest.mark.parametrize("bad_raw", [b'{"broken": [1, 2', b'{"schema": "vb.config/2"}', b'{"config_version": 3}', b'{"config_version": true}', b'{"config_version": 2, "entry_line": {"ab_in": true}}', b'{"config_version": 2, "count_zone": [[0.1, 0.1], [0.9, 0.9]]}', b'{"app": {"options": {"entry_line": {"ab_in": true}}}}'])
def test_invalid_schema_version_or_geometry_rejected_and_retryable(tmp_path: Path, target: str, scope: str, bad_raw: bytes) -> None:
    cfg_sub, root, bdir = ("rknn-config" if target == "rk" else "jetson-config"), tmp_path / "root", tmp_path / "backup"
    conf = root / "docker" / cfg_sub / "config.json"; conf.parent.mkdir(parents=True); conf.write_bytes(bad_raw)
    assert _run_before_shell(target, scope, root, bdir).returncode != 0 and conf.read_bytes() == bad_raw and not (bdir / "config.pre-upload.json").exists() and not (bdir / "config.pre-vb.legacy.json").exists()
    assert _run_migrate(target, root / "docker", bdir).returncode != 0 and conf.read_bytes() == bad_raw and not (bdir / "config.pre-vb.legacy.json").exists()
    # Existing valid history is preserved if a bad config is submitted
    bdir_hist = tmp_path / "bak_hist"; bdir_hist.mkdir(); prev = b'{"config_version": 2, "installation": "hist"}\n'; (bdir_hist / "config.pre-vb.legacy.json").write_bytes(prev)
    assert _run_before_shell(target, scope, root, bdir_hist).returncode != 0 and (bdir_hist / "config.pre-vb.legacy.json").read_bytes() == prev
    good = json.dumps({"config_version": 2, "installation": "s1", "entry_line": {"a": [0.1, 0.5], "b": [0.9, 0.5], "ab_in": True}}).encode()
    conf.write_bytes(good)
    assert _run_before_shell(target, scope, root, bdir).returncode == 0 and _run_migrate(target, root / "docker", bdir).returncode == 0
    assert (bdir / "config.pre-vb.legacy.json").read_bytes() == good and json.loads(conf.read_text(encoding="utf-8"))["app"]["options"]["entry_line"]["ab_in"] is True
    mixed = {"schema": "vb.config/1", "entry_line": {"a": [0.0, 0.0], "b": [1.0, 0.0], "ab_in": True}, "app": {"options": {"entry_line": {"a": [0.3, 0.6], "b": [0.7, 0.6], "ab_in": False}}}}
    conf.write_text(json.dumps(mixed), encoding="utf-8")
    assert _run_migrate(target, root / "docker", bdir).returncode == 0 and json.loads(conf.read_text(encoding="utf-8"))["app"]["options"]["entry_line"] == mixed["app"]["options"]["entry_line"]
@pytest.mark.parametrize(("target", "board"), [("rk", "rk3588"), ("rk", "rk3576"), ("jetson", "jetson")])
def test_fresh_migrate_vb_contract_permissions_and_dotenv_isolation(tmp_path: Path, target: str, board: str) -> None:
    old_umask = os.umask(0o022)
    try:
        workdir, bdir, cfg_sub, probe = tmp_path / "wd", tmp_path / "bak", ("rknn-config" if target == "rk" else "jetson-config"), tmp_path / "librknnrt.so.2.3.2"
        if target == "rk":
            workdir.mkdir(); (workdir / ".env").write_text("# user\nCUSTOM_KEY=keep_me\n", encoding="utf-8"); probe.write_bytes(b"elf")
            assert _run_migrate(target, workdir, bdir, board=board, rknnrt_probe=str(probe)).returncode == 0
        else: assert _run_migrate(target, workdir, bdir, board=board).returncode == 0
        cfg = json.loads((workdir / cfg_sub / "config.json").read_text(encoding="utf-8"))
        assert cfg["schema"] == "vb.config/1" and cfg["backend"]["align"] == "center" and cfg["tracker"] == {"enabled": False} and cfg["mqtt"]["control_enabled"] is False
        assert cfg["mqtt"]["publish_topic_root"] == "store-01/retail-vision" and cfg["mqtt"]["legacy_status"]["topic"] == "store-01/retail-vision/status"
        assert stat.S_IMODE(bdir.stat().st_mode) == 0o700 and stat.S_IMODE((bdir / "deploy_inputs.json").stat().st_mode) == 0o600 and stat.S_IMODE((bdir / "rollback_to_legacy.py").stat().st_mode) == 0o700 and stat.S_IMODE((workdir / cfg_sub / "config.json").stat().st_mode) == 0o600
        if target == "rk":
            assert "# user" in (workdir / ".env").read_text(encoding="utf-8") and f"RETAIL_RKNNRT_LIB={probe}" in (workdir / ".env").read_text(encoding="utf-8")
            assert _run_migrate(target, workdir, bdir, board=board, rknnrt_probe=str(probe)).returncode == 0 and (workdir / ".env").read_text(encoding="utf-8").count("RETAIL_RKNNRT_LIB=") == 1
            probe.unlink(); assert _run_migrate(target, workdir, bdir, board=board, rknnrt_probe=str(probe)).returncode == 0
            env_after = (workdir / ".env").read_text(encoding="utf-8"); assert "CUSTOM_KEY=keep_me" in env_after and "RETAIL_RKNNRT_LIB=" not in env_after
    finally: os.umask(old_umask)
def test_concurrent_legacy_archive_exclusive_and_atomic(tmp_path: Path) -> None:
    bdir, payloads, procs = tmp_path / "race", [], []
    for i in range(6):
        c = tmp_path / f"c{i}.json"; raw = json.dumps({"installation": f"site-{i}", "backend": "rknn"}).encode(); c.write_bytes(raw); payloads.append(raw)
        procs.append(subprocess.Popen([sys.executable, str(TOOL_PATH), "preserve", "--config", str(c), "--backup-dir", str(bdir)]))
    assert all(p.wait() == 0 for p in procs)
    leg = bdir / "config.pre-vb.legacy.json"
    assert leg.read_bytes() in payloads and stat.S_IMODE(leg.stat().st_mode) == 0o600 and not list(bdir.glob(".legacy-*"))
@pytest.mark.parametrize("target", ["rk", "jetson"])
def test_failure_paths_preserve_config_and_rollback_companion_writes(tmp_path: Path, target: str) -> None:
    cfg_sub, cmp_name = ("rknn-config", "docker-compose.rknn.yml") if target == "rk" else ("jetson-config", "docker-compose.jetson.yml")
    workdir, bdir = tmp_path / "wd", tmp_path / "bak"; conf = workdir / cfg_sub / "config.json"; conf.parent.mkdir(parents=True)
    orig = json.dumps({"installation": "s1", "backend": "rknn" if target == "rk" else "tensorrt", "model_path": "/models/yolo11n_pose_rawhead_fp16.rk3588.rknn" if target == "rk" else "/models/yolo11n.engine"}).encode()
    conf.write_bytes(orig)
    for blocker in ("deploy_inputs.json", "rollback_to_legacy.py"):
        (bdir / blocker).mkdir(parents=True, exist_ok=True); assert _run_migrate(target, workdir, bdir).returncode != 0 and conf.read_bytes() == orig; (bdir / blocker).rmdir()
    assert _run_migrate(target, workdir, bdir).returncode == 0; migrated = conf.read_bytes(); mod = _load_tool()
    if target == "rk":
        fp16 = b"fake-rk3588"; (workdir / "rknn-models").mkdir(exist_ok=True); (workdir / "rknn-models" / "yolo11n_pose_rawhead_fp16.rk3588.rknn").write_bytes(fp16); mod.LEGACY_RK_MODELS["rk3588"]["sha256"] = hashlib.sha256(fp16).hexdigest()
    (workdir / cmp_name).mkdir()
    with pytest.raises(OSError): mod.cmd_rollback(str(workdir), str(bdir))
    assert conf.read_bytes() == migrated; (workdir / cmp_name).rmdir()
    (bdir / "deploy_inputs.json").write_text("{corrupt", encoding="utf-8")
    res = mod.cmd_rollback(str(workdir), str(bdir))
    assert res["branch"] == "branch_a_restored_archive" and conf.read_bytes() == orig and res["legacy_image"] in (workdir / cmp_name).read_text(encoding="utf-8")
@pytest.mark.parametrize("board", ["rk3588", "rk3576"])
@pytest.mark.parametrize("branch", ["A", "B"])
def test_rk_rollback_restores_and_verifies_legacy_fp16_model_or_fails_closed(tmp_path: Path, monkeypatch, board: str, branch: str) -> None:
    mod, workdir, bdir = _load_tool(), tmp_path / "wd", tmp_path / "bak"
    conf, cmp_path = workdir / "rknn-config" / "config.json", workdir / "docker-compose.rknn.yml"
    if branch == "A":
        conf.parent.mkdir(parents=True)
        conf.write_bytes((json.dumps({"installation": "f1", "backend": "rknn", "model_path": f"/models/yolo11n_pose_rawhead_fp16.{board}.rknn", "entry_line": {"a": [0.1, 0.5], "b": [0.9, 0.5], "ab_in": True}}) + "\n").encode())
        for _ in range(2):
            assert _run_before_shell("rk", "remote", workdir.parent, bdir).returncode == 0; shutil.rmtree(workdir)
            assert _run_migrate("rk", workdir, bdir, board=board).returncode == 0 and json.loads(conf.read_text(encoding="utf-8"))["app"]["options"]["entry_line"]["ab_in"] is False
    else: assert _run_migrate("rk", workdir, bdir, board=board).returncode == 0 and not (bdir / "config.pre-vb.legacy.json").exists()
    cmp_path.write_text("services:\n  retail-vision:\n    image: current-vb\n", encoding="utf-8"); cur_cfg, cur_cmp = conf.read_bytes(), cmp_path.read_bytes()
    monkeypatch.setattr(mod, "_download_verified", lambda u, d, s: (_ for _ in ()).throw(ValueError("SHA256 mismatch")))
    with pytest.raises(ValueError, match="SHA256"): mod.cmd_rollback(str(workdir), str(bdir))
    assert conf.read_bytes() == cur_cfg and cmp_path.read_bytes() == cur_cmp
    fake_bytes = f"fp16-{board}".encode(); fake_sha = hashlib.sha256(fake_bytes).hexdigest(); monkeypatch.setitem(mod.LEGACY_RK_MODELS[board], "sha256", fake_sha)
    monkeypatch.setattr(mod, "_download_verified", lambda u, d, s: (Path(d).parent.mkdir(parents=True, exist_ok=True), Path(d).write_bytes(fake_bytes), fake_sha)[2])
    mod.cmd_rollback(str(workdir), str(bdir)); mf = workdir / "rknn-models" / f"yolo11n_pose_rawhead_fp16.{board}.rknn"
    assert mf.is_file() and hashlib.sha256(mf.read_bytes()).hexdigest() == fake_sha and "retail-vision-rknn:0.2.0" in cmp_path.read_text(encoding="utf-8")
    if branch == "B": assert json.loads(conf.read_text(encoding="utf-8"))["model_path"] == f"/models/yolo11n_pose_rawhead_fp16.{board}.rknn"
def test_jetson_branch_b_rollback_and_python_optimized_mode(tmp_path: Path) -> None:
    workdir, bdir = tmp_path / "j_fresh", tmp_path / "j_bak"
    assert _run_migrate("jetson", workdir, bdir, device_name="fresh-j", stream_id="cam-9").returncode == 0
    meta = json.loads(subprocess.run([sys.executable, "-O", str(bdir / "rollback_to_legacy.py"), str(workdir)], text=True, capture_output=True, check=True).stdout)
    rebuilt = json.loads((workdir / "jetson-config" / "config.json").read_text(encoding="utf-8"))
    assert meta["branch"] == "branch_b_rebuilt_fresh_legacy" and "schema" not in rebuilt and rebuilt["config_version"] == 2 and rebuilt["backend"] == "tensorrt" and rebuilt["model_path"] == "/models/yolo11n.engine"
    (bdir / "config.pre-vb.legacy.json").write_text('{"schema": "vb.config/1"}', encoding="utf-8")
    assert subprocess.run([sys.executable, "-O", str(bdir / "rollback_to_legacy.py"), str(workdir)], text=True, capture_output=True).returncode != 0
@pytest.mark.parametrize("target", ["rk", "jetson"])
def test_corrupt_archive_and_final_commit_failure_restore_recovery_state(tmp_path: Path, target: str) -> None:
    cfg_sub, workdir, bdir = ("rknn-config" if target == "rk" else "jetson-config"), tmp_path / "wd", tmp_path / "bak"
    probe_old = tmp_path / "librknnrt.so.2.3.2"
    if target == "rk": probe_old.write_bytes(b"elf")
    assert _run_migrate(target, workdir, bdir, device_name="old", stream_id="cam-old", mqtt_host="192.0.2.10", mqtt_port="1883", rknnrt_probe=str(probe_old) if target == "rk" else None).returncode == 0
    conf_dir, conf = workdir / cfg_sub, workdir / cfg_sub / "config.json"
    old_cfg, old_env = conf.read_bytes(), ((workdir / ".env").read_text(encoding="utf-8") if target == "rk" else "")
    leg = bdir / "config.pre-vb.legacy.json"; leg.write_text("{broken", encoding="utf-8")
    assert _run_migrate(target, workdir, bdir, device_name="new", stream_id="cam-new", mqtt_host="192.0.2.99", mqtt_port="1884").returncode != 0 and conf.read_bytes() == old_cfg
    leg.unlink(); conf_dir.chmod(0o500)
    try: assert _run_migrate(target, workdir, bdir, device_name="new", stream_id="cam-new", mqtt_host="192.0.2.99", mqtt_port="1884", rknnrt_probe=str(tmp_path / "absent.so") if target == "rk" else None).returncode != 0
    finally: conf_dir.chmod(0o755)
    assert conf.read_bytes() == old_cfg and (target != "rk" or (workdir / ".env").read_text(encoding="utf-8") == old_env)
    mod = _load_tool()
    if target == "rk":
        fp16 = b"fp16-old"; (workdir / "rknn-models").mkdir(exist_ok=True); (workdir / "rknn-models" / "yolo11n_pose_rawhead_fp16.rk3588.rknn").write_bytes(fp16); mod.LEGACY_RK_MODELS["rk3588"]["sha256"] = hashlib.sha256(fp16).hexdigest()
    mod.cmd_rollback(str(workdir), str(bdir)); restored = json.loads(conf.read_text(encoding="utf-8"))
    assert restored["installation"] == "old" and restored["streams"][0]["id"] == "cam-old" and restored["mqtt"]["host"] == "192.0.2.10" and restored["mqtt"]["port"] == 1883
    assert _run_migrate(target, workdir, bdir, device_name="new", stream_id="cam-new", mqtt_host="192.0.2.99", mqtt_port="1884").returncode == 0
    assert json.loads(conf.read_text(encoding="utf-8"))["mqtt"]["publish_topic_root"] == "new/retail-vision"
@pytest.mark.parametrize("impl", ["tool", "rk_remote", "jetson_remote"])
@pytest.mark.parametrize("fault", ["link_eopnotsupp", "fchmod_eio"])
def test_exclusive_archive_fails_closed_without_o_excl_fallback(tmp_path: Path, impl: str, fault: str) -> None:
    bdir, cfg, raw = tmp_path / "bak", tmp_path / "cfg.json", b'{"config_version": 2, "installation": "s1"}\n'
    cfg.write_bytes(raw); site_dir = tmp_path / "site"; site_dir.mkdir()
    hook = "import errno, os\n" + (
        "os.link = lambda s, d: (_ for _ in ()).throw(OSError(errno.EOPNOTSUPP, 'no link'))\n"
        if fault == "link_eopnotsupp" else
        "os.fchmod = lambda fd, m: (_ for _ in ()).throw(OSError(errno.EIO, 'io'))\n"
    )
    (site_dir / "sitecustomize.py").write_text(hook, encoding="utf-8")
    env_fault = {**os.environ, "PYTHONPATH": str(site_dir)}
    if impl == "tool": cmd, inp_code = [sys.executable, str(TOOL_PATH), "preserve", "--config", str(cfg), "--backup-dir", str(bdir)], None
    else:
        m = re.search(r"python3 - [^\n]*<<'PYEOF'\n(.*?)\nPYEOF", _get_action(RK_YAML if impl == "rk_remote" else JETSON_YAML, "remote", "before", "Preserve existing config before upload")["run"], re.S); assert m
        cmd, inp_code = [sys.executable, "-", str(cfg), str(bdir)], m.group(1)
    assert subprocess.run(cmd, input=inp_code, env=env_fault, text=True, capture_output=True).returncode != 0
    assert not (bdir / "config.pre-vb.legacy.json").exists() and not (bdir / "config.pre-upload.json").exists() and not list(bdir.glob(".pre-*")) and not list(bdir.glob(".legacy-*"))
    assert subprocess.run(cmd, input=inp_code, text=True, capture_output=True).returncode == 0 and (bdir / "config.pre-vb.legacy.json").read_bytes() == raw
    cfg.write_bytes(b'{"config_version": 2, "installation": "other"}\n')
    assert subprocess.run(cmd, input=inp_code, env=env_fault, text=True, capture_output=True).returncode != 0 and (bdir / "config.pre-vb.legacy.json").read_bytes() == raw
    assert subprocess.run(cmd, input=inp_code, text=True, capture_output=True).returncode == 0 and (bdir / "config.pre-vb.legacy.json").read_bytes() == raw
@pytest.mark.parametrize("target", ["rk", "jetson"])
def test_eacces_on_backup_dir_and_local_config_dir_fails_closed(tmp_path: Path, target: str) -> None:
    # Static guard: zero os.path.exists/isfile/isdir swallowing EACCES in vb_migration_tool.py
    tool_src = TOOL_PATH.read_text(encoding="utf-8")
    assert not re.search(r"os\.path\.(exists|isfile|isdir)\b", tool_src)
    cfg_sub = "rknn-config" if target == "rk" else "jetson-config"
    # R3 Major 1: 000 backup_dir with corrupt legacy archive must abort before & VB re-deploy with zero mutations
    wd, bdir = tmp_path / "m1_root" / "docker", tmp_path / "m1_bak"
    probe = tmp_path / "librknnrt.so.2.3.2"
    if target == "rk": probe.write_bytes(b"elf")
    assert _run_migrate(target, wd, bdir, device_name="old", rknnrt_probe=str(probe) if target == "rk" else None).returncode == 0
    leg, inp_p, rb_p, conf = bdir / "config.pre-vb.legacy.json", bdir / "deploy_inputs.json", bdir / "rollback_to_legacy.py", wd / cfg_sub / "config.json"
    leg.write_bytes(b"{broken")
    snap = (conf.read_bytes(), leg.read_bytes(), inp_p.read_bytes(), rb_p.read_bytes(), (wd / ".env").read_bytes() if target == "rk" else b"")
    bdir.chmod(0o000)
    try:
        assert _run_before_shell(target, "local", wd.parent, bdir).returncode != 0
        assert _run_before_shell(target, "remote", wd.parent, bdir).returncode != 0
        assert _run_migrate(target, wd, bdir, device_name="new", rknnrt_probe=str(tmp_path / "absent.so") if target == "rk" else None).returncode != 0
        assert stat.S_IMODE(bdir.stat().st_mode) == 0o000
    finally: bdir.chmod(0o700)
    assert (conf.read_bytes(), leg.read_bytes(), inp_p.read_bytes(), rb_p.read_bytes(), (wd / ".env").read_bytes() if target == "rk" else b"") == snap
    leg.write_bytes(b'{"config_version": 2, "installation": "old"}\n')
    assert _run_migrate(target, wd, bdir, device_name="new").returncode == 0 and json.loads(conf.read_text(encoding="utf-8"))["mqtt"]["publish_topic_root"] == "new/retail-vision"
    # R3 Major 2 + R4 Major 3: 000 local config dir and write-less remote FIFO both fail closed without blocking/writing
    lroot, lbak = tmp_path / "m2_local", tmp_path / "m2_bak"
    lconf = lroot / "docker" / cfg_sub / "config.json"; lconf.parent.mkdir(parents=True)
    orig = b'{"installation":"original"}\n'; lconf.write_bytes(orig)
    lconf.parent.chmod(0o000)
    try: assert _run_before_shell(target, "local", lroot, lbak).returncode != 0 and not lbak.exists()
    finally: lconf.parent.chmod(0o755)
    assert _run_before_shell(target, "local", lroot, lbak).returncode == 0 and (lbak / "config.pre-vb.legacy.json").read_bytes() == orig
    froot, fbak = tmp_path / "m3_fifo", tmp_path / "m3_bak"
    fcfg = froot / "docker" / cfg_sub / "config.json"; fcfg.parent.mkdir(parents=True); os.mkfifo(fcfg)
    assert _run_before_shell(target, "remote", froot, fbak, timeout=2).returncode != 0 and not fbak.exists()
@pytest.mark.parametrize(("target", "scope"), [("rk", "local"), ("rk", "remote"), ("jetson", "local"), ("jetson", "remote")])
@pytest.mark.parametrize("bad_leg", [b"{broken", b'{"schema": "vb.config/1"}', "dir"])
def test_r4_before_rejects_bad_existing_archive_and_migrate_pre_upload_failures(tmp_path: Path, monkeypatch, target: str, scope: str, bad_leg: bytes | str) -> None:
    cfg_sub, wd, bdir = ("rknn-config" if target == "rk" else "jetson-config"), tmp_path / "r4_root" / "docker", tmp_path / "r4_bak"
    probe = tmp_path / "librknnrt.so.2.3.2"
    if target == "rk": probe.write_bytes(b"elf")
    assert _run_migrate(target, wd, bdir, device_name="old", rknnrt_probe=str(probe) if target == "rk" else None).returncode == 0
    leg, pre, conf, inp_p, rb_p = bdir / "config.pre-vb.legacy.json", bdir / "config.pre-upload.json", wd / cfg_sub / "config.json", bdir / "deploy_inputs.json", bdir / "rollback_to_legacy.py"
    prev_pre = b'{"config_version": 2, "installation": "keep-pre"}\n'; pre.write_bytes(prev_pre)
    if bad_leg == "dir": leg.mkdir()
    else: leg.write_bytes(bad_leg)
    assert _run_before_shell(target, scope, wd.parent, bdir).returncode != 0 and pre.read_bytes() == prev_pre
    assert _run_before_shell(target, scope, tmp_path / "no_root", bdir).returncode != 0 and pre.read_bytes() == prev_pre
    if bad_leg == "dir": leg.rmdir()
    else: leg.unlink()
    if scope == "local" and bad_leg == b"{broken":
        # R4 Major 2: pre-upload dir fails before writing anything; unlink error restores config + recovery artifacts + .env
        old_snap = (conf.read_bytes(), inp_p.read_bytes(), rb_p.read_bytes(), (wd / ".env").read_bytes() if target == "rk" else b"")
        pre.unlink(); pre.mkdir()
        assert _run_migrate(target, wd, bdir, device_name="new").returncode != 0
        assert (conf.read_bytes(), inp_p.read_bytes(), rb_p.read_bytes(), (wd / ".env").read_bytes() if target == "rk" else b"") == old_snap
        pre.rmdir(); pre.write_bytes(prev_pre)
        mod, real_unlink = _load_tool(), os.unlink
        monkeypatch.setattr(os, "unlink", lambda p: (_ for _ in ()).throw(OSError("unlink fail")) if str(p) == str(pre) else real_unlink(p))
        for k, v in [("INPUT_BOARD", "rk3588"), ("INPUT_DEVICE_NAME", "new"), ("INPUT_STREAM_ID", "cam-new"), ("INPUT_RTSP_URL", "rtsp://192.0.2.1/s"), ("INPUT_MQTT_HOST", "192.0.2.2"), ("INPUT_MQTT_PORT", "1883")]: monkeypatch.setenv(k, v)
        with pytest.raises(OSError, match="unlink fail"): mod.cmd_migrate(target, str(wd), str(bdir), rknnrt_probe=str(tmp_path / "absent.so"))
        assert (conf.read_bytes(), inp_p.read_bytes(), rb_p.read_bytes(), (wd / ".env").read_bytes() if target == "rk" else b"") == old_snap
@pytest.mark.parametrize(("target", "scope"), [("rk", "local"), ("rk", "remote"), ("jetson", "local"), ("jetson", "remote")])
@pytest.mark.parametrize(("race_kind", "expect_ok"), [(b"{broken", False), (b'{"schema":"vb.config/1"}', False), ("dir", False), (b'{"config_version":2}', True)])
def test_r5_before_race_conflict_defers_pre_upload_until_legacy_validated(tmp_path: Path, target: str, scope: str, race_kind: bytes | str, expect_ok: bool) -> None:
    cfg_sub, root, bdir, site_dir = ("rknn-config" if target == "rk" else "jetson-config"), tmp_path / "r5", tmp_path / "bak", tmp_path / "site"
    conf = root / "docker" / cfg_sub / "config.json"; conf.parent.mkdir(parents=True); bdir.mkdir(mode=0o700); site_dir.mkdir()
    old_pre, new_cfg = b'{"config_version":2,"installation":"old"}\n', b'{"config_version":2,"installation":"new"}\n'
    pre, leg = bdir / "config.pre-upload.json", bdir / "config.pre-vb.legacy.json"; pre.write_bytes(old_pre); conf.write_bytes(new_cfg)
    inject = "os.mkdir(d)" if race_kind == "dir" else f"open(d, 'wb').write({race_kind!r})"
    (site_dir / "sitecustomize.py").write_text(f"import os\n_l = os.link\ndef _race(s, d):\n if d.endswith('config.pre-vb.legacy.json') and not os.path.exists(d): {inject}\n return _l(s, d)\nos.link = _race\n", encoding="utf-8")
    res = _run_before_shell(target, scope, root, bdir, extra_env={"PYTHONPATH": str(site_dir)})
    assert (res.returncode == 0) is expect_ok and not list(bdir.glob(".pre-*")) and not list(bdir.glob(".legacy-*"))
    assert pre.read_bytes() == (new_cfg if expect_ok else old_pre)
    assert leg.is_dir() if race_kind == "dir" else (leg.read_bytes() == race_kind)
