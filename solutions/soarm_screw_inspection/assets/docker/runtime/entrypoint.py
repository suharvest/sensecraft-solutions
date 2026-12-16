"""Run the camera, setup page and frozen 18848 inspection process."""

import os
import signal
import subprocess
import sys
import threading
from pathlib import Path

from camera import Camera, listen_brokers
from setup import StationSetup, listen_setup

RUNTIME = Path(__file__).resolve().parent


def stop_child(child):
    if child is None or child.poll() is not None:
        return
    child.terminate()
    try:
        child.wait(timeout=8)
    except subprocess.TimeoutExpired:
        child.kill()
        child.wait()


def main():
    config_dir = Path("/var/lib/soarm/config")
    inspection_dir = Path("/var/lib/soarm/inspection")
    for path in (config_dir, inspection_dir):
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
    (inspection_dir / "station-mode").write_text("binary-pilot\n")

    camera = Camera()
    state = StationSetup(camera, config_dir, inspection_dir)
    servers = listen_brokers(camera, state) + [listen_setup(state, 18850)]
    threading.Thread(target=camera.run, daemon=True).start()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: camera.stop.set())

    child = None
    revision = -1
    try:
        while not camera.stop.is_set():
            with state.lock:
                desired_revision = state.revision
            if revision != desired_revision:
                stop_child(child)
                revision = desired_revision
                child = subprocess.Popen(
                    [sys.executable, str(RUNTIME / "inspection_adapter.py")],
                    cwd="/trial",
                    env={**os.environ, "SOARM_PORT": "18848", "SOARM_PILOT": "/pilot",
                         "SOARM_SUPPORT": "/v5", "SOARM_INSPECTION_STATE": str(inspection_dir)},
                )
            elif child.poll() is not None:
                print(f"Inspection process exited with code {child.returncode}", flush=True)
                return 1
            camera.stop.wait(.2)
    finally:
        stop_child(child)
        for server in servers:
            server.shutdown()
            server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
