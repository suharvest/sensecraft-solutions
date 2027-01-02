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


@pytest.fixture(autouse=True)
def no_git_hook_env(monkeypatch):
    """Git hooks export GIT_DIR and friends; left set, `git init` and `git remote add`
    in a test would act on the repository running the hook."""
    for var in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        monkeypatch.delenv(var, raising=False)


@pytest.fixture
def repo(tmp_path):
    """The template with every placeholder filled in."""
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


# --- Stage 1 W1-2: --scope code-only, vision_base collision, NPU_CORE_0 AST, count-based baseline ---

def _make_standalone_repo(tmp_path: Path, name: str = "app") -> Path:
    root = tmp_path / name
    root.mkdir()
    (root / "LICENSE").write_text("Apache License 2.0\n", encoding="utf-8")
    (root / "backends").mkdir()
    (root / "ui").mkdir()
    (root / "tests").mkdir()
    (root / "tools").mkdir()
    return root


def _write_baseline(path: Path, entries: list[dict]) -> Path:
    path.write_text(json.dumps({"schema_version": 1, "entries": entries}, indent=2), encoding="utf-8")
    return path


def test_code_only_scope_skips_project_yaml_and_checks_license(tmp_path):
    root = _make_standalone_repo(tmp_path)
    assert checker.check(root, scope="code-only", repo_id="Seeed-Solution/fire-smoke-vision") == []
    # Default full scope still requires project.yaml
    assert any("project.yaml: missing" in e for e in checker.check(root))
    # Empty LICENSE fails code-only
    (root / "LICENSE").write_text("   \n", encoding="utf-8")
    assert checker.check(root, scope="code-only", repo_id="Seeed-Solution/fire-smoke-vision") == [
        "LICENSE: missing or empty"
    ]


def test_vision_base_collision_blocked(tmp_path):
    root = _make_standalone_repo(tmp_path)
    (root / "vision_base").mkdir()
    (root / "vision_base" / "__init__.py").write_text("", encoding="utf-8")
    # Blocked even with self-declared files
    errs = checker.check(root, scope="code-only", repo_id="Seeed-Solution/fire-smoke-vision")
    assert errs == ["vision_base/: collides with the vision-base package; depend on a pinned release"]
    # No identity makes it acceptable
    for repo_id in ("Seeed-Solution/retail-vision", "Seeed-Solution/vision-base", None):
        assert checker.check(root, scope="code-only", repo_id=repo_id) == errs

    # Nested subpackage pkg/vision_base/__init__.py is also blocked
    shutil.rmtree(root / "vision_base")
    nested = root / "pkg" / "vision_base"
    nested.mkdir(parents=True)
    (nested / "__init__.py").write_text("", encoding="utf-8")
    errs_nested = checker.check(root, scope="code-only", repo_id="Seeed-Solution/violence-vision")
    assert errs_nested == ["pkg/vision_base/: collides with the vision-base package; depend on a pinned release"]


IDENTITIES = ("Seeed-Solution/retail-vision", None, "Seeed-Solution/fire-smoke-vision")


@pytest.mark.parametrize("repo_id", IDENTITIES)
@pytest.mark.parametrize("top", ["third_party", "tests", "tools", "training"])
def test_vision_base_copy_in_offline_directory_is_rejected(tmp_path, top, repo_id):
    root = _make_standalone_repo(tmp_path)
    copy = root / top / "vision_base"
    copy.mkdir(parents=True)
    (copy / "__init__.py").write_text("", encoding="utf-8")
    # The capture rule keeps ignoring these directories
    (root / top / "grab.py").write_text("import cv2\ncv2.VideoCapture(0)\n", encoding="utf-8")
    assert checker.check(root, scope="code-only", repo_id=repo_id) == [
        f"{top}/vision_base/: collides with the vision-base package; depend on a pinned release"]


@pytest.mark.parametrize("repo_id", IDENTITIES)
def test_former_frozen_copy_is_rejected(tmp_path, capsys, repo_id):
    """retail-vision was exempt here until its in-tree base was deleted."""
    root = _make_standalone_repo(tmp_path).rename(tmp_path / "retail-vision")
    copy = root / "core-py" / "vision_base"
    copy.mkdir(parents=True)
    (copy / "__init__.py").write_text("", encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "remote", "add", "origin",
                    "https://github.com/Seeed-Solution/retail-vision.git"], check=True)
    assert checker.main(["--scope", "code-only", "--repo-id", repo_id or "", str(root)]) == 1
    assert capsys.readouterr().out == (
        "FAIL core-py/vision_base/: collides with the vision-base package; depend on a pinned release\n")


