"""Unit tests for when_device and when_device_required parsing and EN/ZH parity."""

import pytest
from sensecraft_solution_spec import markdown_parser as mp


@pytest.fixture(autouse=True)
def _restore_step_type_provider():
    prev = mp._STEP_TYPE_PROVIDER
    mp.register_step_type_provider(
        lambda: {"manual", "esp32_usb", "web_dashboard", "docker_deploy"}
    )
    try:
        yield
    finally:
        mp.register_step_type_provider(prev)


def test_parses_single_multi_quoted_dedup_and_unicode_ws():
    md = (
        "## Preset: P {#p}\n\n"
        "## Step 1: Single {#s1 type=manual when_device=sensecap_watcher}\n\nBody.\n\n"
        '## Step 2: Multi {#s2 type=manual required=false when_device="dev_b,dev_a,dev_b" when_device_required=true}\n\nBody.\n\n'
        "## Step 3: NBSP {#s3 type=manual\u00a0when_device=dev_a\u3000when_device_required=false}\n\nBody.\n"
    )
    res = mp.parse_single_language_guide(md, "en")
    assert res.errors == [], res.errors
    steps = res.presets[0].steps
    assert steps[0].when_device == ["sensecap_watcher"]
    assert steps[0].when_device_required is None
    assert steps[1].when_device == ["dev_b", "dev_a"]
    assert steps[1].when_device_required is True
    assert steps[2].when_device == ["dev_a"]
    # C0 control separator U+001F is NOT Rust char::is_whitespace() and must NOT split attributes
    res_ctrl = mp.parse_single_language_guide(
        "## Preset: P {#p}\n\n## Step 1: Ctrl {#s4 type=manual\x1fwhen_device=dev_a}\n\nBody.\n",
        "en",
    )
    assert res_ctrl.presets[0].steps[0].when_device is None
    assert steps[2].when_device_required is False


def test_rejects_malformed_when_device_syntax():
    cases = [
        "## Preset: P {#p}\n\n## Step 1: A {#a type=manual when_device=}\n\nB.\n",
        '## Preset: P {#p}\n\n## Step 1: A {#a type=manual when_device=""}\n\nB.\n',
        '## Preset: P {#p}\n\n## Step 1: A {#a type=manual when_device="unclosed}\n\nB.\n',
        '## Preset: P {#p}\n\n## Step 1: A {#a type=manual when_device="watcher"garbage}\n\nB.\n',
        "## Preset: P {#p}\n\n## Step 1: A {#a type=manual when_device =watcher}\n\nB.\n",
        "## Preset: P {#p}\n\n## Step 1: A {#a type=manual when_device}\n\nB.\n",
        "## Preset: P {#p}\n\n## Step 1: A {#a type=manual\u3000when_device =watcher}\n\nB.\n",
        "## Preset: P {#p}\n\n## Step 1: A {#a type=manual when_device=a,}\n\nB.\n",
        "## Preset: P {#p}\n\n## Step 1: A {#a type=manual when_device=a ,b}\n\nB.\n",
        "## Preset: P {#p}\n\n## Step 1: A {#a type=manual when_device=a , b}\n\nB.\n",
        "## Preset: P {#p}\n\n## Step 1: A {#a type=manual when_device=true}\n\nB.\n",
        "## Preset: P {#p}\n\n## Step 1: A {#a type=manual when_device=a when_device=b}\n\nB.\n",
        "## Preset: P {#p}\n\n## Step 1: A {#a type=manual when_device_required=true}\n\nB.\n",
        "## Preset: P {#p}\n\n## Step 1: A {#a type=manual when_device=a when_device_required=yes}\n\nB.\n",
        '## Preset: P {#p}\n\n## Step 1: A {#a type=manual when_device=a when_device_required="true"junk}\n\nB.\n',
        '## Preset: P {#p}\n\n## Step 1: A {#a type=manual verify="true"when_device=dev_a}\n\nB.\n',
        '## Preset: P {#p}\n\n## Step 1: A {#a type=manual verify="true"when_device_required=true}\n\nB.\n',
    ]
    for md in cases:
        res = mp.parse_single_language_guide(md, "en")
        assert any(
            e.error_type == mp.ParseErrorType.INVALID_WHEN_DEVICE for e in res.errors
        ), f"Expected INVALID_WHEN_DEVICE for {md!r}, got {res.errors}"


def test_multilang_union_parity():
    en_ok = (
        "## Preset: P {#p}\n\n"
        "## Step 1: A {#a type=manual when_device=a,b when_device_required=true}\n\nBody.\n"
    )
    zh_reordered = (
        "## 套餐: P {#p}\n\n"
        "## 步骤 1: A {#a type=manual when_device=b,a when_device_required=true}\n\n内容。\n"
    )
    merged, val = mp.parse_guide_multilang({"en": en_ok, "zh": zh_reordered})
    assert val.valid, val.errors
    assert merged.presets[0].steps[0].when_device == ["a", "b"]
    assert merged.presets[0].steps[0].when_device_required is True

    # Unequal step count with missing conditional step in ZH must still emit STEP_WHEN_DEVICE_MISMATCH
    en_two = (
        "## Preset: P {#p}\n\n"
        "## Step 1: W {#w type=manual when_device=watcher}\n\nB.\n\n"
        "## Step 2: D {#d type=manual when_device=d1001}\n\nB.\n"
    )
    zh_one = "## 套餐: P {#p}\n\n## 步骤 1: W {#w type=manual when_device=watcher}\n\nB。\n"
    _, val_missing = mp.parse_guide_multilang({"en": en_two, "zh": zh_one})
    assert not val_missing.valid
    assert any(
        e.error_type == mp.ParseErrorType.STEP_WHEN_DEVICE_MISMATCH
        for e in val_missing.errors
    )

    # Mismatched when_device_required
    zh_req_diff = (
        "## 套餐: P {#p}\n\n"
        "## 步骤 1: A {#a type=manual when_device=a,b when_device_required=false}\n\n内容。\n"
    )
    _, val_req = mp.parse_guide_multilang({"en": en_ok, "zh": zh_req_diff})
    assert not val_req.valid
    assert any(
        e.error_type == mp.ParseErrorType.STEP_WHEN_DEVICE_MISMATCH
        for e in val_req.errors
    )
