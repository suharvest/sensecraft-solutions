"""Deploying an inspection station again must keep the user's config.json.

Runs the shared tool and the real actions from the device files, in a temporary home
directory. Jetson, Hailo and RK runtimes are replaced by small stand-ins.
"""
import copy
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1] / "solutions"
DEVICES = {
    "jetson_assembly": ("assembly", "jetson", "engine"), "hailo_assembly": ("assembly", "rpi-hailo", "hef"),
    "jetson_inspection": ("surface", "jetson", "engine"), "hailo_inspection": ("surface", "hailo", "hef"),
    "rk3588_assembly": ("assembly", "rk", "rknn"), "rk3576_assembly": ("assembly", "rk", "rknn"),
    "rk3588_inspection": ("surface", "rk", "rknn"), "rk3576_inspection": ("surface", "rk", "rknn")}
SECRET = "Pa55w0rd"
URI = f"rtsp://admin:{SECRET}@10.0.0.9:554/one"
INPUTS = {"username": "u", "device_name": "station-7", "stream_id": "cam1", "source_uri": URI, "source_fps": "10",
          "min_score": "0.4", "modbus_unit_id": "3", "hef_variant": "level1", "detector_track": "yolox",
          "dimension_source_uri": "", "model_url": ""}
# Stand-ins: a model file holds its class count as text.
RUNTIMES = {
    "hailo_platform.py": """
class HEF:
    def __init__(self, path): self.n = int(open(path).read())
    def get_output_vstream_infos(self):
        return [type("I", (), {"shape": (8, 8, c)}) for c in (4, 1, self.n) * 3]
""", "tensorrt.py": """
class Logger:
    ERROR = 0
    def __init__(self, level): pass
class TensorIOMode: INPUT, OUTPUT = 0, 1
class Runtime:
    def __init__(self, logger): pass
    def deserialize_cuda_engine(self, data):
        class E:
            num_io_tensors = 2
            def get_tensor_name(self, i): return "io"[i]
            def get_tensor_mode(self, n): return "io".index(n)
            def get_tensor_shape(self, n): return (1, 8400, 5 + int(data))
        return E()
""", "numpy.py": "uint8 = 0\ndef zeros(shape, kind): return None\n", "rknnlite/__init__.py": "", "rknnlite/api.py": """
class RKNNLite:
    def load_rknn(self, path): self.n = int(open(path).read()); return 0
    def init_runtime(self): return 0
    def inference(self, inputs, data_format): return [type("A", (), {"shape": (1, 8400, 5 + self.n)})]
    def release(self): pass
"""}


class Station:
    """One device: deploys the way the engine does, over SSH or on the same computer."""

    def __init__(self, device, remote, home, old_app=False):
        self.device, self.remote, self.home, self.old_app = device, remote, home, old_app
        self.ws = home / f"edge_inspection_{DEVICES[device][0]}" / "deploy_now"
        solution, platform, self.suffix = DEVICES[device]
        self.package, self.assets = ROOT / f"edge_inspection_{solution}", f"assets/{platform}"
        self.solution = solution
        self.doc = yaml.safe_load((self.package / f"devices/{device}.yaml").read_text())
        over = self.doc["remote_overrides"]
        self.actions = (over if remote else self.doc)["actions"]
        self.dir = Path(self.fill(over["remote_path"])) / device if remote else self.ws / self.assets
        self.config = self.dir / "config/config.json"
        self.backups = self.dir / "config-backup"
        self.inputs = dict(INPUTS)
        self.log, self.rewrite = "", False
        runtime = home / "runtime"
        for name, text in RUNTIMES.items():
            (runtime / name).parent.mkdir(parents=True, exist_ok=True)
            (runtime / name).write_text(text)
        tools = home / "bin"
        tools.mkdir(exist_ok=True)
        (tools / "docker").write_text("#!/bin/sh\nexit 0\n")
        (tools / "docker").chmod(0o755)
        self.env = {**os.environ, "PYTHONPATH": str(runtime), "PATH": f"{tools}:{os.environ['PATH']}"}
        self.dir.mkdir(parents=True)

    def fill(self, text):
        text = str(text).replace("/home/{{username}}", str(self.home / "user"))
        return re.sub(r"\{\{(\w+)\}\}", lambda m: getattr(self, "inputs", INPUTS)[m[1]], text)

    def act(self, name):
        phases = ("before", "after_upload")
        action = next(a for p in phases for a in self.actions.get(p, []) if a["name"].startswith(name))
        if "copy" in action:
            shutil.copy(self.package / action["copy"]["src"], self.fill(action["copy"]["dest"]))
            return
        env = {**self.env, **{k: self.fill(v) for k, v in action.get("env", {}).items()}}
        done = subprocess.run(["bash", "-c", self.fill(action["run"])], env=env, text=True, capture_output=True,
                              cwd=self.home if self.remote else self.ws)
        self.log += done.stdout + done.stderr
        assert "Traceback" not in done.stderr, done.stderr
        if done.returncode:
            raise RuntimeError(done.stdout + done.stderr)

    def upload(self):
        source = self.package / self.assets
        if self.old_app and self.remote:
            for item in source.iterdir():
                shutil.rmtree(self.dir / item.name, ignore_errors=True)
        shutil.copytree(source, self.dir, dirs_exist_ok=True)
        if not self.remote:
            shutil.copy(self.package / "assets/station_config.py", self.ws / "assets")
        if self.rewrite:
            compose = self.dir / "docker-compose.yml"
            compose.write_text(yaml.safe_dump(yaml.safe_load(compose.read_text()), sort_keys=False))

    def deploy(self, **inputs):
        """-> config.json afterwards"""
        self.inputs.update(inputs)
        if not self.remote:
            self.upload()
        else:
            self.act("Send the configuration tool")
        self.act("Back up")
        if self.remote:
            self.upload()
        self.act("Configure and stage" if self.suffix == "rknn" else "Write the")
        return self.read()

    def read(self):
        return json.loads(self.config.read_text())

    def edit(self, change):
        config = self.read()
        change(config)
        self.config.write_text(json.dumps(config))
        return config


