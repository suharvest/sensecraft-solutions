#!/usr/bin/env python3
"""Keep the user's config.json when an inspection station is deployed again.

    station_config.py backup <work dir>     before anything on the device is replaced
    station_config.py restore <work dir>    after the upload; only acts if config/ was wiped
    station_config.py pull <work dir> <variable> <image>
                                            before the app removes the running program

The deploy actions import `update()` and friends for the rest. The same file is in
edge_inspection_assembly and edge_inspection_surface (tests/test_station_config.py
checks that). Runs on the device's own python3, standard library only.

Camera addresses carry passwords: no message here may contain one.
"""
import copy
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time

KEEP = 5
BACKUPS = "config-backup"
APP_COMPOSE = ".sensecraft-compose.yml"
RESTORE = "restore"                 # copy of config/ made by this deployment, until it has succeeded
GAUGE = ".dimension_source.json"    # calibration of a gauge camera that was cleared on the form
# The models these solutions install. Anything else in model.path is the user's own.
BUNDLED = re.compile(r"(yolox_tiny_(deeppcb6|neu6)(_o1)?|dfine_s_neu6|rtdetrv2_s_neu6)"
                     r"(\.rk\d+\.int8\.calib64\.normal)?\.(engine|onnx|hef|rknn)")
BUNDLED_CLASSES = 6                 # both bundled data sets have six
LOCAL_BROKERS = ("127.0.0.1", "localhost", "::1", "mosquitto", "", None)


class Stop(SystemExit):
    """Ends the deployment with a message."""

    def __init__(self, message):
        # The app shows the last line of stdout as the reason and puts the rest in the log.
        reason, more = (message + "\n").split("\n", 1)
        print("STOPPED: %s%s" % (reason, " The log says how to restore it." if more else ""), flush=True)
        super().__init__("STOPPED: " + message)


def _write(path, data, mode):
    tmp = path + ".tmp"
    if os.path.exists(tmp):
        os.remove(tmp)
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode), "wb") as handle:
        handle.write(data)
    os.chmod(tmp, mode)
    os.replace(tmp, path)


def _read(path):
    with open(path, "rb") as handle:
        return handle.read()


def problem(data):
    """What is wrong with a config.json, or None. Never quotes its content."""
    try:
        config = json.loads(data.decode("utf-8"))
    except UnicodeDecodeError:
        return "it is not a text file"
    except ValueError as exc:
        return "it is not valid JSON (line %d)" % exc.lineno
    if not isinstance(config, dict):
        return "it is not a JSON object"
    for key, kind in (("model", dict), ("mqtt", dict), ("rules", dict), ("modbus", dict),
                      ("classes", list), ("sources", list)):
        if not isinstance(config.get(key), kind):
            return "`%s` is missing or has the wrong type" % key
    if not isinstance(config["model"].get("path"), str) or not config["model"]["path"]:
        return "`model.path` is missing"
    sources = config["sources"]
    if not sources or not all(isinstance(s, dict) and isinstance(s.get("stream_id"), str)
                              and s["stream_id"] for s in sources):
        return "every entry in `sources` needs a stream_id"
    ids = [s["stream_id"] for s in sources]
    if len(set(ids)) != len(ids):
        return "two entries in `sources` have the same stream_id"
    return None


def _backups(folder):
    """Oldest first. Numbered, because a Raspberry Pi can start with a clock in the past."""
    names = [n for n in os.listdir(folder) if re.fullmatch(r"config-\d+-\d+-\d+\.json", n)]
    return sorted(names, key=lambda n: int(n.split("-")[1]))


def adopt(workdir):
    """Take over the config.json of an earlier deployment on this computer.

    The app keeps one folder per deployment step, <solution>/<step>/assets/<platform>, and
    the steps were renamed on 2026-12-23. Over SSH the folder has always been the same.
    """
    assets, platform = os.path.split(workdir)
    step, name = os.path.split(assets)
    solution = os.path.dirname(step)
    if name != "assets" or os.path.exists(os.path.join(workdir, BACKUPS)) or \
            not os.path.basename(solution).startswith("edge_inspection_"):
        return
    found = [os.path.join(solution, other, "assets", platform) for other in os.listdir(solution)]
    found = [old for old in found if old != workdir and
             os.path.isfile(os.path.join(old, "config", "config.json"))]
    if not found:
        return
    old = max(found, key=lambda folder: os.path.getmtime(os.path.join(folder, "config", "config.json")))
    data = _read(os.path.join(old, "config", "config.json"))
    for name in ("config.json", GAUGE):
        source = os.path.join(old, "config", name)
        if os.path.isfile(source):
            _write(os.path.join(workdir, "config", name), _read(source), 0o600)
    if problem(data) is None:
        model = model_file(json.loads(data.decode("utf-8"))["model"]["path"], old)
        if model and os.path.isfile(model) and not is_bundled(model):
            target = os.path.join(workdir, os.path.relpath(model, old))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            _write(target, _read(model), 0o644)
    print("Configuration taken over from the earlier deployment in %s" % old)


