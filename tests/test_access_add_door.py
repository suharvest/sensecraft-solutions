"""Unmanned store access: broker accounts of the doors, and offline Jetson installs."""
import os
import stat
import subprocess
from pathlib import Path

import pytest
import yaml

SOLUTION = Path(__file__).resolve().parent.parent / "solutions/unmanned_store_access"
SCRIPT = SOLUTION / "assets/cloud/broker/add-door.sh"


def fake_docker(tmp_path: Path, body: str) -> dict:
    tool = tmp_path / "bin" / "docker"
    tool.parent.mkdir()
    tool.write_text("#!/bin/sh\n" + body)
    tool.chmod(tool.stat().st_mode | stat.S_IEXEC)
    return {**os.environ, "PATH": f"{tool.parent}:{os.environ['PATH']}",
            "CONSOLE_MQTT_PASSWORD": "c" * 16, "DOOR_MQTT_PASSWORD": "d" * 16}


@pytest.fixture
def add(tmp_path):
    env = fake_docker(tmp_path, '[ "$1" = run ]')

    def run(*args, **extra):
        return subprocess.run(["sh", str(SCRIPT), str(tmp_path / "broker"), *args],
                              env={**env, **extra}, capture_output=True, text=True)

    run.env = env
    run.acl = tmp_path / "broker" / "acl"
    return run


def test_a_door_id_in_use_by_another_host_is_refused(add) -> None:
    assert add("host-a", "front").returncode == 0
    before = add.acl.read_text()
    refused = add("host-b", "front")
    assert refused.returncode != 0 and "host-a" in refused.stderr and "deploy again" in refused.stderr
    assert add.acl.read_text() == before
    assert add("host-b", "back").returncode == 0


def test_the_same_host_can_be_added_again(add) -> None:
    assert add("host-a", "front").returncode == 0
    assert add("host-a", "front").returncode == 0
    assert add.acl.read_text().count("commands/front") == 1


def test_a_shared_door_needs_an_explicit_yes(add) -> None:
    assert add("host-a", "front").returncode == 0
    assert add("host-b", "front", SHARE_DOOR="yes").returncode == 0
    assert add("host-b", "front").returncode == 0       # confirmed before; a redeploy goes through


def test_a_camera_whose_id_is_another_doors_id_is_refused(add) -> None:
    assert add("host-a", "front").returncode == 0
    assert add("front").returncode != 0


def test_a_renamed_host_follows_the_message_and_deploys_again(add) -> None:
    """Step 1 again with a new device ID and the same door ID: the form has no way to confirm."""
    assert add("old-id", "front").returncode == 0
    assert add("other", "back").returncode == 0
    refused = add("new-id", "front")
    line = next(ln.strip() for ln in refused.stderr.splitlines() if "--remove" in ln)
    # the command from the message, as printed, needs no password
    removed = subprocess.run(["sh", "-c", line], capture_output=True, text=True, env={
        **add.env, "DOOR_MQTT_PASSWORD": "", "CONSOLE_MQTT_PASSWORD": ""})
    assert removed.returncode == 0, removed.stderr
    assert "old-id" not in add.acl.read_text() and "old-id" not in add.acl.with_name("passwd").read_text()
    assert add("new-id", "front").returncode == 0
    acl = add.acl.read_text()
    assert acl.count("commands/front") == 1 and acl.count("commands/back") == 1
    assert "user console" in acl


def test_removing_an_unknown_host_changes_nothing(add) -> None:
    assert add("host-a", "front").returncode == 0
    before = add.acl.read_text(), add.acl.with_name("passwd").read_text()
    assert add("--remove", "host").returncode != 0      # not a prefix match
    assert add("--remove", "").returncode != 0
    assert (add.acl.read_text(), add.acl.with_name("passwd").read_text()) == before


def test_a_dot_in_a_door_id_is_not_a_wildcard(add) -> None:
    assert add("host-a", "axb").returncode == 0
    assert add("host-b", "a.b").returncode == 0


@pytest.mark.parametrize("present", [True, False])
def test_jetson_images_already_on_the_host_are_not_pulled(tmp_path, present) -> None:
    doc = yaml.safe_load((SOLUTION / "devices/p2_j20.yaml").read_text())
    step = next(a for a in doc["remote_overrides"]["actions"]["after_upload"]
                if a["name"].startswith("Download the images"))
    log = tmp_path / "log"
    env = fake_docker(tmp_path, f"""echo "$*" >> {log}
case "$*" in
  "compose config --images") printf 'reg/a@sha256:1\\nreg/b@sha256:2\\n' ;;
  "image inspect"*) exit {0 if present else 1} ;;
  *pull*) {"echo unreachable >&2; exit 1" if present else "exit 0"} ;;
esac
""")
    script = (step["run"].replace("/opt/usa/models", str(tmp_path / "none"))
              .replace("/home/{{username}}/unmanned-store-access/p2_j20", str(tmp_path))
              .replace("{{access_node_image}}", "reg/b@sha256:2"))
    done = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert log.read_text().count("pull") == (0 if present else 2)
