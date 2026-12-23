"""Regression tests for ``parse_guide_multilang`` / ``parse_guide_pair``.

Ensures step-level metadata flags (``verify_override`` and
``target_inherit_from``) survive multilingual merging instead of being
silently reset to defaults.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from sensecraft_solution_spec import markdown_parser as mp

REPO_ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(autouse=True)
def _restore_step_type_provider():
    """Keep global step-type provider isolated across test modules."""
    prev = mp._STEP_TYPE_PROVIDER
    try:
        yield
    finally:
        mp.register_step_type_provider(prev)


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
        ("r2000_hailo", "hailo_edge_llm_service"): "hailo_speech_service",
        ("r2000_hailo", "reachy_hailo_deploy"): "hailo_speech_service",
        ("cm4", "cm4_edge_llm_service"): "cm4_speech_service",
        ("cm4", "reachy_cm4_deploy"): "cm4_speech_service",
    }


def test_parse_guide_multilang_preserves_mode_device_and_device_name():
    mp.register_step_type_provider(
        lambda: {"recamera_pro_app", "recamera_cpp", "web_dashboard"}
    )

    en_guide = """## Preset: AI Camera {#ai_camera}

## Step 1: Deploy App {#deploy type=recamera_pro_app required=true config=devices/pro.yaml}

Choose hardware mode.

### Mode: reCamera Pro {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/pro.yaml default=true}

Deploy on Pro.

### Mode: reCamera 2002 {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/c2002.yaml}

Deploy on 2002.
"""

    zh_guide = """## 套餐: AI 摄像头 {#ai_camera}

## 步骤 1: 部署应用 {#deploy type=recamera_pro_app required=true config=devices/pro.yaml}

选择硬件模式。

### 模式: reCamera Pro {#recamera_pro device=recamera_pro device_name="reCamera Pro" config=devices/pro.yaml default=true}

部署到 Pro。

### 模式: reCamera 2002 {#recamera_2002 device=recamera_2002 device_name="reCamera 2002" config=devices/c2002.yaml}

部署到 2002。
"""

    merged, validation = mp.parse_guide_pair(en_guide, zh_guide)
    assert validation.valid, validation.errors
    modes = merged.presets[0].steps[0].modes
    assert modes is not None and len(modes) == 2
    assert [(m.id, m.device, m.device_name, m.config_file, m.default) for m in modes] == [
        ("recamera_pro", "recamera_pro", "reCamera Pro", "devices/pro.yaml", True),
        ("recamera_2002", "recamera_2002", "reCamera 2002", "devices/c2002.yaml", False),
    ]


def test_parse_guide_pair_rejects_conflicting_mode_device_bindings():
    mp.register_step_type_provider(lambda: {"recamera_pro_app", "recamera_cpp"})

    en_guide = """## Preset: AI Camera {#ai_camera}

## Step 1: Deploy App {#deploy type=recamera_pro_app required=true config=devices/pro.yaml}

### Mode: reCamera Pro {#recamera_pro device=recamera_pro config=devices/pro.yaml default=true}

Deploy on Pro.
"""

    zh_guide = """## 套餐: AI 摄像头 {#ai_camera}

## 步骤 1: 部署应用 {#deploy type=recamera_pro_app required=true config=devices/pro.yaml}

### 模式: reCamera Pro {#recamera_pro device=recamera_2002 config=devices/pro.yaml default=true}

部署到 Pro。
"""

    _merged, validation = mp.parse_guide_pair(en_guide, zh_guide)
    assert not validation.valid
    assert any(
        err.error_type == mp.ParseErrorType.STEP_MODE_MISMATCH
        and "Mode device mismatch" in err.message
        for err in validation.errors
    )


def test_parse_modes_direct_preserves_zh_prerequisites_and_troubleshoot():
    en_step_body = """### Mode: reCamera Pro {#recamera_pro device=recamera_pro config=devices/pro.yaml default=true}

Deploy Pro.

### Prerequisites

1. Connect Pro via Ethernet.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Offline | Check power |
"""
    zh_step_body = """### 模式: reCamera Pro {#recamera_pro device=recamera_pro config=devices/pro.yaml default=true}

部署 Pro。

### 前置条件

1. 使用网线连接 Pro。

### 故障排查

| 问题 | 解决方法 |
|---|---|
| 离线 | 检查供电 |
"""
    modes = mp.parse_modes(en_step_body, zh_step_body)
    assert len(modes) == 1
    m = modes[0]
    assert "Connect Pro via Ethernet" in (m.prerequisites.get("en") or "")
    assert "使用网线连接 Pro" in (m.prerequisites.get("zh") or "")
    assert "Check power" in (m.troubleshoot.get("en") or "")
    assert "检查供电" in (m.troubleshoot.get("zh") or "")
