"""Stage only the production files used by 18848, without host configuration."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path

SOURCE_HEAD = "c829b2a60c8bc61009fa390d3bcec94c3cd38c67"
TRIAL = """
assist-guide.js assist-layout.js assist-reference.jpg assist_inspection.py best.pt
binary_trial.py binary_trt.py candidate.py candidate_live.py continuous_inspection.py
evaluate_trial.py field-timing.js frozen.json inspection.css inspection.html inspection.js
inspection_pace.py inspection_progress.py inspection_web.py jaw_recovery.py layouts.json
pose-fp32.engine presence_pixels.py preview-packets.js preview_transport.js probe.py
radius.json review_session.py rim.py schema.json screw_view_quality.py screw_view_refs.npz
selection.json station_qualification.py station_scene.py timed_playback.py
v8_live_presence.py v8_presence.py
binary-candidate/classifier-trt.json binary-candidate/classifier.engine
binary-candidate/model.json binary-candidate/model.onnx jaw_references/profiles.json
jaw_references/left-upright.png jaw_references/right-front.png
jaw_references/right-steep.png jaw_references/right-tilted.png
""".split()
WORK = """
acceptance.py capture.py evaluate_v7.py guard-selection.json replay_v7.py selection.json
lowlatency/evaluate_release.py lowlatency/live.html lowlatency/schema.json
runtime/continuity.py runtime/guard.py runtime/shadow_web.py
""".split()
MODEL_HASHES = {
    "trial/pose-fp32.engine": "0e68ebfabbaea988086962a589aa2afc7e4f762f465cfab8cafb1b7ce2ded4e8",
    "trial/binary-candidate/classifier.engine": "3591f0a62ffe0ae817a8d95687c093b7ddb1763d9b5890814e19593f8e73488f",
    "trial/binary-candidate/model.onnx": "4f942e94f0adb270b36899cf42554fb20ca35de294deaa0c1f2f95f76008620e",
}
PILOT = "repo/data-collection/pilots/hole-v1"
ROLL = "rollout/candidate/station/runtime/v7"
RELEASE = "release/trial-18848"


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def sources(source):
    files = {f"trial/{name}": f"{RELEASE}/{name}" for name in TRIAL}
    files.update({f"work/{name}": f"repo/station/runtime/v7/{name}" for name in WORK})
    for name in ("evaluate.py", "schema.json", "train.py"):
        files[f"v5/{name}"] = f"repo/station/runtime/v6/support/{name}"
    for name in ("left_plates.py", "live_predict.py", "locator.py"):
        files[f"pilot/{name}"] = f"release/common/{name}"
    for name in ("live_web.py", "live.html", "schema.json"):
        files[f"pilot/{name}"] = f"{PILOT}/{name}"
    for name in ("pose_backend.py", "split_locator.py"):
        files[f"work/lowlatency/{name}"] = f"release/common/{name}"
    files.update({
        "pilot/track.py": f"{PILOT}/releases/v6-l25-r2/runtime/track.py",
        "pilot/annotations.json": "rollout/rollout/18848/annotations.json",
        "work/lowlatency/live.py": f"{RELEASE}/continuous_preview.py",
        "work/runtime/v7_predict.py": "release/common/scoped_predict.py",
        "work/runtime/layout.json": f"{ROLL}/runtime/layout.json",
        "work/schema.json": f"{ROLL}/lowlatency/schema.json",
    })
    annotations = json.loads((source / files["pilot/annotations.json"]).read_text())
    for row in annotations["images"]:
        name = row["file"]
        if Path(name).name != name or Path(name).suffix != ".png":
            raise ValueError("Unexpected name in pilot reference")
        files[f"pilot/images/{name}"] = f"{PILOT}/images/{name}"
    return files


def stage(source, wheels, output):
    source = source.resolve(strict=True)
    wheels = wheels.resolve(strict=True)
    assets = Path(__file__).resolve().parents[1]
    stage_files = sources(source)
    for address, expected in MODEL_HASHES.items():
        if digest(source / stage_files[address]) != expected:
            raise ValueError(f"Model checksum mismatch: {address}")
    output.mkdir(mode=0o700)
    for target, origin in sorted(stage_files.items()):
        src = (source / origin).resolve(strict=True)
        if not src.is_relative_to(source):
            raise ValueError(f"Source points outside the snapshot: {origin}")
        dest = output / "station" / target
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
    for name in ("Dockerfile", ".dockerignore", "requirements.lock"):
        shutil.copyfile(assets / name, output / name)
    (output / "runtime").mkdir()
    for name in ("camera.py", "setup.py", "entrypoint.py", "inspection_adapter.py"):
        shutil.copyfile(assets / "runtime" / name, output / "runtime" / name)
    (output / "wheels").mkdir()
    approved_hashes = {
        word.partition(":")[2] for word in (assets / "requirements.lock").read_text().split()
        if word.startswith("--hash=sha256:")
    }
    found = set()
    for wheel in sorted(wheels.glob("*.whl")):
        wheel_hash = digest(wheel)
        if wheel_hash in approved_hashes:
            shutil.copyfile(wheel, output / "wheels" / wheel.name)
            found.add(wheel_hash)
    if found != approved_hashes:
        raise ValueError(f"Missing {len(approved_hashes - found)} locked wheel(s)")
    (output / "SOURCE_COMMIT").write_text(SOURCE_HEAD + "\n")
    paths = sorted(path for path in output.rglob("*") if path.is_file())
    (output / "SHA256SUMS").write_text("".join(
        f"{digest(path)}  {path.relative_to(output)}\n" for path in paths
    ))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("wheels", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    stage(args.source, args.wheels, args.output)
