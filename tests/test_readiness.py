"""Unit tests for the readiness rules."""

import json
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import readiness  # noqa: E402

MODELS = {
    use: {
        "label": {"en": use, "zh": use},
        "commercial_use": use,
        "source": "https://example.com/LICENSE",
        "files": [f"{use}*"],
    }
    for use in readiness.COMMERCIAL_USE
}
FAMILIES = {"box_a": {"title": {"en": "Box A Series", "zh-hans": "Box A 系列"}}}


def preset(verified=None, options=()):
    return {
        "id": "box",
        "verified": verified or [],
        "device_groups": [
            {"options": [{"device_ref": r, "verified": ["hardware"] if ok else []} for r, ok in options]}
        ],
    }


def derive(p, *models, issues=(), optional=False):
    record = {"models": [{"id": m, "optional": optional} for m in models], "issues": list(issues)}
    return readiness.derive(p, record, MODELS, FAMILIES)


def kinds(value):
    return [r["kind"] for r in value["reasons"]]


def issue(level):
    both = {"en": "x", "zh": "甲"}
    return {"level": level, "text": both, "fix": both, "source": "a.md:1"}


def test_no_hardware_run_means_no_label():
    assert derive(preset(), "not_allowed") is None
    assert derive(preset(["deploy-smoke", "results"])) is None
    assert derive(preset(options=[("box_a", False)])) is None


def test_ready_needs_clear_licences_and_accepted_results():
    assert derive(preset(["hardware"])) == {"level": "ready", "reasons": []}
    assert derive(preset(["hardware", "results"]), "allowed")["level"] == "ready"
    value = derive(preset(["hardware"]), "allowed")
    assert (value["level"], kinds(value)) == ("pilot", ["results"])


@pytest.mark.parametrize(
    "use,optional,level",
    [
        ("paid_licence", False, "pilot"),
        ("unconfirmed", False, "pilot"),
        ("not_allowed", False, "demo"),
        ("not_allowed", True, "pilot"),
    ],
)
def test_licence_levels(use, optional, level):
    value = derive(preset(["hardware", "results"]), use, optional=optional)
    assert (value["level"], kinds(value)) == (level, ["licence"])


def test_a_run_on_some_devices_only_is_a_pilot():
    value = derive(preset(options=[("box_a", True), ("box_b", False)]))
    assert (value["level"], kinds(value)) == ("pilot", ["hardware"])
    assert value["reasons"][0]["text"] == "Only checked on Box A."
    assert value["reasons"][0]["text_i18n"]["zh"] == "只在 Box A 上验证过。"
    assert derive(preset(options=[("box_a", True), ("box_b", True)]))["level"] == "ready"


def test_when_most_devices_are_checked_the_unchecked_ones_are_named():
    value = derive(preset(options=[("box_a", True), ("box_b", True), ("box_c", False)]))
    assert (value["level"], kinds(value)) == ("pilot", ["hardware"])
    assert value["reasons"][0]["text"].startswith("Not checked yet on ")
    assert "box_c" in value["reasons"][0]["text"].lower().replace(" ", "_")
    assert "Box A" not in value["reasons"][0]["text"]


def test_worst_reason_wins_and_three_are_shown():
    value = derive(
        preset(options=[("box_a", True), ("box_b", False)]),
        "unconfirmed", "paid_licence",
        issues=[issue("pilot"), issue("demo")],
    )
    assert value["level"] == "demo"
    assert kinds(value) == ["issue", "issue", "licence"]


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "readiness").mkdir()
    (tmp_path / "readiness" / "models.yaml").write_text(yaml.safe_dump(MODELS), encoding="utf-8")
    (tmp_path / "readiness" / "demo.yaml").write_text("models: [{id: allowed}]\n", encoding="utf-8")
    (tmp_path / "spec").mkdir()
    (tmp_path / "spec" / "product-family-manifest.json").write_text(
        json.dumps({"families": FAMILIES}), encoding="utf-8"
    )
    sol = tmp_path / "solutions" / "demo"
    (sol / "devices").mkdir(parents=True)
    (sol / "devices" / "a.yaml").write_text("url: https://cdn.example/allowed_v1.onnx\n", encoding="utf-8")
    (sol / "solution.yaml").write_text(
        "id: demo\nintro:\n  tags: [a]\n  presets:\n    # first\n    - id: box  # keep\n"
        "      name: Box\n      verified: [hardware]\n      device_groups:\n        - id: box\n"
        "          options: []\n    - id: other\n      name: Other\n",
        encoding="utf-8",
    )
    return tmp_path


def test_write_then_check(repo):
    path = repo / "solutions" / "demo" / "solution.yaml"
    before = path.read_text(encoding="utf-8")
    assert readiness.main([], repo) == 1  # missing label
    assert readiness.main(["--write"], repo) == 0
    assert readiness.main([], repo) == 0
    written = path.read_text(encoding="utf-8")
    box, other = yaml.safe_load(written)["intro"]["presets"]
    assert box["readiness"]["level"] == "pilot"
    assert "readiness" not in other
    assert readiness.GENERATED.sub("", written) == before  # nothing else changed
    path.write_text(written.replace("level: pilot", "level: ready"), encoding="utf-8")
    assert readiness.main([], repo) == 1  # edited by hand
    path.write_text(written.replace("verified: [hardware]", "verified: []"), encoding="utf-8")
    assert readiness.main(["--write"], repo) == 0
    assert "readiness:" not in path.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "record,message",
    [
        (None, "readiness/demo.yaml is missing"),
        ("issues: []\n", "list every model"),
        ("models: []\n", "'allowed_v1.onnx' is not covered"),
        ("models: [{id: nope}]\n", "'nope' is not in readiness/models.yaml"),
        ("models: [{id: allowed, presets: [nope]}]\n", "preset 'nope' does not exist"),
        ("models: [{id: allowed}]\nissues: [{level: ready}]\n", "an issue needs"),
        ("models: [{id: allowed}]\nhardware_runs: [{device: x}]\n", "a hardware run needs a source"),
    ],
)
def test_incomplete_records_fail(repo, capsys, record, message):
    path = repo / "readiness" / "demo.yaml"
    path.unlink() if record is None else path.write_text(record, encoding="utf-8")
    assert readiness.main([], repo) == 1
    assert message in capsys.readouterr().out


def test_allowed_needs_a_source():
    broken = {"m": {"label": {"en": "a", "zh": "甲"}, "commercial_use": "allowed"}}
    assert "needs a source URL" in readiness.check_models(broken)[0]


def test_only_complete_model_file_names_count(tmp_path):
    (tmp_path / "devices").mkdir()
    (tmp_path / "devices" / "a.yaml").write_text(
        "# old: gone.onnx\n"
        "a: docker-compose.rknn.yml\n"
        "b: /models/$NAME.onnx and ${NAME}.fp16.rknn and *.hef\n"
        "c: /opt/models/real-1.0.rk3588.rknn, then quit.\n",
        encoding="utf-8",
    )
    assert list(readiness.model_files(tmp_path)) == ["real-1.0.rk3588.rknn"]