def test_native_base_copy_is_rejected_for_its_capture_code(tmp_path):
    root = _make_standalone_repo(tmp_path)
    source = root / "core-cpp" / "vb" / "src" / "gst_source.cpp"
    source.parent.mkdir(parents=True)
    source.write_text('auto p = "rtspsrc location=x ! fakesink";\n', encoding="utf-8")
    assert checker.check(root, scope="code-only", repo_id="Seeed-Solution/retail-vision") == [
        "core-cpp/vb/src/gst_source.cpp:1: own stream capture; use the base's frame source"]


@pytest.mark.parametrize("repo_id", IDENTITIES)
def test_layout_after_the_split_passes(tmp_path, repo_id):
    """What stays when the base is deleted: shared fixtures, vendored headers, a pinned dependency."""
    root = _make_standalone_repo(tmp_path).rename(tmp_path / "retail-vision")
    for path, text in {
        "core-py/retail_core/vb_app.py": "from vision_base.hooks import App\n",
        "core-cpp/third_party/nlohmann/json.hpp": "#pragma once\n",
        "contracts/fixtures/vb/letterbox_cases.json": "{}\n",
        "pyproject.toml": '[project]\ndependencies = ["vision-base @ git+https://github.com/'
                          'Seeed-Solution/vision-base@v0.2.1#subdirectory=core-py"]\n',
    }.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")
    assert checker.check(root, scope="code-only", repo_id=repo_id) == []


@pytest.mark.parametrize("rel, code", [
    ("backends/rknn_yolo.py", "rknn.init_runtime(core_mask=1)\n"),
    ("backends/rknn_yolo.py", "rknn.init_runtime(core_mask=0x1)\n"),
    ("backends/rknn_yolo.py", "import rknnlite.api as r\nrknn.init_runtime(core_mask=r.RKNNLite.NPU_CORE_0)\n"),
    ("backends/rknn_yolo.py", "from rknnlite.api import RKNNLite as R\nm = R.NPU_CORE_0\nrknn.init_runtime(core_mask=m)\n"),
    ("backends/rknn_yolo.py", "rknn.init_runtime(None, None, False, 1)\n"),
    ("backends/rknn_yolo.py", "from rknnlite.api import RKNNLite\nrknn.init_runtime(None, None, False, RKNNLite.NPU_CORE_0)\n"),
    ("ui/server.py", "def start(rknn):\n    m = 1\n    rknn.init_runtime(core_mask=m)\n"),
    ("ui/server.py", "def start(rknn):\n    m = 1\n    rknn.init_runtime(None, None, False, m)\n"),
    ("ui/server.py", "MASK = 0x1\ndef start(rknn):\n    rknn.init_runtime(core_mask=MASK)\n"),
])
def test_npu_core_0_hardcoding_rejected_in_production_paths(tmp_path, rel, code):
    root = _make_standalone_repo(tmp_path)
    (root / rel).write_text(code, encoding="utf-8")
    errs = checker.check(root, scope="code-only", repo_id="Seeed-Solution/fire-smoke-vision")
    assert any("NPU_CORE_0" in e and rel in e for e in errs), errs


def test_npu_core_0_allows_mapping_table_dynamic_mask_and_offline_dirs(tmp_path):
    root = _make_standalone_repo(tmp_path)
    # Mapping table + dynamic resolution + safe positional core_mask=0/3 -> PASS
    (root / "backends" / "rknn_common.py").write_text(
        '_TOKEN_TO_ATTR = {"0": ("NPU_CORE_0", 1), "0_1": ("NPU_CORE_0_1", 3)}\n'
        'def init_rt(rknn, core_mask):\n'
        '    mask = resolve_mask(core_mask)\n'
        '    rknn.init_runtime(core_mask=mask)\n'
        '    rknn.init_runtime(core_mask=0)\n'
        '    rknn.init_runtime(core_mask=3)\n'
        '    rknn.init_runtime(None, None, False, 0)\n'
        '    rknn.init_runtime(None, None, False, mask)\n',
        encoding="utf-8",
    )
    # Offline dirs (tests/ and tools/) allowed to use NPU_CORE_0 and VideoCapture -> PASS
    (root / "tests" / "test_offline.py").write_text(
        "import cv2\ncap = cv2.VideoCapture(0)\nrknn.init_runtime(core_mask=1)\n",
        encoding="utf-8",
    )
    (root / "tools" / "bench.py").write_text(
        "import cv2\ncap = cv2.VideoCapture('clip.mp4')\nrknn.init_runtime(core_mask=RKNNLite.NPU_CORE_0)\n",
        encoding="utf-8",
    )
    assert checker.check(root, scope="code-only", repo_id="Seeed-Solution/fire-smoke-vision") == []

    # Same single-core hardcoding or VideoCapture placed into production ui/server.py -> FAIL
    (root / "ui" / "server.py").write_text(
        "import cv2\ncap = cv2.VideoCapture(0)\nrknn.init_runtime(core_mask=1)\n",
        encoding="utf-8",
    )
    errs = checker.check(root, scope="code-only", repo_id="Seeed-Solution/fire-smoke-vision")
    assert any("ui/server.py:2:" in e and "own stream capture" in e for e in errs)
    assert any("ui/server.py:3:" in e and "NPU_CORE_0" in e for e in errs)


