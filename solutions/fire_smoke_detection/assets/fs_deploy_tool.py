#!/usr/bin/env python3
"""Unified RK/Jetson fire-smoke deploy, immutable TRT cache, external backup, and dual-branch rollback tool (stdlib only)."""
from __future__ import annotations
import argparse, contextlib, errno, fcntl, hashlib, inspect, json, os, platform, re, shutil, stat, subprocess, sys, tempfile, urllib.request, uuid

TARGETS = {"rk3576_fire_smoke": ("rk3576", "fire_smoke_rk3576"), "rk3588_fire_smoke": ("rk3588", "fire_smoke_rk3588"), "jetson_fire_smoke": ("jetson", "fire_smoke_jetson")}
RK_VERSIONED_LIB, LEGACY_TRT_PY_DIR = "/usr/lib/aarch64-linux-gnu/librknnrt.so.2.3.2", "/usr/lib/python3.10/dist-packages/tensorrt"
TRT_BUILD_FLAGS, TRT_ENGINE_NAME, TRT_ONNX_NAME = ["--fp16", "--memPoolSize=workspace:512M"], "fire_smoke_yolo11n.engine", "fire_smoke_yolo11n.onnx"
LEGACY_JETSON_ONNX = {"filename": TRT_ONNX_NAME, "url": "https://sensecraft-statics.seeed.cc/solution-app/fire_smoke_detection/models/fire_smoke_yolo11n.onnx", "sha256": "ecd33c4f32f909fef808aea7330f24667c5578ed1a172fee84fd88be3335115c"}
CURRENT_RK_MODELS = {
    "rk3576": {"filename": "fire_smoke_yolo11n_fp16_dfl6.rk3576.rknn", "url": "https://sensecraft-statics.seeed.cc/solution-app/fire_smoke_detection/models/fire_smoke_yolo11n_fp16_dfl6.rk3576.rknn", "sha256": "c205a7f5ddc11f305386c697d53997fe16126ac975bc166b2bd472bafed0ab47"},
    "rk3588": {"filename": "fire_smoke_yolo11n_fp16_dfl6.rk3588.rknn", "url": "https://sensecraft-statics.seeed.cc/solution-app/fire_smoke_detection/models/fire_smoke_yolo11n_fp16_dfl6.rk3588.rknn", "sha256": "81213930534cbd2641e287f6cebac2c43ffa6341ed50b606f050eca09d09650a"},
}
LEGACY_RK_MODELS = {
    "rk3576": {"filename": "fire_smoke_yolo11n.rk3576.rknn", "url": "https://sensecraft-statics.seeed.cc/solution-app/fire_smoke_detection/models/fire_smoke_yolo11n.rk3576.rknn", "sha256": "a53a4efb284bed80f3c3ccfb4d3f2087353d0ccbef4d469fe6e0e5d67c459af1"},
    "rk3588": {"filename": "fire_smoke_yolo11n.rk3588.rknn", "url": "https://sensecraft-statics.seeed.cc/solution-app/fire_smoke_detection/models/fire_smoke_yolo11n.rk3588.rknn", "sha256": "db1db39d56cfeaae75620e90238a7f16292a627746e83806f4d86293eb680f79"},
}
LEGACY_IMAGES = {
    "rk": "sensecraft-missionpack.seeed.cn/solution/fire-smoke-vision-rk:0.1.0-ippfix@sha256:8d6aebcd593e11bb9cc3ced304df97c0e5f8fedfe9a6cffbfece066b4235347a",
    "jetson": "sensecraft-missionpack.seeed.cn/solution/fire-smoke-vision-jetson:0.1.0-ippfix@sha256:336b5566f13c95781c8b2aec0355173b410cfacb5ad1918face5878d1014c74f",
}
_LOG = '    logging:\n      driver: json-file\n      options:\n        max-size: "10m"\n        max-file: "3"\n'
LEGACY_MOSQUITTO = "# Development/PoC local broker config; use authenticated ACLs in production.\nlistener 1883\nallow_anonymous true\n"
LEGACY_RK_COMPOSE = (
    f"services:\n  mosquitto:\n    image: eclipse-mosquitto:2.0\n    network_mode: host\n    restart: unless-stopped\n    volumes:\n      - ./config/mosquitto.conf:/mosquitto/config/mosquitto.conf:ro\n{_LOG}"
    f"  fire-smoke-vision:\n    image: {LEGACY_IMAGES['rk']}\n    network_mode: host\n    restart: unless-stopped\n    privileged: true\n"
    "    volumes:\n      - /usr/lib/librknnrt.so:/usr/lib/librknnrt.so:ro\n      - ./config/config.yaml:/app/config.yaml:ro\n      - ./models:/app/models:ro\n      - ./data:/app/data\n"
    f'    tmpfs:\n      - /root/.cache:size=64m\n{_LOG}    environment:\n      - RTSP_URL=${{RTSP_URL:-}}\n    command: ["python3", "ui/server.py", "--board", "/app/config.yaml", "--mqtt", "127.0.0.1"]\n'
)
LEGACY_JETSON_COMPOSE = (
    f"services:\n  mosquitto:\n    image: eclipse-mosquitto:2.0\n    network_mode: host\n    restart: unless-stopped\n    volumes:\n      - ./config/mosquitto.conf:/mosquitto/config/mosquitto.conf:ro\n{_LOG}"
    f"  fire-smoke-vision:\n    image: {LEGACY_IMAGES['jetson']}\n    runtime: nvidia\n    network_mode: host\n    restart: unless-stopped\n"
    "    environment:\n      - NVIDIA_VISIBLE_DEVICES=all\n      - NVIDIA_DRIVER_CAPABILITIES=compute,utility,video\n      - PYTHONPATH=/app:/host-python\n"
    "      - LD_LIBRARY_PATH=/usr/local/cuda/lib64:/host-trt:/usr/lib/aarch64-linux-gnu/nvidia:/usr/lib/aarch64-linux-gnu:/lib/aarch64-linux-gnu:/host-arch-libs\n      - RTSP_URL=${RTSP_URL:-}\n"
    "    volumes:\n      - /usr/local/cuda:/usr/local/cuda:ro\n      - /usr/lib/aarch64-linux-gnu/libnvinfer.so.10:/host-trt/libnvinfer.so.10:ro\n"
    "      - /usr/lib/aarch64-linux-gnu/libnvinfer_plugin.so.10:/host-trt/libnvinfer_plugin.so.10:ro\n      - /usr/lib/aarch64-linux-gnu/libnvonnxparser.so.10:/host-trt/libnvonnxparser.so.10:ro\n"
    "      - /usr/lib/python3.10/dist-packages/tensorrt:/host-python/tensorrt:ro\n      - /usr/lib/aarch64-linux-gnu:/host-arch-libs:ro\n"
    f'      - ./config/config.yaml:/app/config.yaml:ro\n      - ./models:/app/models:rw\n      - ./data:/app/data\n{_LOG}    command: ["python3", "ui/server.py", "--board", "/app/config.yaml", "--mqtt", "127.0.0.1"]\n'
)
LEGACY_JETSON_CONFIG = "device_id: orin-nx-fire-smoke\nstream_id: cam-01\nbackend: tensorrt\nmodel_path: /app/models/fire_smoke_yolo11n.engine\ninput_size: 640\nconf_threshold: 0.35\nnms_threshold: 0.45\npublish_hz: 1.0\ndebouncer:\n  window_size: 8\n  min_hits: 5\n  cooldown_s: 5.0\nmqtt:\n  host: 127.0.0.1\n  port: 1883\n  topic_prefix: vision/fire-smoke\n"
ARCHIVE_FILES = (("docker-compose.yml", "docker-compose.yml", 0o644), ("config/config.yaml", "config.yaml", 0o600), ("config/mosquitto.conf", "mosquitto.conf", 0o644), (".env", ".env", 0o600), ("data/rtsp_source.json", "rtsp_source.json", 0o600))
REQUIRED_ARCHIVE_FILES = ("docker-compose.yml", "config.yaml", "mosquitto.conf")
ALLOWED_ARCHIVE_NAMES = frozenset(n for _, n, _ in ARCHIVE_FILES)
ALLOWED_MODEL_NAMES = frozenset({"fire_smoke_yolo11n.rk3576.rknn", "fire_smoke_yolo11n.rk3588.rknn", TRT_ENGINE_NAME, TRT_ONNX_NAME})
MANAGED_ENV_KEYS = ("RTSP_URL", "FIRE_SMOKE_MODEL_PATH", "FIRE_SMOKE_MODEL_SHA256", "FIRE_SMOKE_RKNNRT_LIB")
O_NOFOLLOW, O_NONBLOCK, O_DIRECTORY = getattr(os, "O_NOFOLLOW", 0), getattr(os, "O_NONBLOCK", 0), getattr(os, "O_DIRECTORY", 0)
def _unlink_quiet(p: str) -> None:
    with contextlib.suppress(FileNotFoundError): os.unlink(p)
