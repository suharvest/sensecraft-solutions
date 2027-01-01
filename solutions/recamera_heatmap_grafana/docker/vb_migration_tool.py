#!/usr/bin/env python3
"""Shared vision-base config preserver, migrator, and dual-branch rollback tool
for recamera_heatmap_grafana (rk_deploy & jetson_deploy).
"""
from __future__ import annotations
import argparse, copy, hashlib, json, math, os, re, stat, sys, tempfile, urllib.request

RK_VERSIONED_LIB = "/usr/lib/aarch64-linux-gnu/librknnrt.so.2.3.2"
HYBRID_RK_MODELS = {
    "rk3588": {"filename": "yolo11n_det_rawhead_hybrid.rk3588.rknn", "sha256": "8ad20c8f95f74c6c0291549965d360753a86f7839f9f2ecd7297f64111271b3f", "core_masks": [1, 2, 4], "contexts": 3},
    "rk3576": {"filename": "yolo11n_det_rawhead_hybrid.rk3576.rknn", "sha256": "93481030260c6a7c655cdea719cdf3014dfff7f93ef720580b58736b2eab9de7", "core_masks": [1, 2], "contexts": 2},
}
LEGACY_RK_MODELS = {
    "rk3588": {"filename": "yolo11n_pose_rawhead_fp16.rk3588.rknn", "url": "https://sensecraft-statics.seeed.cc/solution-app/fall_detection/models/yolo11n_pose_rawhead_fp16.rk3588.rknn", "sha256": "22f00270870b25dc013e4e8e39aed98f82bcabb69b9272302280a6b8b8f48d5c"},
    "rk3576": {"filename": "yolo11n_pose_rawhead_fp16.rk3576.rknn", "url": "https://sensecraft-statics.seeed.cc/solution-app/fall_detection/models/yolo11n_pose_rawhead_fp16.rk3576.rknn", "sha256": "659519ae8179749925c3f15d978b760f6040a00ae01666c9050036077bac8bbd"},
}
LEGACY_IMAGES = {"rk_deploy": "sensecraft-missionpack.seeed.cn/solution/retail-vision-rknn:0.2.0", "jetson_deploy": "sensecraft-missionpack.seeed.cn/solution/retail-vision-jetson:0.3.0"}
DEFAULT_TRACKER = {"iou_threshold": 0.2, "dist_threshold": 0.15, "dwell_speed_threshold": 10.0, "dwell_min_duration": 1.5, "dwell_assistance_threshold": 20.0, "avg_person_height_m": 1.7}
LEGACY_COMPOSE = {
    "rk_deploy": "services:\n  retail-vision:\n    image: sensecraft-missionpack.seeed.cn/solution/retail-vision-rknn:0.2.0\n    container_name: retail-vision-rknn\n    network_mode: host\n    privileged: true\n    restart: unless-stopped\n    devices: [\"/dev/dri:/dev/dri\"]\n    tmpfs: [\"/root/.cache\"]\n    volumes:\n      - /lib/aarch64-linux-gnu/gstreamer-1.0/libgstrockchipmpp.so:/lib/aarch64-linux-gnu/gstreamer-1.0/libgstrockchipmpp.so:ro\n      - /lib/aarch64-linux-gnu/gstreamer-1.0/libgstvideoparsersbad.so:/lib/aarch64-linux-gnu/gstreamer-1.0/libgstvideoparsersbad.so:ro\n      - /lib/aarch64-linux-gnu/libgstcodecparsers-1.0.so.0:/lib/aarch64-linux-gnu/libgstcodecparsers-1.0.so.0:ro\n      - /lib/aarch64-linux-gnu/librockchip_mpp.so.1:/lib/aarch64-linux-gnu/librockchip_mpp.so.1:ro\n      - /lib/aarch64-linux-gnu/librga.so.2:/lib/aarch64-linux-gnu/librga.so.2:ro\n      - /usr/lib/librknnrt.so:/usr/lib/librknnrt.so:ro\n      - /usr/lib/python3/dist-packages/rknnlite:/usr/local/lib/python3.11/site-packages/rknnlite:ro\n      - /usr/lib/python3/dist-packages/ruamel:/usr/local/lib/python3.11/site-packages/ruamel:ro\n      - /usr/lib/python3/dist-packages/psutil:/usr/local/lib/python3.11/site-packages/psutil:ro\n      - ./rknn-config:/config:ro\n      - ./rknn-models:/models:ro\n    command: [\"--config\", \"/config/config.json\"]\n",
    "jetson_deploy": "services:\n  retail-vision:\n    image: sensecraft-missionpack.seeed.cn/solution/retail-vision-jetson:0.3.0\n    container_name: retail-vision-jetson\n    runtime: nvidia\n    restart: unless-stopped\n    environment:\n      - NVIDIA_VISIBLE_DEVICES=all\n      - NVIDIA_DRIVER_CAPABILITIES=compute,utility\n      - LD_LIBRARY_PATH=/usr/local/cuda/lib64:/usr/lib/aarch64-linux-gnu:/usr/lib/aarch64-linux-gnu/tegra\n    volumes:\n      - /usr/local/cuda:/usr/local/cuda:ro\n      - /usr/lib/aarch64-linux-gnu:/usr/lib/aarch64-linux-gnu:ro\n      - /usr/lib/aarch64-linux-gnu/tegra:/usr/lib/aarch64-linux-gnu/tegra:ro\n      - /usr/lib/python3.10/dist-packages/tensorrt:/usr/lib/python3.10/dist-packages/tensorrt:ro\n      - /usr/lib/python3.10/dist-packages/tensorrt_lean:/usr/lib/python3.10/dist-packages/tensorrt_lean:ro\n      - /usr/lib/python3.10/dist-packages/tensorrt_dispatch:/usr/lib/python3.10/dist-packages/tensorrt_dispatch:ro\n      - jetson-models:/models:ro\n      - ./jetson-config:/config:ro\n    command: [\"--config\", \"/config/config.json\"]\nvolumes:\n  jetson-models:\n    name: retail-vision-jetson-models\n",
}