def test_count_based_baseline_reconciliation_and_monotonic_ratchet(tmp_path):
    root = _make_standalone_repo(tmp_path)
    src = root / "backends" / "sources.py"
    src.write_text("import cv2\ncap = cv2.VideoCapture(0)\n", encoding="utf-8")

    # Without baseline -> FAIL
    errs = checker.check(root, scope="code-only", repo_id="Seeed-Solution/fire-smoke-vision")
    assert errs == ["backends/sources.py:2: own stream capture; use the base's frame source"]

    # With exact count=1 baseline -> PASS
    base_b = _write_baseline(
        tmp_path / "base.json",
        [{"rule": "capture", "path": "backends/sources.py", "symbol": "VideoCapture", "max_count": 1}],
    )
    cand_b = _write_baseline(
        tmp_path / "cand.json",
        [{"rule": "capture", "path": "backends/sources.py", "symbol": "VideoCapture", "max_count": 1}],
    )
    assert checker.check(
        root,
        scope="code-only",
        repo_id="Seeed-Solution/fire-smoke-vision",
        baseline=cand_b,
        base_baseline=base_b,
    ) == []

    # Second cv2.VideoCapture call in the SAME file -> FAIL (actual=2 > max_count=1)
    src.write_text("import cv2\ncap1 = cv2.VideoCapture(0)\ncap2 = cv2.VideoCapture(1)\n", encoding="utf-8")
    errs_2nd = checker.check(
        root,
        scope="code-only",
        repo_id="Seeed-Solution/fire-smoke-vision",
        baseline=cand_b,
        base_baseline=base_b,
    )
    assert any("count for VideoCapture is 2, exceeds baseline max_count=1" in e for e in errs_2nd)

    # Candidate tries to inflate max_count from 1 to 2 -> FAIL ratchet
    cand_inflated = _write_baseline(
        tmp_path / "cand_inflated.json",
        [{"rule": "capture", "path": "backends/sources.py", "symbol": "VideoCapture", "max_count": 2}],
    )
    errs_inflate = checker.check(
        root,
        scope="code-only",
        repo_id="Seeed-Solution/fire-smoke-vision",
        baseline=cand_inflated,
        base_baseline=base_b,
    )
    assert any("max_count increased from 1 to 2" in e for e in errs_inflate)

    # Removing VideoCapture makes baseline entry stale -> FAIL until removed
    src.write_text("# migrated to vision-base\n", encoding="utf-8")
    errs_stale = checker.check(
        root,
        scope="code-only",
        repo_id="Seeed-Solution/fire-smoke-vision",
        baseline=cand_b,
        base_baseline=base_b,
    )
    assert any("stale entry" in e and "actual_count=0" in e for e in errs_stale)

    # Shrinking baseline to empty entries -> PASS
    cand_empty = _write_baseline(tmp_path / "cand_empty.json", [])
    assert checker.check(
        root,
        scope="code-only",
        repo_id="Seeed-Solution/fire-smoke-vision",
        baseline=cand_empty,
        base_baseline=base_b,
    ) == []

    # Attempting to restore deleted entry against shrunken base -> FAIL
    src.write_text("import cv2\ncap = cv2.VideoCapture(0)\n", encoding="utf-8")
    errs_restore = checker.check(
        root,
        scope="code-only",
        repo_id="Seeed-Solution/fire-smoke-vision",
        baseline=cand_b,
        base_baseline=cand_empty,
    )
    assert any("new entry" in e and "forbidden" in e for e in errs_restore)


def test_baseline_rejects_vision_base_rule_and_duplicates(tmp_path):
    root = _make_standalone_repo(tmp_path)
    bad_rule = _write_baseline(
        tmp_path / "bad_rule.json",
        [{"rule": "vision_base_collision", "path": "vision_base/", "symbol": "vision_base", "max_count": 1}],
    )
    errs = checker.check(root, scope="code-only", baseline=bad_rule)
    assert any("non-allowlistable rule" in e for e in errs)

    dup = _write_baseline(
        tmp_path / "dup.json",
        [
            {"rule": "capture", "path": "backends/sources.py", "symbol": "VideoCapture", "max_count": 1},
            {"rule": "capture", "path": "backends/sources.py", "symbol": "VideoCapture", "max_count": 1},
        ],
    )
    errs_dup = checker.check(root, scope="code-only", baseline=dup)
    assert any("duplicate baseline key" in e for e in errs_dup)