@pytest.fixture(params=[(d, r) for d in DEVICES for r in (True, False)],
                ids=lambda p: f"{p[0]}-{'ssh' if p[1] else 'local'}")
def station(request, tmp_path):
    station = Station(*request.param, tmp_path)
    yield station
    assert SECRET not in station.log and "10.0.0." not in station.log


@pytest.fixture(params=DEVICES)
def device_local(request, tmp_path):
    return Station(request.param, False, tmp_path)


def ids(config):
    return [s["stream_id"] for s in config["sources"]]


def customise(config):
    extra = copy.deepcopy(config["sources"][0])
    extra.update(stream_id="by-hand", uri=f"rtsp://admin:{SECRET}@10.0.0.8/two")
    config["sources"].append(extra)
    config["mqtt"].update(host="broker.factory", topic="line/{stream_id}", password=SECRET)
    config["rules"]["consecutive_frames"] = 4


def own_model(station, config, file_classes, listed):
    (station.dir / "models").mkdir(exist_ok=True)
    (station.dir / f"models/mine.{station.suffix}").write_text(str(file_classes))
    config["model"]["path"] = f"/models/mine.{station.suffix}"
    config["classes"] = [f"part-{i}" for i in range(listed)]


def test_first_deployment_and_an_unchanged_second_one(station):
    first = station.deploy()
    assert ids(first) == ["cam1"] and first["sources"][0]["uri"] == URI
    assert stat.S_IMODE(station.config.stat().st_mode) == 0o600
    assert first["mqtt"]["topic"].startswith("station-7/")
    assert station.deploy() == first
    if station.solution == "surface":
        assert first["rules"]["min_score"] == 0.4 and first["modbus"]["unit_id"] == 3


def test_what_the_user_changed_survives(station):
    station.deploy()
    before = station.edit(lambda c: (customise(c), own_model(station, c, 3, 3)))
    assert station.deploy() == before
    assert "by-hand" in station.log


def test_the_page_decides_about_its_own_camera(station):
    station.deploy()
    station.edit(customise)
    after = station.deploy(source_uri="rtsp://10.0.0.7/new", stream_id="cam1")
    assert ids(after) == ["cam1", "by-hand"] and after["sources"][0]["uri"] == "rtsp://10.0.0.7/new"
    after = station.deploy(stream_id="renamed")
    assert ids(after) == ["renamed", "by-hand"]