def _unlink_quiet(path: str) -> None:
    try: os.unlink(path)
    except FileNotFoundError: pass

def probe_regular_file(path: str) -> bool:
    try: st = os.stat(path)
    except FileNotFoundError: return False
    if not stat.S_ISREG(st.st_mode): raise ValueError(f"Expected regular file at {path}")
    return True

def ensure_private_dir(path: str) -> None:
    try: st = os.stat(path)
    except FileNotFoundError:
        os.makedirs(path, mode=0o700, exist_ok=True); os.chmod(path, 0o700); return
    if not stat.S_ISDIR(st.st_mode): raise ValueError(f"Expected directory at {path}")
    mode = stat.S_IMODE(st.st_mode)
    if (mode & 0o700) != 0o700: raise PermissionError(f"Backup directory {path} is not accessible (mode {oct(mode)})")
    if mode != 0o700: os.chmod(path, 0o700)

def write_atomic(path: str, data: bytes, mode: int = 0o600, *, exclusive: bool = False) -> bool:
    parent = os.path.dirname(os.path.abspath(path))
    if exclusive: ensure_private_dir(parent)
    else: os.makedirs(parent, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".legacy-" if exclusive else ".tmp-", dir=parent)
    try:
        with os.fdopen(fd, "wb") as f: f.write(data); f.flush(); os.fsync(f.fileno()); os.fchmod(f.fileno(), mode)
        if not exclusive: os.replace(tmp, path); return True
        try: os.link(tmp, path); return True
        except FileExistsError: return False
    finally: _unlink_quiet(tmp)

def _snap(path: str) -> tuple[bool, bytes | None, int]:
    if not probe_regular_file(path): return (False, None, 0o600)
    return (True, open(path, "rb").read(), stat.S_IMODE(os.stat(path).st_mode))

def _restore(path: str, snap: tuple[bool, bytes | None, int]) -> None:
    existed, data, mode = snap
    if existed and data is not None: write_atomic(path, data, mode=mode)
    else: _unlink_quiet(path)

def _is_num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)

def _check_pt(pt: object, label: str) -> None:
    if not isinstance(pt, (list, tuple)) or len(pt) != 2 or not (_is_num(pt[0]) and _is_num(pt[1])):
        raise ValueError(f"Invalid {label}: expected [x, y] finite numbers")