def backup(workdir):
    workdir = os.path.abspath(workdir)          # the messages contain commands to copy
    config_dir, folder = os.path.join(workdir, "config"), os.path.join(workdir, BACKUPS)
    path = os.path.join(config_dir, "config.json")
    if not os.path.exists(path):
        adopt(workdir)
    if not os.path.exists(path):
        print("No earlier config.json, nothing to back up.")
        return
    try:
        data = _read(path)
    except OSError as exc:
        raise Stop("cannot read %s (%s). Make it readable for this user and deploy again."
                   % (path, exc.strerror))
    os.makedirs(folder, exist_ok=True)
    os.chmod(folder, 0o700)
    names = _backups(folder)
    if names and _read(os.path.join(folder, names[-1])) == data:
        saved = os.path.join(folder, names[-1])
    else:
        number = int(names[-1].split("-")[1]) + 1 if names else 1
        saved = os.path.join(folder, "config-%04d-%s.json" % (number, time.strftime("%Y%m%d-%H%M%S")))
        _write(saved, data, 0o600)
    names = _backups(folder)
    good = [n for n in names if problem(_read(os.path.join(folder, n))) is None]
    for name in names[:-KEEP]:
        if name not in good[-1:]:       # the last good one stays, however often a broken file is tried
            os.remove(os.path.join(folder, name))
    wrong = problem(data)
    if wrong:
        done(workdir)       # or a config.json deleted to start over would come back from there
        raise Stop(
            "the configuration on this device cannot be used: %s.\n"
            "  File:   %s\n  Backup: %s\nNothing was changed. Do one of these, then deploy again:\n"
            "  - correct the file;\n  - %s;\n"
            "  - to start over with the default settings, delete the file."
            % (wrong, path, saved,
               "go back to the last good backup: cp %s %s"
               % (shlex.quote(os.path.join(folder, good[-1])), shlex.quote(path))
               if good else "there is no earlier good backup to go back to"))
    print("Configuration backed up: %s" % saved)
    # Over SSH the program is still running now; the app stops it after this step.
    config = json.loads(data.decode("utf-8"))
    check_model(config, workdir)
    if os.environ.get("INPUT_STREAM_ID"):
        check_camera(config, {"stream_id": os.environ["INPUT_STREAM_ID"], "uri": os.environ["INPUT_SOURCE_URI"]})
    done(workdir)
    keep = os.path.join(folder, RESTORE)
    os.mkdir(keep, 0o700)
    for name in os.listdir(config_dir):
        source = os.path.join(config_dir, name)
        if name.endswith(".json") and name != "config.template.json" and os.path.isfile(source):
            _write(os.path.join(keep, name), _read(source), 0o600)


def restore(workdir):
    """Desktop app versions before 2026-11-07 delete config/ while uploading."""
    config_dir, keep = os.path.join(workdir, "config"), os.path.join(workdir, BACKUPS, RESTORE)
    if os.path.exists(os.path.join(config_dir, "config.json")) or not os.path.isdir(keep):
        return
    names = os.listdir(keep)
    for name in names:
        _write(os.path.join(config_dir, name), _read(os.path.join(keep, name)), 0o600)
    if names:
        print("Configuration restored from the backup made before the upload.")


def done(workdir):
    shutil.rmtree(os.path.join(workdir, BACKUPS, RESTORE), ignore_errors=True)