def probe_lstat(p: str) -> os.stat_result | None:
    try: return os.lstat(p)
    except FileNotFoundError: return None
def _open_dir_nofollow(p: str, *, check_owner: bool = False, require_mode: int | None = None, dir_fd: int | None = None) -> int:
    fd = os.open(p, os.O_RDONLY | O_DIRECTORY | O_NOFOLLOW, dir_fd=dir_fd)
    try:
        st = os.fstat(fd)
        if not stat.S_ISDIR(st.st_mode): raise ValueError(f"Not a directory: {p}")
        if check_owner and st.st_uid != os.geteuid(): raise PermissionError(f"Owner mismatch: {p}")
        if require_mode is not None and stat.S_IMODE(st.st_mode) != require_mode: raise PermissionError(f"Bad mode {oct(stat.S_IMODE(st.st_mode))} on {p}")
        return fd
    except BaseException: os.close(fd); raise
@contextlib.contextmanager
def _open_chain(root: str, *subs: str, create: bool = False):
    """Open root and each nested directory relative to its parent fd, refusing symlinks at every level."""
    root = _clean_workdir(root)
    if create: os.makedirs(root, exist_ok=True)
    fds = [_open_dir_nofollow(root)]
    try:
        for sub in subs:
            if create:
                with contextlib.suppress(FileExistsError): os.mkdir(sub, 0o755, dir_fd=fds[-1])
            fds.append(_open_dir_nofollow(sub, dir_fd=fds[-1]))
        yield fds
    finally:
        for fd in fds: os.close(fd)
def _file_op(dfd: int, op: str, name: str, mode: int, data: bytes, limit: int = 0) -> bytes:
    """Read, atomically replace or remove one regular file in an opened directory. Self-contained: its source also runs in the root helper."""
    tmp, replaced = f".{name}.fs-tmp", False
    if op == "read":
        with os.fdopen(os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dfd), "rb") as f:
            st = os.fstat(f.fileno())
            if not stat.S_ISREG(st.st_mode): raise ValueError(f"Not a regular file: {name}")
            if limit and st.st_uid != os.geteuid(): raise ValueError(f"Owner changed: {name}")  # the helper runs as root and only reads root's file
            if limit and (st.st_size > limit or len(raw := f.read(limit + 1)) > limit): raise ValueError(f"File is larger than {limit} bytes: {name}")
            return raw if limit else f.read()
    for stale in (tmp, name) if op == "rm" else (tmp,):  # a killed earlier write may have left its temp file
        try: os.unlink(stale, dir_fd=dfd)
        except FileNotFoundError: pass
    if op == "rm": return b""
    try:
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=dfd), "wb") as f:
            f.write(data); f.flush(); os.fchmod(f.fileno(), mode); os.fsync(f.fileno())
        os.replace(tmp, name, src_dir_fd=dfd, dst_dir_fd=dfd); replaced = True
        os.fsync(dfd)
    finally:
        if not replaced:
            try: os.unlink(tmp, dir_fd=dfd)
            except FileNotFoundError: pass
    return b""
# The legacy container runs as root and leaves data/rtsp_source.json root:root 0600, which the deploy user cannot open. For that one path only, a
# throwaway container of the legacy image (no network, capabilities or logs) runs _file_op; contents use stdin/stdout, never argv or env.
RTSP_REL, ROOT_UID, ROOT_IO_TIMEOUT_S, _stuck_helpers = "data/rtsp_source.json", 0, 60, []
_ROOT_IO_MAIN = """
d = os.open("/d", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW); s = os.fstat(d)
if f"{s.st_dev}:{s.st_ino}" != sys.argv[1]: sys.exit("mounted directory is not the one that was checked")
out = _file_op(d, sys.argv[2], sys.argv[3], int(sys.argv[4], 8), sys.stdin.buffer.read() if sys.argv[2] == "write" else b"", 65536)
sys.stdout.buffer.write(out)
"""
class _DockerTimeout(PermissionError): pass
class _DockerMissing(PermissionError): pass
def _docker_io(args: list[str], what: str, image: str, timeout: int, data: bytes = b"") -> bytes:
    env = {k: os.environ[k] for k in ("PATH", "HOME", "DOCKER_HOST", "DOCKER_CONFIG", "DOCKER_CONTEXT", "DOCKER_TLS_VERIFY", "DOCKER_CERT_PATH", "XDG_RUNTIME_DIR") if k in os.environ}
    try: res = subprocess.run(["docker", *args], input=data, capture_output=True, timeout=timeout, env=env)
    except FileNotFoundError as e: raise _DockerMissing(f"Cannot {what}: docker command not found. Install or restore the Docker CLI on PATH, then retry.\nHelper image: {image}") from e
    except subprocess.TimeoutExpired as e: raise _DockerTimeout(f"Cannot {what}: docker {args[0]} timed out after {timeout}s. Check that the Docker daemon responds.\nHelper image: {image}") from e
    if res.returncode == 0: return res.stdout
    raise PermissionError(f"Cannot {what} (docker rc={res.returncode}): {res.stderr.decode('utf-8', 'replace').strip()[-300:]}\nHelper image: {image}\nIf it is missing and this device is offline, connect it and run: docker pull {image} (docker save/load drops the digest), then retry.")
def _require_no_stuck_helper(action: str) -> None:
    if _stuck_helpers: raise PermissionError(f"Refusing to {action}: helper container {_stuck_helpers[0]} may still be running and could still change {RTSP_REL}. First confirm it is gone (docker rm -f {_stuck_helpers[0]}, then docker ps -a), then run the rollback again.")
def _root_io(op: str, root: str, rel: str, board: str, data: bytes = b"", mode: int = 0o600) -> bytes:
    path, image, name = os.path.join(os.path.abspath(root), rel), LEGACY_IMAGES["jetson" if board == "jetson" else "rk"], f"fs-root-io-{uuid.uuid4().hex}"
    if rel != RTSP_REL: raise PermissionError(f"Permission denied on {path}")
    _require_no_stuck_helper(f"{op} {path}")
    d, leaf = os.path.split(path)
    with _open_chain(root, "data") as fds:  # kept open so the checked inode cannot be reused while the container runs
        dst = os.fstat(fds[-1])
        try: fst = os.stat(leaf, dir_fd=fds[-1], follow_symlinks=False)
        except FileNotFoundError: fst = None
        if (fst is None and (op != "write" or dst.st_uid != ROOT_UID)) or (fst is not None and fst.st_uid != ROOT_UID): raise PermissionError(f"Permission denied on {path} (not left by the legacy root container)")
        if "," in d or (fst is not None and not stat.S_ISREG(fst.st_mode)): raise ValueError(f"Refusing unsafe path {path}")
        what = f"{op} root-owned {path}"
        try: _docker_io(["image", "inspect", image], what, image, 30)
        except (_DockerTimeout, _DockerMissing): raise  # pulling cannot help
        except PermissionError: _docker_io(["pull", image], what, image, 900)
        try:
            return _docker_io(["run", "--rm", "-i", "--name", name, "--pull=missing", "--runtime", "runc", "--network", "none", "--log-driver", "none", "--user", "0:0", "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--read-only",
                               "--mount", f"type=bind,src={d},dst=/d" + (",readonly" if op == "read" else ""), "--entrypoint", "python3", image, "-c", "import os, stat, sys\n" + inspect.getsource(_file_op) + _ROOT_IO_MAIN,
                               f"{dst.st_dev}:{dst.st_ino}", op, leaf, oct(mode)], what, image, ROOT_IO_TIMEOUT_S, data)
        except _DockerTimeout as e:  # only the docker client was killed: stop the container before anyone touches the file again
            _stuck_helpers.append(name)
            with contextlib.suppress(PermissionError): _docker_io(["rm", "-f", name], what, image, 30)
            with contextlib.suppress(PermissionError):
                if not _docker_io(["ps", "-aq", "--filter", f"name=^/{name}$"], what, image, 30).strip(): _stuck_helpers.remove(name)
            raise PermissionError(f"{e}\nHelper container {name} " + ("may still be running" if _stuck_helpers else "was removed")) from e
def _read_deployed(root: str, rel: str, board: str) -> tuple[bytes, int] | None:
    """Content and mode of a deployed file, or None when it does not exist."""
    *subs, name = rel.split("/")
    if rel == RTSP_REL: _require_no_stuck_helper(f"read {rel}")
    try:
        with _open_chain(root, *subs) as fds:
            mode = stat.S_IMODE(os.stat(name, dir_fd=fds[-1], follow_symlinks=False).st_mode)
            try: return _file_op(fds[-1], "read", name, 0, b""), mode
            except PermissionError: return _root_io("read", root, rel, board), mode
    except FileNotFoundError: return None