def test_a_gauge_camera_cleared_on_the_page_goes_and_keeps_its_calibration(station):
    if station.solution == "surface":
        pytest.skip("no gauge camera in this solution")
    station.deploy(dimension_source_uri="rtsp://10.0.0.5/gauge")
    station.edit(lambda c: (customise(c), c["sources"][1]["dimension"]["calibration"].update(ref_object_width_mm=31)))
    assert ids(station.deploy(dimension_source_uri="")) == ["cam1", "by-hand"]
    after = station.deploy(dimension_source_uri="rtsp://10.0.0.5/gauge")
    assert ids(after) == ["cam1", "cam1-gauge", "by-hand"]
    assert after["sources"][1]["dimension"]["calibration"]["ref_object_width_mm"] == 31


@pytest.mark.parametrize("broken", ["", "{", '{"sources": []}', "[1]", '{"a": "' + SECRET])
def test_a_broken_config_stops_the_deployment_before_anything_changes(station, broken):
    station.deploy()
    station.edit(customise)
    good = station.deploy()
    station.config.write_text(broken)
    files = {p: p.read_bytes() for p in station.dir.rglob("*") if p.is_file() and "config-backup" not in p.parts}
    with pytest.raises(RuntimeError, match="STOPPED: [^\n]*cannot be used[^\n]*how to restore it.\nSTOPPED(.|\n)*Backup:(.|\n)*last good backup: cp \\S+ \\S+") as e:
        station.deploy()
    assert files == {p: p.read_bytes() for p in files}
    command = re.search(r"cp /.*(?=;)", str(e.value))[0]      # what the message says works
    subprocess.run(command, shell=True, check=True)
    assert station.deploy() == good


def test_trying_a_broken_config_again_and_again_keeps_the_last_good_backup(device_local):
    station = device_local
    station.deploy()
    good = station.edit(customise)
    station.act("Back up")
    for n in range(8):
        station.config.write_text("{" * (n + 1))
        with pytest.raises(RuntimeError, match="go back to the last good backup"):
            station.act("Back up")
    names = [p for p in station.backups.iterdir() if p.is_file()]
    assert len(names) == 6 and good in [json.loads(p.read_text()) for p in names if "broker" in p.read_text()]


def test_starting_over_after_an_interrupted_deployment_and_a_broken_config(device_local):
    station = device_local
    station.deploy()
    station.edit(lambda c: c["rules"].update(min_area=0.5))
    station.act("Back up")              # and the deployment failed after this
    station.config.write_text("{")
    with pytest.raises(RuntimeError, match="delete the file"):
        station.act("Back up")
    station.config.unlink()
    assert station.deploy()["rules"]["min_area"] != 0.5


def test_restore_command_with_a_quote_in_the_path(tmp_path):
    home = tmp_path / "it's here"
    home.mkdir()
    station = Station("hailo_inspection", True, home)
    (station.dir / "config").mkdir()
    tool = [sys.executable, str(station.package / "assets/station_config.py"), "backup", str(station.dir)]
    shipped = (station.package / station.assets / "config/config.template.json").read_text()
    station.config.write_text(shipped)
    subprocess.run(tool, check=True)
    station.config.write_text("{")
    done = subprocess.run(tool, capture_output=True, text=True)
    subprocess.run(re.search(r"cp .*(?=;)", done.stderr)[0], shell=True, check=True)
    assert station.config.read_text() == shipped


@pytest.mark.parametrize("dotenv, environ, present, pulled, stops", [
    (None, None, False, "default:1", False),
    (None, None, True, None, False),
    ("export INSPECTION_IMAGE='mine:2'  # offline", None, True, None, False),
    ("INSPECTION_IMAGE=mine:2", None, False, "mine:2", True),
    ("INSPECTION_IMAGE=mine:2", "other:3", False, "other:3", False),
    ("INSPECTION_IMAGE=", None, False, "default:1", True)])
def test_the_image_is_fetched_before_the_program_is_removed(tmp_path, dotenv, environ, present, pulled, stops):
    log, docker = tmp_path / "log", tmp_path / "docker"
    docker.write_text(f'#!/bin/sh\necho "$*" >> {log}\n[ "$1" = image ] && exit {int(not present)}\nexit {int(stops)}\n')
    docker.chmod(0o755)
    if dotenv is not None:
        (tmp_path / ".env").write_text(dotenv + "\n")
    env = {k: v for k, v in os.environ.items() if k != "INSPECTION_IMAGE"}
    env.update(PATH=f"{tmp_path}:{env['PATH']}", **({"INSPECTION_IMAGE": environ} if environ else {}))
    done = subprocess.run([sys.executable, str(ROOT / "edge_inspection_assembly/assets/station_config.py"), "pull",
                           str(tmp_path), "INSPECTION_IMAGE", "default:1"], env=env, capture_output=True, text=True)
    assert bool(done.returncode) == stops and ("was not stopped" in done.stdout) == stops
    assert [line for line in log.read_text().splitlines() if line.startswith("pull")] == (
        [f"pull -q {pulled}"] if pulled else [])