def _own_camera(sources, form):
    """Index of the camera the deployment page is about."""
    by_id = next((i for i, s in enumerate(sources) if s["stream_id"] == form["stream_id"]), None)
    by_uri = next((i for i, s in enumerate(sources) if s.get("uri") == form["uri"]), None)
    if by_id is not None and by_uri is not None and by_id != by_uri:
        raise Stop("the camera address entered on the page already belongs to stream '%s', but the "
                   "stream ID '%s' is used by another camera. Use one of the two stream IDs for one "
                   "camera only." % (sources[by_uri]["stream_id"], form["stream_id"]))
    if by_id is not None:
        return by_id
    return by_uri if by_uri is not None else 0      # earlier deployments always wrote theirs first


def check_camera(config, form):
    """-> index of the page's camera. Stops when the page would give two cameras one stream ID."""
    sources = config["sources"]
    k = _own_camera(sources, form)
    gauge_id = sources[k]["stream_id"] + "-gauge"
    others = [s["stream_id"] for i, s in enumerate(sources)
              if i != k and not (s["stream_id"] == gauge_id and "dimension" in s)]
    for taken in (form["stream_id"], form["stream_id"] + "-gauge"):
        if taken in others:
            raise Stop("another camera in config.json already has the stream ID '%s'. Enter another "
                       "one on the page." % taken)
    return k


def say_kept(config, stream_id):
    others = [s["stream_id"] for s in config["sources"]
              if s["stream_id"] not in (stream_id, stream_id + "-gauge")]
    if others:
        print("kept the cameras added by hand: %s" % ", ".join(others))


def _cameras(config, template, fresh, form, gauge_uri, workdir):
    sources = config["sources"]
    own = sources[0 if fresh else check_camera(config, form)]
    gauge_id, others = own["stream_id"] + "-gauge", []
    if not fresh and own["stream_id"] != form["stream_id"]:
        print("camera '%s' is now '%s', as entered on the page" % (own["stream_id"], form["stream_id"]))
    examples = [(s["stream_id"], s["uri"]) for s in template["sources"]]
    gauge, saved = None, os.path.join(workdir, "config", GAUGE)
    for source in [] if fresh else sources:         # a fresh config only holds examples
        if source["stream_id"] == gauge_id and "dimension" in source:
            gauge = source
        elif source is not own and (source["stream_id"], source.get("uri")) not in examples:
            others.append(source)
    own.update(form)
    config["sources"] = [own]
    if gauge_uri:
        if gauge is None:
            gauge = json.loads(_read(saved).decode("utf-8")) if os.path.exists(saved) else \
                copy.deepcopy(next(s for s in template["sources"] if "dimension" in s))
        gauge.update(stream_id=form["stream_id"] + "-gauge", uri=gauge_uri, kind=kind_of(gauge_uri))
        gauge.pop("disabled", None)
        config["sources"].append(gauge)
    elif gauge is not None:
        del gauge["uri"]
        _write(saved, json.dumps(gauge, indent=2).encode("utf-8"), 0o600)
        print("gauge camera '%s' removed, because its address is empty on the page" % gauge_id)
    config["sources"] += others
    say_kept(config, form["stream_id"])


def kind_of(uri):
    if uri.startswith(("rtsp://", "rtsps://")):
        return "rtsp"
    return "usb" if uri.startswith("/dev/video") else "file"


def is_bundled(model_path):
    return bool(BUNDLED.fullmatch(os.path.basename(model_path)))


def model_file(model_path, workdir):
    """Where a path inside the container is on the device, or None."""
    folder = {"/models/": "models", "/data/": "data"}.get(model_path[:model_path.find("/", 1) + 1])
    return os.path.join(workdir, folder, model_path.split("/", 2)[2]) if folder else None


def _class_count(path):
    """Classes the model puts out, or None when this device cannot tell."""
    if path.endswith(".hef"):
        from hailo_platform import HEF
        channels = [int(info.shape[-1]) for info in HEF(path).get_output_vstream_infos()]
        for other in (4, 4, 4, 1, 1, 1):        # box and objectness, three scales each
            channels.remove(other)
        return channels[0] if len(set(channels)) == 1 else None
    if path.endswith(".engine"):
        import tensorrt as trt
        engine = trt.Runtime(trt.Logger(trt.Logger.ERROR)).deserialize_cuda_engine(_read(path))
        names = [engine.get_tensor_name(i) for i in range(engine.num_io_tensors)]
        out = [n for n in names if engine.get_tensor_mode(n) == trt.TensorIOMode.OUTPUT]
        return int(engine.get_tensor_shape(out[0])[-1]) - 5
    if path.endswith(".rknn"):
        import numpy
        from rknnlite.api import RKNNLite
        rknn = RKNNLite()
        try:
            if rknn.load_rknn(path) != 0 or rknn.init_runtime() != 0:
                return None
            blank = numpy.zeros((1, 640, 640, 3), numpy.uint8)
            return int(rknn.inference(inputs=[blank], data_format=["nhwc"])[0].shape[-1]) - 5
        finally:
            rknn.release()
    return None