def _check_geom(d: dict, label: str) -> None:
    el, cz = d.get("entry_line"), d.get("count_zone")
    if el is not None:
        if not isinstance(el, dict) or "a" not in el or "b" not in el: raise ValueError(f"{label}.entry_line requires object with 'a' and 'b'")
        _check_pt(el["a"], f"{label}.entry_line.a"); _check_pt(el["b"], f"{label}.entry_line.b")
        if "ab_in" in el and not isinstance(el["ab_in"], bool): raise ValueError(f"{label}.entry_line.ab_in must be boolean")
    if cz is not None:
        if not isinstance(cz, list) or (cz and len(cz) < 3): raise ValueError(f"{label}.count_zone must be empty or >= 3 points")
        for i, pt in enumerate(cz): _check_pt(pt, f"{label}.count_zone[{i}]")

def validate_config(obj: object, *, require_legacy: bool = False) -> str:
    if not isinstance(obj, dict): raise ValueError("Config root must be a JSON object")
    if "schema" in obj:
        if require_legacy or obj["schema"] != "vb.config/1": raise ValueError(f"Unsupported config schema: {obj['schema']!r}")
        if obj.get("app") is not None:
            if not isinstance(obj["app"], dict): raise ValueError("vb.config/1 app must be an object")
            opts = obj["app"].get("options")
            if opts is not None:
                if not isinstance(opts, dict): raise ValueError("vb.config/1 app.options must be an object")
                _check_geom(opts, "app.options")
        _check_geom(obj, "root"); return "vb1"
    if "config_version" in obj:
        cv = obj["config_version"]
        if type(cv) is not int or cv != 2: raise ValueError(f"Unsupported legacy config_version: {cv!r}")
        kind = "legacy_v2"
    else: kind = "legacy_v1"
    if "app" in obj: raise ValueError("Legacy config must not contain 'app' section")
    if "backend" in obj and not (isinstance(obj["backend"], str) and obj["backend"].strip()):
        raise ValueError("Legacy config backend must be a non-empty string")
    _check_geom(obj, "legacy"); return kind

def _parse_cfg(raw: bytes, label: str, *, require_legacy: bool = False) -> tuple[dict, str]:
    try: obj = json.loads(raw.decode("utf-8"))
    except Exception as exc: raise ValueError(f"Invalid JSON in {label}: {exc}") from exc
    return obj, validate_config(obj, require_legacy=require_legacy)

def update_dotenv_key(env_path: str, key: str, value: str | None) -> None:
    existed = probe_regular_file(env_path)
    if not existed and value is None: return
    mode = stat.S_IMODE(os.stat(env_path).st_mode) if existed else 0o600
    lines = open(env_path, encoding="utf-8").read().splitlines(keepends=True) if existed else []
    pat, out, replaced = re.compile(rf"^\s*{re.escape(key)}="), [], False
    for line in lines:
        if pat.match(line):
            if value is not None and not replaced: out.append(f"{key}={value}\n"); replaced = True
        else: out.append(line)
    if value is not None and not replaced:
        if out and not out[-1].endswith("\n"): out[-1] += "\n"
        out.append(f"{key}={value}\n")
    write_atomic(env_path, "".join(out).encode("utf-8"), mode=mode)

def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""): h.update(chunk)
    return h.hexdigest()

def _download_verified(url: str, dest: str, expected_sha256: str) -> str:
    parent = os.path.dirname(os.path.abspath(dest)); os.makedirs(parent, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".model-", dir=parent)
    try:
        h = hashlib.sha256()
        with urllib.request.urlopen(url, timeout=120) as resp, os.fdopen(fd, "wb") as out:
            for chunk in iter(lambda: resp.read(1 << 20), b""): h.update(chunk); out.write(chunk)
            out.flush(); os.fsync(out.fileno()); os.fchmod(out.fileno(), 0o644)
        actual = h.hexdigest()
        if actual != expected_sha256: raise ValueError(f"SHA256 mismatch for {dest}: expected {expected_sha256}, got {actual}")
        os.replace(tmp, dest); return actual
    except BaseException:
        _unlink_quiet(tmp); raise

