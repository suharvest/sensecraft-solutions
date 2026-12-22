"""Positive and negative cases for the content-consistency lint."""
from __future__ import annotations

import importlib.util
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "lint_content_consistency", ROOT / "scripts" / "ci" / "lint_content_consistency.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
sys.modules[SPEC.name] = MODULE  # dataclasses resolve their module by name
SPEC.loader.exec_module(MODULE)

SOLUTION = """\
id: demo
intro:
  summary: Detects defects on the line.
  summary_i18n:
    zh: 检测产线缺陷。
  stats:
    estimated_time: 40min
  device_catalog:
    recomputer_j40:
      purchase:
        require:
          module: [orin_nx_16]
  presets:
    - id: cabinet
      name: reComputer Industrial J (Orin NX 16GB)
      device_groups:
        - id: compute
          options:
            - device_ref: recomputer_j40
"""
MANIFEST = {
    "families": {
        "recomputer_j40": {"axes": {"form": {"values": ["industrial", "super"]}}},
        "recomputer_j50": {"axes": {"form": {"values": ["mini", "robotics"]}}},
        "epaper_raw_panel": {"axes": {"form": {"values": ["flexible", "standard"]}}},
    }
}


def write(tmp_path: pathlib.Path, rel: str, text: str) -> pathlib.Path:
    path = tmp_path / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


@pytest.fixture()
def repo(tmp_path: pathlib.Path) -> pathlib.Path:
    write(tmp_path, "spec/product-family-manifest.json", json.dumps(MANIFEST))
    write(tmp_path, "solutions/demo/solution.yaml", SOLUTION)
    write(tmp_path, "solutions/demo/guide.md", "## Preset: Orin {#orin}\n\n## Step 1: Deploy {#deploy}\n\nAllow about 10 minutes.\n")
    return tmp_path


def rules(root: pathlib.Path) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for finding in MODULE.collect(root):
        out.setdefault(finding.rule, []).append(finding.key)
    return out


def test_industrial_preset_without_industrial_form_is_flagged(repo: pathlib.Path) -> None:
    assert rules(repo)["industrial-preset-form"] == ["cabinet:recomputer_j40"]


def test_industrial_preset_requiring_industrial_form_passes(repo: pathlib.Path) -> None:
    text = SOLUTION.replace("module: [orin_nx_16]", "module: [orin_nx_16]\n          form: [industrial]")
    write(repo, "solutions/demo/solution.yaml", text)
    assert "industrial-preset-form" not in rules(repo)


def test_industrial_preset_ignores_families_without_industrial_form(repo: pathlib.Path) -> None:
    text = SOLUTION.replace("recomputer_j40", "epaper_raw_panel")
    write(repo, "solutions/demo/solution.yaml", text)
    assert "industrial-preset-form" not in rules(repo)


@pytest.mark.parametrize(
    "line",
    [
        "Budget: a first deployment takes about 20 minutes.",
        "首次部署预留约 **20 分钟**。",
        "Allow **60 minutes** for a first deploy.",
    ],
)
def test_total_duration_must_match_estimated_time(repo: pathlib.Path, line: str) -> None:
    write(repo, "solutions/demo/description.md", line + "\n")
    assert len(rules(repo)["duration-claim"]) == 1


@pytest.mark.parametrize(
    "line",
    [
        "A first deployment takes about 40 minutes.",
        "首次部署约 30–60 分钟。",
        "| Preset | Time |\n|---|---|\n| Orin | first deploy takes 5 minutes |",
    ],
)
def test_matching_or_per_preset_durations_pass(repo: pathlib.Path, line: str) -> None:
    write(repo, "solutions/demo/description.md", line + "\n")
    assert "duration-claim" not in rules(repo)


def test_step_longer_than_total_is_flagged(repo: pathlib.Path) -> None:
    write(repo, "solutions/demo/guide.md", "## Step 1: Pull {#pull}\n\nThe download can take 15-60 minutes.\n")
    assert rules(repo)["step-duration-exceeds"] == ["step:take 15-60 minutes"]