def check_model(config, workdir, template=None):
    """The class names must belong to the model, otherwise the results carry wrong names."""
    model, classes = config["model"]["path"], config["classes"]
    name = os.path.basename(model)
    if is_bundled(model):
        if len(classes) != BUNDLED_CLASSES:
            raise Stop("config.json lists %d classes, but the bundled model %s has %d. If you use your "
                       "own model, set `model.path` to it; if not, correct `classes`."
                       % (len(classes), name, BUNDLED_CLASSES))
        if template and classes != template["classes"]:
            print("NOTE: the class names differ from the bundled model's own (%s). Check that they are "
                  "only renamed, in the same order." % ", ".join(template["classes"]))
        return
    path = model_file(model, workdir)
    if not path or not os.path.isfile(path):
        raise Stop("config.json uses your own model %s, but the file is not in the models folder (%s). "
                   "Copy it there, or go back to the bundled model in `model.path` and `classes`."
                   % (name, os.path.join(workdir, "models")))
    try:
        count = _class_count(path)
    except Exception as exc:  # noqa: BLE001 - a missing runtime must not hide the reason
        print("could not read the model here: %s" % type(exc).__name__)
        count = None
    if count is None:
        print("kept your own model %s. Its class count could not be checked here; the program checks it "
              "when it starts and does not run if it is wrong." % name)
    elif count != len(classes):
        raise Stop("your own model %s has %d classes, but config.json lists %d. Correct `classes`."
                   % (name, count, len(classes)))
    else:
        print("kept your own model %s (%d classes, matches config.json)" % (name, count))


def set_model(config, bundled):
    """Use the bundled model unless the user has put in another one."""
    if is_bundled(config["model"]["path"]):
        config["model"].update(bundled)


def set_topic(config, device_name):
    if config["mqtt"].get("host") in LOCAL_BROKERS or not config["mqtt"].get("topic"):
        config["mqtt"]["topic"] = device_name + "/inspection/{stream_id}/results"