def ensure_rk_legacy_model(workdir: str, board: str, model_path_hint: str | None = None) -> dict:
    if board not in LEGACY_RK_MODELS: raise ValueError(f"Unsupported RK board: {board!r}")
    models_dir = os.path.join(workdir, "rknn-models"); os.makedirs(models_dir, exist_ok=True)
    filename = os.path.basename(model_path_hint) if model_path_hint else LEGACY_RK_MODELS[board]["filename"]
    known, dest = {m["filename"]: m for m in LEGACY_RK_MODELS.values()}, os.path.join(models_dir, filename)
    if filename in known:
        spec = known[filename]
        if probe_regular_file(dest) and _sha256_file(dest) == spec["sha256"]:
            return {"path": dest, "filename": filename, "sha256": spec["sha256"], "restored": "verified_existing"}
        _download_verified(spec["url"], dest, spec["sha256"])
        return {"path": dest, "filename": filename, "sha256": spec["sha256"], "restored": "downloaded_verified"}
    if not probe_regular_file(dest): raise ValueError(f"Custom legacy RK model missing at {dest}")
    return {"path": dest, "filename": filename, "sha256": _sha256_file(dest), "restored": "verified_custom"}

def cmd_preserve(conf_path: str, backup_dir: str) -> None:
    leg, pre = os.path.join(backup_dir, "config.pre-vb.legacy.json"), os.path.join(backup_dir, "config.pre-upload.json")
    if probe_regular_file(leg): _parse_cfg(open(leg, "rb").read(), leg, require_legacy=True)
    probe_regular_file(pre)
    if not probe_regular_file(conf_path): return
    raw = open(conf_path, "rb").read()
    _, kind = _parse_cfg(raw, conf_path)
    ensure_private_dir(backup_dir)
    if probe_regular_file(leg): _parse_cfg(open(leg, "rb").read(), leg, require_legacy=True)
    probe_regular_file(pre)
    if kind != "vb1" and not write_atomic(leg, raw, mode=0o600, exclusive=True):
        if not probe_regular_file(leg): raise ValueError(f"Invalid legacy archive path: {leg}")
        _parse_cfg(open(leg, "rb").read(), leg, require_legacy=True)
    write_atomic(pre, raw, mode=0o600)

