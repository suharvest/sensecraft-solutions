"""Downloaded files must land in the directory the containers mount."""

from __future__ import annotations

import getpass
import hashlib
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "ci"))
import lint_deploy_files as lint  # noqa: E402

BASE = "/home/{{username}}/app"
FETCH = {"before": [{"run": "curl -o models/a.onnx https://x/a.onnx"}]}
SHARED_STEPS = ["bus_violence_detection", "mall_customer_flow"]
DEVICES = sorted(
    p
    for s in SHARED_STEPS
    for p in (REPO_ROOT / "solutions" / s / "devices").glob("*.yaml")
    if "\nfiles:" in p.read_text(encoding="utf-8")
)


def _check(tmp_path: Path, remote_path: str, *, local: bool = False, **extra: object) -> list[str]:
    device = {
        "id": "box",
        "type": "docker_deploy",
        "docker": {"remote_path": BASE},
        "files": [{"url": "https://x/a.onnx", "remote_path": remote_path}],
        **extra,
    }
    path = tmp_path / "box.yaml"
    path.write_text(yaml.safe_dump(device), encoding="utf-8")
    return lint.check_device(tmp_path, path, local)


def test_every_solution_passes() -> None:
    count, errors = lint.check_all(REPO_ROOT / "solutions")
    assert count > 300 and errors == []


@pytest.mark.parametrize("path", ["models/a.onnx", "./models/a.onnx", f"{BASE}/box/models/a.onnx"])
def test_path_in_the_deployment_directory_passes(tmp_path: Path, path: str) -> None:
    assert _check(tmp_path, path) == []


@pytest.mark.parametrize("path", [f"{BASE}/models/a.onnx", f"{BASE}/a.onnx", f"{BASE}/box2/models/a.onnx", "../models/a.onnx"])
def test_path_beside_the_deployment_directory_fails(tmp_path: Path, path: str) -> None:
    steps = {"before": [{"run": f"mkdir -p {BASE}"}]}
    assert len(_check(tmp_path, path, remote_overrides={"actions": steps})) == 1


def test_outside_folder_passes_when_the_compose_environment_names_it(tmp_path: Path) -> None:
    overrides = {"environment": {"MODELS": "/opt/models"}}
    assert _check(tmp_path, "/opt/models/a.onnx", remote_overrides=overrides) == []
    assert len(_check(tmp_path, "/opt/models/a.onnx")) == 1


def test_workdir_must_be_the_deployment_directory(tmp_path: Path) -> None:
    def run(workdir: str) -> list[str]:
        actions = {"before": [{"run": f'python3 tool.py --workdir "{workdir}"'}]}
        return _check(tmp_path, "models/a.onnx", remote_overrides={"actions": actions})

    assert len(run(BASE)) == 1 and run(f"{BASE}/box") == []


def test_local_deployment_needs_its_own_download(tmp_path: Path) -> None:
    remote_only = {"remote_overrides": {"actions": FETCH}}
    assert len(_check(tmp_path, "models/a.onnx", local=True, **remote_only)) == 1
    assert _check(tmp_path, "models/a.onnx", local=False, **remote_only) == []
    assert _check(tmp_path, "models/a.onnx", local=True, actions=FETCH) == []


def test_file_names_built_from_variables_are_recognised() -> None:
    assert lint._mentions('fetch "model_${BOARD}.onnx"', "model_rk3588.onnx")
    assert not lint._mentions('fetch "model_${BOARD}.onnx"', "other_rk3588.onnx")
    assert not lint._mentions('echo "$NAME" $1', "model_rk3588.onnx")


def _steps(path: Path, view: str) -> list[dict]:
    """The folder step (when there is one) and the download step."""
    device = yaml.safe_load(path.read_text(encoding="utf-8"))
    actions = device["actions"] if view == "local" else device["remote_overrides"]["actions"]
    return [
        step
        for step in actions["before"] + actions.get("after_upload", [])
        if step["name"].startswith(("Prepare the folders", "Download and check"))
    ]


def _run(step: dict, deploy_dir: Path) -> subprocess.CompletedProcess:
    env = {**os.environ, "DEPLOY_DIR": str(deploy_dir)}
    return subprocess.run(["sh", "-c", step["run"]], env=env, text=True, capture_output=True, timeout=30)


@pytest.mark.parametrize("path", DEVICES, ids=lambda p: f"{p.parts[-3]}-{p.stem}")
def test_steps_match_the_files_and_folders(path: Path) -> None:
    device = yaml.safe_load(path.read_text(encoding="utf-8"))
    for view, deploy_dir in (
        ("local", device["docker"]["compose_dir"]),
        ("remote", f"{device['remote_overrides']['remote_path']}/{device['id']}"),
    ):
        prepare, fetch = _steps(path, view)
        assert prepare["env"] == fetch["env"] == {"DEPLOY_DIR": deploy_dir}
        for entry in device["files"]:
            line = f"fetch {entry['remote_path']} {entry['checksum']['sha256']} \\\n  {entry['url']}\n"
            assert line in fetch["run"]
            assert entry["remote_path"].split("/")[0] in prepare["run"].splitlines()[1]


