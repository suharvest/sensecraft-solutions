"""Run: uv run pytest skills/extend-vision-solution/tests -q"""
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parent.parent
TEMPLATE = SKILL / "templates" / "multi-device-repo"


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


checker = load(SKILL / "scripts" / "check_solution_repo.py")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """The template with every placeholder filled in."""
    # Git hooks export GIT_DIR and friends; left set, `git init` and
    # `git ls-files` below would act on the repository running the hook.
    for var in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        monkeypatch.delenv(var, raising=False)
    root = tmp_path / "repo"
    shutil.copytree(TEMPLATE, root, ignore=shutil.ignore_patterns("__pycache__"))
    project = root / "project.yaml"
    text = project.read_text().replace("<40-hex-commit>", "a" * 40)
    project.write_text(re.sub(r"<[^>]+>", "filled", text))
    return root


def test_filled_template_passes(repo, capsys):
    assert checker.main([str(repo)]) == 0
    assert capsys.readouterr().out == "OK\n"


def test_untouched_template_reports_only_placeholders():
    errors = checker.check(TEMPLATE)
    assert errors and all("placeholder" in e for e in errors)


def edit(path, old, new):
    text = path.read_text()
    assert old in text
    path.write_text(text.replace(old, new))


@pytest.mark.parametrize("old, new, expected", [
    ("version: 0.1.0\nlicense", "license", "version: missing"),
    ("runtime: box", "runtime: docker", "runtime: must be box"),
    ("    backend: rknn\n", "", "devices[0].backend: missing"),
    ("  ref: filled\n", "", "base.ref: missing"),
    ("a" * 40, "main", "source.commit: must be a full"),
    ("training_data: {terms: filled, evidence: filled}", "training_data: {terms: filled}",
     "models[0].licenses.training_data.evidence: missing"),
    ("verified: none", "verified: yes", "verified: must be hardware"),
    ("verified: none", "verified: partial", "devices[0].note: missing"),
    ("verified: none", "board: other", "boards/other/ is missing"),
    ("devices: [recomputer_rk3588]", "devices: [rk3588]", "models[0].devices: unknown 'rk3588'"),
    ("devices: [recomputer_rk3588]", "modes: [night]", "models[0].modes: unknown 'night'"),
])
def test_project_fields(repo, old, new, expected):
    edit(repo / "project.yaml", old, new)
    assert any(expected in e for e in checker.check(repo))


def test_license_not_found_needs_no_evidence(repo):
    edit(repo / "project.yaml", "training_data: {terms: filled, evidence: filled}", "training_data: {terms: not found}")
    assert checker.check(repo) == []


def test_missing_base_is_covered_by_the_capture_finding(repo):
    edit(repo / "project.yaml", "  ref: filled\n", "")
    (repo / "core" / "a.py").write_text("import cv2\ncap = cv2.VideoCapture(0)\n")
    assert checker.check(repo) == ["core/a.py:2: own stream capture; use the base's frame source"]


def test_ignored_files_are_skipped_in_a_git_checkout(repo):
    generated = repo / "boards" / "recomputer_rk3588" / "rknnsite" / "rknnlite.py"
    generated.parent.mkdir()
    generated.write_text("x = 1\n")
    assert checker.check(repo)
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    assert checker.check(repo) == []
    (repo / "boards" / "recomputer_rk3588" / "main.py").write_text("x = 1\n")
    assert len(checker.check(repo)) == 1


@pytest.mark.parametrize("content", [None, "- a\n", "a: [\n", "devices: [1]\nmodels: x\n"])
def test_broken_project_file_is_reported(repo, content):
    project = repo / "project.yaml"
    project.unlink() if content is None else project.write_text(content)
    assert checker.check(repo)


def test_missing_board_and_license(repo):
    shutil.rmtree(repo / "boards")
    (repo / "LICENSE").unlink()
    errors = checker.check(repo)
    assert any("boards/recomputer_rk3588/ is missing" in e for e in errors)
    assert "LICENSE: missing or empty" in errors