@pytest.mark.parametrize("device", [d for d in DEVICES if not d.startswith("rk")])
def test_the_image_step_names_the_image_of_the_compose_file(device):
    package = ROOT / f"edge_inspection_{DEVICES[device][0]}"
    doc = yaml.safe_load((package / f"devices/{device}.yaml").read_text())
    image = yaml.safe_load((package / doc["docker"]["compose_file"]).read_text())["services"]["inspection"]["image"]
    steps = doc["remote_overrides"]["actions"]["before"]
    names = [s["name"] for s in steps]
    step = steps[names.index("Get the runtime image")]
    assert step["sudo"] is True         # the login user need not be in the docker group
    assert names.index("Send the configuration tool to the device") < names.index("Get the runtime image")
    assert image == "${INSPECTION_IMAGE:-" + step["run"].split('"')[-2] + "}"


def test_own_model_that_is_missing_or_has_other_classes_stops(station):
    station.deploy()
    station.edit(lambda c: own_model(station, c, 3, 4))
    saved = station.config.read_bytes()
    with pytest.raises(RuntimeError, match="has 3 classes, but config.json lists 4"):
        station.deploy()
    (station.dir / f"models/mine.{station.suffix}").unlink()
    with pytest.raises(RuntimeError, match="not in the models folder"):
        station.deploy()
    assert station.config.read_bytes() == saved
    with pytest.raises(RuntimeError):       # over SSH this step comes before the app stops the program
        station.act("Back up")


def test_a_stream_id_that_another_camera_has_stops_early(station):
    if station.suffix == "rknn":
        pytest.skip("RK has its own rules for this")
    station.deploy()
    station.edit(customise)
    station.inputs.update(stream_id="by-hand")
    with pytest.raises(RuntimeError, match="is used by another camera"):
        station.act("Back up")
    station.inputs.update(stream_id="by-hand", source_uri="rtsp://10.0.0.7/new")
    station.act("Back up")      # the page is now about that camera
    assert ids(station.deploy()) == ["by-hand", "cam1"]


def test_bundled_model_with_the_users_classes_stops(station):
    station.deploy()
    station.edit(lambda c: c.update(classes=["a", "b"]))
    with pytest.raises(RuntimeError, match="lists 2 classes, but the bundled model"):
        station.deploy()


def test_five_private_backups(station):
    station.deploy()
    for n in range(8):
        station.edit(lambda c: c["rules"].update(min_area=n / 1000))
        station.deploy()
        station.deploy()            # nothing new, no new backup
    names = sorted(station.backups.iterdir())
    assert len(names) == 5
    assert all(stat.S_IMODE(p.stat().st_mode) == 0o600 for p in names)
    assert stat.S_IMODE(station.backups.stat().st_mode) == 0o700
    assert json.loads(names[-1].read_text())["rules"]["min_area"] == 0.007
    for path in names:          # the clock jumped ahead before, and is back now
        path.rename(path.with_name(re.sub(r"-20\d{6}-", "-20990101-", path.name)))
    station.edit(lambda c: c["rules"].update(min_area=0.5))
    station.deploy()
    newest = max(station.backups.iterdir(), key=lambda p: int(p.name.split("-")[1]))
    assert json.loads(newest.read_text())["rules"]["min_area"] == 0.5


@pytest.mark.parametrize("device", DEVICES)
def test_an_old_app_that_wipes_the_config_folder(device, tmp_path):
    """Before 2026-11-07 the app deleted config/ while uploading."""
    station = Station(device, True, tmp_path, old_app=True)
    station.deploy()
    before = station.edit(customise)
    assert station.deploy() == before
    assert not (station.backups / "restore").exists()
    station.edit(lambda c: c["rules"].update(min_area=0.5))
    station.act("Back up")
    station.upload()                # interrupted here, config.json is gone
    assert not station.config.exists()
    assert station.deploy()["rules"]["min_area"] == 0.5
    station.config.unlink()         # starting over on purpose
    assert ids(station.deploy()) == ["cam1"] and station.read()["rules"]["min_area"] != 0.5