def test_valid_total_range_under_step_does_not_trigger_step_duration_exceeds(repo: pathlib.Path) -> None:
    write(
        repo,
        "solutions/demo/guide.md",
        "## Step 1: Setup {#setup}\n\n"
        "A first deployment takes 30–60 minutes.\n"
        "首次部署约 30–60 分钟。\n",
    )
    found = rules(repo)
    assert "duration-claim" not in found
    assert "step-duration-exceeds" not in found

    write(
        repo,
        "solutions/demo/guide.md",
        "## Step 1: Setup {#setup}\n\n"
        "A first deployment takes 30–60 minutes. Pulling weights takes 50 minutes.\n",
    )
    found = rules(repo)
    assert "duration-claim" not in found
    assert found["step-duration-exceeds"] == ["step:takes 50 minutes"]


def test_missing_and_invalid_estimated_time(repo: pathlib.Path) -> None:
    write(repo, "solutions/demo/solution.yaml", SOLUTION.replace("    estimated_time: 40min\n", ""))
    assert rules(repo)["estimated-time-missing"] == ["estimated_time"]

    write(repo, "solutions/demo/solution.yaml", SOLUTION.replace("40min", "40minimum"))
    assert rules(repo)["estimated-time-missing"] == ["estimated_time"]

    write(repo, "solutions/demo/solution.yaml", SOLUTION.replace("40min", "40 MIN"))
    assert "estimated-time-missing" not in rules(repo)

    write(repo, "solutions/demo/solution.yaml", SOLUTION.replace("40min", "1h"))
    assert "estimated-time-missing" not in rules(repo)
    assert MODULE.estimated_minutes(MODULE.load_solution(repo / "solutions/demo")) == 60


@pytest.mark.parametrize(
    "line",
    [
        "1. The model file is not on the CDN: place `model.onnx` at `~/models/` on the device.",
        "- 原型库需手工拷到设备。",
        "- The ONNX copied onto the device by hand.",
        "Copy model.onnx to the device by hand.",
        "Place yolox_tiny.hef at ~/models/ on the device by hand.",
        "Put firmware.bin into /opt/app by hand.",
        "- 部署前手工把 `model.onnx` 放到设备的 `~/models/`。",
        "Copy model.onnx by hand. See [troubleshooting](faq.md).",
        "Copy model.onnx by hand, see [troubleshooting](faq.md).",
        "Copy model.onnx by hand, see [troubleshooting](https://wiki.seeedstudio.com/faq).",
    ],
)
def test_manual_asset_without_source_is_flagged(repo: pathlib.Path, line: str) -> None:
    write(repo, "solutions/demo/guide_zh.md", line + "\n")
    assert len(rules(repo)["manual-asset-no-source"]) == 1


@pytest.mark.parametrize(
    "line",
    [
        "1. The model is not on the CDN: download it from https://example.org/model.onnx and place it.",
        "- 原型库需手工拷到设备，见 [模型下载](docs/models.md)。",
        "| `docker compose` not found | Install `docker-compose-plugin` by hand. |",
        "Pose the arm by hand, then click Observe.",
        "Place the camera by hand.",
        "Put the sensor into the enclosure by hand.",
        "Copy the repo. Then pose the arm by hand.",
        "Copy the model by hand from `assets/weights/`.",
        "Copy model.onnx from assets/models/model.onnx to the device by hand.",
        "Copy model.onnx from /opt/models/model.onnx to the device by hand.",
        "Copy model.onnx by hand from C:/models/model.onnx.",
        "- 从 `assets/weights/` 手工拷到设备。",
    ],
)
def test_manual_asset_with_source_or_unrelated_passes(repo: pathlib.Path, line: str) -> None:
    write(repo, "solutions/demo/guide.md", line + "\n")
    assert "manual-asset-no-source" not in rules(repo)


def test_internal_only_guide_needs_summary_disclosure(repo: pathlib.Path) -> None:
    write(repo, "solutions/demo/guide.md", "- **Usage limits:** Internal validation only.\n")
    assert sorted(rules(repo)["restriction-not-in-summary"]) == ["summary", "summary_i18n.zh"]
    text = SOLUTION.replace("Detects defects on the line.", "Evaluation demo; retrain before production.")
    text = text.replace("检测产线缺陷。", "算法评估演示，商用前请重训。")
    write(repo, "solutions/demo/solution.yaml", text)
    assert "restriction-not-in-summary" not in rules(repo)


