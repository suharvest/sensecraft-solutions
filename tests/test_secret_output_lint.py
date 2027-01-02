"""Deployment steps must not print a password, token or key."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "ci"))
import lint_secret_output as lint  # noqa: E402

DEVICES = REPO_ROOT / "solutions" / "edge_security" / "devices"
HUBS = {
    "hub_stack.yaml": "edge_security_hub-hub-1",
    "jetson_hub_stack.yaml": "edge_security-hub-1",
    "rk3588_detector.yaml": "edge_security_rk3588-hub-1",
    "hailo_detector.yaml": "edge_security_hailo-hub-1",
}


def test_every_solution_passes() -> None:
    count, errors = lint.check_all(REPO_ROOT / "solutions")
    assert count > 800 and errors == []


@pytest.mark.parametrize(
    "script",
    [
        "cat /opt/app/config/api_key",
        "sudo head -1 /data/initial-password.txt",
        "docker exec hub cat /data/initial-password.txt 2>/dev/null || true",
        'docker logs hub 2>&1 | grep -iE "password" | tail -3',
        'echo "Token: $GATEWAY_TOKEN"',
        'printf "%s\\n" "${ADMIN_PASSWORD}"',
        'echo "$DB_PASS" | tail -1',
        'echo "Password: {{panel_password}}"',
        "if true; then echo $API_KEY; fi",
        'echo "$TOKEN" >&2',
        "cat <<EOF\nToken: $TOKEN\nEOF",
        'python3 - <<\'PY\'\nprint("$SECRET")\nPY',
    ],
)
def test_printing_a_secret_is_found(script: str) -> None:
    assert len(lint.find_output(script)) == 1


@pytest.mark.parametrize(
    "script",
    [
        'echo "On the device, run: sudo cat /opt/app/config/api_key"',
        'echo "    docker exec $HUB cat /data/initial-password.txt"',
        'printf "TOKEN=%s\\n" "$TOKEN" > "$ENV_FILE"',
        'printf "%s" "$PASSWORD" | docker login --password-stdin registry',
        'KEY=$(cat /opt/app/config/api_key)',
        'echo "Missing password file ($PASSWORD_FILE)" >&2',
        '{\n  printf "TOKEN=%s\\n" "$TOKEN"\n} > "$ENV_FILE.tmp"',
        'cat > "$ENV_FILE" <<EOF\nTOKEN=$TOKEN\nEOF',
        'if docker logs hub 2>&1 | grep -q "password"; then echo ok; fi',
        "# cat /data/initial-password.txt",
        'echo "Alarm panel password set"',
    ],
)
def test_using_or_mentioning_a_secret_passes(script: str) -> None:
    assert lint.find_output(script) == []


def _step(name: str, view: str) -> dict:
    device = yaml.safe_load((DEVICES / name).read_text(encoding="utf-8"))
    actions = device["actions"] if view == "local" else device["remote_overrides"]["actions"]
    return next(a for a in actions["after"] if a["name"] == "Show how to read the admin password")


@pytest.mark.parametrize("port", ["22", "2222"])
@pytest.mark.parametrize("view", ["local", "remote"])
@pytest.mark.parametrize("name", HUBS)
def test_log_shows_a_command_that_reads_the_password(tmp_path: Path, name: str, view: str, port: str) -> None:
    docker = tmp_path / "docker"
    docker.write_text('#!/bin/sh\ncase "$*" in *" cat "*) echo hunter2 ;; *"test -s"*) exit "${MISSING:-0}" ;; esac\n')
    docker.chmod(0o755)
    script = _step(name, view)["run"]
    for key, value in {"port": port, "username": "pi", "host": "192.0.2.7"}.items():
        script = script.replace("{{%s}}" % key, value)
    env = {**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}"}

    done = subprocess.run(["sh", "-c", script], env=env, text=True, capture_output=True, timeout=20)
    read = f"docker exec {HUBS[name]} cat /data/initial-password.txt"
    ssh = {"22": "ssh pi@192.0.2.7 ", "2222": "ssh -p 2222 pi@192.0.2.7 "}[port] if view == "remote" else ""
    assert done.returncode == 0 and "hunter2" not in done.stdout + done.stderr
    assert f"    {ssh}{read}\n" in done.stdout

    missing = subprocess.run(["sh", "-c", script], env={**env, "MISSING": "1"}, text=True, capture_output=True, timeout=20)
    assert missing.returncode == 1 and "No admin account was found" in missing.stderr