def _put_deployed(root: str, rel: str, data: bytes | None, mode: int, board: str) -> None:
    """Replace a deployed file, or remove it when data is None."""
    op, (*subs, name) = "rm" if data is None else "write", rel.split("/")
    if rel == RTSP_REL: _require_no_stuck_helper(f"{op} {rel}")
    try:
        with _open_chain(root, *subs, create=op == "write") as fds: _file_op(fds[-1], op, name, mode, data or b"")
    except FileNotFoundError:
        if op == "write": raise
    except PermissionError: _root_io(op, root, rel, board, data or b"", mode)
def _open_reg_fd(p: str, *, dir_fd: int | None = None, require_private: bool = False, check_owner: bool = False) -> tuple[int, os.stat_result]:
    fd = os.open(p, os.O_RDONLY | O_NOFOLLOW | O_NONBLOCK, dir_fd=dir_fd)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode): raise ValueError(f"Not a regular file: {p}")
        if check_owner and st.st_uid != os.geteuid(): raise PermissionError(f"Owner mismatch: {p}")
        if require_private and stat.S_IMODE(st.st_mode) != 0o600: raise PermissionError(f"Expected 0600 on {p}, got {oct(stat.S_IMODE(st.st_mode))}")
        return fd, st
    except BaseException: os.close(fd); raise
def read_regular_fd(p: str, *, dir_fd: int | None = None, require_private: bool = False, check_owner: bool = False) -> tuple[bytes, os.stat_result]:
    fd, st = _open_reg_fd(p, dir_fd=dir_fd, require_private=require_private, check_owner=check_owner)
    with os.fdopen(fd, "rb") as f: return f.read(), st
def sha256_regular_fd(p: str, *, dir_fd: int | None = None, require_private: bool = False, check_owner: bool = False) -> tuple[str, int]:
    fd, _ = _open_reg_fd(p, dir_fd=dir_fd, require_private=require_private, check_owner=check_owner)
    h, total = hashlib.sha256(), 0
    with os.fdopen(fd, "rb") as f:
        while (ch := f.read(1 << 20)): h.update(ch); total += len(ch)
    return h.hexdigest(), total
def _try_read_regular(p: str) -> tuple[bytes, os.stat_result] | None:
    try: return read_regular_fd(p)
    except FileNotFoundError: return None
def _probe_dir_no_symlink(p: str) -> bool:
    st = probe_lstat(p)
    if st is None: return False
    if not stat.S_ISDIR(st.st_mode): raise ValueError(f"Expected real directory at {p}")
    return True
def _clean_workdir(p: str) -> str:
    """Strip trailing "/" and "/." (they make lstat and O_NOFOLLOW follow a symlink), then refuse "..", an empty path and a symlinked directory."""
    if not p or ".." in p.split("/"): raise ValueError(f"Work directory must not be empty or contain '..': {p!r}")
    while len(p) > 1 and p.endswith(("/", "/.")): p = p[:-1] if p.endswith("/") else p[:-2] or "/"
    _probe_dir_no_symlink(p); return p
def _ensure_private_one(p: str) -> None:
    try: os.mkdir(p, 0o700)
    except FileExistsError: pass
    st = os.lstat(p)
    if not stat.S_ISDIR(st.st_mode): raise ValueError(f"Expected real directory at {p}")
    if st.st_uid != os.geteuid() or (stat.S_IMODE(st.st_mode) & 0o700) != 0o700: raise PermissionError(f"Inaccessible dir {p}")
    fd = _open_dir_nofollow(p, check_owner=True)
    try:
        if stat.S_IMODE(os.fstat(fd).st_mode) != 0o700: os.fchmod(fd, 0o700)
    finally: os.close(fd)
def ensure_private_tree(backup_dir: str) -> None:
    bdir = os.path.abspath(backup_dir); root = os.path.dirname(bdir); grand = os.path.dirname(root)
    if grand and grand != root and probe_lstat(grand) is None: os.makedirs(grand, exist_ok=True)
    _ensure_private_one(root); _ensure_private_one(bdir)
def fsync_dir(directory: str) -> None:
    fd = _open_dir_nofollow(directory)
    try: os.fsync(fd)
    finally: os.close(fd)
def fsync_file(path: str) -> None:
    fd = os.open(path, os.O_RDONLY | O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)
def _stream_atomic(chunks, dst: str, mode: int, expected_sha256: str | None = None, what: str = "") -> tuple[str, int]:
    """Write chunks to a private temp file, fsync, check the digest, then rename into place."""
    parent = os.path.dirname(os.path.abspath(dst))
    if probe_lstat(parent) is None: os.makedirs(parent, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=parent)
    try:
        h, total = hashlib.sha256(), 0
        with os.fdopen(fd, "wb") as out:
            for ch in chunks: h.update(ch); out.write(ch); total += len(ch)
            out.flush(); os.fsync(out.fileno()); os.fchmod(out.fileno(), mode)
        if expected_sha256 and h.hexdigest() != expected_sha256.lower(): raise ValueError(f"SHA256 mismatch {what}: expected {expected_sha256}, got {h.hexdigest()}")
        os.replace(tmp, dst); return h.hexdigest(), total
    finally: _unlink_quiet(tmp)
def write_atomic(p: str, data: bytes, mode: int = 0o600) -> None: _stream_atomic((data,), p, mode)
def _copy_file_atomic(src: str, dst: str, mode: int = 0o600, *, expected_sha256: str | None = None) -> tuple[str, int]:
    sfd, _ = _open_reg_fd(src)
    try: return _stream_atomic(iter(lambda: os.read(sfd, 1 << 20), b""), dst, mode, expected_sha256, f"copying {src}")
    finally: os.close(sfd)
@contextlib.contextmanager
def _flock(lock_path: str):
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR | O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "r+"): os.fchmod(fd, 0o600); fcntl.flock(fd, fcntl.LOCK_EX); yield fd  # closing releases the lock
def format_dotenv_value(value: str) -> str:
    if any(c in value for c in ("\n", "\r", "\x00")): raise ValueError("Invalid control char in dotenv value")
    return f"'{value}'" if "'" not in value else '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("$", "$$") + '"'