def test_restriction_in_table_unrelated_internal_and_empty_summary(repo: pathlib.Path) -> None:
    # Table rows must still trigger restriction-not-in-summary
    write(repo, "solutions/demo/guide.md", "| Field | Note |\n|---|---|\n| Usage | Internal validation only |\n")
    assert sorted(rules(repo)["restriction-not-in-summary"]) == ["summary", "summary_i18n.zh"]

    # Unrelated or contradictory commercial/production wording must not satisfy disclosure
    for en_text, zh_text in [
        ("Monitors internal temperature.", "内部温度监测。"),
        ("Monitors internal users.", "监控内部用户。"),
        ("Production quality evaluation for factories.", "评估生产线质量。"),
        ("No retraining required for production.", "无需重训，适用于内部测试和商业部署。"),
        ("Ready for internal use and commercial deployment.", "可直接商用和商业部署。"),
    ]:
        unrelated = SOLUTION.replace("Detects defects on the line.", en_text)
        unrelated = unrelated.replace("检测产线缺陷。", zh_text)
        write(repo, "solutions/demo/solution.yaml", unrelated)
        assert sorted(rules(repo)["restriction-not-in-summary"]) == ["summary", "summary_i18n.zh"]

    # Empty summaries must not silently pass
    empty_summary = SOLUTION.replace("Detects defects on the line.", '""').replace("检测产线缺陷。", '""')
    write(repo, "solutions/demo/solution.yaml", empty_summary)
    assert sorted(rules(repo)["restriction-not-in-summary"]) == ["summary", "summary_i18n.zh"]

    # Pure English solution without zh docs or summary_i18n.zh only checks summary
    en_only = SOLUTION.replace("  summary_i18n:\n    zh: 检测产线缺陷。\n", "")
    write(repo, "solutions/demo/solution.yaml", en_only)
    assert rules(repo)["restriction-not-in-summary"] == ["summary"]


def test_relative_link_targets(repo: pathlib.Path) -> None:
    write(repo, "README.md", "root readme\n")
    write(repo, "solutions/demo/gallery/ok.png", "")
    write(repo, "solutions/demo/gallery/setup guide.png", "")
    write(repo, "solutions/demo/assets/evidence/log.txt", "ok")
    write(
        repo,
        "solutions/demo/description.md",
        "![ok](gallery/ok.png) ![encoded](gallery/setup%20guide.png) "
        "[dir](assets/evidence/) ![dir-img](assets/evidence/) "
        "[![badge](https://cdn.seeed.cc/a)](missing.md) "
        "[file-slash](guide.md/) [escape](../../README.md) ![gone](gallery/gone.png) "
        "[site](/solutions/x) [web](https://a.test/b.png)\n"
        "```\n[not a link](gallery/in-code.png)\n```\n",
    )
    assert sorted(rules(repo)["relative-link-target"]) == [
        "link:../../README.md",
        "link:assets/evidence/",
        "link:gallery/gone.png",
        "link:guide.md/",
        "link:missing.md",
    ]


def test_tool_name_and_zh_terms(repo: pathlib.Path) -> None:
    write(
        repo,
        "solutions/demo/description_zh.md",
        "请用solutionctl部署。本参考设计提供三个预设。阈值为预设值。\n",
    )
    found = rules(repo)
    assert len(found["tool-name"]) == 1
    assert sorted(k.split(":")[0] for k in found["zh-term"]) == ["三个预设", "参考设计"]


