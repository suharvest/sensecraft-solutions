"""Regression tests for ``parse_guide_multilang`` / ``parse_guide_pair``.

Ensures step-level metadata flags (``verify_override`` and
``target_inherit_from``) survive multilingual merging instead of being
silently reset to defaults.
"""

from __future__ import annotations

from pathlib import Path

from sensecraft_solution_spec import markdown_parser as mp

REPO_ROOT = Path(__file__).resolve().parents[3]


def _register_test_types() -> None:
    mp.register_step_type_provider(
        lambda: {"docker_deploy", "manual", "web_dashboard"}
    )


def test_parse_guide_multilang_preserves_target_inherit_from_and_verify_override():
    _register_test_types()

    en_guide = """## Preset: Demo {#demo}

## Step 1: Deploy Speech {#speech type=docker_deploy required=true config=devices/speech.yaml}

Deploy speech stack.

### Target {#local type=local config=devices/speech.yaml default=true}

Run locally.

### Target {#remote type=remote config=devices/speech.yaml}

Run remotely.

## Step 2: Deploy App {#app type=docker_deploy required=true config=devices/app.yaml target_inherit_from=speech}

Deploy app following speech target.

### Target {#app_local type=local config=devices/app.yaml default=true}

Run locally.

### Target {#app_remote type=remote config=devices/app.yaml}

Run remotely.

## Step 3: Manual Check {#check type=manual required=true verify=true config=devices/check.yaml}

Confirm audio output.
"""

    zh_guide = """## 套餐: 演示 {#demo}

## 步骤 1: 部署语音服务 {#speech type=docker_deploy required=true config=devices/speech.yaml}

部署语音服务。

### 部署目标 {#local type=local config=devices/speech.yaml default=true}

本地运行。

### 部署目标 {#remote type=remote config=devices/speech.yaml}

远程运行。

## 步骤 2: 部署应用 {#app type=docker_deploy required=true config=devices/app.yaml target_inherit_from=speech}

跟随语音服务目标部署应用。

### 部署目标 {#app_local type=local config=devices/app.yaml default=true}

本地运行。

### 部署目标 {#app_remote type=remote config=devices/app.yaml}

远程运行。

## 步骤 3: 手动验证 {#check type=manual required=true verify=true config=devices/check.yaml}

确认语音输出。
"""

    merged, validation = mp.parse_guide_pair(en_guide, zh_guide)
    assert validation.valid, validation.errors
    assert len(merged.presets) == 1

    steps = {step.id: step for step in merged.presets[0].steps}
    assert steps["speech"].target_inherit_from is None
    assert steps["speech"].verify_override is False

    assert steps["app"].target_inherit_from == "speech"
    assert steps["app"].verify_override is False

    assert steps["check"].target_inherit_from is None
    assert steps["check"].verify_override is True


def test_parse_guide_multilang_real_reachy_solution_preserves_target_inherit_from():
    _register_test_types()

    sol_dir = REPO_ROOT / "solutions" / "reachy_claw_voice_robot"
    en_content = (sol_dir / "guide.md").read_text(encoding="utf-8")
    zh_content = (sol_dir / "guide_zh.md").read_text(encoding="utf-8")

    merged, validation = mp.parse_guide_pair(en_content, zh_content)
    assert validation.valid, validation.errors

    found = {
        (preset.id, step.id): step.target_inherit_from
        for preset in merged.presets
        for step in preset.steps
        if step.target_inherit_from is not None
    }
    assert found == {
        ("jetson", "edge_llm_service"): "speech_service",
        ("jetson", "reachy_deploy"): "speech_service",
        ("r2000_hailo", "reachy_hailo_deploy"): "hailo_speech_service",
        ("cm4", "reachy_cm4_deploy"): "cm4_speech_service",
    }