@pytest.mark.parametrize("device", [d for d in DEVICES if not d.startswith("rk")])   # RK came later
def test_a_deployment_on_the_same_computer_under_the_old_step_name(device, tmp_path):
    station = Station(device, False, tmp_path)
    station.deploy()
    before = station.edit(lambda c: (customise(c), own_model(station, c, 3, 3)))
    station.ws.rename(station.ws.with_name("deploy_before"))
    station.dir.mkdir(parents=True)
    assert station.deploy() == before
    station.config.unlink()             # starting over on purpose
    assert station.deploy() != before


def test_a_changed_compose_file_gets_the_new_image(device_local):
    """On the same computer the app keeps a docker-compose.yml that was changed, with its old image."""
    station = device_local
    station.upload()
    compose, shipped = station.dir / "docker-compose.yml", (station.dir / "docker-compose.yml").read_text()
    image = re.search(r":-(.*)\}", next(l for l in shipped.splitlines() if "image:" in l and "inspection" in l))[1]
    old = shipped.replace(image, image.split(":")[0] + ":0.1.0-dev") + "# my note\n"
    app_copy = station.dir / ".sensecraft-compose.yml"
    for path in (compose, app_copy):
        path.write_text(old)
    station.act("Back up")
    assert compose.read_text() == app_copy.read_text() == shipped + "# my note\n"
    station.log = ""
    station.act("Back up")
    assert "its image is now" not in station.log


def test_usb_cameras_do_not_change_the_apps_source_file(device_local):
    station = device_local
    if station.suffix == "rknn":
        pytest.skip("RK does not take USB cameras")
    station.deploy()
    station.edit(lambda c: c["sources"].append(dict(c["sources"][0], stream_id="usb", kind="usb", uri="/dev/video2")))
    compose, app_copy = station.dir / "docker-compose.yml", station.dir / ".sensecraft-compose.yml"
    before = compose.read_text()
    app_copy.write_text(before)
    station.act("Write the")
    assert compose.read_text() == before
    assert "/dev/video2:/dev/video2" in yaml.safe_load(app_copy.read_text())["services"]["inspection"]["devices"]


def test_examples_of_an_untouched_config_are_not_the_users_cameras(station):
    """Before 2026-10-14 a deployment on the same computer left the shipped file as it was."""
    station.upload()
    shutil.copy(station.config.with_name("config.template.json"), station.config)
    if station.suffix == "rknn":
        pytest.skip("RK was added later")
    assert ids(station.deploy()) == ["cam1"]


@pytest.mark.parametrize("device", [d for d in DEVICES if not d.startswith("rk")])
@pytest.mark.parametrize("rewritten", [False, True], ids=["as shipped", "rewritten by the app"])
def test_usb_cameras_added_by_hand_reach_the_container(device, rewritten, tmp_path):
    station = Station(device, True, tmp_path)
    station.rewrite = rewritten
    station.deploy()
    station.edit(lambda c: c["sources"].append(dict(c["sources"][0], stream_id="usb", kind="usb", uri="/dev/video2")))
    station.deploy()
    service = yaml.safe_load((station.dir / "docker-compose.yml").read_text())["services"]["inspection"]
    shipped = yaml.safe_load((station.package / station.assets / "docker-compose.yml").read_text())["services"]
    assert service.pop("devices") == shipped["inspection"].pop("devices", []) + ["/dev/video2:/dev/video2"]
    assert service == shipped["inspection"]


def test_both_solutions_carry_the_same_tool_and_no_config_json():
    one, two = (ROOT / f"edge_inspection_{s}/assets/station_config.py" for s in ("assembly", "surface"))
    assert one.read_bytes() == two.read_bytes()
    assert not list(ROOT.glob("edge_inspection_*/assets/*/config/config.json"))


def test_exports_leave_out_the_users_files(tmp_path):
    sys.path.insert(0, str(ROOT.parent / "packages/solutionctl/src"))
    from solutionctl.commands.export import _keep

    for device, (solution, platform, _) in DEVICES.items():
        package = tmp_path / device / f"edge_inspection_{solution}"
        shutil.copytree(ROOT / f"edge_inspection_{solution}/assets/{platform}", package / "assets" / platform)
        folder = package / "assets" / platform
        (folder / "config-backup").mkdir()
        for name in ("config/config.json", "config/.dimension_source.json", "config-backup/config-0001-1-1.json"):
            (folder / name).write_text("{}")
            assert not _keep(folder / name, package), name
        assert _keep(folder / "config/config.template.json", package)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
