"""Run the template's run.sh with stand-ins for docker, curl and python3."""
import hashlib
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

TEMPLATE = Path(__file__).resolve().parent.parent / "templates" / "multi-device-repo"
MODEL = b"weights"
CONFIG = "boards/recomputer_rk3588/config/config{}.json"


@pytest.fixture
def run(tmp_path):
    root = tmp_path / "repo"
    shutil.copytree(TEMPLATE, root, ignore=shutil.ignore_patterns("__pycache__"))
    text = (root / "project.yaml").read_text()
    text = text.replace("<solution-id>", "demo").replace("<40-hex-commit>", "a" * 40)
    text = text.replace("<registry>/<image>:<version>", "reg.example/app:1@sha256:abc")
    text = text.replace("<sha256>", hashlib.sha256(MODEL).hexdigest())
    for name in ("det.rknn", "rec.rknn"):
        text = text.replace("<download-url>", f"https://example.com/m/{name}", 1)
    (root / "project.yaml").write_text(re.sub(r"<[^>]+>", "filled", text))

    fakes = tmp_path / "bin"
    fakes.mkdir()
    for name, body in {
        "docker": 'echo "docker $* IMAGE=$IMAGE APP_MODE=$APP_MODE"; pwd',
        "curl": 'while [ "$1" != -o ]; do shift; done; echo "$3" >> "$CURL_LOG"; printf weights > "$2"',
        "python3": f'echo "{tmp_path}/site"',
    }.items():
        (fakes / name).write_text(f"#!/bin/sh\n{body}\n")
        (fakes / name).chmod(0o755)
    (tmp_path / "site" / "rknnlite").mkdir(parents=True)

    def call(*args, compatible=b""):
        (tmp_path / "compatible").write_bytes(compatible)
        env = {**os.environ, "PATH": f"{fakes}:{os.environ['PATH']}", "CURL_LOG": str(tmp_path / "curl.log"),
               "DEVICE_TREE_COMPATIBLE": str(tmp_path / "compatible")}
        env.pop("IMAGE", None)
        return subprocess.run(["bash", str(root / "run.sh"), *args], env=env, capture_output=True, text=True)

    call.root = root
    call.log = tmp_path / "curl.log"
    return call


def edit(path, old, new, count=-1):
    text = path.read_text()
    assert old in text
    path.write_text(text.replace(old, new, count))


def set_camera(run, mode=""):
    edit(run.root / CONFIG.format(mode), "<camera-ip>", "192.0.2.1")


@pytest.mark.parametrize("args, compatible", [
    ((), b"radxa,rock-5t\0rockchip,rk3588\0"),
    (("auto",), b"radxa,rock-5t\0rockchip,rk3588\0"),
    (("rk3588",), b""),
    (("recomputer_rk3588",), b""),
])
def test_selects_the_device_and_creates_its_config(run, args, compatible):
    result = run(*args, compatible=compatible)
    assert result.returncode == 1 and "Set source.uri" in result.stderr
    assert ("Detected recomputer_rk3588" in result.stdout) == bool(compatible)
    assert (run.root / CONFIG.format("")).is_file()
    assert "to your camera first" in run(*args, compatible=compatible).stderr


def test_unknown_device_lists_the_choices(run):
    for result in (run(), run("raspberry-pi")):
        assert result.returncode == 1
        assert result.stderr.endswith("Choose one of: recomputer_rk3588 recamera_pro recamera_2002\n")


@pytest.mark.parametrize("name", ["recamera-2002", "recamera_2002"])
def test_recamera_points_to_its_source(run, name):
    result = run(name)
    assert result.returncode == 1
    assert "solutions/filled, commit " + "a" * 40 in result.stderr


def test_downloads_verifies_and_starts(run):
    run("rk3588")
    set_camera(run)
    result = run("rk3588")
    assert result.returncode == 0, result.stderr
    assert "docker compose -p demo up -d IMAGE=reg.example/app:1@sha256:abc" in result.stdout
    assert result.stdout.rstrip().endswith("boards/recomputer_rk3588")
    urls = ["https://example.com/m/det.rknn", "https://example.com/m/rec.rknn"]
    assert run.log.read_text().split() == urls
    assert run("rk3588").returncode == 0
    assert run.log.read_text().split() == urls, "models are downloaded once"


def test_wrong_checksum_stops(run):
    run("rk3588")
    set_camera(run)
    edit(run.root / "project.yaml", hashlib.sha256(MODEL).hexdigest(), "0" * 64)
    result = run("rk3588")
    assert result.returncode == 1 and "docker" not in result.stdout


def test_modes_select_config_and_models(run):
    project = run.root / "project.yaml"
    edit(project, "# modes: [attributes, drowsiness]", "modes: [day, night]")
    edit(project, "    devices: [recomputer_rk3588]\n", "    modes: [day]\n", 1)
    edit(project, "    devices: [recomputer_rk3588]\n", "    modes: [night]\n", 1)
    config = run.root / CONFIG.format(".example")
    for mode in ("day", "night"):
        shutil.copy(config, config.with_name(f"config.{mode}.example.json"))
    run("rk3588", "night")
    set_camera(run, ".night")
    result = run("rk3588", "night")
    assert result.returncode == 0, result.stderr
    assert "APP_MODE=night" in result.stdout
    assert run.log.read_text().split() == ["https://example.com/m/rec.rknn"]
    assert "config.day.json" in run("rk3588").stderr, "the first mode is the default"
    assert "Choose one of: day night" in run("rk3588", "dusk").stderr


def test_a_mode_is_rejected_when_the_project_has_none(run):
    assert "Unknown mode: night" in run("rk3588", "night").stderr


@pytest.mark.parametrize("awk", ["awk", "mawk", "gawk", "busybox"])
def test_items_agrees_with_a_yaml_parser(run, tmp_path, awk):
    if not shutil.which(awk):
        pytest.skip(f"{awk} is not installed")
    shim = tmp_path / "bin" / "awk"
    shim.write_text(f'#!/bin/sh\nexec {shutil.which(awk)}{" awk" if awk == "busybox" else ""} "$@"\n')
    shim.chmod(0o755)
    script = (run.root / "run.sh").read_text().split("device=${1:-auto}")[0]
    keys = ["id", "runtime", "match", "image", "note", "source.commit", "package.version"]
    out = subprocess.run(["bash", "-c", f'{script}\nitems devices "{" ".join(keys)}"', str(run.root / "run.sh")],
                         env={**os.environ, "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}"},
                         capture_output=True, text=True, check=True).stdout

    def text(device, key):
        for part in key.split("."):
            device = device.get(part, "") if isinstance(device, dict) else ""
        return " ".join(device) if isinstance(device, list) else str(device)

    devices = yaml.safe_load((run.root / "project.yaml").read_text())["devices"]
    assert [line.split("\t") for line in out.splitlines()] == [[text(d, k) for k in keys] for d in devices]