def cmd_migrate(target: str, workdir: str, backup_dir: str, *, rknnrt_probe: str = RK_VERSIONED_LIB) -> None:
    if target not in ("rk", "jetson"): raise ValueError(f"Unsupported target: {target!r}")
    dev, sid, rtsp = os.environ["INPUT_DEVICE_NAME"], os.environ["INPUT_STREAM_ID"], os.environ["INPUT_RTSP_URL"]
    mhost, mport = os.environ["INPUT_MQTT_HOST"], int(os.environ["INPUT_MQTT_PORT"])
    if not re.fullmatch(r"[A-Za-z0-9_-]+", dev) or not re.fullmatch(r"[A-Za-z0-9_-]+", sid): raise ValueError("Invalid device_name or stream_id")
    if not (1 <= mport <= 65535): raise ValueError(f"Invalid mqtt_port: {mport}")
    board = os.environ["INPUT_BOARD"] if target == "rk" else "jetson"
    if target == "rk" and board not in HYBRID_RK_MODELS: raise ValueError(f"Unsupported RK board: {board!r}")
    conf_path = os.path.join(workdir, "rknn-config" if target == "rk" else "jetson-config", "config.json")
    pre_up, legacy_bak = os.path.join(backup_dir, "config.pre-upload.json"), os.path.join(backup_dir, "config.pre-vb.legacy.json")
    if probe_regular_file(legacy_bak): _parse_cfg(open(legacy_bak, "rb").read(), legacy_bak, require_legacy=True)
    has_pre = probe_regular_file(pre_up)
    src = conf_path if probe_regular_file(conf_path) else (pre_up if has_pre else None)
    old_raw = open(src, "rb").read() if src else None
    old_cfg, old_kind = _parse_cfg(old_raw, src) if (src and old_raw is not None) else (None, None)
    device_id, pub_root = (f"retail-vision-{board}" if target == "rk" else "retail-vision-jetson"), f"{dev}/retail-vision"
    app_opts: dict = {"config_version": 2, "publish_hz": 1.0, "window_duration": 60.0, "input_size": 640, "frame_width": 1280, "frame_height": 720, "tracker": copy.deepcopy(DEFAULT_TRACKER)}
    if old_cfg is not None:
        old_opts = ((old_cfg.get("app") or {}).get("options") or {}) if old_kind == "vb1" else {}
        for k in ("entry_line", "count_zone"):
            v = old_opts.get(k) if old_opts.get(k) is not None else old_cfg.get(k)
            if v is not None and v != []: app_opts[k] = copy.deepcopy(v)
        if "entry_line" in app_opts and old_kind == "legacy_v1": app_opts["entry_line"]["ab_in"] = not bool(app_opts["entry_line"].get("ab_in", True))
    if target == "rk":
        m = HYBRID_RK_MODELS[board]; contexts = m["contexts"]
        backend = {"name": "rknn", "model_path": f"/models/{m['filename']}", "model_sha256": m["sha256"], "input_size": [640, 640], "align": "center", "score_threshold": 0.35, "nms_threshold": 0.45, "input": {"color_order": "rgb", "divide": 1.0}, "options": {"codec": "h264"}, "decoder": {"type": "yolov8_dfl", "num_classes": 80, "reg_max": 16, "strides": [8, 16, 32]}, "core_masks": m["core_masks"], "max_contexts": contexts}
        deploy_inputs = {"target": "rk_deploy", "baseline_commit": "d663a157", "board": board, "device_name": dev, "stream_id": sid, "rtsp_url": rtsp, "mqtt_host": mhost, "mqtt_port": mport, "legacy_image": LEGACY_IMAGES["rk_deploy"], "legacy_model": LEGACY_RK_MODELS[board]}
    else:
        contexts = 2
        backend = {"name": "trt", "model_path": "/models/yolo11n.engine", "input_size": [640, 640], "align": "center", "score_threshold": 0.35, "nms_threshold": 0.45, "input": {"color_order": "rgb", "divide": 255.0}, "options": {"codec": "h264"}, "decoder": {"type": "yolov8", "num_classes": 80}, "max_contexts": 2}
        deploy_inputs = {"target": "jetson_deploy", "baseline_commit": "d663a157", "device_name": dev, "stream_id": sid, "rtsp_url": rtsp, "mqtt_host": mhost, "mqtt_port": mport, "legacy_image": LEGACY_IMAGES["jetson_deploy"], "legacy_models_volume": "retail-vision-jetson-models"}
    cfg = {
        "schema": "vb.config/1", "device_id": device_id, "state_dir": "/data/retail", "backend": backend,
        "runtime": {"workers": 1, "max_streams_per_worker": 0, "contexts_per_worker": contexts, "publishers_per_process": 1, "publish_queue": 256, "max_streams": 16, "open_timeout_s": 8.0, "reconnect_delay_s": 1.0, "restart_backoff_s": 5.0},
        "native": {"binary": "/opt/vb/bin/vb-runtime", "hello_timeout_s": 10.0, "snapshot_ring": 4}, "tracker": {"enabled": False},
        "mqtt": {"host": mhost, "port": mport, "client_id": device_id, "username": "", "password": "", "tls": False, "ca_file": "", "topic_root": f"{pub_root}/vb/{device_id}", "publish_topic_root": pub_root, "keepalive_s": 15, "status_interval_s": 10, "control_enabled": False, "legacy_status": {"topic": f"{pub_root}/status", "online_payload": "online", "offline_payload": "offline", "qos": 0, "retain": True}},
        "health": {"host": "127.0.0.1", "port": 8099}, "streams_file": "",
        "streams": [{"stream_id": sid, "url": rtsp, "name": "", "transport": "tcp", "score_threshold": None, "options": {"codec": "h264", "publish_hz": 1.0, "frame_width": 1280, "frame_height": 720}}],
        "app": {"name": "retail", "module": "retail_core.vb_app:RetailApp", "options": app_opts},
    }
    validate_config(cfg)
    ensure_private_dir(backup_dir)
    if probe_regular_file(legacy_bak): _parse_cfg(open(legacy_bak, "rb").read(), legacy_bak, require_legacy=True)
    probe_regular_file(pre_up)
    inp_p, rb_p, env_p = os.path.join(backup_dir, "deploy_inputs.json"), os.path.join(backup_dir, "rollback_to_legacy.py"), os.path.join(workdir, ".env")
    snap_cfg, snap_inp, snap_rb, snap_env = _snap(conf_path), _snap(inp_p), _snap(rb_p), (_snap(env_p) if target == "rk" else None)
    created_legacy, wrote_cfg = False, False
    try:
        if old_raw is not None and old_kind != "vb1":
            created_legacy = write_atomic(legacy_bak, old_raw, mode=0o600, exclusive=True)
            if not created_legacy:
                if not probe_regular_file(legacy_bak): raise ValueError(f"Invalid legacy archive path: {legacy_bak}")
                _parse_cfg(open(legacy_bak, "rb").read(), legacy_bak, require_legacy=True)
        write_atomic(inp_p, (json.dumps(deploy_inputs, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), mode=0o600)
        if not isinstance(json.loads(open(inp_p, encoding="utf-8").read()), dict): raise ValueError("Invalid deploy_inputs.json")
        write_atomic(rb_p, open(os.path.abspath(__file__), "rb").read(), mode=0o700)
        if not (probe_regular_file(rb_p) and os.access(rb_p, os.X_OK)): raise ValueError("Invalid rollback_to_legacy.py")
        if target == "rk": update_dotenv_key(env_p, "RETAIL_RKNNRT_LIB", rknnrt_probe if probe_regular_file(rknnrt_probe) else None)
        write_atomic(conf_path, (json.dumps(cfg, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), mode=0o600)
        wrote_cfg = True; _unlink_quiet(pre_up)
    except BaseException:
        if wrote_cfg: _restore(conf_path, snap_cfg)
        _restore(inp_p, snap_inp); _restore(rb_p, snap_rb)
        if snap_env is not None: _restore(env_p, snap_env)
        if created_legacy: _unlink_quiet(legacy_bak)
        raise

def _load_inputs(backup_dir: str) -> dict | None:
    p = os.path.join(backup_dir, "deploy_inputs.json")
    if not probe_regular_file(p): return None
    obj = json.loads(open(p, encoding="utf-8").read())
    if not isinstance(obj, dict): raise ValueError("deploy_inputs.json must be a JSON object")
    return obj

def _infer_rk_board(cfg: dict, inp: dict | None) -> str:
    for hint in (str(cfg.get("model_path") or ""), str((cfg.get("mqtt") or {}).get("client_id") or "")):
        if "rk3588" in hint: return "rk3588"
        if "rk3576" in hint: return "rk3576"
    if inp and inp.get("board") in LEGACY_RK_MODELS: return str(inp["board"])
    raise ValueError("Cannot determine RK board for legacy model restoration")

def cmd_rollback(workdir: str, backup_dir: str) -> dict:
    legacy_bak = os.path.join(backup_dir, "config.pre-vb.legacy.json")
    if probe_regular_file(legacy_bak):
        raw = open(legacy_bak, "rb").read(); legacy_cfg, _ = _parse_cfg(raw, legacy_bak, require_legacy=True)
        inp, be = None, legacy_cfg.get("backend")
        if be == "rknn": target = "rk_deploy"
        elif be == "tensorrt": target = "jetson_deploy"
        else:
            inp = _load_inputs(backup_dir)
            if inp and inp.get("target") in LEGACY_COMPOSE: target = str(inp["target"])
            else: raise ValueError("Cannot determine deploy target from legacy archive or deploy_inputs.json")
        if target == "rk_deploy":
            try: board = _infer_rk_board(legacy_cfg, None)
            except ValueError: board = _infer_rk_board(legacy_cfg, inp if inp is not None else _load_inputs(backup_dir))
        else: board = "jetson"
        model_hint = legacy_cfg.get("model_path") if isinstance(legacy_cfg.get("model_path"), str) else None
        out_cfg_bytes, branch = raw, "branch_a_restored_archive"
    else:
        inp = _load_inputs(backup_dir)
        if inp is None or inp.get("target") not in LEGACY_COMPOSE: raise ValueError(f"Missing or invalid deploy_inputs.json in {backup_dir}")
        for req in ("device_name", "stream_id", "rtsp_url", "mqtt_host", "mqtt_port"):
            if req not in inp: raise ValueError(f"Missing {req!r} in deploy_inputs.json")
        target, board = str(inp["target"]), str(inp.get("board") or "jetson")
        if target == "rk_deploy":
            if board not in LEGACY_RK_MODELS: raise ValueError(f"Unsupported RK board: {board!r}")
            rebuilt = {"config_version": 2, "installation": inp["device_name"], "backend": "rknn", "model_path": f"/models/{LEGACY_RK_MODELS[board]['filename']}", "input_size": 640, "score_threshold": 0.35, "nms_threshold": 0.45, "publish_hz": 1.0, "window_duration": 60.0, "frame_width": 1280, "frame_height": 720, "video": {"backend": "gstreamer_mpp", "strict": False, "fallback": "gstreamer_soft", "codec": "h264", "latency_ms": 100, "appsink_timeout_ms": 2000, "failure_limit": 3}, "tracker": copy.deepcopy(DEFAULT_TRACKER), "mqtt": {"host": inp["mqtt_host"], "port": int(inp["mqtt_port"]), "client_id": f"retail-vision-{board}", "username": "", "password": "", "tls": False}, "streams": [{"id": inp["stream_id"], "rtsp_url": inp["rtsp_url"], "enabled": True, "reconnect_delay_ms": 1000, "frame_width": 1280, "frame_height": 720}]}
            model_hint = rebuilt["model_path"]
        else:
            rebuilt = {"config_version": 2, "installation": inp["device_name"], "backend": "tensorrt", "model_path": "/models/yolo11n.engine", "input_size": 640, "score_threshold": 0.35, "nms_threshold": 0.45, "publish_hz": 1.0, "window_duration": 60.0, "frame_width": 1280, "frame_height": 720, "video": {"backend": "cv2_ffmpeg", "strict": False, "fallback": "none", "read_timeout_ms": 5000, "reopen_delay_ms": 1000, "read_failure_limit": 10}, "tracker": copy.deepcopy(DEFAULT_TRACKER), "mqtt": {"host": inp["mqtt_host"], "port": int(inp["mqtt_port"]), "client_id": "retail-vision-jetson", "username": "", "password": "", "tls": False}, "streams": [{"id": inp["stream_id"], "rtsp_url": inp["rtsp_url"], "enabled": True, "reconnect_delay_ms": 1000, "frame_width": 1280, "frame_height": 720, "transport": "tcp"}]}
            model_hint = None
        validate_config(rebuilt, require_legacy=True)
        out_cfg_bytes, branch = (json.dumps(rebuilt, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), "branch_b_rebuilt_fresh_legacy"
    model_info = ensure_rk_legacy_model(workdir, board, model_hint) if target == "rk_deploy" else None
    tcfg = os.path.join(workdir, "rknn-config" if target == "rk_deploy" else "jetson-config", "config.json")
    tcmp = os.path.join(workdir, "docker-compose.rknn.yml" if target == "rk_deploy" else "docker-compose.jetson.yml")
    snap_cfg = _snap(tcfg)
    write_atomic(tcfg, out_cfg_bytes, mode=0o600)
    try: write_atomic(tcmp, LEGACY_COMPOSE[target].encode("utf-8"), mode=0o644)
    except BaseException:
        _restore(tcfg, snap_cfg); raise
    res: dict = {"branch": branch, "target": target, "config_path": tcfg, "compose_path": tcmp, "legacy_image": LEGACY_IMAGES[target]}
    if model_info is not None: res["legacy_model"] = model_info
    else: res["legacy_models_volume"] = "retail-vision-jetson-models"
    return res

def main(argv: list[str] | None = None) -> int:
    al = list(sys.argv[1:] if argv is None else argv)
    if len(al) == 1 and al[0] not in ("preserve", "migrate", "rollback", "-h", "--help"):
        print(json.dumps(cmd_rollback(al[0], os.path.dirname(os.path.abspath(__file__))))); return 0
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("preserve"); p1.add_argument("--config", required=True); p1.add_argument("--backup-dir", required=True)
    p2 = sub.add_parser("migrate"); p2.add_argument("--target", choices=("rk", "jetson"), required=True); p2.add_argument("--workdir", required=True); p2.add_argument("--backup-dir", required=True); p2.add_argument("--rknnrt-probe", default=RK_VERSIONED_LIB)
    p3 = sub.add_parser("rollback"); p3.add_argument("--workdir", required=True); p3.add_argument("--backup-dir", default=os.path.dirname(os.path.abspath(__file__)))
    ns = ap.parse_args(al)
    if ns.cmd == "preserve": cmd_preserve(ns.config, ns.backup_dir)
    elif ns.cmd == "migrate": cmd_migrate(ns.target, ns.workdir, ns.backup_dir, rknnrt_probe=ns.rknnrt_probe)
    else: print(json.dumps(cmd_rollback(ns.workdir, ns.backup_dir)))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