def test_ratchet_steps_multiplicity_and_reintroduction(repo: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    baseline = repo / "baseline.json"
    write(
        repo,
        "solutions/demo/guide.md",
        "## Preset: A {#preset_a}\n\n"
        "## Step 1: Deploy A {#step_a}\n\n"
        "First startup takes 50 minutes.\n"
        "First startup takes 50 minutes.\n\n"
        "## Preset: B {#preset_b}\n\n"
        "## Step 1: Deploy B {#step_b}\n\n"
        "First startup takes 50 minutes.\n",
    )
    findings = [f for f in MODULE.collect(repo) if f.rule == "step-duration-exceeds"]
    assert [f.fingerprint for f in findings] == [
        "solutions/demo/guide.md|preset_a/step_a|step:takes 50 minutes",
        "solutions/demo/guide.md|preset_a/step_a|step:takes 50 minutes#2",
        "solutions/demo/guide.md|preset_b/step_b|step:takes 50 minutes",
    ]

    assert MODULE.run(repo, baseline) == 1
    assert MODULE.run(repo, baseline, update=True) == 0
    assert MODULE.run(repo, baseline) == 0

    # Adding the same violation in a third step must fail even though identical text is baselined elsewhere
    write(
        repo,
        "solutions/demo/guide.md",
        (repo / "solutions/demo/guide.md").read_text(encoding="utf-8")
        + "\n## Preset: C {#preset_c}\n\n## Step 1: Deploy C {#step_c}\n\nFirst startup takes 50 minutes.\n",
    )
    assert MODULE.run(repo, baseline) == 1
    assert "step-duration-exceeds" in capsys.readouterr().out

    # Adding a 3rd duplicate inside the same step must also fail via multiplicity
    write(
        repo,
        "solutions/demo/guide.md",
        "## Preset: A {#preset_a}\n\n"
        "## Step 1: Deploy A {#step_a}\n\n"
        "First startup takes 50 minutes.\n"
        "First startup takes 50 minutes.\n"
        "First startup takes 50 minutes.\n\n"
        "## Preset: B {#preset_b}\n\n"
        "## Step 1: Deploy B {#step_b}\n\n"
        "First startup takes 50 minutes.\n",
    )
    assert MODULE.run(repo, baseline) == 1


    # Moving a violation between two targets in the same step must fail the ratchet
    write(
        repo,
        "solutions/demo/guide.md",
        "## Preset: A {#preset_a}\n\n"
        "## Step 1: Deploy A {#step_a}\n\n"
        "### Target {#target_remote type=remote}\n\n"
        "First startup takes 50 minutes.\n\n"
        "### Target {#target_local type=local}\n\n"
        "Allow about 10 minutes.\n",
    )
    assert MODULE.run(repo, baseline, update=True) == 0
    write(
        repo,
        "solutions/demo/guide.md",
        "## Preset: A {#preset_a}\n\n"
        "## Step 1: Deploy A {#step_a}\n\n"
        "### Target {#target_remote type=remote}\n\n"
        "Allow about 10 minutes.\n\n"
        "### Target {#target_local type=local}\n\n"
        "First startup takes 50 minutes.\n",
    )
    assert MODULE.run(repo, baseline) == 1


def test_malformed_inputs_report_clean_error(repo: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    bad_baseline = repo / "bad_baseline.json"
    for bad_payload in (
        {"rules": {"tool-name": None}},
        {"rules": None},
        {"rules": {"tool-nam": []}},
    ):
        bad_baseline.write_text(json.dumps(bad_payload), encoding="utf-8")
        assert MODULE.main([str(repo), "--baseline", str(bad_baseline)]) == 2
        assert "invalid baseline JSON" in capsys.readouterr().err

    write(repo, "solutions/demo/solution.yaml", "id: demo\nintro: [invalid]\n")
    assert MODULE.collect(repo)  # non-mapping intro does not raise AttributeError

    for bad_manifest in (
        {"families": [{"id": []}]},
        {"families": {"recomputer_j40": {"axes": {"form": {"values": [None, {}]}}}}},
    ):
        write(repo, "spec/product-family-manifest.json", json.dumps(bad_manifest))
        assert MODULE.main([str(repo)]) == 2
        assert "invalid product-family manifest" in capsys.readouterr().err

    write(repo, "spec/product-family-manifest.json", "{not-json")
    assert MODULE.main([str(repo)]) == 2
    assert "invalid product-family manifest" in capsys.readouterr().err


def test_repository_has_no_new_violations() -> None:
    assert MODULE.run(ROOT, MODULE.BASELINE_PATH) == 0