@pytest.mark.skipif(os.geteuid() == 0, reason="root can write everywhere")
@pytest.mark.parametrize("path", DEVICES, ids=lambda p: f"{p.parts[-3]}-{p.stem}")
def test_unwritable_folder_is_replaced_only_while_empty(tmp_path: Path, path: Path) -> None:
    prepare, _ = _steps(path, "remote")
    models = tmp_path / "deploy" / "models"
    assert _run(prepare, models.parent).returncode == 0 and models.is_dir()

    (models / "keep.onnx").write_text("x")
    models.chmod(0o555)
    blocked = _run(prepare, models.parent)
    assert blocked.returncode == 1 and f'sudo chown -R {getpass.getuser()} "{models}"' in blocked.stderr
    assert (models / "keep.onnx").read_text() == "x"
    assert [p.name for p in models.parent.glob("models.*")] == []

    models.chmod(0o755)
    (models / "keep.onnx").unlink()
    models.chmod(0o555)
    assert _run(prepare, models.parent).returncode == 0 and os.access(models, os.W_OK)


def test_download_step_keeps_good_files_and_rejects_bad_ones(tmp_path: Path) -> None:
    _, fetch = _steps(DEVICES[0], "remote")
    body = fetch["run"].split("\nfetch ")[0] + "\n"
    source = tmp_path / "source"
    source.write_text("model")
    digest = hashlib.sha256(b"model").hexdigest()
    target = tmp_path / "deploy" / "models" / "a.onnx"

    def run(sha: str, url: str) -> int:
        return _run({"run": f"{body}fetch models/a.onnx {sha} {url}\n"}, tmp_path / "deploy").returncode

    assert run("0" * 64, source.as_uri()) != 0 and not target.exists()
    assert run(digest, source.as_uri()) == 0 and target.read_text() == "model"
    assert run(digest, "file:///missing") == 0  # already in place, so nothing is downloaded
    assert [p.name for p in target.parent.iterdir()] == ["a.onnx"]


GUN = REPO_ROOT / "solutions" / "gun_detection_frigate"
GUN_DEVICES = [GUN / "devices" / f"{name}_deploy.yaml" for name in ("jetson", "r2000_hailo")]


@pytest.mark.parametrize("path", DEVICES + GUN_DEVICES, ids=lambda p: f"{p.parts[-3]}-{p.stem}")
def test_old_service_runs_until_the_downloads_are_done(path: Path) -> None:
    # The engine removes containers with a fixed name before the first step.
    device = yaml.safe_load(path.read_text(encoding="utf-8"))
    compose = yaml.safe_load((path.parents[1] / device["docker"]["compose_file"]).read_text(encoding="utf-8"))
    assert [name for name, service in compose["services"].items() if "container_name" in service] == []


@pytest.mark.skipif(os.geteuid() == 0, reason="root can write everywhere")
@pytest.mark.parametrize("path", GUN_DEVICES, ids=lambda p: p.stem)
def test_gun_detection_never_writes_to_the_folders_frigate_owns(tmp_path: Path, path: Path) -> None:
    device = yaml.safe_load(path.read_text(encoding="utf-8"))
    compose = yaml.safe_load((path.parents[1] / device["docker"]["compose_file"]).read_text(encoding="utf-8"))
    mounts = {v["source"] for s in compose["services"].values() for v in s["volumes"] if isinstance(v, dict) and v.get("source")}
    assert mounts == {f"./{entry['remote_path']}" for entry in device["files"]}

    [fetch] = _steps(path, "local")
    for folder in ("storage", "config/model_cache"):  # as an earlier version left them
        (tmp_path / folder).mkdir(parents=True)
        (tmp_path / folder / "frigate.db").write_text("recordings")
        (tmp_path / folder).chmod(0o555)
    (tmp_path / "curl").write_text("#!/bin/sh\nwhile [ $# -gt 1 ]; do [ \"$1\" = -o ] && echo x > \"$2\"; shift; done\n")
    (tmp_path / "sha256sum").write_text("#!/bin/sh\nread -r _ file; [ -s \"$file\" ]\n")
    for tool in ("curl", "sha256sum"):
        (tmp_path / tool).chmod(0o755)
    fetch = {"run": f'PATH="{tmp_path}:$PATH"\n{fetch["run"]}'}
    done = _run(fetch, tmp_path)
    for folder in ("storage", "config/model_cache"):
        (tmp_path / folder).chmod(0o755)
    assert done.returncode == 0, done.stderr
    assert all((tmp_path / entry["remote_path"]).is_file() for entry in device["files"])
    assert (tmp_path / "storage" / "frigate.db").read_text() == "recordings"


@pytest.mark.parametrize("path", DEVICES + GUN_DEVICES, ids=lambda p: f"{p.parts[-3]}-{p.stem}")
def test_compose_v1_is_refused_with_a_reason(tmp_path: Path, path: Path) -> None:
    device = yaml.safe_load(path.read_text(encoding="utf-8"))
    for actions in (device["actions"], device["remote_overrides"]["actions"]):
        check = actions["before"][0]
        assert check["name"] == "Check the Docker Compose version"

        def run(plugin: int, standalone: str) -> subprocess.CompletedProcess:
            (tmp_path / "docker").write_text(f"#!/bin/sh\nexit {plugin}\n")
            (tmp_path / "docker-compose").write_text(f"#!/bin/sh\n{standalone}\n")
            for tool in ("docker", "docker-compose"):
                (tmp_path / tool).chmod(0o755)
            return _run({"run": f'PATH="{tmp_path}:$PATH"\n{check["run"]}'}, tmp_path)

        old = run(1, "echo 1.29.2")
        assert old.returncode == 1 and "needs Docker Compose v2" in old.stderr
        assert run(0, "echo 1.29.2").returncode == 0  # the v2 plugin is used
        assert run(1, "echo 2.24.0").returncode == 0
        assert run(1, "exit 127").returncode == 0  # the engine handles a missing Compose