@pytest.mark.parametrize("rel, code, expected", [
    ("boards/recomputer_rk3588/main.py", "x = 1\n", "configuration only"),
    ("boards/recomputer_rk3588/start.sh", "echo\n", "configuration only"),
    ("core/a.py", 'def f(name):\n    if name == "rknn":\n        pass\n', "core/a.py:2"),
    ("core/a.py", "import platform\nx = 1 if platform.machine() else 2\n", "core/a.py:2"),
    ("core/a.py", "from rknnlite.api import RKNNLite\n", "core/a.py:1"),
    ("core/a.py", 'TABLE = {"rk3588": 1}\n', "core/a.py:1"),
    ("core/a.cpp", "/* x\n */\n#ifdef USE_HAILO\n#endif\n", "core/a.cpp:3"),
    ("core/a.py", "def broken(:\n", "cannot parse"),
    ("core/a.py", "import cv2\ncap = cv2.VideoCapture(0)\n", "core/a.py:2: own stream capture"),
    ("backends/rknn/a.py", "from cv2 import VideoCapture as V\n", "own stream capture"),
    ("backends/rknn/a.py", 'PIPE = "rtspsrc location=x ! appsink"\n', "own stream capture"),
    ("backends/rknn/a.cpp", "cv::VideoCapture cap(url);\n", "own stream capture"),
])
def test_forbidden_code(repo, rel, code, expected):
    (repo / rel).write_text(code)
    assert any(expected in e for e in checker.check(repo))


@pytest.mark.parametrize("rel, code", [
    ("core/a.py", '"""Shared by rknn and jetson; no VideoCapture here."""\n# rk3588\nx = 1\n'),
    ("core/a.py", 'def f(s):\n    return s if s == "attribute" else "string"\n'),
    ("core/a.cpp", '// if (rknn) VideoCapture\nint f(int a) { if (a) return 1; return 0; }\n'),
    ("tools/a.py", "import cv2\ncap = cv2.VideoCapture('clip.mp4')\n"),
    ("backends/rknn/a.py", "from rknnlite.api import RKNNLite\n"),
])
def test_allowed_code(repo, rel, code):
    (repo / rel).parent.mkdir(exist_ok=True)
    (repo / rel).write_text(code)
    assert checker.check(repo) == []


def test_template_pipeline_crops_the_original_frame(monkeypatch):
    monkeypatch.syspath_prepend(str(TEMPLATE))
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    pipeline = load(TEMPLATE / "core" / "pipeline.py")

    class Frame:
        image = "full"

        def crop(self, box):
            return ("crop", box)

    class Backend:
        def infer(self, model_id, image):
            return (model_id, image)

    box = (0.1, 0.2, 0.3, 0.4)
    seen = []
    run = pipeline.Pipeline(Backend(), lambda out, frame: [box],
                            lambda out: seen.append(out) or {"text": "A"})
    assert run.process(Frame()) == {"items": [{"slot": 0, "box": list(box), "text": "A"}]}
    assert seen == [("recognizer", ("crop", box))]


@pytest.mark.parametrize("change, code", [
    ({}, 0),
    ({"score": 0.91}, 0),
    ({"timestamp": 9}, 0),
    ({"box": [10.8, 20]}, 0),
    ({"box": [12, 20]}, 1),
    ({"box": [10]}, 1),
    ({"score": 0.5}, 1),
    ({"score": True}, 1),
    ({"text": "B"}, 1),
    (None, 1),
])
def test_compare_samples(repo, tmp_path, change, code):
    compare = load(repo / "tests" / "compare_samples.py")
    want = {"text": "A", "score": 0.9, "box": [10, 20]}
    (compare.SAMPLES / "tolerance.json").write_text('{"absolute": 0.02, "fields": {"box": 1.0}}')
    sample = compare.SAMPLES / "one"
    sample.mkdir()
    (sample / "expected.json").write_text(json.dumps(want))
    if change is not None:
        (tmp_path / "one.json").write_text(json.dumps({**want, **change}))
    assert compare.main(tmp_path) == code


def test_compare_samples_needs_samples(repo, tmp_path):
    assert load(repo / "tests" / "compare_samples.py").main(tmp_path) == 1