def update(workdir, form, model, device_name, gauge_uri="", rules=None, modbus=None):
    """Write config/config.json: the user's own settings, plus what the page says."""
    workdir = os.path.abspath(workdir)
    restore(workdir)
    path = os.path.join(workdir, "config", "config.json")
    template = json.loads(_read(os.path.join(workdir, "config", "config.template.json")).decode("utf-8"))
    fresh = not os.path.exists(path)
    if fresh:
        config, mode = copy.deepcopy(template), 0o600     # it holds camera passwords
    else:
        data, mode = _read(path), os.stat(path).st_mode & 0o777
        wrong = problem(data)
        if wrong:
            raise Stop("%s cannot be used: %s. Backups are in %s."
                       % (path, wrong, os.path.join(workdir, BACKUPS)))
        config = json.loads(data.decode("utf-8"))
    _cameras(config, template, fresh, form, gauge_uri, workdir)
    set_model(config, model)
    set_topic(config, device_name)
    config["rules"].update(rules or {})
    config["modbus"].update(modbus or {})
    check_model(config, workdir, template)
    _write(path, (json.dumps(config, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), mode)
    done(workdir)
    print("model = %s" % config["model"]["path"])
    for source in config["sources"]:
        print("camera %s: %s%s" % (source["stream_id"], source.get("kind"),
                                   ", disabled" if source.get("disabled") else ""))
    return config


def _env_key(line):
    return re.sub(r"^export\s+", "", line.strip()).split("=", 1)[0].strip()


def pull(workdir, variable, image):
    """Get the image while the old program still runs. The app would only do it after removing that."""
    path, chosen = os.path.join(workdir, ".env"), ""
    if os.path.exists(path):
        for line in _read(path).decode("utf-8").splitlines():
            if _env_key(line) == variable and "=" in line:
                chosen = line.split("=", 1)[1].split(" #")[0].strip().strip("\"'")
    image = os.environ.get(variable, chosen) or image       # the order Docker Compose uses
    if subprocess.run(["docker", "image", "inspect", image], stdout=subprocess.DEVNULL,
                      stderr=subprocess.DEVNULL).returncode == 0:
        print("image present: %s" % image)
        return
    print("downloading %s" % image, flush=True)
    if subprocess.run(["docker", "pull", "-q", image]).returncode != 0:
        raise Stop("could not download the image %s. The program on this device was not stopped. Check the "
                   "network and deploy again; for a device without internet access, follow \"Devices "
                   "without internet access\" in the guide." % image)


def set_env(workdir, values):
    """Set these variables in .env and keep the others."""
    path, lines = os.path.join(workdir, ".env"), []
    if os.path.exists(path):
        lines = [line for line in _read(path).decode("utf-8").splitlines() if _env_key(line) not in values]
    for line in lines:
        if _env_key(line) in ("INSPECTION_IMAGE", "INSPECTION_RKNN_IMAGE"):
            print("NOTE: %s in %s decides which image runs, not this version of the solution. Remove "
                  "that line unless this device has no internet access." % (_env_key(line), path))
    lines += ["%s=%s" % item for item in values.items()]
    _write(path, ("\n".join(lines) + "\n").encode("utf-8"), 0o644)


def use_image(workdir, image):
    """Put this version's image into a docker-compose.yml that the app keeps because it was changed.

    Deployments before 0.2.3 changed it themselves to map devices. Other changes stay.
    """
    repository = image.split("@")[0].rsplit(":", 1)[0]
    pattern = re.compile(r"^(\s+image:.*?)" + re.escape(repository) + r":[\w.@:-]+", re.M)
    for name in ("docker-compose.yml", APP_COMPOSE):
        path = os.path.join(workdir, name)
        if not os.path.exists(path):
            continue
        text = _read(path).decode("utf-8")
        new = pattern.sub(lambda m: m.group(1) + image, text)
        if new != text:
            _write(path, new.encode("utf-8"), 0o644)
            print("%s was changed on this device earlier and is kept; its image is now %s" % (name, image))


def map_usb_cameras(workdir, config):
    """Give the inspection container the USB cameras that config.json uses."""
    wanted = []
    for source in config["sources"]:
        uri = source.get("uri", "")
        if source.get("kind") == "usb" and not source.get("disabled") and uri.startswith("/dev/video") \
                and uri not in wanted:
            wanted.append(uri)
    # On the same computer the app runs its own copy, made new for every deployment. It keeps a
    # changed docker-compose.yml forever, so that one must stay as it is.
    for name in (APP_COMPOSE, "docker-compose.yml"):
        path = os.path.join(workdir, name)
        if os.path.exists(path):
            break
    else:
        return
    with open(path, encoding="utf-8") as handle:
        lines = handle.read().splitlines()
    start = lines.index("  inspection:") + 1
    end = next((i for i in range(start, len(lines)) if re.match(r" {0,2}[^\s#]", lines[i])), len(lines))
    if not wanted and not any("/dev/video" in line and "- " in line.split("#")[0] for line in lines[start:end]):
        return
    block, devices, inside = [], [], False
    for line in lines[start:end]:
        if re.match(r" {4}devices:", line):
            inside = True
        elif inside and re.match(r" {4,}- ", line):
            if "/dev/video" not in line:
                devices.append("      " + line.strip())     # the app re-indents lists
        elif not (inside and re.match(r"\s*(#|$)", line)):
            inside = False
            block.append(line)
    devices += ['      - "%s:%s"' % (d, d) for d in wanted]
    if devices:
        block[:0] = ["    devices:"] + devices
    with open(path + ".tmp", "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines[:start] + block + lines[end:]) + "\n")
    os.replace(path + ".tmp", path)
    if wanted:
        print("USB cameras available to the container: %s" % ", ".join(wanted))


if __name__ == "__main__":
    command, args = (sys.argv[1:2] or [""])[0], sys.argv[2:]
    if command == "backup" and len(args) == 1:
        backup(*args)
        if os.environ.get("STATION_IMAGE"):
            use_image(args[0], os.environ["STATION_IMAGE"])
    elif command == "restore" and len(args) == 1:
        restore(*args)
    elif command == "pull" and len(args) == 3:
        pull(*args)
    else:
        raise SystemExit(__doc__)
