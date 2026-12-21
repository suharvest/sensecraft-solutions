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
MANIFEST = {"families": {"recomputer_j40": {"axes": {"form": {"values": ["industrial", "super"]}}}}}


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


def test_missing_estimated_time(repo: pathlib.Path) -> None:
    write(repo, "solutions/demo/solution.yaml", SOLUTION.replace("    estimated_time: 40min\n", ""))
    assert rules(repo)["estimated-time-missing"] == ["estimated_time"]


@pytest.mark.parametrize(
    "line",
    [
        "1. The model file is not on the CDN: place `model.onnx` at `~/models/` on the device.",
        "- 原型库需手工拷到设备。",
        "- The ONNX copied onto the device by hand.",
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


def test_relative_link_targets(repo: pathlib.Path) -> None:
    write(repo, "solutions/demo/gallery/ok.png", "")
    write(repo, "solutions/demo/description.md",
          "![ok](gallery/ok.png) ![gone](gallery/gone.png) [site](/solutions/x) [web](https://a.test/b.png)\n"
          "```\n[not a link](gallery/in-code.png)\n```\n")
    assert rules(repo)["relative-link-target"] == ["link:gallery/gone.png"]


def test_tool_name_and_zh_terms(repo: pathlib.Path) -> None:
    write(repo, "solutions/demo/description_zh.md",
          "用 solutionctl 部署。本参考设计提供三个预设。阈值为预设值。\n")
    found = rules(repo)
    assert len(found["tool-name"]) == 1
    assert sorted(k.split(":")[0] for k in found["zh-term"]) == ["三个预设", "参考设计"]


def test_ratchet(repo: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    baseline = repo / "baseline.json"
    assert MODULE.run(repo, baseline) == 1
    assert MODULE.run(repo, baseline, update=True) == 0
    assert MODULE.run(repo, baseline) == 0
    write(repo, "solutions/demo/description.md", "Install sensecraft-engine first.\n")
    assert MODULE.run(repo, baseline) == 1
    assert "tool-name" in capsys.readouterr().out


def test_repository_has_no_new_violations() -> None:
    assert MODULE.run(ROOT, MODULE.BASELINE_PATH) == 0
