#!/usr/bin/env python3
"""Load every deployment step of every preset with the real engine, without deploying.

`sensecraft-engine validate` runs the engine's own loader and start-up checks on a
request. It opens no connection to a device. This script sends one request per
preset for each target and mode, filled with placeholder values, and fails when a
step cannot be loaded.

Usage: python scripts/ci/check_engine_load.py [--engine PATH] [solution_id ...]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SOLUTIONS = REPO_ROOT / "solutions"
# 192.0.2.0/24 is reserved for documentation, so a placeholder never names a real device.
HOST = "192.0.2.1"
# Tried in turn when the engine rejects a placeholder for an input with a format rule.
FALLBACKS = ["a" * 64, "x1" * 8, "x1", "1", ""]
MAX_ATTEMPTS = 12


class EngineError(Exception):
    pass


def run_engine(engine: str, sc_home: str, *args: str) -> dict:
    proc = subprocess.run(
        [engine, *args, "--solutions-dir", str(SOLUTIONS)],
        capture_output=True,
        text=True,
        timeout=120,
        env={**os.environ, "SC_HOME": sc_home},
    )
    try:
        result = json.loads(proc.stdout[proc.stdout.index("{") :])
    except ValueError:
        raise EngineError((proc.stderr or proc.stdout).strip()[-400:] or f"exit {proc.returncode}") from None
    # The result only says "Config file not found"; the reason is in the engine's log.
    result["load_errors"] = dict(re.findall(r"Failed to load device config \S+?/(devices/\S+): (.+)", proc.stderr))
    return result


def placeholder(param: dict) -> str:
    if param.get("default") not in (None, ""):
        return param["default"]
    if param.get("options"):
        first = param["options"][0]
        return first.get("value", "") if isinstance(first, dict) else first
    if param.get("example"):
        return str(param["example"])
    key = param["key"].lower()
    if "url" in key:
        return f"rtsp://{HOST}:554/x" if "rtsp" in key else f"http://{HOST}:8000"
    return HOST if "host" in key else "x1"


def connection(step: dict, variant: dict | None, is_target: bool) -> dict:
    params = step.get("parameters") or []
    if isinstance(params, dict):
        params = params.get(variant["id"], []) if variant else []
    conn = {"host": HOST, "username": "u", "password": "x1"}
    conn.update({p["key"]: placeholder(p) for p in params})
    if variant and is_target:
        conn.update(target=variant["id"], target_type=variant["type"])
    elif variant:
        conn["mode"] = variant["id"]
    return conn


def requests_for(steps: list[dict]) -> list[dict]:
    """One request per variant index, so each target and mode is used at least once."""
    variants = [(s, s.get("targets") or s.get("modes") or [], bool(s.get("targets"))) for s in steps]
    rounds = max([len(v) for _, v, _ in variants] + [1])
    return [
        {s["device_id"]: connection(s, v[i % len(v)] if v else None, is_target) for s, v, is_target in variants}
        for i in range(rounds)
    ]


def check_request(engine: str, sc_home: str, sid: str, preset: str, conns: dict) -> tuple[list[str], int]:
    tried: dict[tuple[str, str], int] = {}
    for _ in range(MAX_ATTEMPTS):
        with tempfile.NamedTemporaryFile("w", suffix=".json", dir=sc_home) as params:
            json.dump(
                {
                    "solution_id": sid,
                    "preset_id": preset,
                    "device_connections": conns,
                    "selected_devices": list(conns),
                },
                params,
            )
            params.flush()
            result = run_engine(
                engine, sc_home, "validate", "--standalone", "--no-telemetry", "--params", params.name
            )
        if result.get("code") == "missing_params":
            for item in result["missing"]:
                _, device, key = item["field"].split(".", 2)
                conns[device][key] = HOST
            continue
        rejected = re.findall(r"([\w-]+)\.([\w-]+): (?:does not|must)", str(result.get("detail", "")))
        if not rejected:
            break
        for field in rejected:
            tried[field] = tried.get(field, -1) + 1
            conns[field[0]][field[1]] = FALLBACKS[tried[field] % len(FALLBACKS)]

    if "devices" not in result:
        return [f"{sid}/{preset}: request refused: {json.dumps(result, ensure_ascii=False)[:400]}"], 0
    errors, loaded = [], 0
    for device in result["devices"]:
        name = device["device_id"]
        variant = conns[name].get("target") or conns[name].get("mode") or "-"
        if device["status"] == "ready":
            loaded += 1
        elif "info-only step" not in str(device["reason"]):
            reason = result["load_errors"].get(device["config_file"]) or device["reason"]
            errors.append(f"{sid}/{preset}/{name} [{variant}] {device['config_file']}: {reason}")
    return errors, loaded


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    default = Path(os.environ.get("SC_HOME") or Path.home() / ".sensecraft") / "bin" / "sensecraft-engine"
    parser.add_argument("--engine", default=str(default))
    parser.add_argument("--jobs", type=int, default=min(6, os.cpu_count() or 2))
    parser.add_argument("solutions", nargs="*")
    args = parser.parse_args()
    if not os.access(args.engine, os.X_OK):
        print(f"✗ no engine at {args.engine}; install it or pass --engine", file=sys.stderr)
        return 1

    ids = args.solutions or sorted(p.parent.name for p in SOLUTIONS.glob("*/solution.yaml"))
    errors: list[str] = []
    jobs: list[tuple[str, str, dict]] = []
    presets = loaded = 0

    with tempfile.TemporaryDirectory() as sc_home, ThreadPoolExecutor(args.jobs) as pool:

        def explore(sid: str) -> tuple[list[tuple[str, str, dict]], int, list[str]]:
            try:
                names = [p["id"] for p in run_engine(args.engine, sc_home, "deploy-info", sid)["presets"]]
                found = []
                for name in names:
                    steps = run_engine(args.engine, sc_home, "deploy-info", sid, "--preset", name)["steps"]
                    found += [(sid, name, conns) for conns in requests_for(steps)]
                return found, len(names), []
            except (EngineError, KeyError) as exc:
                return [], 0, [f"{sid}: deploy-info failed: {exc}"]

        def check(job: tuple[str, str, dict]) -> tuple[list[str], int]:
            try:
                return check_request(args.engine, sc_home, *job)
            except EngineError as exc:
                return [f"{job[0]}/{job[1]}: {exc}"], 0

        for found, count, failed in pool.map(explore, ids):
            jobs += found
            presets += count
            errors += failed
        for failed, count in pool.map(check, jobs):
            errors += failed
            loaded += count

    for line in dict.fromkeys(errors):
        print(f"✗ {line}")
    print(f"{len(ids)} solutions, {presets} presets, {len(jobs)} target/mode requests, {loaded} steps loaded")
    if errors or not loaded:
        print("✗ some steps cannot be loaded by the engine")
        return 1
    print("✓ the engine loads every step")
    return 0


if __name__ == "__main__":
    sys.exit(main())