# Compose dotenv accepts KEY=val and KEY: val (optional export prefix, surrounding blanks) and ignores a UTF-8 BOM at file start
_ENV_LINE_RE = re.compile(r"^\s*(?:export\s+)?([^\s=:#]+)\s*[=:](.*)$", re.S)
def _parse_dotenv_map(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for ln in text.removeprefix("\ufeff").splitlines():
        if (m := _ENV_LINE_RE.match(ln)) is None: continue
        k, v = m.group(1), m.group(2).strip()
        if len(v) >= 2 and v[0] == "'" and v[-1] == "'": v = v[1:-1]
        elif len(v) >= 2 and v[0] == '"' and v[-1] == '"': v = v[1:-1].replace("$$", "$").replace('\\"', '"').replace("\\\\", "\\")
        else: v = v.replace("$$", "$")
        out[k] = v
    return out
def update_dotenv_keys(env_path: str, updates: dict[str, str | None], *, unlink_if_empty: bool = False) -> None:
    got = _try_read_regular(env_path)
    if got is None and all(v is None for v in updates.values()): return
    mode = stat.S_IMODE(got[1].st_mode) if got is not None else 0o600
    lines = got[0].decode("utf-8").removeprefix("\ufeff").splitlines(keepends=True) if got is not None else []
    out, seen = [], set()
    for ln in lines:
        m = _ENV_LINE_RE.match(ln); matched = m.group(1) if m else None
        if matched not in updates: out.append(ln)
        elif updates[matched] is not None and matched not in seen: out.append(f"{matched}={format_dotenv_value(updates[matched])}\n"); seen.add(matched)
    for k, val in updates.items():
        if val is not None and k not in seen:
            if out and not out[-1].endswith("\n"): out[-1] += "\n"
            out.append(f"{k}={format_dotenv_value(val)}\n")
    if unlink_if_empty and not any(ln.strip() and not ln.strip().startswith("#") for ln in out): _unlink_quiet(env_path); return
    write_atomic(env_path, "".join(out).encode("utf-8"), mode=mode)

def _resolve_target(target: str | None, board: str | None) -> tuple[str, str, str]:
    if target is None and board in ("rk3576", "rk3588", "jetson"): target = f"{board}_fire_smoke"
    if target not in TARGETS: raise ValueError(f"Unsupported target: {target!r}")
    exp_board, proj = TARGETS[target]
    if board is not None and board != exp_board: raise ValueError(f"Board conflict: target {target!r} requires {exp_board!r}, got {board!r}")
    return target, exp_board, proj
def _legacy_rk_config(board: str) -> bytes:
    return f"device_id: rk-fire-smoke\nstream_id: cam-01\nbackend: rknn\nmodel_path: /app/models/{LEGACY_RK_MODELS[board]['filename']}\ninput_size: 640\nconf_threshold: 0.35\nnms_threshold: 0.45\npublish_hz: 1.0\ndebouncer:\n  window_size: 8\n  min_hits: 5\n  cooldown_s: 5.0\nmqtt:\n  host: 127.0.0.1\n  port: 1883\n  topic_prefix: vision/fire-smoke\n".encode("utf-8")
def _check_rk_board_consistency(board: str, cfg_text: str, workdir: str | None = None) -> None:
    if board not in LEGACY_RK_MODELS: return
    dev_m, mp_m = re.search(r"^\s*device_id\s*:\s*([^\n#]+)", cfg_text, re.M), re.search(r"^\s*model_path\s*:\s*([^\n#]+)", cfg_text, re.M)
    dev_v, mp_v = (dev_m.group(1).strip().strip("'\"") if dev_m else "").lower(), (mp_m.group(1).strip().strip("'\"") if mp_m else "").lower()
    other = "rk3588" if board == "rk3576" else "rk3576"
    if other in dev_v: raise ValueError(f"Board conflict: {board} target vs device_id={dev_v!r}")
    if (board == "rk3576" and "rk3588" in mp_v) or (board == "rk3588" and "rk3576" in mp_v and mp_v != "/app/models/fire_smoke_yolo11n.rk3576.rknn"):
        raise ValueError(f"Board conflict: {board} target vs model_path={mp_v!r}")
    if workdir is not None and probe_lstat(os.path.join(workdir, "models", LEGACY_RK_MODELS[other]["filename"])) is not None and probe_lstat(os.path.join(workdir, "models", LEGACY_RK_MODELS[board]["filename"])) is None:
        raise ValueError(f"Board conflict: {board} target found only {other} legacy model in workdir")
def _validate_archive_dir(adir: str, *, require_legacy: bool, expected_board: str | None = None) -> tuple[dict, dict[str, bytes]]:
    dfd = _open_dir_nofollow(adir, check_owner=True, require_mode=0o700)
    try:
        m = json.loads(read_regular_fd("manifest.json", dir_fd=dfd, require_private=True, check_owner=True)[0].decode("utf-8"))
        if not isinstance(m, dict) or m.get("schema") != "fire_smoke.archive/2" or (require_legacy and m.get("is_legacy") is not True): raise ValueError(f"Invalid archive manifest in {adir}")
        if m.get("board") not in ("rk3576", "rk3588", "jetson") or (expected_board is not None and m["board"] != expected_board): raise ValueError(f"Board conflict in {adir}")
        files, models = m.get("files"), m.get("models") or {}
        if not isinstance(files, dict) or not all(r in files for r in REQUIRED_ARCHIVE_FILES) or not set(files).issubset(ALLOWED_ARCHIVE_NAMES): raise ValueError(f"Invalid files in {adir}")
        if not isinstance(models, dict) or not set(models).issubset(ALLOWED_MODEL_NAMES): raise ValueError(f"Invalid models in {adir}")
        if require_legacy:
            if m["board"] in LEGACY_RK_MODELS and LEGACY_RK_MODELS[m["board"]]["filename"] not in models: raise ValueError(f"Missing offline RK legacy model in {adir}")
            if m["board"] == "jetson" and not ({TRT_ENGINE_NAME, TRT_ONNX_NAME} & set(models)): raise ValueError(f"Missing offline Jetson legacy model in {adir}")
        if set(os.listdir(dfd)) != (set(files) | {"manifest.json"} | ({"models"} if models else set())): raise ValueError(f"Unexpected archive entries in {adir}")
        payloads: dict[str, bytes] = {}
        for name, spec in files.items():
            raw, _ = read_regular_fd(name, dir_fd=dfd, require_private=True, check_owner=True)
            if not isinstance(spec, dict) or len(raw) != spec.get("size") or hashlib.sha256(raw).hexdigest() != spec.get("sha256"): raise ValueError(f"Digest/size mismatch for {name}")
            if name in REQUIRED_ARCHIVE_FILES and not raw.decode("utf-8").strip(): raise ValueError(f"Empty {name}")
            if name == "rtsp_source.json" and not isinstance(json.loads(raw.decode("utf-8")), dict): raise ValueError(f"Invalid JSON in {name}")
            payloads[name] = raw
        if models:
            mfd = _open_dir_nofollow("models", check_owner=True, require_mode=0o700, dir_fd=dfd)
            try:
                if set(os.listdir(mfd)) != set(models): raise ValueError(f"Unexpected model entries in {adir}")
                for mn, spec in models.items():
                    sha, sz = sha256_regular_fd(mn, dir_fd=mfd, require_private=True, check_owner=True)
                    if sz != spec.get("size") or sha != spec.get("sha256"): raise ValueError(f"Model digest mismatch for {mn}")
            finally: os.close(mfd)
        return m, payloads
    finally: os.close(dfd)
def _resolve_pre_upload_dir(backup_dir: str) -> str | None:
    link = os.path.join(backup_dir, "pre-upload"); st = probe_lstat(link)
    if st is None: return None
    if not stat.S_ISLNK(st.st_mode): raise ValueError(f"pre-upload must be controlled symlink: {link}")
    rel = os.readlink(link)
    if not re.fullmatch(r"pre-[0-9a-f]{16}", rel): raise ValueError(f"Invalid pre-upload target: {rel!r}")
    return os.path.join(backup_dir, rel)
def _stage_and_commit_gen(backup_dir: str, kind: str, cap: dict[str, bytes], model_sources: dict[str, tuple[str, str | None]], meta: dict, *, write_file_fn=write_atomic, rename_fn=os.rename, replace_fn=os.replace) -> str:
    stage = os.path.join(backup_dir, f".stage-{kind}-{uuid.uuid4().hex[:12]}"); os.mkdir(stage, 0o700)
    try:
        os.chmod(stage, 0o700); fspecs, mspecs = {}, {}
        for n in sorted(cap):
            raw = cap[n]; write_file_fn(os.path.join(stage, n), raw, 0o600)
            fspecs[n] = {"sha256": hashlib.sha256(raw).hexdigest(), "size": len(raw)}
        if model_sources:
            mdir = os.path.join(stage, "models"); os.mkdir(mdir, 0o700); os.chmod(mdir, 0o700)
            for mn, (src_p, exp_sha) in sorted(model_sources.items()):
                sha, sz = _copy_file_atomic(src_p, os.path.join(mdir, mn), 0o600, expected_sha256=exp_sha)
                mspecs[mn] = {"sha256": sha, "size": sz}
            fsync_dir(mdir)
        manifest = {**meta, "schema": "fire_smoke.archive/2", "files": fspecs, "models": mspecs}
        write_file_fn(os.path.join(stage, "manifest.json"), (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8"), 0o600)
        fsync_dir(stage); _validate_archive_dir(stage, require_legacy=(kind == "legacy"), expected_board=meta["board"])
        if kind == "legacy":
            leg = os.path.join(backup_dir, "legacy")
            if probe_lstat(leg) is not None:
                _validate_archive_dir(leg, require_legacy=True, expected_board=meta["board"]); shutil.rmtree(stage, ignore_errors=True); return leg
            rename_fn(stage, leg); fsync_dir(backup_dir); return leg
        gen_name = f"pre-{uuid.uuid4().hex[:16]}"; gen_dir = os.path.join(backup_dir, gen_name)
        rename_fn(stage, gen_dir); fsync_dir(backup_dir)
        tmp_link, pre_link, rep_started = os.path.join(backup_dir, f".pre-link-{uuid.uuid4().hex[:8]}"), os.path.join(backup_dir, "pre-upload"), False
        try:
            os.symlink(gen_name, tmp_link); rep_started = True; replace_fn(tmp_link, pre_link); fsync_dir(backup_dir)
        except BaseException:
            _unlink_quiet(tmp_link); keep = rep_started
            if keep:
                try: st_p = probe_lstat(pre_link); keep = (st_p is not None and stat.S_ISLNK(st_p.st_mode) and os.readlink(pre_link) == gen_name)
                except OSError: keep = True
            if not keep: shutil.rmtree(gen_dir, ignore_errors=True)
            raise
        finally: _unlink_quiet(tmp_link)
        for e in os.listdir(backup_dir):
            if re.fullmatch(r"pre-[0-9a-f]{16}", e) and e != gen_name: shutil.rmtree(os.path.join(backup_dir, e), ignore_errors=True)
        return gen_dir
    except BaseException: shutil.rmtree(stage, ignore_errors=True); raise
def _write_bundle_meta(backup_dir: str, target: str, board: str, proj: str, rtsp_url: str) -> None:
    inp = {"target": target, "board": board, "project_name": proj, "baseline_commit": "d663a157", "rtsp_url": rtsp_url, "legacy_image": LEGACY_IMAGES["jetson" if board == "jetson" else "rk"]}
    inp["legacy_model" if board in LEGACY_RK_MODELS else "legacy_onnx"] = LEGACY_RK_MODELS[board] if board in LEGACY_RK_MODELS else LEGACY_JETSON_ONNX
    write_atomic(os.path.join(backup_dir, "deploy_inputs.json"), (json.dumps(inp, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8"), mode=0o600)
    write_atomic(os.path.join(backup_dir, "rollback_to_legacy.py"), read_regular_fd(os.path.abspath(__file__))[0], mode=0o700)
    fsync_dir(backup_dir)

def _verify_engine_loadable(path: str, trtexec: str = "/usr/src/tensorrt/bin/trtexec") -> None:
    subprocess.run([trtexec, f"--loadEngine={path}", "--iterations=1", "--warmUp=0"], check=True, stdout=subprocess.DEVNULL, timeout=600)

def _open_below(held: contextlib.ExitStack, work_fd: int, *subs: str) -> str | None:
    """Open a directory step by step from work_fd, refusing symlinks. The returned path goes through the handle, which stays open until held closes."""
    fd = work_fd
    for sub in subs:
        try: fd = _open_dir_nofollow(sub, dir_fd=fd)
        except FileNotFoundError: return None
        except OSError as e:
            if e.errno in (errno.ELOOP, errno.ENOTDIR): raise ValueError(f"Expected real directory at {'/'.join(subs)} in the work directory") from e
            raise
        held.callback(os.close, fd)
    return f"/proc/{os.getpid()}/fd/{fd}"  # not /proc/self: trtexec opens it from a child process
def _prepare_models_dir(workdir: str, work_fd: int) -> None:
    """Docker creates a missing ./models mount source as root, and the upload user cannot write there. Replace it with our own directory, but only while it is root's and empty. Create it when it is missing, before a restarting container does. Whatever directory is there in the end must be writable."""
    path = os.path.join(workdir, "models")
    def _require_writable(fd: int, *, own: bool = False) -> None:
        uid = os.fstat(fd).st_uid
        if (own and uid != os.geteuid()) or not os.access(".", os.W_OK | os.X_OK, dir_fd=fd): raise PermissionError(f"Cannot write to {path} (owner uid {uid}). Stop the fire-smoke containers, give the deploy user write access to this directory, then retry.")
    if not os.path.samestat(os.lstat(workdir), os.fstat(work_fd)): raise ValueError(f"Work directory changed during the backup: {workdir}")
    try: fd = _open_dir_nofollow("models", dir_fd=work_fd)
    except FileNotFoundError: fd = None
    if fd is not None:
        try:
            st = os.fstat(fd)
            if st.st_uid != ROOT_UID or os.geteuid() == ROOT_UID or os.listdir(fd): return _require_writable(fd)
            if not os.path.samestat(os.stat("models", dir_fd=work_fd, follow_symlinks=False), st): raise ValueError(f"Directory changed while it was checked: {path}")
            os.rmdir("models", dir_fd=work_fd)
        finally: os.close(fd)
    with contextlib.suppress(FileExistsError): os.mkdir("models", 0o755, dir_fd=work_fd)  # a restarting container can recreate it first, so check what is there now
    fd = _open_dir_nofollow("models", dir_fd=work_fd)
    try: _require_writable(fd, own=True)
    finally: os.close(fd)
def cmd_preserve(target: str, board: str | None, workdir: str, backup_dir: str, *, verify_engine_fn=None, write_file_fn=write_atomic, rename_fn=os.rename, replace_fn=os.replace) -> dict:
    workdir = _clean_workdir(workdir); target, board, proj = _resolve_target(target, board); ensure_private_tree(backup_dir)
    with _flock(os.path.join(backup_dir, ".lock")), contextlib.ExitStack() as held:
        leg, pre_dir = os.path.join(backup_dir, "legacy"), _resolve_pre_upload_dir(backup_dir)
        if probe_lstat(leg) is not None: _validate_archive_dir(leg, require_legacy=True, expected_board=board)
        if pre_dir is not None: _validate_archive_dir(pre_dir, require_legacy=False, expected_board=board)
        rtsp_in = os.environ.get("INPUT_RTSP_URL", "")
        if not _probe_dir_no_symlink(workdir):
            _write_bundle_meta(backup_dir, target, board, proj, rtsp_in); return {"preserved": False, "reason": "workdir_absent", "board": board, "bundle_ready": True}
        work_fd = held.enter_context(_open_chain(workdir))[-1]
        for sub in ("config", "data", "models"): _probe_dir_no_symlink(os.path.join(workdir, sub))
        cap, txt = {}, {}
        for rel, n, _ in ARCHIVE_FILES:
            got = _read_deployed(workdir, rel, board)
            if got is not None:
                raw = got[0]
                if b"\x00" in raw: raise ValueError(f"NUL byte in {rel}")
                t = raw.decode("utf-8")
                if (rel == "data/rtsp_source.json" and not isinstance(json.loads(t), dict)) or (n in REQUIRED_ARCHIVE_FILES and not t.strip()): raise ValueError(f"Invalid {rel}")
                cap[n], txt[n] = raw, t
        present_req = [r for r in REQUIRED_ARCHIVE_FILES if r in cap]
        if not present_req:
            _prepare_models_dir(workdir, work_fd)  # before the metadata is written
            _write_bundle_meta(backup_dir, target, board, proj, rtsp_in); return {"preserved": False, "reason": "fresh_install", "board": board, "bundle_ready": True}
        if len(present_req) != len(REQUIRED_ARCHIVE_FILES):
            raise ValueError(f"Incomplete stack in {workdir}: missing {sorted(set(REQUIRED_ARCHIVE_FILES) - set(cap))}")
        is_leg = ("fire-smoke-web:" not in txt["docker-compose.yml"]) and ("fire_smoke_app.launcher" not in txt["docker-compose.yml"])
        if is_leg: _check_rk_board_consistency(board, txt["config.yaml"], workdir)
        model_sources: dict[str, tuple[str, str | None]] = {}
        if is_leg:
            cands = [(LEGACY_RK_MODELS[board]["filename"], LEGACY_RK_MODELS[board]["sha256"])] if board in LEGACY_RK_MODELS else [(TRT_ENGINE_NAME, None), (TRT_ONNX_NAME, LEGACY_JETSON_ONNX["sha256"])]
            for mn, exp in cands:
                # Releases up to 2027-01 downloaded the model to <remote_path>/models, beside the deployment directory. Accept only a pinned digest from there.
                mp = None
                for subs in (("models",), ("..", "models")) if exp is not None else (("models",),):
                    if (d := _open_below(held, work_fd, *subs)) is not None and probe_lstat(os.path.join(d, mn)) is not None: mp = os.path.join(d, mn); break
                if mp is not None:
                    sha, sz = sha256_regular_fd(mp)
                    if sz <= 0 or (exp is not None and sha != exp): continue
                    if exp is None:  # digest is pinned BEFORE the load check, so any later source change fails the bound copy
                        try:
                            if (verify_engine_fn or _verify_engine_loadable)(mp) is False: raise ValueError("load check returned False")
                        except Exception as exc: print(f"WARNING: not archiving unverified engine {os.path.join(workdir, 'models', mn)}: {exc}", file=sys.stderr); continue
                    model_sources[mn] = (mp, sha)
            if not model_sources:
                raise ValueError(f"Legacy {board} stack missing valid offline legacy model in {os.path.join(workdir, 'models')}")
        env_map = _parse_dotenv_map(txt[".env"]) if ".env" in txt else {}
        meta = {"is_legacy": is_leg, "target": target, "board": board, "project_name": proj, "presence": {".env": ".env" in cap, "rtsp_source.json": "rtsp_source.json" in cap}, "env_managed": {"RTSP_URL": env_map.get("RTSP_URL")}}
        _prepare_models_dir(workdir, work_fd)  # before any backup is published, so that a failure keeps the previous one
        if is_leg and probe_lstat(leg) is None:
            _stage_and_commit_gen(backup_dir, "legacy", cap, model_sources, meta, write_file_fn=write_file_fn, rename_fn=rename_fn, replace_fn=replace_fn)
        _stage_and_commit_gen(backup_dir, "pre-upload", cap, model_sources if is_leg else {}, meta, write_file_fn=write_file_fn, rename_fn=rename_fn, replace_fn=replace_fn)
        _write_bundle_meta(backup_dir, target, board, proj, rtsp_in)
        return {"preserved": True, "is_legacy": is_leg, "board": board, "files": sorted(cap), "models": sorted(model_sources), "bundle_ready": True}
def _probe_l4t(tegra_release: str = "/etc/nv_tegra_release") -> str:
    got_t = _try_read_regular(tegra_release)
    return f"R{m.group(1)}.{m.group(2)}" if (got_t is not None and (m := re.search(r"R(\d+)\s*\(release\),\s*REVISION:\s*([0-9.]+)", got_t[0].decode("utf-8", "replace")))) else "unknown"
def _probe_versions(trtexec: str, *, cuda_version_json: str = "/usr/local/cuda/version.json", device_compat_path: str = "/proc/device-tree/compatible", nvidia_smi: str = "nvidia-smi") -> tuple[str, str, str]:
    dev_id, trt_v, cuda_v = "unknown", "unknown", "unknown"
    if (got_dt := _try_read_regular(device_compat_path)) is not None and (toks := [x.decode("utf-8", "replace").strip() for x in got_dt[0].split(b"\x00") if x.strip()]):
        dev_id = f"{platform.machine() or 'aarch64'}:{';'.join(toks[:3])}"
    if dev_id == "unknown":
        try:
            if (smi := subprocess.check_output([nvidia_smi, "--query-gpu=name,compute_cap", "--format=csv,noheader"], stderr=subprocess.DEVNULL, text=True, timeout=10).strip()):
                dev_id = f"{platform.machine() or 'aarch64'}:{smi.splitlines()[0].strip()}"
        except Exception: pass
    try:
        # TensorRT 10.3 has no --version option: it prints "[TensorRT v100300]" plus the help text and exits 1, so the exit code is not checked
        res = subprocess.run([trtexec, "--version"], capture_output=True, text=True, errors="replace", timeout=15, check=False)
        # every whole "TensorRT v..." token must be one and the same valid version; only the help words "version(s)" are skipped
        found = {t for t in re.findall(r"\bTensorRT\s+([vV][^\s\]),;]*)", res.stdout + "\n" + res.stderr) if t.lower() not in ("version", "versions")}
        if res.returncode >= 0 and len(found) == 1 and (m := re.fullmatch(r"v([0-9]{5,6}|[0-9]{1,2}(?:\.[0-9]+){1,3})", found.pop())): trt_v = m.group(1)
    except Exception: pass
    if (got_c := _try_read_regular(cuda_version_json)) is not None:
        try:
            obj = json.loads(got_c[0].decode("utf-8"))
            if isinstance(obj, dict):
                c1, c2 = obj.get("cuda"), obj.get("cuda_cudart")
                v = (c1.get("version") if isinstance(c1, dict) else None) or (c2.get("version") if isinstance(c2, dict) else None) or obj.get("version")
                if isinstance(v, str) and re.fullmatch(r"[0-9]+\.[0-9]+(?:\.[0-9]+)*", v.strip()): cuda_v = v.strip()
        except Exception: pass
    return dev_id, trt_v, cuda_v
def compute_cache_key(onnx_sha256: str, device_arch: str, tensorrt_version: str, cuda_version: str, build_flags: list[str] | None = None) -> tuple[str, dict]:
    spec = {"onnx_sha256": onnx_sha256, "device_arch": device_arch, "tensorrt_version": tensorrt_version, "cuda_version": cuda_version, "build_flags": list(TRT_BUILD_FLAGS if build_flags is None else build_flags)}
    return hashlib.sha256(json.dumps(spec, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest(), spec
def _parse_build_rel(rel: str) -> str | None:
    if os.path.isabs(rel) or not rel.startswith("builds/"): return None
    gen = rel[len("builds/"):]
    return gen if (gen not in (".", "..") and re.fullmatch(r"[A-Za-z0-9._-]+", gen)) else None

def _cached_engine_sha(models_dir: str, gen: str, cache_key: str, key_spec: dict) -> str | None:
    try:
        with _open_chain(models_dir, "builds"): pass  # a symlinked builds/ must abort, not count as a miss
    except FileNotFoundError: return None
    try:
        with _open_chain(models_dir, "builds", gen) as fds:
            meta = json.loads(read_regular_fd("meta.json", dir_fd=fds[-1])[0].decode("utf-8")); esha, _ = sha256_regular_fd(TRT_ENGINE_NAME, dir_fd=fds[-1])
    except ValueError: return None
    except OSError as e:
        if e.errno in (errno.ENOENT, errno.ENOTDIR, errno.ELOOP): return None
        raise
    return esha if isinstance(meta, dict) and meta.get("cache_key") == cache_key and all(meta.get(k) == v for k, v in key_spec.items()) and meta.get("engine_sha256") == esha else None

def cmd_jetson_cache(workdir: str, *, onnx_path: str | None = None, trtexec: str = "/usr/src/tensorrt/bin/trtexec", device_arch: str | None = None, tensorrt_version: str | None = None, cuda_version: str | None = None, cuda_version_json: str = "/usr/local/cuda/version.json", tegra_release: str = "/etc/nv_tegra_release", device_compat_path: str = "/proc/device-tree/compatible", nvidia_smi: str = "nvidia-smi", replace_fn=os.replace, fsync_file_fn=fsync_file, fsync_dir_fn=fsync_dir) -> dict:
    workdir = _clean_workdir(workdir); models_dir = os.path.join(workdir, "models"); onnx = onnx_path or os.path.join(models_dir, TRT_ONNX_NAME)
    if not _probe_dir_no_symlink(models_dir): os.makedirs(models_dir, exist_ok=True)
    with _flock(os.path.join(models_dir, ".trt-cache.lock")):
        onnx_sha, _ = sha256_regular_fd(onnx); l4t_v = _probe_l4t(tegra_release)
        p_a, p_t, p_c = _probe_versions(trtexec, cuda_version_json=cuda_version_json, device_compat_path=device_compat_path, nvidia_smi=nvidia_smi) if None in (device_arch, tensorrt_version, cuda_version) else (device_arch, tensorrt_version, cuda_version)
        eff = (device_arch or p_a, tensorrt_version or p_t, cuda_version or p_c)
        allow_reuse = all(v and v != "unknown" for v in eff)
        cache_key, key_spec = compute_cache_key(onnx_sha, *eff)
        current_link = os.path.join(models_dir, "current"); st_cur = probe_lstat(current_link)
        if st_cur is not None:
            if not stat.S_ISLNK(st_cur.st_mode): raise ValueError(f"Expected symlink at {current_link}")
            t_rel = os.readlink(current_link); gen = _parse_build_rel(t_rel)
            if allow_reuse and gen is not None and (esha := _cached_engine_sha(models_dir, gen, cache_key, key_spec)) is not None:
                return {"action": "reused", "cache_key": cache_key, "current": t_rel, "engine_sha256": esha, "reuse_allowed": True, "tensorrt_version": eff[1], "l4t_release": l4t_v}
        gen_new = f"{cache_key[:16]}-{uuid.uuid4().hex[:8]}"; rel_dir = os.path.join("builds", gen_new)
        with _open_chain(models_dir) as (mfd,), contextlib.suppress(FileExistsError): os.mkdir("builds", 0o755, dir_fd=mfd)
        with _open_chain(models_dir, "builds") as (_, bfd): os.mkdir(gen_new, 0o755, dir_fd=bfd); os.close(_open_dir_nofollow(gen_new, dir_fd=bfd))
        builds_dir, build_dir = os.path.join(models_dir, "builds"), os.path.join(models_dir, rel_dir)
        eng_dst, tmp_link, rep_started = os.path.join(build_dir, TRT_ENGINE_NAME), os.path.join(models_dir, f".current-{uuid.uuid4().hex[:8]}.tmp"), False
        try:
            subprocess.run([trtexec, f"--onnx={onnx}", f"--saveEngine={eng_dst}", *TRT_BUILD_FLAGS], check=True)
            eng_sha, eng_sz = sha256_regular_fd(eng_dst)
            if eng_sz <= 0: raise RuntimeError(f"Empty TRT engine at {eng_dst}")
            subprocess.run([trtexec, f"--loadEngine={eng_dst}", "--iterations=1", "--warmUp=0"], check=True)
            if sha256_regular_fd(onnx)[0] != onnx_sha: raise RuntimeError("ONNX input changed during TRT build")
            fsync_file_fn(eng_dst)
            write_atomic(os.path.join(build_dir, "meta.json"), (json.dumps({**key_spec, "l4t_release": l4t_v, "cache_key": cache_key, "engine_name": TRT_ENGINE_NAME, "engine_sha256": eng_sha}, indent=2, sort_keys=True) + "\n").encode("utf-8"), mode=0o644)
            fsync_dir_fn(build_dir); fsync_dir_fn(builds_dir)
            os.symlink(rel_dir, tmp_link); rep_started = True; replace_fn(tmp_link, current_link)
        except BaseException:
            _unlink_quiet(tmp_link); safe_del = not rep_started
            if not safe_del:
                try: st_n = probe_lstat(current_link); safe_del = (st_n is None) or (stat.S_ISLNK(st_n.st_mode) and os.readlink(current_link) != rel_dir)
                except OSError: safe_del = False
            if safe_del: shutil.rmtree(build_dir, ignore_errors=True)
            raise
        warn = None
        try: fsync_dir_fn(models_dir)
        except OSError as exc: warn = f"post-replace fsync_dir failed (new models/current pointer already visible): {exc}"; print(f"WARNING: {warn}", file=sys.stderr)
        res = {"action": "rebuilt", "cache_key": cache_key, "current": rel_dir, "engine_sha256": eng_sha, "reuse_allowed": allow_reuse, "tensorrt_version": eff[1], "l4t_release": l4t_v}
        if warn is not None: res["post_replace_dir_fsync_warning"] = warn
        return res
def prune_unreferenced_builds(models_dir: str) -> list[str]:
    if probe_lstat(models_dir) is None: return []
    with _flock(os.path.join(models_dir, ".trt-cache.lock")):
        st_cur = probe_lstat(os.path.join(models_dir, "current"))
        if st_cur is None or not stat.S_ISLNK(st_cur.st_mode): return []
        keep = _parse_build_rel(os.readlink(os.path.join(models_dir, "current")))
        if keep is None: return []
        try:
            with _open_chain(models_dir, "builds") as fds: entries = sorted(os.listdir(fds[-1]))
        except FileNotFoundError: return []
        removed = []
        for name in entries:
            if name != keep: shutil.rmtree(os.path.join(models_dir, "builds", name), ignore_errors=True); removed.append(name)
        return removed
def _download_verified(url: str, dest: str, expected_sha256: str) -> str:
    if not re.fullmatch(r"[0-9a-fA-F]{64}", expected_sha256): raise ValueError(f"Expected 64-hex SHA256 for {dest}")
    with urllib.request.urlopen(url, timeout=120) as resp: return _stream_atomic(iter(lambda: resp.read(1 << 20), b""), dest, 0o644, expected_sha256, f"for {dest}")[0]
def cmd_migrate(target: str, board: str | None, workdir: str, backup_dir: str, *, rknnrt_probe: str = RK_VERSIONED_LIB, expected_sha256: str | None = None, verify_model: bool = True) -> dict:
    workdir = _clean_workdir(workdir); target, board, proj = _resolve_target(target, board); ensure_private_tree(backup_dir)
    with _flock(os.path.join(backup_dir, ".lock")):
        leg = os.path.join(backup_dir, "legacy")
        if probe_lstat(leg) is not None: _validate_archive_dir(leg, require_legacy=True, expected_board=board)
        if board in CURRENT_RK_MODELS:
            spec = CURRENT_RK_MODELS[board]; sha = spec["sha256"] if expected_sha256 is None else expected_sha256
            if verify_model:
                if not re.fullmatch(r"[0-9a-fA-F]{64}", sha): raise ValueError(f"Invalid RK model sha256 for {board}")
                actual, _ = sha256_regular_fd(os.path.join(workdir, "models", spec["filename"]))
                if actual != sha.lower(): raise ValueError(f"RK model SHA256 mismatch: expected {sha}, got {actual}")
            update_dotenv_keys(os.path.join(workdir, ".env"), {"FIRE_SMOKE_MODEL_PATH": f"/app/models/{spec['filename']}", "FIRE_SMOKE_MODEL_SHA256": sha, "FIRE_SMOKE_RKNNRT_LIB": rknnrt_probe if probe_lstat(rknnrt_probe) is not None else None})
        _write_bundle_meta(backup_dir, target, board, proj, os.environ.get("INPUT_RTSP_URL", ""))
        return {"target": target, "board": board, "project_name": proj}
def _preflight_rollback_model(board: str, mdir: str, src_dir: str | None, manifest: dict | None) -> tuple[tuple[str, str, str] | None, dict]:
    arch_m = (manifest.get("models") or {}) if manifest else {}
    def _pick(name: str, sha: str, url: str, tag: str) -> tuple[tuple[str, str, str] | None, dict]:
        """Prefer the verified file in place, then the offline archive, then a verified download."""
        dest, info = os.path.join(mdir, name), {"filename": name, "sha256": sha}
        if probe_lstat(dest) is not None and sha256_regular_fd(dest)[0] == sha: return None, {**info, "restored": f"verified_existing{tag}"}
        if src_dir is not None and name in arch_m:
            am = os.path.join(src_dir, "models", name)
            if sha256_regular_fd(am, require_private=True, check_owner=True)[0] != sha: raise ValueError(f"Archived legacy model {name} SHA256 mismatch")
            return (am, dest, sha), {**info, "restored": f"restored_offline{tag or '_archive'}"}
        dl_tmp = os.path.join(mdir, f".rollback-dl-{uuid.uuid4().hex[:8]}"); _download_verified(url, dl_tmp, sha)
        return (dl_tmp, dest, sha), {**info, "restored": f"downloaded_verified{tag}"}
    if board in LEGACY_RK_MODELS: return _pick(LEGACY_RK_MODELS[board]["filename"], LEGACY_RK_MODELS[board]["sha256"], LEGACY_RK_MODELS[board]["url"], "")
    if src_dir is not None and TRT_ENGINE_NAME in arch_m: return _pick(TRT_ENGINE_NAME, str(arch_m[TRT_ENGINE_NAME]["sha256"]), "", "_engine")
    return _pick(TRT_ONNX_NAME, LEGACY_JETSON_ONNX["sha256"], LEGACY_JETSON_ONNX["url"], "_onnx")
def _run_docker_cmd(runner, cmd: list[str], cwd: str) -> str:
    if "up" in cmd: _require_no_stuck_helper("run docker compose up")
    return ("" if (out := runner(cmd)) is None else str(out)) if runner is not None else subprocess.check_output(cmd, cwd=cwd, text=True)

def cmd_rollback(workdir: str, backup_dir: str, *, apply_docker: bool = False, docker_runner=None, verify_fn=None, legacy_trt_py_dir: str = LEGACY_TRT_PY_DIR, quarantine_hook=None) -> dict:
    workdir = _clean_workdir(workdir); ensure_private_tree(backup_dir)
    with _flock(os.path.join(backup_dir, ".lock")), contextlib.ExitStack() as held:
        inp_p = os.path.join(backup_dir, "deploy_inputs.json")
        inp = json.loads(read_regular_fd(inp_p, require_private=True, check_owner=True)[0].decode("utf-8")) if probe_lstat(inp_p) is not None else None
        leg, pre_dir = os.path.join(backup_dir, "legacy"), _resolve_pre_upload_dir(backup_dir)
        src_dir, manifest, archived = None, None, None
        if probe_lstat(leg) is not None: manifest, archived = _validate_archive_dir(leg, require_legacy=True); src_dir = leg
        elif pre_dir is not None:
            pm, pa = _validate_archive_dir(pre_dir, require_legacy=False)
            if pm.get("is_legacy") is True: manifest, archived, src_dir = pm, pa, pre_dir
        if src_dir is not None:
            board, target, proj = str(manifest["board"]), str(manifest["target"]), str(manifest["project_name"])
            if isinstance(inp, dict) and inp.get("board") and inp["board"] != board: raise ValueError(f"Board conflict: archive={board!r} vs inputs={inp['board']!r}")
            _check_rk_board_consistency(board, archived["config.yaml"].decode("utf-8"))
            payloads = dict(archived)
            if board == "rk3588":
                payloads["config.yaml"] = payloads["config.yaml"].decode("utf-8").replace("/app/models/fire_smoke_yolo11n.rk3576.rknn", f"/app/models/{LEGACY_RK_MODELS['rk3588']['filename']}").encode("utf-8")
            presence, branch = manifest.get("presence") or {".env": ".env" in payloads, "rtsp_source.json": "rtsp_source.json" in payloads}, "branch_a_restored_archive"
        else:
            if not isinstance(inp, dict) or inp.get("target") not in TARGETS: raise ValueError(f"Missing or invalid deploy_inputs.json in {backup_dir}")
            target, board, proj = _resolve_target(inp["target"], inp.get("board"))
            is_j = board == "jetson"
            payloads = {"docker-compose.yml": (LEGACY_JETSON_COMPOSE if is_j else LEGACY_RK_COMPOSE).encode("utf-8"), "config.yaml": LEGACY_JETSON_CONFIG.encode("utf-8") if is_j else _legacy_rk_config(board), "mosquitto.conf": LEGACY_MOSQUITTO.encode("utf-8")}
            presence, branch = {".env": False, "rtsp_source.json": False}, "branch_b_rebuilt_d663a157"
        had_wd = _probe_dir_no_symlink(workdir)
        for sub in ("config", "data", "models"): _probe_dir_no_symlink(os.path.join(workdir, sub))
        if board == "jetson":
            try: os.close(_open_dir_nofollow(legacy_trt_py_dir))
            except OSError as e: raise FileNotFoundError(f"Missing legacy host TensorRT Python dir {legacy_trt_py_dir}: {e}") from e
        # every model path below goes through this verified handle, which stays open until the rollback (and any compensation) is over
        mdir = f"/proc/self/fd/{held.enter_context(_open_chain(workdir, 'models', create=True))[-1]}"
        staged_model, model_info = _preflight_rollback_model(board, mdir, src_dir, manifest)
        m_dst = staged_model[1] if staged_model else None
        def _snapshot() -> dict: return {**({m_dst: _try_read_regular(m_dst)} if m_dst else {}), **{rel: _read_deployed(workdir, rel, board) for rel, _, _ in ARCHIVE_FILES}}
        snaps = _snapshot(); had_orig_compose = snaps["docker-compose.yml"] is not None  # early read: unreadable files abort before any stop
        moved_q: list[tuple[str, str]] = []; qdir = os.path.join(mdir, f".vb-quarantine-{uuid.uuid4().hex[:8]}")
        cmds, use_docker, p2_cwd = [], (apply_docker or docker_runner is not None), (workdir if had_wd else backup_dir)
        c_run = ["docker", "compose", "-p", proj, "ps", "--services", "--status", "running", "--status", "restarting"]
        orig_up: set[str] = set(); down_attempted, up_attempted, files_mutated = False, False, False
        def _active() -> set[str]: return set(_run_docker_cmd(docker_runner, c_run, p2_cwd).split())
        def _undo() -> None:
            _require_no_stuck_helper("restore files")
            for orig, qdst in reversed(moved_q):
                if probe_lstat(qdst) is not None and (probe_lstat(orig) is None or os.path.basename(orig) == TRT_ENGINE_NAME): os.replace(qdst, orig)
            if probe_lstat(qdir) is not None:
                try: os.rmdir(qdir)
                except OSError: pass
            for rel, sn in snaps.items():
                if rel != m_dst: _put_deployed(workdir, rel, *(sn or (None, 0)), board)
                elif sn: write_atomic(rel, sn[0], stat.S_IMODE(sn[1].st_mode))
                else: _unlink_quiet(rel)
        def _compensate(err: BaseException) -> None:
            if staged_model and ".rollback-dl-" in staged_model[0]: _unlink_quiet(staged_model[0])
            ce: list[str] = []
            if _stuck_helpers: raise RuntimeError(f"Rollback failed ({err}); nothing was restored or restarted, services may be stopped. Helper container {_stuck_helpers[0]} may still be running: first confirm it is gone (docker rm -f {_stuck_helpers[0]}, then docker ps -a), then run the rollback again") from err
            if up_attempted and use_docker:
                try: _run_docker_cmd(docker_runner, ["docker", "compose", "-p", proj, "down", "--remove-orphans"], workdir)
                except Exception as exc: ce.append(f"stop-partial-legacy: {exc}")
            try:
                if files_mutated: _undo()
            except Exception as exc: ce.append(f"restore-files: {exc}")
            if down_attempted and (orig_up or had_orig_compose):  # orig_up is empty when a previous attempt already left the stack stopped
                try:
                    if had_orig_compose: _run_docker_cmd(docker_runner, ["docker", "compose", "-p", proj, "up", "-d", "--remove-orphans"], workdir)
                    if (lost := orig_up - _active()): raise RuntimeError(f"services still down: {sorted(lost)}")
                except Exception as exc: ce.append(f"restart-original: {exc}")
            if ce: raise RuntimeError(f"Rollback failed ({err}); compensation errors: {'; '.join(ce)}; retry rollback_to_legacy.py idempotently") from err
        try:
            if use_docker:
                cmds.append(c_run); orig_up = _active(); down_attempted = True  # set before down: a failing down may already have stopped services
                c_dn = ["docker", "compose", "-p", proj, "down", "--remove-orphans"]; cmds.append(c_dn); _run_docker_cmd(docker_runner, c_dn, p2_cwd)
                c_ps = ["docker", "compose", "-p", proj, "ps", "-q"]; cmds.append(c_ps)
                if (out := _run_docker_cmd(docker_runner, c_ps, p2_cwd)).strip(): raise RuntimeError(f"Services still running for {proj}: {out.strip()}")
            snaps = _snapshot(); files_mutated = True  # services are stopped: keep whatever they wrote up to now; no file is restored before this point
            if staged_model is not None:
                s_src, s_dst, exp_sha = staged_model
                if ".rollback-dl-" in s_src:
                    if sha256_regular_fd(s_src)[0] != exp_sha.lower(): raise ValueError("Staged download SHA256 mismatch")
                    os.replace(s_src, s_dst)
                else: _copy_file_atomic(s_src, s_dst, mode=0o644, expected_sha256=exp_sha)
            for rel, n, mode in ARCHIVE_FILES:
                dst = os.path.join(workdir, rel)
                if n in REQUIRED_ARCHIVE_FILES: _put_deployed(workdir, rel, payloads[n], mode, board)
                elif n == ".env":
                    if branch == "branch_a_restored_archive":
                        if presence.get(".env") and ".env" in payloads: _put_deployed(workdir, rel, payloads[n], mode, board)
                        else: update_dotenv_keys(dst, {k: None for k in MANAGED_ENV_KEYS}, unlink_if_empty=True)
                    else:
                        ups = {k: None for k in MANAGED_ENV_KEYS}
                        if (rtsp := str((inp or {}).get("rtsp_url") or "")): ups["RTSP_URL"] = rtsp
                        update_dotenv_keys(dst, ups, unlink_if_empty=True)
                elif n == "rtsp_source.json":
                    _put_deployed(workdir, rel, payloads.get(n) if branch == "branch_a_restored_archive" and presence.get(n) else None, 0o600, board)
            if board == "jetson":
                # ONNX path: an unverified leftover engine would stop the legacy container from rebuilding on first boot
                for qn in ("current", "builds", *((TRT_ENGINE_NAME,) if model_info["filename"] == TRT_ONNX_NAME else ())):
                    qp = os.path.join(mdir, qn)
                    if probe_lstat(qp) is not None:
                        if probe_lstat(qdir) is None: os.mkdir(qdir, 0o700)
                        if quarantine_hook is not None: quarantine_hook(qn)
                        qdst = os.path.join(qdir, qn); os.replace(qp, qdst); moved_q.append((qp, qdst))
            if use_docker:
                up_attempted = True
                for c in (["docker", "compose", "-p", proj, "up", "-d", "--remove-orphans"], ["docker", "compose", "-p", proj, "ps", "--services", "--status", "running"]):
                    cmds.append(c); out = _run_docker_cmd(docker_runner, c, workdir)
                    if "--services" in c:
                        running = {ln.strip() for ln in out.splitlines() if ln.strip()}
                        if "fire-smoke-web" in running or not {"fire-smoke-vision", "mosquitto"}.issubset(running): raise RuntimeError(f"Legacy verify failed; running={sorted(running)}")
                if verify_fn is not None: verify_fn(proj, workdir)
        except BaseException as exc:
            _compensate(exc); raise
        notice = "The legacy container now rebuilds its TensorRT engine; allow about 3-4 minutes before detections appear." if model_info["filename"] == TRT_ONNX_NAME else None
        if notice: print(f"NOTICE: {notice}", file=sys.stderr)
        return {"branch": branch, "notice": notice, "target": target, "board": board, "project_name": proj, "legacy_image": LEGACY_IMAGES["jetson" if board == "jetson" else "rk"], "legacy_model": model_info, "quarantined": [os.path.basename(o) for o, _ in moved_q], "restored_files": sorted(payloads), "docker_cmds": cmds}

def main(argv: list[str] | None = None) -> int:
    al = list(sys.argv[1:] if argv is None else argv)
    if len(al) == 1 and al[0] not in ("preserve", "jetson-cache", "migrate", "rollback", "-h", "--help"):
        print(json.dumps(cmd_rollback(al[0], os.path.dirname(os.path.abspath(__file__)), apply_docker=True))); return 0
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("preserve"); p1.add_argument("--target", required=True); p1.add_argument("--board", default=None); p1.add_argument("--workdir", required=True); p1.add_argument("--backup-dir", required=True)
    p2 = sub.add_parser("jetson-cache"); p2.add_argument("--workdir", required=True); p2.add_argument("--onnx", default=None); p2.add_argument("--trtexec", default="/usr/src/tensorrt/bin/trtexec"); p2.add_argument("--device-arch", default=None); p2.add_argument("--trt-version", default=None); p2.add_argument("--cuda-version", default=None)
    p3 = sub.add_parser("migrate"); p3.add_argument("--target", required=True); p3.add_argument("--board", default=None); p3.add_argument("--workdir", required=True); p3.add_argument("--backup-dir", required=True); p3.add_argument("--rknnrt-probe", default=RK_VERSIONED_LIB); p3.add_argument("--expected-sha256", default=None)
    p4 = sub.add_parser("rollback"); p4.add_argument("--workdir", required=True); p4.add_argument("--backup-dir", default=os.path.dirname(os.path.abspath(__file__))); p4.add_argument("--apply-docker", action="store_true")
    ns = ap.parse_args(al)
    if ns.cmd == "preserve": print(json.dumps(cmd_preserve(ns.target, ns.board, ns.workdir, ns.backup_dir)))
    elif ns.cmd == "jetson-cache": print(json.dumps(cmd_jetson_cache(ns.workdir, onnx_path=ns.onnx, trtexec=ns.trtexec, device_arch=ns.device_arch, tensorrt_version=ns.trt_version, cuda_version=ns.cuda_version)))
    elif ns.cmd == "migrate": print(json.dumps(cmd_migrate(ns.target, ns.board, ns.workdir, ns.backup_dir, rknnrt_probe=ns.rknnrt_probe, expected_sha256=ns.expected_sha256)))
    else: print(json.dumps(cmd_rollback(ns.workdir, ns.backup_dir, apply_docker=ns.apply_docker)))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
