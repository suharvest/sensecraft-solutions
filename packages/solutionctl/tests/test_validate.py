"""Tests for the offline ``validate`` command (zero engine dependency)."""

from __future__ import annotations

from pathlib import Path

from solutionctl.commands import validate
from sensecraft_solution_spec.markdown_parser import parse_single_language_guide

# Repo root: packages/solutionctl/tests/test_validate.py -> up 3 levels.
REPO_ROOT = Path(__file__).resolve().parents[3]
SPEC_DIR = REPO_ROOT / "spec"
REAL_SOLUTION = REPO_ROOT / "solutions" / "recamera_heatmap_grafana"


def test_validate_real_solution_passes(capsys):
    """A real, valid solution validates with exit code 0."""
    rc = validate.run(str(REAL_SOLUTION), spec_dir=str(SPEC_DIR))
    assert rc == 0
    out = capsys.readouterr().out
    assert "valid" in out
    assert "recamera_heatmap_grafana" in out


def _write_min_solution(base: Path) -> None:
    """Write a minimal but valid-ish solution skeleton under ``base``."""
    base.mkdir(parents=True, exist_ok=True)
    (base / "solution.yaml").write_text(
        "version: 1\n"
        "id: broken_solution\n"
        "name: Broken Solution\n"
        "intro:\n"
        "  description_file: description.md\n"
        "deployment:\n"
        "  guide_file: guide.md\n",
        encoding="utf-8",
    )
    (base / "guide.md").write_text(
        "## Step 1: Do thing {#dothing type=web_dashboard required=true "
        "config=devices/d.yaml}\n\nHello\n",
        encoding="utf-8",
    )


def test_validate_missing_required_field_fails(tmp_path, capsys):
    """A solution.yaml missing required schema fields fails with exit 1."""
    base = tmp_path / "broken_required"
    base.mkdir()
    # Missing required 'id', 'intro', 'deployment'.
    (base / "solution.yaml").write_text("name: No Id Here\n", encoding="utf-8")
    (base / "guide.md").write_text(
        "## Step 1: X {#x type=web_dashboard required=true config=devices/x.yaml}\n\nhi\n",
        encoding="utf-8",
    )

    rc = validate.run(str(base), spec_dir=str(SPEC_DIR))
    assert rc == 1
    err = capsys.readouterr().err
    assert "invalid" in err
    assert "solution.yaml" in err


def test_validate_illegal_step_type_fails(tmp_path, capsys):
    """A guide.md with an unknown step type= fails with exit 1."""
    base = tmp_path / "broken_steptype"
    _write_min_solution(base)
    # Overwrite guide with an illegal step type.
    (base / "guide.md").write_text(
        "## Step 1: Bad {#bad type=totally_bogus required=true config=devices/x.yaml}\n\nhi\n",
        encoding="utf-8",
    )

    rc = validate.run(str(base), spec_dir=str(SPEC_DIR))
    assert rc == 1
    err = capsys.readouterr().err
    assert "guide.md" in err
    assert "totally_bogus" in err


def test_validate_bad_device_yaml_fails(tmp_path, capsys):
    """An invalid devices/*.yaml fails schema validation with exit 1."""
    base = tmp_path / "broken_device"
    _write_min_solution(base)
    devices = base / "devices"
    devices.mkdir()
    # Device YAML that is the wrong shape entirely (a list, not an object).
    (devices / "d.yaml").write_text("- not\n- a\n- device\n", encoding="utf-8")

    rc = validate.run(str(base), spec_dir=str(SPEC_DIR))
    assert rc == 1
    err = capsys.readouterr().err
    assert "devices/d.yaml" in err


def test_validate_bad_spec_dir(tmp_path, capsys):
    """An explicit --spec-dir without the schema reports a friendly error."""
    base = tmp_path / "sol"
    _write_min_solution(base)
    rc = validate.run(str(base), spec_dir=str(tmp_path))
    assert rc == 1
    err = capsys.readouterr().err
    assert "cannot locate contract files" in err


def test_validate_missing_solution_path(tmp_path, capsys):
    rc = validate.run(str(tmp_path / "does_not_exist"), spec_dir=str(SPEC_DIR))
    assert rc == 1
    err = capsys.readouterr().err
    assert "not found" in err


def test_find_spec_dir_autodiscovery():
    """Auto-discovery walks up from the solution path to find spec/."""
    found = validate._find_spec_dir(REAL_SOLUTION, None)
    assert found is not None
    assert (found / "solution.schema.json").is_file()


def test_no_provisioning_station_import():
    """Sanity: the validate module source must not import the engine."""
    src = Path(validate.__file__).read_text(encoding="utf-8")
    assert "import provisioning_station" not in src
    assert "from provisioning_station" not in src


# ---------------------------------------------------------------------------
# Parser-based structure/format checks (mirror tests/unit/test_solution_format.py)
# ---------------------------------------------------------------------------


def _write_solution(base: Path, guide_en: str, guide_zh: str | None = None) -> None:
    """Write a schema-valid solution skeleton with the given guide content(s)."""
    base.mkdir(parents=True, exist_ok=True)
    (base / "solution.yaml").write_text(
        'version: "1.0"\n'
        f"id: {base.name}\n"
        "name: Test Solution\n"
        "intro:\n"
        "  summary: A test solution.\n"
        "  description_file: description.md\n"
        "deployment:\n"
        "  guide_file: guide.md\n",
        encoding="utf-8",
    )
    (base / "guide.md").write_text(guide_en, encoding="utf-8")
    if guide_zh is not None:
        (base / "guide_zh.md").write_text(guide_zh, encoding="utf-8")


def test_validate_missing_verify_step_fails(tmp_path, capsys):
    """A preset with no verify-category step fails with exit 1."""
    base = tmp_path / "no_verify"
    # Single docker_deploy step, no verify step in the preset.
    _write_solution(
        base,
        "## Preset: Demo {#default}\n\n"
        "## Step 1: Deploy {#deploy type=docker_deploy required=true}\n\n"
        "Deploy the stack.\n\n"
        "### Target {#local type=local config=devices/x.yaml default=true}\n\n"
        "Run here.\n",
    )
    rc = validate.run(str(base), spec_dir=str(SPEC_DIR))
    assert rc == 1
    err = capsys.readouterr().err
    assert "no verify step" in err
    assert "default" in err


def test_validate_orphan_h2_fails(tmp_path, capsys):
    """A non-canonical top-level H2 fails with exit 1."""
    base = tmp_path / "orphan_h2"
    _write_solution(
        base,
        "## Preset: Demo {#default}\n\n"
        "## Step 1: Verify {#check type=web_dashboard required=true config=devices/x.yaml}\n\n"
        "Open the dashboard.\n\n"
        "## Quick Verification\n\n"
        "This appendix H2 is an orphan.\n",
    )
    rc = validate.run(str(base), spec_dir=str(SPEC_DIR))
    assert rc == 1
    err = capsys.readouterr().err
    assert "orphan H2" in err
    assert "Quick Verification" in err


def test_validate_direction_word_target_name_fails(tmp_path, capsys):
    """A Target named with a bare direction word fails with exit 1."""
    base = tmp_path / "dir_target"
    _write_solution(
        base,
        "## Preset: Demo {#default}\n\n"
        "## Step 1: Verify {#check type=web_dashboard required=true}\n\n"
        "Open it.\n\n"
        "## Step 2: Deploy {#deploy type=docker_deploy required=true}\n\n"
        "Deploy.\n\n"
        "### Target: Local {#local type=local config=devices/x.yaml default=true}\n\n"
        "Run here.\n",
    )
    rc = validate.run(str(base), spec_dir=str(SPEC_DIR))
    assert rc == 1
    err = capsys.readouterr().err
    assert "bare direction word" in err
    assert "'Local'" in err


def _multi_target_guide(targets: str) -> str:
    return (
        "## Preset: Demo {#default}\n\n"
        "## Step 1: Verify {#check type=web_dashboard required=true}\n\n"
        "Open the dashboard.\n\n"
        "## Step 2: Deploy {#deploy type=docker_deploy required=true}\n\n"
        "Deploy the service.\n\n"
        f"{targets}"
    )


def test_validate_rejects_multi_remote_targets_without_device_grouping(tmp_path, capsys):
    """Three remote cards must not silently bypass the device dropdown contract."""
    base = tmp_path / "ungrouped_targets"
    guide = _multi_target_guide(
        "### Target {#rk3576 type=remote}\n\nRK3576.\n\n"
        "### Target {#rk3588 type=remote}\n\nRK3588.\n\n"
        "### Target {#jetson type=remote}\n\nJetson.\n"
    )
    _write_solution(base, guide)

    rc = validate.run(str(base), spec_dir=str(SPEC_DIR))

    assert rc == 1
    err = capsys.readouterr().err
    assert "omit `device=`" in err
    assert "one method card with a device dropdown" in err


def test_validate_rejects_duplicate_device_group(tmp_path, capsys):
    """Two targets sharing one device id would make an ambiguous dropdown."""
    base = tmp_path / "duplicate_device_targets"
    guide = _multi_target_guide(
        "### Target {#first type=remote device=rk3576}\n\nFirst.\n\n"
        "### Target {#second type=remote device=rk3576}\n\nSecond.\n"
    )
    _write_solution(base, guide)

    rc = validate.run(str(base), spec_dir=str(SPEC_DIR))

    assert rc == 1
    err = capsys.readouterr().err
    assert "duplicate device groups" in err
    assert "'rk3576'" in err


def test_device_aware_grouping_accepts_local_remote_dropdown_shape():
    """The intended Local + Remote-with-device-options shape remains valid."""
    guide = _multi_target_guide(
        "### Target {#local type=local device=jetson}\n\nLocal.\n\n"
        "### Target {#rk3576 type=remote device=rk3576}\n\nRK3576.\n\n"
        "### Target {#jetson type=remote device=jetson}\n\nJetson.\n"
    )
    result = parse_single_language_guide(guide, "en")

    assert result.errors == []
    assert validate._check_device_aware_target_grouping(result, "guide.md", "en") == []


def test_validate_en_zh_mismatch_fails(tmp_path, capsys):
    """EN and ZH guides with mismatched structure fail with exit 1."""
    base = tmp_path / "en_zh_mismatch"
    en = (
        "## Preset: Demo {#default}\n\n"
        "## Step 1: Verify {#check type=web_dashboard required=true config=devices/x.yaml}\n\n"
        "Open the dashboard.\n"
    )
    # ZH guide has a different step id (#different vs #check) → structure mismatch.
    zh = (
        "## 套餐: 演示 {#default}\n\n"
        "## 步骤 1: 验证 {#different type=web_dashboard required=true config=devices/x.yaml}\n\n"
        "打开仪表盘。\n"
    )
    _write_solution(base, en, zh)
    rc = validate.run(str(base), spec_dir=str(SPEC_DIR))
    assert rc == 1
    err = capsys.readouterr().err
    assert "EN/ZH structure mismatch" in err


# ---------------------------------------------------------------------------
# Plugin-contributed step types (P3b): WARN, never ERROR
# ---------------------------------------------------------------------------


def _write_solution_with_yaml(base: Path, sol_yaml: str, guide_en: str) -> None:
    """Write a solution with a custom solution.yaml + guide.

    Also drops the referenced ``description.md`` and ``devices/x.yaml`` so the
    shared static checks (referenced-file existence, device-ref integrity) don't
    fail on missing fixtures — keeping each test focused on the behaviour under
    test rather than incidental scaffolding.
    """
    base.mkdir(parents=True, exist_ok=True)
    (base / "solution.yaml").write_text(sol_yaml, encoding="utf-8")
    (base / "guide.md").write_text(guide_en, encoding="utf-8")
    (base / "description.md").write_text("# Desc\n", encoding="utf-8")
    devices = base / "devices"
    devices.mkdir(exist_ok=True)
    (devices / "x.yaml").write_text(
        "id: x\nname: X\ntype: docker_local\n", encoding="utf-8"
    )


_PLUGIN_GUIDE = (
    "## Preset: Demo {#default}\n\n"
    "## Step 1: Teleop {#teleop type=myplugin/robot_arm required=true verify=true "
    "config=devices/x.yaml}\n\n"
    "Drive the arm to confirm it deployed.\n"
)


def test_validate_plugin_type_warns_not_errors(tmp_path, capsys):
    """A namespaced plugin type with verify=true validates (exit 0) with a WARN."""
    base = tmp_path / "plugin_ok"
    _write_solution_with_yaml(
        base,
        'version: "1.0"\n'
        "id: plugin_ok\n"
        "name: Plugin Solution\n"
        "intro:\n"
        "  summary: Uses a plugin type.\n"
        "  description_file: description.md\n"
        "requires_plugins:\n"
        "  - id: myplugin\n"
        "    version: 1.0.0\n"
        "deployment:\n"
        "  guide_file: guide.md\n",
        _PLUGIN_GUIDE,
    )
    rc = validate.run(str(base), spec_dir=str(SPEC_DIR))
    err = capsys.readouterr().err
    # Not an error: the plugin type must not be rejected as unknown.
    assert rc == 0
    assert "Invalid step type" not in err
    assert "error(s)" not in err
    # It IS surfaced as a warning.
    assert "warning(s)" in err
    assert "plugin-contributed type 'myplugin/robot_arm'" in err
    assert "not eligible for the public catalog until graduated" in err


def test_validate_plugin_type_missing_requires_plugins_warns(tmp_path, capsys):
    """Plugin type used but not declared in requires_plugins → WARN, still exit 0."""
    base = tmp_path / "plugin_no_req"
    _write_solution_with_yaml(
        base,
        'version: "1.0"\n'
        "id: plugin_no_req\n"
        "name: Plugin Solution\n"
        "intro:\n"
        "  summary: Uses a plugin type.\n"
        "  description_file: description.md\n"
        "deployment:\n"
        "  guide_file: guide.md\n",
        _PLUGIN_GUIDE,
    )
    rc = validate.run(str(base), spec_dir=str(SPEC_DIR))
    err = capsys.readouterr().err
    assert rc == 0
    assert "warning(s)" in err
    assert "not declared in requires_plugins" in err
    assert "myplugin" in err


def test_validate_plugin_verify_not_marked_warns(tmp_path, capsys):
    """A preset relying on a plugin step that isn't verify=true → verify WARN.

    The preset has no core-typed verify step, so it also fails the ≥1-verify
    rule (ERROR); the plugin advisory tells the author to mark verify=true.
    """
    base = tmp_path / "plugin_no_verify"
    _write_solution_with_yaml(
        base,
        'version: "1.0"\n'
        "id: plugin_no_verify\n"
        "name: Plugin Solution\n"
        "intro:\n"
        "  summary: Uses a plugin type.\n"
        "  description_file: description.md\n"
        "requires_plugins:\n"
        "  - id: myplugin\n"
        "    version: 1.0.0\n"
        "deployment:\n"
        "  guide_file: guide.md\n",
        "## Preset: Demo {#default}\n\n"
        "## Step 1: Teleop {#teleop type=myplugin/robot_arm required=true "
        "config=devices/x.yaml}\n\n"
        "Drive the arm.\n",
    )
    rc = validate.run(str(base), spec_dir=str(SPEC_DIR))
    err = capsys.readouterr().err
    # No core-typed verify step → the ≥1-verify rule still ERRORs (exit 1)…
    assert rc == 1
    assert "no verify step" in err
    # …and the plugin advisory tells the author how to satisfy it.
    assert "warning(s)" in err
    assert "mark a plugin verify step verify=true" in err


def test_validate_non_namespaced_unknown_type_still_errors(tmp_path, capsys):
    """A non-namespaced unknown type (no '/') is still a hard ERROR."""
    base = tmp_path / "bogus_type"
    _write_solution_with_yaml(
        base,
        'version: "1.0"\n'
        "id: bogus_type\n"
        "name: Bogus\n"
        "intro:\n"
        "  summary: x\n"
        "  description_file: description.md\n"
        "deployment:\n"
        "  guide_file: guide.md\n",
        "## Preset: Demo {#default}\n\n"
        "## Step 1: Bad {#bad type=totally_bogus required=true config=devices/x.yaml}\n\n"
        "hi\n",
    )
    rc = validate.run(str(base), spec_dir=str(SPEC_DIR))
    assert rc == 1
    err = capsys.readouterr().err
    assert "totally_bogus" in err
    assert "Invalid step type" in err


# --- action image-reference lint ------------------------------------------ #

# The exact shape that shipped broken: the image sits on a `docker run` line
# that ends in `sh -c '`, with the quoted body spanning many lines. Any
# tokenizer that splits on newlines before tracking quotes drops this one.
_OPENCLAW_ACTION = """\
set -e
VOL="openclaw_openclaw-config"
docker volume create "$VOL" 2>/dev/null || true
WS_VOL="openclaw_openclaw-workspace"
docker run --rm --network none -v "$VOL":/data -v "$WS_VOL":/ws alpine sh -c '
  chown 1000:1000 /data /ws
  if [ ! -f /data/openclaw.json ]; then
    cat > /data/openclaw.json <<VOLCFG
{"gateway":{"controlUi":{"dangerouslyAllowHostHeaderOriginFallback":true}}}
VOLCFG
    echo "Initial config written"
  fi
'
"""


def _device_with_action(script: str) -> dict:
    return {"actions": {"before": [{"name": "step", "run": script}]}}


def test_action_image_without_mirror_prefix_errors():
    errors = validate._check_action_image_refs(
        _device_with_action(_OPENCLAW_ACTION), "devices/d.yaml"
    )
    assert len(errors) == 1
    assert "'alpine'" in errors[0]
    assert "DOCKER_REGISTRY_PREFIX" in errors[0]
    assert "library/alpine" in errors[0]


def test_action_image_with_mirror_prefix_passes():
    fixed = _OPENCLAW_ACTION.replace(
        " alpine ", " ${DOCKER_REGISTRY_PREFIX}library/alpine "
    )
    assert validate._check_action_image_refs(_device_with_action(fixed), "d") == []


def test_mirror_prefixed_bare_official_image_errors():
    # docker.m.daocloud.io/alpine is not docker.m.daocloud.io/library/alpine:
    # the implicit library/ namespace is only added for Docker Hub itself.
    bare = _OPENCLAW_ACTION.replace(" alpine ", " ${DOCKER_REGISTRY_PREFIX}alpine ")
    errors = validate._check_action_image_refs(_device_with_action(bare), "d")
    assert len(errors) == 1
    assert "library/alpine" in errors[0]


def test_variable_named_like_mirror_prefix_is_not_treated_as_prefix():
    # $DOCKER_REGISTRY_PREFIXED_IMAGE is its own variable holding a full
    # reference; it must not be read as the prefix followed by "ED_IMAGE".
    for ref in ("${DOCKER_REGISTRY_PREFIXED_IMAGE}", "$DOCKER_REGISTRY_PREFIXED_IMAGE"):
        script = f"docker run --rm {ref} true\n"
        assert validate._check_action_image_refs(_device_with_action(script), "d") == [], ref


def test_mirror_prefixed_namespaced_image_passes():
    script = "docker pull ${DOCKER_REGISTRY_PREFIX}ollama/ollama:0.32.5\n"
    assert validate._check_action_image_refs(_device_with_action(script), "d") == []


def test_private_registry_image_is_not_flagged():
    # The mirror only fronts Docker Hub; prefixing a self-hosted registry
    # would break the pull.
    script = (
        "docker run --rm --privileged \\\n"
        "  -v /dev/bus/usb:/dev/bus/usb \\\n"
        "  sensecraft-missionpack.seeed.cn/solution/voice-client:v0.4 \\\n"
        "  python3 -c 'print(1)'\n"
    )
    assert validate._check_action_image_refs(_device_with_action(script), "d") == []
    assert validate._extract_docker_images(script) == [
        "sensecraft-missionpack.seeed.cn/solution/voice-client:v0.4"
    ]


def test_variable_image_reference_is_not_flagged():
    script = "docker pull $IMAGE\ndocker run --rm ${IMG}:${TAG} sh\n"
    assert validate._check_action_image_refs(_device_with_action(script), "d") == []


def test_flag_values_are_not_mistaken_for_images():
    # `none` (value of --network) and `mlc:/data` (value of -v) must not be
    # reported as the image.
    script = "docker run --rm --network none -v mlc:/data -e A=B alpine sh\n"
    assert validate._extract_docker_images(script) == ["alpine"]


def test_docker_pull_form_is_checked():
    errors = validate._check_action_image_refs(
        _device_with_action("docker pull redis:7-alpine\n"), "devices/d.yaml"
    )
    assert len(errors) == 1
    assert "'redis:7-alpine'" in errors[0]


def test_non_docker_commands_are_ignored():
    script = "echo 'docker run something' > /tmp/doc.txt\ndockerize --rm foo\n"
    assert validate._extract_docker_images(script) == []


def test_shipped_solutions_have_no_unprefixed_hub_images():
    """Corpus guard: every device YAML in the repo must already comply."""
    import yaml

    findings = []
    for dev in sorted((REPO_ROOT / "solutions").glob("*/devices/*.yaml")):
        data = yaml.safe_load(dev.read_text(encoding="utf-8"))
        findings += validate._check_action_image_refs(
            data, f"{dev.parent.parent.name}/{dev.name}"
        )
    assert findings == []


# ---------------------------------------------------------------------------
# Cross-step placeholder check
# ---------------------------------------------------------------------------

_DEPLOYERS = {
    "docker_deploy": {"category": "deploy"},
    "manual": {"category": "deploy"},
    "video_stream": {"category": "verify"},
    "web_dashboard": {"category": "verify"},
    "recamera_cpp": {"category": "deploy"},
    "robot_inspect": {"category": "verify"},
}


def _placeholder_errors(tmp_path: Path, steps: str, devices: dict[str, str]):
    guide = "## Preset: Default {#default}\n\n" + steps
    (tmp_path / "devices").mkdir(exist_ok=True)
    for name, body in devices.items():
        (tmp_path / "devices" / name).write_text(body, encoding="utf-8")
    from sensecraft_solution_spec import markdown_parser as mp

    mp.register_step_type_provider(lambda: set(_DEPLOYERS))
    result = parse_single_language_guide(guide, "en")
    assert result.errors == []
    return validate._check_placeholders(result, "guide.md", tmp_path, _DEPLOYERS)


_DEPLOY_STEP = (
    "## Step 1: Deploy {#deploy_onvif type=docker_deploy required=true "
    "config=devices/deploy.yaml}\n\nDeploy.\n\n"
)
_PREVIEW_STEP = (
    "## Step 2: Preview {#preview type=video_stream required=false "
    "config=devices/preview.yaml}\n\nPreview.\n\n"
)
_DEPLOY_YAML = (
    'version: "1.0"\nid: onvif_stack\nname: D\ntype: docker_deploy\n'
    "user_inputs:\n  - id: camera_ip\n    name: IP\n    type: text\n"
)


def _preview_yaml(extra: str, url: str) -> str:
    return (
        'version: "1.0"\nid: preview\nname: P\ntype: video_stream\n'
        f"{extra}video:\n  type: rtsp_proxy\n  rtsp_url_template: \"{url}\"\n"
    )


def test_placeholder_deploy_host_with_upstream_passes(tmp_path):
    errors = _placeholder_errors(
        tmp_path,
        _DEPLOY_STEP + _PREVIEW_STEP,
        {
            "deploy.yaml": _DEPLOY_YAML,
            "preview.yaml": _preview_yaml(
                "inherit_host_from: deploy_onvif\n",
                "rtsp://{{deploy.host}}:8554/{{deploy.camera_ip}}/{{camera_ip}}"
                "/{{deploy_onvif.camera_ip}}/{{host}}",
            ),
        },
    )
    assert errors == []


def test_placeholder_deploy_host_without_upstream_errors(tmp_path):
    errors = _placeholder_errors(
        tmp_path,
        _PREVIEW_STEP,
        {"preview.yaml": _preview_yaml("", "rtsp://{{deploy.host}}:8554/live0")},
    )
    assert len(errors) == 1
    assert "video.rtsp_url_template" in errors[0]
    assert "{{deploy.host}}" in errors[0]
    assert "devices/preview.yaml" in errors[0]


def test_placeholder_inherit_host_from_wrong_step_errors(tmp_path):
    errors = _placeholder_errors(
        tmp_path,
        _DEPLOY_STEP + _PREVIEW_STEP,
        {
            "deploy.yaml": _DEPLOY_YAML,
            "preview.yaml": _preview_yaml(
                "inherit_host_from: nowhere\n", "rtsp://{{deploy.host}}:8554/live0"
            ),
        },
    )
    assert any(
        "inherit_host_from 'nowhere'" in e and "'deploy_onvif': ['onvif_stack']" in e
        for e in errors
    )
    assert any("{{deploy.host}}" in e for e in errors)


def test_placeholder_inherit_host_from_later_step_errors(tmp_path):
    later_deploy = _DEPLOY_STEP.replace("Step 1", "Step 3")
    errors = _placeholder_errors(
        tmp_path,
        _PREVIEW_STEP.replace("Step 2", "Step 1") + later_deploy,
        {
            "deploy.yaml": _DEPLOY_YAML,
            "preview.yaml": _preview_yaml(
                "inherit_host_from: deploy_onvif\n", "rtsp://{{deploy.host}}:8554/live0"
            ),
        },
    )
    assert any("inherit_host_from 'deploy_onvif'" in e for e in errors)


def test_placeholder_unknown_field_and_step_errors(tmp_path):
    dash = (
        'version: "1.0"\nid: dash\nname: W\ntype: web_dashboard\n'
        "user_inputs:\n  - id: port\n    name: Port\n    type: text\n"
        '    default_template: "{{nope}}"\n'
        'web_dashboard:\n  url: "http://{{deploy.bogus}}:{{ghost.host}}/"\n'
    )
    errors = _placeholder_errors(
        tmp_path,
        _DEPLOY_STEP
        + "## Step 2: Open {#dash type=web_dashboard required=false "
        "config=devices/dash.yaml}\n\nOpen.\n\n",
        {"deploy.yaml": _DEPLOY_YAML, "dash.yaml": dash},
    )
    text = "\n".join(errors)
    assert "user_inputs[port].default_template" in text and "{{nope}}" in text
    assert "{{deploy.bogus}}" in text and "deploy.camera_ip" in text
    assert "{{ghost.host}}" in text
    assert len(errors) == 3


def test_placeholder_out_of_scope_fields_ignored(tmp_path):
    body = (
        'version: "1.0"\nid: deploy\nname: D\ntype: docker_deploy\n'
        "post_deployment:\n  open_browser:\n"
        '    - url: "http://{{undefined_thing}}:1/"\n'
    )
    errors = _placeholder_errors(tmp_path, _DEPLOY_STEP, {"deploy.yaml": body})
    assert errors == []


def test_rtsp_preview_regression_deploy_host_without_upstream(tmp_path, capsys):
    """The recamera_onvif_nvr incident: {{deploy.host}} with no resolvable upstream."""
    import shutil

    src = REPO_ROOT / "solutions" / "recamera_onvif_nvr"
    dst = tmp_path / "recamera_onvif_nvr"
    shutil.copytree(src, dst)
    preview = dst / "devices" / "rtsp_preview.yaml"
    preview.write_text(
        preview.read_text(encoding="utf-8")
        .replace("{{host}}", "{{deploy.host}}")
        .replace("inherit_host_from: deploy_onvif", "inherit_host_from: deploy_typo"),
        encoding="utf-8",
    )
    rc = validate.run(str(dst), spec_dir=str(SPEC_DIR))
    err = capsys.readouterr().err
    assert rc == 1
    assert "inherit_host_from 'deploy_typo'" in err
    assert "{{deploy.host}}" in err


def test_placeholder_non_docker_upstream_requires_inherit(tmp_path):
    step = _DEPLOY_STEP.replace("type=docker_deploy", "type=recamera_cpp")
    base = {"deploy.yaml": _DEPLOY_YAML}
    errors = _placeholder_errors(
        tmp_path,
        step + _PREVIEW_STEP,
        {**base, "preview.yaml": _preview_yaml("", "rtsp://{{deploy.host}}:8554/live0")},
    )
    assert len(errors) == 1 and "inherit_host_from" in errors[0]
    assert "deploy_onvif" in errors[0]
    errors = _placeholder_errors(
        tmp_path,
        step + _PREVIEW_STEP,
        {
            **base,
            "preview.yaml": _preview_yaml(
                "inherit_host_from: deploy_onvif\n", "rtsp://{{deploy.host}}:8554/live0"
            ),
        },
    )
    assert errors == []


def test_placeholder_preview_default_template_scope(tmp_path):
    preview = (
        'version: "1.0"\nid: preview\nname: P\ntype: video_stream\n'
        "user_inputs:\n  - id: rtsp_url\n    name: U\n    type: text\n"
        '    default_template: "rtsp://{{host}}/{{camera_ip}}/{{rtsp_url}}/{{deploy_onvif.camera_ip}}"\n'
    )
    errors = _placeholder_errors(
        tmp_path,
        _DEPLOY_STEP + _PREVIEW_STEP,
        {"deploy.yaml": _DEPLOY_YAML, "preview.yaml": preview},
    )
    text = "\n".join(errors)
    assert len(errors) == 2
    assert "{{rtsp_url}}" in text and "{{deploy_onvif.camera_ip}}" in text


def test_placeholder_robot_inspect_observation_port_allowed(tmp_path):
    arm = (
        'version: "1.0"\nid: arm\nname: A\ntype: robot_inspect\n'
        "inherit_host_from: deploy_onvif\nrobot_inspect:\n"
        '  endpoint: "http://{{deploy.host}}:{{deploy.observation_port}}/observation"\n'
    )
    errors = _placeholder_errors(
        tmp_path,
        _DEPLOY_STEP
        + "## Step 2: Arm {#arm type=robot_inspect required=false "
        "config=devices/arm.yaml}\n\nArm.\n\n",
        {"deploy.yaml": _DEPLOY_YAML, "arm.yaml": arm},
    )
    assert errors == []


def test_inherit_host_from_step_id_match(tmp_path):
    errors = _placeholder_errors(
        tmp_path,
        _DEPLOY_STEP + _PREVIEW_STEP,
        {
            "deploy.yaml": _DEPLOY_YAML,
            "preview.yaml": _preview_yaml(
                "inherit_host_from: deploy_onvif\n", "rtsp://{{deploy.camera_ip}}/x"
            ),
        },
    )
    assert errors == []


def test_inherit_host_from_device_id_match(tmp_path):
    """Top-level YAML id (onvif_stack), not the file name (deploy.yaml)."""
    step = _DEPLOY_STEP.replace("type=docker_deploy", "type=recamera_cpp")
    ok = _placeholder_errors(
        tmp_path,
        step + _PREVIEW_STEP,
        {
            "deploy.yaml": _DEPLOY_YAML,
            "preview.yaml": _preview_yaml(
                "inherit_host_from: onvif_stack\n",
                "rtsp://{{deploy.host}}/{{deploy.camera_ip}}",
            ),
        },
    )
    assert ok == []
    by_filename = _placeholder_errors(
        tmp_path,
        step + _PREVIEW_STEP,
        {
            "deploy.yaml": _DEPLOY_YAML,
            "preview.yaml": _preview_yaml(
                "inherit_host_from: deploy\n", "rtsp://{{deploy.host}}/x"
            ),
        },
    )
    assert any("inherit_host_from 'deploy'" in e for e in by_filename)


def test_inherit_host_from_ambiguous_device_id_errors(tmp_path):
    second = (
        "## Step 2: Deploy again {#deploy_again type=docker_deploy required=true "
        "config=devices/deploy2.yaml}\n\nAgain.\n\n"
    )
    errors = _placeholder_errors(
        tmp_path,
        _DEPLOY_STEP + second + _PREVIEW_STEP.replace("Step 2", "Step 3"),
        {
            "deploy.yaml": _DEPLOY_YAML,
            "deploy2.yaml": _DEPLOY_YAML,
            "preview.yaml": _preview_yaml(
                "inherit_host_from: onvif_stack\n", "rtsp://{{deploy.host}}/x"
            ),
        },
    )
    text = "\n".join(errors)
    assert "ambiguous" in text
    assert "['deploy_onvif', 'deploy_again']" in text


def test_inherit_host_from_later_step_device_id_not_counted(tmp_path):
    later = _DEPLOY_STEP.replace("Step 1", "Step 3")
    errors = _placeholder_errors(
        tmp_path,
        _PREVIEW_STEP.replace("Step 2", "Step 1") + later,
        {
            "deploy.yaml": _DEPLOY_YAML,
            "preview.yaml": _preview_yaml(
                "inherit_host_from: onvif_stack\n", "rtsp://{{deploy.host}}/x"
            ),
        },
    )
    assert any("inherit_host_from 'onvif_stack'" in e for e in errors)
    assert any("{{deploy.host}}" in e for e in errors)


def test_anti_console_infrastructure_recamera_ecosystem_allowed(capsys):
    """The recamera_ecosystem platform solution is explicitly permitted to bundle and declare console steps."""
    sol = REPO_ROOT / "solutions" / "recamera_ecosystem"
    rc = validate.run(str(sol), spec_dir=str(SPEC_DIR))
    assert rc == 0
    out = capsys.readouterr().out
    assert "recamera_ecosystem valid" in out


def test_anti_console_infrastructure_app_declaring_console_fails(tmp_path, capsys):
    """An application solution declaring update_console or bundling recamera_console.yaml fails validation."""
    base = tmp_path / "sample_app"
    _write_solution(
        base,
        guide_en=(
            "## Preset: Default {#default}\n\n"
            "## Step 1: Update Console {#update_console type=recamera_cpp required=false config=devices/recamera_console.yaml}\n\nUpdate.\n\n"
            "## Step 2: Dashboard {#dash type=web_dashboard required=true config=devices/dash.yaml}\n\nDash.\n"
        ),
    )
    devices = base / "devices"
    devices.mkdir(exist_ok=True)
    (devices / "recamera_console.yaml").write_text(
        'version: "1.0"\nid: recamera_console\nname: Console\ntype: recamera_cpp\n'
        'device_class: recamera\nuser_inputs: []\n',
        encoding="utf-8",
    )
    (devices / "dash.yaml").write_text(
        'version: "1.0"\nid: dash\nname: Dash\ntype: web_dashboard\n'
        'web_dashboard:\n  url: "http://192.168.42.1/"\nuser_inputs: []\n',
        encoding="utf-8",
    )

    rc = validate.run(str(base), spec_dir=str(SPEC_DIR))
    assert rc == 1
    err = capsys.readouterr().err
    assert (
        "Anti-pattern: Application solution 'sample_app' must not declare console "
        "infrastructure step 'update_console' or bundle 'recamera_console.yaml'"
    ) in err


def test_validate_rejects_local_gifs(tmp_path, capsys):
    """Validation fails when a solution contains local .gif files or references them."""
    base = tmp_path / "gif_solution"
    _write_solution(
        base,
        guide_en=(
            "## Preset: Default {#default}\n\n"
            "## Step 1: Dash {#dash type=web_dashboard required=true config=devices/dash.yaml}\n\n"
            "See animation: ![Demo](gallery/demo.gif)\n"
        ),
    )
    gallery = base / "gallery"
    gallery.mkdir(exist_ok=True)
    (gallery / "demo.gif").write_bytes(b"GIF89a...")
    devices = base / "devices"
    devices.mkdir(exist_ok=True)
    (devices / "dash.yaml").write_text(
        'version: "1.0"\nid: dash\nname: Dash\ntype: web_dashboard\n'
        'web_dashboard:\n  url: "http://192.168.42.1/"\nuser_inputs: []\n',
        encoding="utf-8",
    )

    rc = validate.run(str(base), spec_dir=str(SPEC_DIR))
    assert rc == 1
    err = capsys.readouterr().err
    assert "[no_local_gifs] local .gif file found: gallery/demo.gif" in err
    assert "GIFs are excluded from desktop packaging" in err


# ---------------------------------------------------------------------------
# Unknown action hooks, undefined device template vars, docker_deploy dual
# target, and orphan gallery warnings
# ---------------------------------------------------------------------------


def _write_docker_solution(
    base: Path,
    *,
    targets_md: str,
    device_extra: str = "",
) -> None:
    base.mkdir(parents=True, exist_ok=True)
    (base / "solution.yaml").write_text(
        'version: "1.0"\n'
        f"id: {base.name}\n"
        "name: Test Solution\n"
        "intro:\n"
        "  summary: A test solution.\n"
        "  description_file: description.md\n"
        "deployment:\n"
        "  guide_file: guide.md\n",
        encoding="utf-8",
    )
    (base / "description.md").write_text("# Test\n", encoding="utf-8")
    (base / "assets").mkdir(exist_ok=True)
    (base / "assets" / "docker-compose.yml").write_text(
        "services:\n  app:\n    image: alpine:latest\n", encoding="utf-8"
    )
    (base / "devices").mkdir(exist_ok=True)
    (base / "devices" / "deploy.yaml").write_text(
        'version: "1.0"\n'
        "id: deploy\n"
        "name: Deploy\n"
        "type: docker_deploy\n"
        "docker:\n"
        "  compose_file: assets/docker-compose.yml\n"
        "user_inputs:\n"
        "  - id: http_port\n"
        "    name: Port\n"
        "    type: number\n"
        f"{device_extra}",
        encoding="utf-8",
    )
    (base / "devices" / "dash.yaml").write_text(
        'version: "1.0"\n'
        "id: dash\n"
        "name: Dash\n"
        "type: web_dashboard\n"
        'web_dashboard:\n  url: "http://{{host}}:{{http_port}}/"\n',
        encoding="utf-8",
    )
    (base / "guide.md").write_text(
        "## Preset: Default {#default}\n\n"
        "## Step 1: Deploy {#deploy type=docker_deploy required=true config=devices/deploy.yaml}\n\n"
        f"{targets_md}\n\n"
        "## Step 2: Open {#dash type=web_dashboard required=false config=devices/dash.yaml}\n\n"
        "Open dashboard.\n",
        encoding="utf-8",
    )


def test_validate_rejects_unknown_action_hooks(tmp_path, capsys):
    """ActionsConfig additionalProperties=false rejects before_start / on_failure."""
    base = tmp_path / "bad_hooks"
    _write_docker_solution(
        base,
        targets_md=(
            "### Target: Local box {#local type=local config=devices/deploy.yaml default=true}\n\nLocal.\n\n"
            "### Target: Remote box {#remote type=remote config=devices/deploy.yaml}\n\nRemote.\n"
        ),
        device_extra=(
            "actions:\n"
            "  before_start:\n"
            "    - name: bad1\n"
            "      run: echo hi\n"
            "  on_failure:\n"
            "    - name: bad2\n"
            "      run: echo fail\n"
        ),
    )
    rc = validate.run(str(base), spec_dir=str(SPEC_DIR))
    assert rc == 1
    err = capsys.readouterr().err
    assert "before_start" in err
    assert "on_failure" in err


def test_validate_rejects_undefined_device_template_var(tmp_path, capsys):
    """Undefined {{deployment_dir}} in device YAML fails validate."""
    base = tmp_path / "bad_tmpl"
    _write_docker_solution(
        base,
        targets_md=(
            "### Target: Local box {#local type=local config=devices/deploy.yaml default=true}\n\nLocal.\n\n"
            "### Target: Remote box {#remote type=remote config=devices/deploy.yaml}\n\nRemote.\n"
        ),
        device_extra=(
            "actions:\n"
            "  after:\n"
            "    - name: run_hook\n"
            "      env:\n"
            '        DEPLOYMENT_DIR: "{{deployment_dir}}"\n'
            "      run: echo ok\n"
        ),
    )
    rc = validate.run(str(base), spec_dir=str(SPEC_DIR))
    assert rc == 1
    err = capsys.readouterr().err
    assert "[device_template_vars]" in err
    assert "{{deployment_dir}}" in err


def test_validate_docker_deploy_requires_both_local_and_remote(tmp_path, capsys):
    """docker_deploy missing local or remote target fails validate."""
    for label, targets_md, expected_got in [
        (
            "only_remote",
            "### Target: Jetson Orin {#jetson type=remote config=devices/deploy.yaml default=true}\n\nRemote.\n",
            "got: remote",
        ),
        (
            "only_local",
            "### Target: Local box {#local type=local config=devices/deploy.yaml default=true}\n\nLocal.\n",
            "got: local",
        ),
        (
            "no_targets",
            "Deploy directly.\n",
            "got: none",
        ),
    ]:
        base = tmp_path / f"docker_{label}"
        _write_docker_solution(base, targets_md=targets_md)
        rc = validate.run(str(base), spec_dir=str(SPEC_DIR))
        assert rc == 1, label
        err = capsys.readouterr().err
        assert "must expose both 'local' and 'remote' targets" in err
        assert expected_got in err

    # Both present -> passes
    good = tmp_path / "docker_both"
    _write_docker_solution(
        good,
        targets_md=(
            "### Target: Local box {#local type=local config=devices/deploy.yaml default=true}\n\nLocal.\n\n"
            "### Target: Jetson Orin {#jetson type=remote config=devices/deploy.yaml}\n\nRemote.\n"
        ),
    )
    rc = validate.run(str(good), spec_dir=str(SPEC_DIR))
    assert rc == 0


def test_validate_warns_on_orphan_gallery_files(tmp_path, capsys):
    """Unreferenced gallery files emit WARNING while keeping exit code 0."""
    base = tmp_path / "orphan_gallery"
    _write_docker_solution(
        base,
        targets_md=(
            "### Target: Local box {#local type=local config=devices/deploy.yaml default=true}\n\nLocal.\n\n"
            "### Target: Jetson Orin {#jetson type=remote config=devices/deploy.yaml}\n\nRemote.\n"
        ),
    )
    (base / "solution.yaml").write_text(
        'version: "1.0"\n'
        f"id: {base.name}\n"
        "name: Test Solution\n"
        "intro:\n"
        "  summary: A test solution.\n"
        "  cover_image: gallery/used.webp\n"
        "  description_file: description.md\n"
        "deployment:\n"
        "  guide_file: guide.md\n",
        encoding="utf-8",
    )
    gallery = base / "gallery"
    gallery.mkdir(exist_ok=True)
    (gallery / "used.webp").write_text("used", encoding="utf-8")
    (gallery / "cover.svg").write_text("<svg/>", encoding="utf-8")
    (gallery / "ATTRIBUTION.md").write_text("credits", encoding="utf-8")
    (gallery / "README.md").write_text("notes", encoding="utf-8")

    rc = validate.run(str(base), spec_dir=str(SPEC_DIR))
    assert rc == 0
    captured = capsys.readouterr()
    assert "warning(s)" in captured.err
    assert "gallery/cover.svg" in captured.err
    assert "gallery/used.webp" not in captured.err
    assert "ATTRIBUTION.md" not in captured.err
    assert "README.md" not in captured.err


# ---------------------------------------------------------------------------
# M0 Option A+ guardrails: EN/ZH target parity, target_inherit_from,
# Target.device -> device_catalog ratchet, and solution.yaml unknown keys
# ---------------------------------------------------------------------------


def test_en_zh_targets_parity_detects_mismatches():
    en_guide = (
        "## Preset: Demo {#default}\n\n"
        "## Step 1: Deploy {#deploy type=docker_deploy required=true config=devices/a.yaml}\n\n"
        "### Target {#t_local type=local device=recomputer_j40 config=devices/a.yaml default=true}\n\n"
        "### Target {#t_remote type=remote device=recomputer_j40 config=devices/a.yaml}\n\n"
        "## Step 2: Follow {#follow type=docker_deploy required=true config=devices/b.yaml target_inherit_from=deploy}\n\n"
        "### Target {#f_local type=local config=devices/b.yaml default=true}\n\n"
        "### Target {#f_remote type=remote config=devices/b.yaml}\n"
    )
    zh_matching = (
        "## 套餐: 演示 {#default}\n\n"
        "## 步骤 1: 部署 {#deploy type=docker_deploy required=true config=devices/a.yaml}\n\n"
        "### 部署目标 {#t_local type=local device=recomputer_j40 config=devices/a.yaml default=true}\n\n"
        "### 部署目标 {#t_remote type=remote device=recomputer_j40 config=devices/a.yaml}\n\n"
        "## 步骤 2: 跟随 {#follow type=docker_deploy required=true config=devices/b.yaml target_inherit_from=deploy}\n\n"
        "### 部署目标 {#f_local type=local config=devices/b.yaml default=true}\n\n"
        "### 部署目标 {#f_remote type=remote config=devices/b.yaml}\n"
    )
    zh_mismatch = (
        "## 套餐: 演示 {#default}\n\n"
        "## 步骤 1: 部署 {#deploy type=docker_deploy required=true config=devices/a.yaml}\n\n"
        "### 部署目标 {#t_local type=local device=recomputer_j30 config=devices/a.yaml}\n\n"
        "### 部署目标 {#t_other type=local device=recomputer_j40 config=devices/c.yaml}\n\n"
        "## 步骤 2: 跟随 {#follow type=docker_deploy required=true config=devices/b.yaml}\n\n"
        "### 部署目标 {#f_local type=local config=devices/b.yaml default=true}\n"
    )
    en_res = parse_single_language_guide(en_guide, "en")
    assert validate._check_en_zh_targets_parity(
        en_res, parse_single_language_guide(zh_matching, "zh")
    ) == []

    errs = validate._check_en_zh_targets_parity(
        en_res, parse_single_language_guide(zh_mismatch, "zh")
    )
    joined = "\n".join(errs)
    assert "EN/ZH target device mismatch" in joined
    assert "EN/ZH target default flag mismatch" in joined
    assert "EN/ZH target ID mismatch" in joined
    assert "EN/ZH target type mismatch" in joined
    assert "EN/ZH target config_file mismatch" in joined
    assert "EN/ZH target_inherit_from mismatch" in joined
    assert "EN/ZH target count mismatch" in joined


def test_target_inherit_from_validation():
    guide = (
        "## Preset: Demo {#default}\n\n"
        "## Step 1: No Targets {#prep type=manual required=true config=devices/p.yaml}\n\nPrep.\n\n"
        "## Step 2: Deploy {#deploy type=docker_deploy required=true config=devices/d.yaml}\n\n"
        "### Target {#local type=local config=devices/d.yaml default=true}\n\n"
        "### Target {#remote type=remote config=devices/d.yaml}\n\n"
        "## Step 3: Valid {#valid_follow type=docker_deploy required=true config=devices/f.yaml target_inherit_from=deploy}\n\n"
        "### Target {#f_local type=local config=devices/f.yaml default=true}\n\n"
        "### Target {#f_remote type=remote config=devices/f.yaml}\n\n"
        "## Step 4: Self {#self_ref type=docker_deploy required=true config=devices/f.yaml target_inherit_from=self_ref}\n\n"
        "## Step 5: Later {#later_ref type=docker_deploy required=true config=devices/f.yaml target_inherit_from=late_step}\n\n"
        "## Step 6: NoTargetUpstream {#no_target_ref type=docker_deploy required=true config=devices/f.yaml target_inherit_from=prep}\n\n"
        "## Step 7: Late {#late_step type=docker_deploy required=true config=devices/d.yaml}\n\n"
        "### Target {#l_local type=local config=devices/d.yaml default=true}\n\n"
        "### Target {#l_remote type=remote config=devices/d.yaml}\n"
    )
    res = parse_single_language_guide(guide, "en")
    errs = validate._check_target_inherit_from(res, "guide.md")
    joined = "\n".join(errs)
    assert len(errs) == 3
    assert "step '#valid_follow'" not in joined
    assert "pointing to itself" in joined
    assert "does not reference an earlier step" in joined
    assert "defines no ### Target subsections" in joined


def test_target_device_in_catalog_and_ratchet(tmp_path, capsys):
    """Target.device must match intro.device_catalog unless grandfathered in baseline."""
    import json

    base = tmp_path / "target_dev_test"
    _write_docker_solution(
        base,
        targets_md=(
            "### Target {#local type=local device=jetson_ad_hoc config=devices/deploy.yaml default=true}\n\nLocal.\n\n"
            "### Target {#remote type=remote device=jetson_ad_hoc config=devices/deploy.yaml}\n\nRemote.\n"
        ),
    )
    # Without baseline entry -> strict failure
    rc = validate.run(str(base), spec_dir=str(SPEC_DIR))
    assert rc == 1
    err = capsys.readouterr().err
    assert "device='jetson_ad_hoc'" in err
    assert "intro.device_catalog" in err

    # With ratchet baseline entry -> grandfathered pass
    baseline = tmp_path / "baseline.json"
    baseline.write_text(
        json.dumps(
            {
                "target_device_not_in_catalog": [
                    "target_dev_test|default|deploy|local|jetson_ad_hoc",
                    "target_dev_test|default|deploy|remote|jetson_ad_hoc",
                ],
                "solution_yaml_unknown_keys": [],
            }
        ),
        encoding="utf-8",
    )
    rc_baselined = validate.run(str(base), spec_dir=str(SPEC_DIR), baseline_path=baseline)
    assert rc_baselined == 0

    # Aligning device= to intro.device_catalog passes without any baseline
    (base / "solution.yaml").write_text(
        'version: "1.0"\n'
        f"id: {base.name}\n"
        "name: Test Solution\n"
        "intro:\n"
        "  summary: A test solution.\n"
        "  description_file: description.md\n"
        "  device_catalog:\n"
        "    recomputer_j40:\n"
        "      description: Edge host\n"
        "deployment:\n"
        "  guide_file: guide.md\n",
        encoding="utf-8",
    )
    (base / "guide.md").write_text(
        (base / "guide.md").read_text(encoding="utf-8").replace("jetson_ad_hoc", "recomputer_j40"),
        encoding="utf-8",
    )
    rc_aligned = validate.run(str(base), spec_dir=str(SPEC_DIR))
    assert rc_aligned == 0


def test_solution_yaml_unknown_keys_ratchet_catches_misplaced_presets(tmp_path, capsys):
    """Catches eldercare_safety / smart-badge class silent extra='ignore' bugs."""
    import json

    base = tmp_path / "misplaced_keys"
    _write_docker_solution(
        base,
        targets_md=(
            "### Target {#local type=local config=devices/deploy.yaml default=true}\n\nLocal.\n\n"
            "### Target {#remote type=remote config=devices/deploy.yaml}\n\nRemote.\n"
        ),
    )
    (base / "solution.yaml").write_text(
        'version: "1.0"\n'
        f"id: {base.name}\n"
        "name: Test Solution\n"
        "intro:\n"
        "  summary: A test solution.\n"
        "  description_file: description.md\n"
        "presets:\n"
        "  - id: default\n"
        "    name: Misplaced\n"
        "deployment:\n"
        "  guide_file: guide.md\n",
        encoding="utf-8",
    )

    rc = validate.run(str(base), spec_dir=str(SPEC_DIR))
    assert rc == 1
    err = capsys.readouterr().err
    assert "unknown field 'presets'" in err

    # Baselining that key lets legacy pass while any NEW unknown key still fails
    baseline = tmp_path / "baseline.json"
    baseline.write_text(
        json.dumps(
            {
                "target_device_not_in_catalog": [],
                "solution_yaml_unknown_keys": ["misplaced_keys|presets"],
            }
        ),
        encoding="utf-8",
    )
    assert validate.run(str(base), spec_dir=str(SPEC_DIR), baseline_path=baseline) == 0


def test_four_m0_repaired_solutions_are_clean():
    """Ensure the 4 M0-fixed solutions validate cleanly with no stale ratchet entries."""
    import json
    import yaml

    baseline_path = REPO_ROOT / "scripts" / "ci" / "solution-validation-baseline.json"
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    assert not any(
        entry.startswith("unmanned_store_access|")
        for entry in baseline["target_device_not_in_catalog"]
    )
    assert "eldercare_safety|presets" not in baseline["solution_yaml_unknown_keys"]
    assert "eldercare_safety|hardware_requirements" not in baseline["solution_yaml_unknown_keys"]

    eldercare = yaml.safe_load((REPO_ROOT / "solutions/eldercare_safety/solution.yaml").read_text(encoding="utf-8"))
    assert "presets" not in eldercare
    assert "hardware_requirements" not in eldercare
    assert len(eldercare["intro"]["presets"]) == 1

    badge = yaml.safe_load((REPO_ROOT / "solutions/smart-badge-voice-transcription/solution.yaml").read_text(encoding="utf-8"))
    host_group = badge["intro"]["presets"][0]["device_groups"][0]
    assert host_group["description"] == "Jetson Orin NX with JetPack 6.2, RK3576 (8 GB), or RK3588 (8/16 GB); Bluetooth is required."
    assert "or RK3576 with 8 GB RAM; Bluetooth is required." not in host_group
    assert "or RK3588 (8/16 GB); Bluetooth is required." not in host_group

    wio = yaml.safe_load((REPO_ROOT / "solutions/wio_weather_station/solution.yaml").read_text(encoding="utf-8"))
    assert set(wio["intro"]["device_catalog"].keys()) >= {"wio_terminal", "grove_bmp280", "grove_dht11"}
    assert len(wio["intro"]["presets"][0]["device_groups"]) == 3


def test_device_group_role_and_option_verified_schema(tmp_path, capsys):
    """Option A+ optional DeviceGroup.role and DeviceGroupOption.verified validate cleanly."""
    import json

    schema = json.loads((SPEC_DIR / "solution.schema.json").read_text(encoding="utf-8"))
    defs = schema["$defs"]
    assert "role" in defs["DeviceGroup"]["properties"]
    assert "verified" in defs["DeviceGroupOption"]["properties"]
    assert "role" not in defs["DeviceRef"]["properties"]
    assert "verified" not in defs["DeviceRef"]["properties"]

    base = tmp_path / "option_a_plus_fields"
    _write_docker_solution(
        base,
        targets_md=(
            "### Target {#local type=local device=recomputer_j40 config=devices/deploy.yaml default=true}\n\nLocal.\n\n"
            "### Target {#remote type=remote device=recomputer_j40 config=devices/deploy.yaml}\n\nRemote.\n"
        ),
    )
    valid_yaml = (
        'version: "1.0"\n'
        f"id: {base.name}\n"
        "name: Test Solution\n"
        "intro:\n"
        "  summary: A test solution.\n"
        "  description_file: description.md\n"
        "  device_catalog:\n"
        "    recomputer_j40:\n"
        "      description: Edge host\n"
        "  presets:\n"
        "    - id: default\n"
        "      name: Default\n"
        "      verified: [hardware]\n"
        "      device_groups:\n"
        "        - id: compute\n"
        "          name: Host\n"
        "          role: primary_host\n"
        "          type: single\n"
        "          required: true\n"
        "          options:\n"
        "            - device_ref: recomputer_j40\n"
        "              verified: [hardware]\n"
        "          default: recomputer_j40\n"
        "deployment:\n"
        "  guide_file: guide.md\n"
    )
    (base / "solution.yaml").write_text(valid_yaml, encoding="utf-8")
    assert validate.run(str(base), spec_dir=str(SPEC_DIR)) == 0

    # Null values and omitted optional fields must both pass
    (base / "solution.yaml").write_text(
        valid_yaml.replace("role: primary_host", "role: null").replace(
            "verified: [hardware]\n          default:", "verified: null\n          default:"
        ),
        encoding="utf-8",
    )
    assert validate.run(str(base), spec_dir=str(SPEC_DIR)) == 0

    (base / "solution.yaml").write_text(
        valid_yaml.replace("          role: primary_host\n", "").replace(
            "              verified: [hardware]\n", ""
        ),
        encoding="utf-8",
    )
    assert validate.run(str(base), spec_dir=str(SPEC_DIR)) == 0

    # Invalid role enum value must fail JSON Schema validation
    (base / "solution.yaml").write_text(
        valid_yaml.replace("role: primary_host", "role: invalid_role"),
        encoding="utf-8",
    )
    assert validate.run(str(base), spec_dir=str(SPEC_DIR)) == 1
    assert "invalid_role" in capsys.readouterr().err

    # Scalar and non-string verified values must fail JSON Schema validation
    (base / "solution.yaml").write_text(
        valid_yaml.replace("              verified: [hardware]", "              verified: hardware"),
        encoding="utf-8",
    )
    assert validate.run(str(base), spec_dir=str(SPEC_DIR)) == 1
    capsys.readouterr()

    (base / "solution.yaml").write_text(
        valid_yaml.replace("              verified: [hardware]", "              verified: [hardware, 123]"),
        encoding="utf-8",
    )
    assert validate.run(str(base), spec_dir=str(SPEC_DIR)) == 1
    capsys.readouterr()


def test_conversational_voice_ai_local_targets_define_all_env_inputs():
    """Every local target in conversational_voice_ai must expose all mandatory and {{VAR}} base env inputs."""
    import re
    import yaml

    sol_dir = REPO_ROOT / "solutions" / "conversational_voice_ai"
    guide_text = (sol_dir / "guide.md").read_text(encoding="utf-8")
    local_configs = sorted(
        set(re.findall(r"type=local\b[^}]*config=([^\s}]+)", guide_text))
    )
    expected_cloud = {
        "devices/cloud_jetson.yaml",
        "devices/cloud_rk3576.yaml",
        "devices/cloud_rk3588.yaml",
        "devices/cloud_rpi5.yaml",
    }
    expected_local = {
        "devices/local_orin_nx.yaml",
        "devices/local_rk3588_rk1828.yaml",
    }
    assert set(local_configs) == expected_cloud | expected_local

    for rel_cfg in local_configs:
        cfg = yaml.safe_load((sol_dir / rel_cfg).read_text(encoding="utf-8"))
        env = (cfg.get("docker") or {}).get("environment") or {}
        env_vars: set[str] = set()
        for val in env.values():
            env_vars.update(re.findall(r"\{\{(\w+)\}\}", str(val)))
        input_ids = {u["id"] for u in (cfg.get("user_inputs") or [])}
        missing = sorted(env_vars - input_ids)
        assert not missing, f"{rel_cfg} local view missing base user_inputs for: {missing}"

        mandatory = (
            {"LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL", "SYSTEM_PROMPT"}
            if rel_cfg in expected_cloud
            else {"SYSTEM_PROMPT"}
        )
        for var in sorted(mandatory):
            assert env.get(var) == f"{{{{{var}}}}}", f"{rel_cfg} must bind {var} dynamically in local env"
            assert var in input_ids, f"{rel_cfg} must declare {var} in local user_inputs"


def test_workstation_monitoring_jetson_local_preserves_instructions():
    """Appending J30 targets must not strip Wiring / Deployment Complete / Troubleshooting from jetson_local."""
    from sensecraft_solution_spec.markdown_parser import parse_guide_multilang

    sol_dir = REPO_ROOT / "solutions" / "workstation_monitoring"
    parsed, _ = parse_guide_multilang(
        {
            "en": (sol_dir / "guide.md").read_text(encoding="utf-8"),
            "zh": (sol_dir / "guide_zh.md").read_text(encoding="utf-8"),
        }
    )
    step = parsed.presets[0].steps[0]
    by_id = {t.id: t for t in step.targets}
    assert {"jetson_remote", "jetson_local", "j30_remote", "j30_local"} <= set(by_id)
    local_j40 = by_id["jetson_local"]
    assert local_j40.wiring and local_j40.wiring.steps.get("en") and local_j40.wiring.steps.get("zh")
    assert local_j40.post_deploy.get("en") and local_j40.post_deploy.get("zh")
    assert local_j40.troubleshoot.get("en") and local_j40.troubleshoot.get("zh")


def test_wave2_merged_docker_solutions_structure_and_reverse_coverage():
    """Wave 2 Batch 1 (7 pure-Docker solutions) keep exact topology presets, roles, EN/ZH parity, and full coverage."""
    import json
    import yaml
    from sensecraft_solution_spec import markdown_parser as mp

    schema = json.loads((SPEC_DIR / "solution.schema.json").read_text(encoding="utf-8"))
    valid_roles = set(schema["$defs"]["DeviceGroup"]["properties"]["role"]["anyOf"][0]["enum"])
    caps = json.loads((SPEC_DIR / "capabilities.json").read_text(encoding="utf-8"))
    valid_step_types = set((caps.get("deployers") or {}).keys())
    assert valid_step_types

    expected_presets = {
        "bus_violence_detection": ["ip_camera_box"],
        "fire_smoke_detection": ["ip_camera_box", "ai_camera"],
        "mall_customer_flow": ["ip_camera_box"],
        "gun_detection_frigate": ["ip_camera_box"],
        "edge_inspection_surface": ["ip_camera_box", "recamera_pro"],
        "edge_inspection_assembly": ["ip_camera_box", "recamera_pro"],
        "edge_security": ["single_box", "hub_only", "ai_camera"],
        "parking-entry-exit-counting": ["ip_camera_box", "ai_camera"],
        "parking-space-occupancy-detection": ["ip_camera_box", "ai_camera"],
    }
    remote_only_exceptions: set[tuple[str, str]] = set()
    non_docker_presets = {
        ("edge_inspection_assembly", "recamera_pro"),
        ("edge_inspection_surface", "recamera_pro"),
        ("fire_smoke_detection", "ai_camera"),
        ("edge_security", "ai_camera"),
        ("parking-entry-exit-counting", "ai_camera"),
        ("parking-space-occupancy-detection", "ai_camera"),
    }

    def _signature(guide):
        sig = []
        for pr in guide.presets:
            steps_sig = []
            for st in pr.steps:
                targets_sig = [
                    (t.id, t.target_type, t.device, t.config_file, bool(t.default))
                    for t in (st.targets or [])
                ]
                modes_sig = [
                    (m.id, m.device, m.config_file, bool(m.default))
                    for m in (st.modes or [])
                ]
                steps_sig.append(
                    (
                        st.id,
                        st.type,
                        bool(st.required),
                        st.config_file,
                        bool(st.verify_override),
                        st.target_inherit_from,
                        targets_sig,
                        modes_sig,
                    )
                )
            sig.append((pr.id, steps_sig))
        return sig

    prev_provider = mp._STEP_TYPE_PROVIDER
    mp.register_step_type_provider(lambda: valid_step_types)
    try:
        for sol_id, exp_ids in expected_presets.items():
            sol_dir = REPO_ROOT / "solutions" / sol_id
            meta = yaml.safe_load((sol_dir / "solution.yaml").read_text(encoding="utf-8"))
            presets = meta["intro"]["presets"]
            assert [p["id"] for p in presets] == exp_ids, sol_id
            catalog = set(meta["intro"]["device_catalog"].keys())

            en_text = (sol_dir / "guide.md").read_text(encoding="utf-8")
            zh_text = (sol_dir / "guide_zh.md").read_text(encoding="utf-8")

            en_guide = parse_single_language_guide(en_text, "en")
            zh_guide = parse_single_language_guide(zh_text, "zh")
            assert not en_guide.errors, (sol_id, "en", en_guide.errors)
            assert not zh_guide.errors, (sol_id, "zh", zh_guide.errors)
            assert _signature(en_guide) == _signature(zh_guide), (sol_id, "EN/ZH structure mismatch")

            parsed, validation = mp.parse_guide_multilang({"en": en_text, "zh": zh_text})
            assert not parsed.errors, (sol_id, parsed.errors)
            assert validation.valid and not validation.errors, (sol_id, validation.errors)
            assert [p.id for p in parsed.presets] == exp_ids, sol_id

            for pr_meta, pr_parsed in zip(presets, parsed.presets):
                for group in pr_meta["device_groups"]:
                    assert group.get("role") in valid_roles, (sol_id, pr_meta["id"], group["id"], group.get("role"))

                methods_by_device: dict[str, set[str]] = {}
                for step in pr_parsed.steps:
                    if step.config_file:
                        assert (sol_dir / step.config_file).is_file(), (sol_id, step.id, step.config_file)
                    if step.type == "docker_deploy":
                        for target in step.targets or []:
                            if target.device:
                                assert target.config_file, (
                                    sol_id,
                                    pr_meta["id"],
                                    step.id,
                                    target.id,
                                    "device-bound docker_deploy target must declare explicit config_file",
                                )
                            if target.config_file:
                                assert (sol_dir / target.config_file).is_file(), (sol_id, step.id, target.id, target.config_file)
                            if target.device:
                                assert target.device in catalog, (sol_id, pr_meta["id"], target.id, target.device)
                                methods_by_device.setdefault(target.device, set()).add(target.target_type or "local")

                if (sol_id, pr_meta["id"]) in non_docker_presets:
                    continue

                host_refs = [
                    opt["device_ref"]
                    for group in pr_meta["device_groups"]
                    if group.get("role") in ("primary_host", "hub")
                    for opt in (group.get("options") or [])
                ]
                assert host_refs, (sol_id, pr_meta["id"], "expected at least one primary_host/hub option")
                expected_methods = (
                    {"remote"} if (sol_id, pr_meta["id"]) in remote_only_exceptions else {"local", "remote"}
                )
                for ref in host_refs:
                    assert methods_by_device.get(ref) == expected_methods, (
                        sol_id,
                        pr_meta["id"],
                        ref,
                        methods_by_device.get(ref),
                        expected_methods,
                    )
    finally:
        mp.register_step_type_provider(prev_provider)

    # Verification provenance guard:
    # - edge_security/single_box must NOT claim preset-level hardware verification, and across all
    #   its device_groups only recomputer_j40 and recomputer_rk3576 carry option-level verified: [hardware].
    # - edge_security/hub_only keeps its independently documented preset-level verified: [hardware].
    # - edge_security/ai_camera has no end-to-end run on record, so neither camera is marked.
    # - retail_voice makes no unverified hardware claim at preset or option level.
    sec = yaml.safe_load((REPO_ROOT / "solutions/edge_security/solution.yaml").read_text(encoding="utf-8"))
    sec_by_id = {p["id"]: p for p in sec["intro"]["presets"]}
    assert not sec_by_id["single_box"].get("verified")
    assert sec_by_id["hub_only"].get("verified") == ["hardware"]
    assert not sec_by_id["ai_camera"].get("verified")
    verified_ai_camera_opts = {
        o["device_ref"]: o.get("verified")
        for g in sec_by_id["ai_camera"]["device_groups"]
        for o in (g.get("options") or [])
        if o.get("verified")
    }
    assert verified_ai_camera_opts == {}
    verified_single_box_opts = {
        o["device_ref"]: o.get("verified")
        for g in sec_by_id["single_box"]["device_groups"]
        for o in (g.get("options") or [])
        if o.get("verified")
    }
    assert verified_single_box_opts == {
        "recomputer_j40": ["hardware"],
        "recomputer_rk3576": ["hardware"],
    }

    rv = yaml.safe_load((REPO_ROOT / "solutions/retail_voice/solution.yaml").read_text(encoding="utf-8"))
    for pr in rv["intro"]["presets"]:
        assert not pr.get("verified"), f"retail_voice/{pr['id']} must not claim unverified hardware"
        for g in pr["device_groups"]:
            for o in g.get("options") or []:
                assert not o.get("verified"), f"retail_voice/{pr['id']}/{o['device_ref']} must not claim verified"


def test_wave3_recamera_ecosystem_split_and_catalog_integrity():
    """Wave 3: 3 new A-class RDs, artifact provenance, live catalog generator, bilingual constants, and B-class roles."""
    import importlib.util
    import json
    import yaml
    from sensecraft_solution_spec import markdown_parser as mp

    schema = json.loads((SPEC_DIR / "solution.schema.json").read_text(encoding="utf-8"))
    valid_roles = set(schema["$defs"]["DeviceGroup"]["properties"]["role"]["anyOf"][0]["enum"])
    caps = json.loads((SPEC_DIR / "capabilities.json").read_text(encoding="utf-8"))
    valid_step_types = set((caps.get("deployers") or {}).keys())

    # 1. Verify the 3 new A-class standalone RDs + exact artifact provenance against devices/apps/*.yaml
    a_class_expected = {
        "recamera_ocr_reader": ["ai_camera", "ip_camera_box"],
        "recamera_drowsiness_detection": ["ai_camera", "ip_camera_box"],
        "recamera_face_analysis": ["ai_camera", "ip_camera_box"],
    }
    standalone_to_source = {
        "solutions/recamera_ocr_reader/devices/recamera_ppocr.yaml": "solutions/recamera_ecosystem/devices/apps/recamera_ppocr.yaml",
        "solutions/recamera_drowsiness_detection/devices/recamera_drowsiness.yaml": "solutions/recamera_ecosystem/devices/apps/recamera_facemesh_drowsiness.yaml",
        "solutions/recamera_face_analysis/devices/recamera_face_analysis.yaml": "solutions/recamera_ecosystem/devices/apps/recamera_face_analysis.yaml",
    }

    def _sig(guide):
        return [
            (
                pr.id,
                [
                    (
                        st.id,
                        st.type,
                        bool(st.required),
                        st.config_file,
                        bool(st.verify_override),
                        st.target_inherit_from,
                        [(t.id, t.target_type, t.device, t.config_file, bool(t.default)) for t in (st.targets or [])],
                        [(m.id, m.config_file, bool(m.default)) for m in (st.modes or [])],
                    )
                    for st in pr.steps
                ],
            )
            for pr in guide.presets
        ]

    prev_provider = mp._STEP_TYPE_PROVIDER
    mp.register_step_type_provider(lambda: valid_step_types)
    try:
        for sol_id, exp_presets in a_class_expected.items():
            sol_dir = REPO_ROOT / "solutions" / sol_id
            assert validate.run(str(sol_dir), spec_dir=str(SPEC_DIR)) == 0, sol_id
            meta = yaml.safe_load((sol_dir / "solution.yaml").read_text(encoding="utf-8"))
            assert meta["intro"]["solution_type"] == "solution"
            presets = meta["intro"]["presets"]
            assert [p["id"] for p in presets] == exp_presets, sol_id
            expected_verified_opts = {
                ("recamera_ocr_reader", "ip_camera_box"): {
                    "recomputer_rk3588",
                },
                ("recamera_face_analysis", "ip_camera_box"): {
                    "recomputer_j30",
                    "recomputer_rk3588",
                },
                ("recamera_drowsiness_detection", "ip_camera_box"): {
                    "recomputer_j30",
                    "recomputer_rk3588",
                },
                # Sources: hardware_runs in readiness/<id>.yaml
                ("recamera_face_analysis", "ai_camera"): {"recamera_2002"},
                ("recamera_drowsiness_detection", "ai_camera"): {"recamera_2002"},
            }
            for pr in presets:
                assert not pr.get("verified"), f"{sol_id}/{pr['id']} must not fabricate hardware verification"
                allowed_hw = expected_verified_opts.get((sol_id, pr["id"]), set())
                for g in pr["device_groups"]:
                    assert g.get("role") in valid_roles, (sol_id, pr["id"], g["id"])
                    for o in g.get("options") or []:
                        if o["device_ref"] in allowed_hw:
                            assert o.get("verified") == ["hardware"], f"{sol_id}/{pr['id']}/{o['device_ref']}"
                        else:
                            assert not o.get("verified"), f"{sol_id}/{pr['id']}/{o['device_ref']}"

            en_text = (sol_dir / "guide.md").read_text(encoding="utf-8")
            zh_text = (sol_dir / "guide_zh.md").read_text(encoding="utf-8")
            en_g = parse_single_language_guide(en_text, "en")
            zh_g = parse_single_language_guide(zh_text, "zh")
            assert not en_g.errors and not zh_g.errors
            assert _sig(en_g) == _sig(zh_g), (sol_id, "EN/ZH structure mismatch")
            parsed, validation = mp.parse_guide_multilang({"en": en_text, "zh": zh_text})
            assert not parsed.errors and validation.valid and not validation.errors
            for pr in parsed.presets:
                for st in pr.steps:
                    assert st.config_file and (sol_dir / st.config_file).is_file(), (sol_id, pr.id, st.id)

        # Artifact provenance, strict input validation, behavioral shell checks, and no system Mosquitto mutation
        import re
        import subprocess

        def _extract_validation_prefix(script: str) -> str:
            lines = []
            for ln in script.splitlines():
                if ln.strip().startswith(("OPTS=", "CONF=")):
                    break
                lines.append(ln)
            return "\n".join(lines) + "\n"

        for dst_rel, src_rel in standalone_to_source.items():
            dst = yaml.safe_load((REPO_ROOT / dst_rel).read_text(encoding="utf-8"))
            src = yaml.safe_load((REPO_ROOT / src_rel).read_text(encoding="utf-8"))
            assert dst["type"] == src["type"] == "recamera_cpp"
            assert dst["ssh"] == src["ssh"]
            assert dst["binary"] == src["binary"], f"binary mismatch between {dst_rel} and {src_rel}"

            # User inputs match source modulo added strict validation on mqtt_host / mqtt_port
            # and corrected MAR sensitivity labels on recamera_drowsiness.yaml
            dst_inputs = dst["user_inputs"]
            src_inputs = src["user_inputs"]
            assert [u["id"] for u in dst_inputs] == [u["id"] for u in src_inputs], dst_rel
            for du, su in zip(dst_inputs, src_inputs):
                if du["id"] in ("mqtt_host", "mqtt_port"):
                    pat = (du.get("validation") or {}).get("pattern")
                    assert pat, (dst_rel, du["id"], "missing validation pattern")
                    rx = re.compile(pat)
                    if du["id"] == "mqtt_host":
                        assert rx.match("localhost") and rx.match("192.168.1.50") and rx.match("mqtt.local")
                        assert not rx.match("127.0.0.1; id") and not rx.match("$(whoami)")
                    else:
                        assert rx.match("1883") and rx.match("1884") and rx.match("65535")
                        assert not rx.match("0") and not rx.match("65536") and not rx.match("1883;id")
                    du_stripped = {k: v for k, v in du.items() if k != "validation"}
                    assert du_stripped == su, (dst_rel, du["id"])
                elif du["id"] == "mar_threshold":
                    # Corrected sensitivity labels: lower MAR = higher sensitivity
                    assert [o["value"] for o in du["options"]] == [o["value"] for o in su["options"]] == ["0.55", "0.65", "0.75"]
                    assert du["default"] == su["default"] == "0.65"
                    opt_by_val = {o["value"]: o for o in du["options"]}
                    assert "High" in opt_by_val["0.55"]["label"] and "高" in opt_by_val["0.55"]["label_i18n"]["zh"]
                    assert "Low" in opt_by_val["0.75"]["label"] and "低" in opt_by_val["0.75"]["label_i18n"]["zh"]
                else:
                    assert du == su, (dst_rel, du["id"])

            assert (dst.get("actions") or {}).get("before") == (src.get("actions") or {}).get("before"), dst_rel
            dst_after = (dst.get("actions") or {}).get("after") or []
            src_after_no_mqtt = [
                a for a in ((src.get("actions") or {}).get("after") or [])
                if a["name"] != "Enable external MQTT access"
            ]
            assert [a["name"] for a in dst_after] == [a["name"] for a in src_after_no_mqtt], dst_rel
            for da in dst_after:
                assert "mosquitto.conf" not in da["run"] and "allow_anonymous" not in da["run"], dst_rel
                if da["name"] == "Disable Node-RED autostart":
                    sa = next(a for a in src_after_no_mqtt if a["name"] == da["name"])
                    assert da == sa, (dst_rel, da["name"])
                else:
                    prefix = _extract_validation_prefix(da["run"])
                    base_vars = {
                        "mqtt_host": "localhost",
                        "mqtt_port": "1883",
                        "enhance": "clahe",
                        "ear_threshold": "0.21",
                        "mar_threshold": "0.65",
                        "enable_blur": "true",
                    }
                    def _run_prefix(overrides):
                        vals = {**base_vars, **overrides}
                        rendered = prefix
                        for k, v in vals.items():
                            rendered = rendered.replace("{{" + k + "}}", v)
                        return subprocess.run(["/bin/sh", "-c", rendered], capture_output=True, text=True)

                    assert _run_prefix({}).returncode == 0, (dst_rel, da["name"], "valid defaults failed")
                    assert _run_prefix({"mqtt_host": "192.168.1.50", "mqtt_port": "65535"}).returncode == 0
                    assert _run_prefix({"mqtt_host": "bad host!"}).returncode != 0
                    assert _run_prefix({"mqtt_port": "0"}).returncode != 0
                    assert _run_prefix({"mqtt_port": "65536"}).returncode != 0
                    assert _run_prefix({"mqtt_port": "abc"}).returncode != 0

        # Pro OCR stable activation contract (including conditional MQTT forwarding)
        pro_ocr = yaml.safe_load(
            (REPO_ROOT / "solutions/recamera_ocr_reader/devices/recamera_pro_ocr.yaml").read_text(encoding="utf-8")
        )
        assert pro_ocr["type"] == "recamera_pro_app"
        assert pro_ocr["recamera_pro_app"]["app_id"] == "ppocr-reader"
        assert pro_ocr["recamera_pro_app"]["config"] == {"output_channels": ["ws"]}
        assert pro_ocr["recamera_pro_app"]["config_when"] == [
            {
                "when_present": "mqtt_host",
                "config": {
                    "output_channels": ["ws", "mqtt"],
                    "dMqtt": {
                        "sURL": "{{mqtt_host}}",
                        "iPort": "{{mqtt_port}}",
                        "sTopic": "{{device_name}}",
                        "sUsername": "{{mqtt_username}}",
                        "sPassword": "{{mqtt_password}}",
                    },
                },
            }
        ]
        assert pro_ocr["ssh"]["port"] == 443 and pro_ocr["ssh"]["default_user"] == "admin"
        assert [u["id"] for u in pro_ocr["user_inputs"]] == [
            "device_name",
            "mqtt_host",
            "mqtt_port",
            "mqtt_username",
            "mqtt_password",
        ]

        # 2. Verify recamera_ecosystem via the REAL catalog generator + single-preset structure
        eco_dir = REPO_ROOT / "solutions/recamera_ecosystem"
        assert validate.run(str(eco_dir), spec_dir=str(SPEC_DIR)) == 0
        eco = yaml.safe_load((eco_dir / "solution.yaml").read_text(encoding="utf-8"))
        assert eco["intro"]["solution_type"] == "technical"
        assert [p["id"] for p in eco["intro"]["presets"]] == ["object_detection"]
        for g in eco["intro"]["presets"][0]["device_groups"]:
            assert g.get("role") in valid_roles

        spec = importlib.util.spec_from_file_location(
            "generate_recamera_catalog", REPO_ROOT / "scripts/generate_recamera_catalog.py"
        )
        assert spec and spec.loader
        gen_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gen_mod)
        catalog = gen_mod.build(with_sizes=False)
        generated_apps = catalog["apps"]
        assert len(generated_apps) == 13
        generated_ids = [a["id"] for a in generated_apps]
        assert len(set(generated_ids)) == 13
        for entry in generated_apps:
            assert entry["package"]["url"] and entry["package"]["filename"], entry["id"]
            for m in entry["models"]:
                assert m["url"] and m["filename"] and m["target_path"], (entry["id"], m)

        console_app = yaml.safe_load((eco_dir / "devices/recamera_console_app.yaml").read_text(encoding="utf-8"))
        app_input = next(u for u in console_app["user_inputs"] if u["id"] == "app_id")
        fallback_ids = {opt["value"] for opt in app_input["options"]}
        assert fallback_ids == set(generated_ids), "recamera_console_app.yaml fallback options drifted from generated catalog"

        eco_en_txt = (eco_dir / "guide.md").read_text(encoding="utf-8")
        eco_zh_txt = (eco_dir / "guide_zh.md").read_text(encoding="utf-8")
        eco_en = parse_single_language_guide(eco_en_txt, "en")
        eco_zh = parse_single_language_guide(eco_zh_txt, "zh")
        assert not eco_en.errors and not eco_zh.errors
        assert _sig(eco_en) == _sig(eco_zh)

        # 3. Bilingual operational constant parity (console version, 13 app IDs, package versions, privacy defaults)
        for lang_txt in (eco_en_txt, eco_zh_txt):
            assert "0.5.11" in lang_txt and "0.5.6" not in lang_txt
        for desc_path in (eco_dir / "description.md", eco_dir / "description_zh.md"):
            desc_txt = desc_path.read_text(encoding="utf-8")
            for app_id in generated_ids:
                assert app_id in desc_txt, (desc_path.name, app_id)
            assert "crayfish-fight" in desc_txt, desc_path.name

        for lang_file in ("guide.md", "guide_zh.md"):
            fa_txt = (REPO_ROOT / "solutions/recamera_face_analysis" / lang_file).read_text(encoding="utf-8")
            assert "BLUR_ENABLED=1" in fa_txt and "enable_blur=true" in fa_txt and "0.6.4" in fa_txt
            assert "1883" in fa_txt and "mosquitto_sub" in fa_txt and "mosquitto.conf" in fa_txt
            dr_txt = (REPO_ROOT / "solutions/recamera_drowsiness_detection" / lang_file).read_text(encoding="utf-8")
            assert "0.4.2" in dr_txt and "1883" in dr_txt and "mosquitto_sub" in dr_txt and "mosquitto.conf" in dr_txt
            assert "zero video leaving the device" not in dr_txt.lower() and "原始视频不出设备" not in dr_txt
            ocr_txt = (REPO_ROOT / "solutions/recamera_ocr_reader" / lang_file).read_text(encoding="utf-8")
            assert "ppocr-reader_0.6.1_riscv64.deb" in ocr_txt and "ocr" in ocr_txt
            assert "1883" in ocr_txt and "mosquitto_sub" in ocr_txt and "mosquitto.conf" in ocr_txt
            assert "sscma-node" in ocr_txt and "mqtt_username" in ocr_txt and "mqtt_password" in ocr_txt
            assert "sha256:" not in ocr_txt
            usa_txt = (REPO_ROOT / "solutions/unmanned_store_access" / lang_file).read_text(encoding="utf-8")
            assert "sha256:" not in usa_txt

        # Verify unified ai_camera ### Mode parity on recamera_ocr_reader, recamera_face_analysis, recamera_drowsiness_detection & recamera_heatmap_grafana
        for sol_id, step_id, exp_modes in (
            (
                "recamera_ocr_reader",
                "deploy_ocr_camera",
                [
                    ("recamera_pro", "recamera_pro", "devices/recamera_pro_ocr.yaml", True),
                    ("recamera_2002", "recamera_2002", "devices/recamera_ppocr.yaml", False),
                ],
            ),
            (
                "recamera_face_analysis",
                "deploy_face_analysis",
                [
                    ("recamera_pro", "recamera_pro", "devices/recamera_pro_face_analysis.yaml", True),
                    ("recamera_2002", "recamera_2002", "devices/recamera_face_analysis.yaml", False),
                ],
            ),
            (
                "recamera_drowsiness_detection",
                "deploy_drowsiness",
                [
                    ("recamera_pro", "recamera_pro", "devices/recamera_pro_drowsiness.yaml", True),
                    ("recamera_2002", "recamera_2002", "devices/recamera_drowsiness.yaml", False),
                ],
            ),
            (
                "recamera_heatmap_grafana",
                "deploy_camera",
                [
                    ("recamera_pro", "recamera_pro", "devices/recamera_pro.yaml", True),
                    ("recamera_2002", "recamera_2002", "devices/recamera_cpp.yaml", False),
                ],
            ),
        ):
            sol_dir = REPO_ROOT / "solutions" / sol_id
            for lang, fname in (("en", "guide.md"), ("zh", "guide_zh.md")):
                g = parse_single_language_guide((sol_dir / fname).read_text(encoding="utf-8"), lang)
                assert not g.errors, (sol_id, fname, g.errors)
                ai_preset = next(p for p in g.presets if p.id == "ai_camera")
                step = next(s for s in ai_preset.steps if s.id == step_id)
                got_modes = [(m.id, m.device, m.config_file, bool(m.default)) for m in (step.modes or [])]
                assert got_modes == exp_modes, (sol_id, fname, got_modes)

        for desc_file in ("description.md", "description_zh.md"):
            hm_desc = (REPO_ROOT / "solutions/recamera_heatmap_grafana" / desc_file).read_text(encoding="utf-8")
            for key in ("zone.entry_count", "zone.exit_count", "zone.browsing_count", "zone.engaged_count", "zone.assist_count"):
                assert key in hm_desc, (desc_file, key)
    finally:
        mp.register_step_type_provider(prev_provider)

    # 4. Verify B-class target updates (recamera_heatmap_grafana jetson camera + roles)
    hm = yaml.safe_load((REPO_ROOT / "solutions/recamera_heatmap_grafana/solution.yaml").read_text(encoding="utf-8"))
    hm_by_id = {p["id"]: p for p in hm["intro"]["presets"]}
    jetson_refs = {
        o["device_ref"]
        for g in hm_by_id["jetson"]["device_groups"]
        for o in (g.get("options") or [])
    }
    assert "generic_ip_camera" in jetson_refs
    for sol_id in ("recamera_heatmap_grafana", "fall_detection", "rebot_agent_arm"):
        data = yaml.safe_load((REPO_ROOT / "solutions" / sol_id / "solution.yaml").read_text(encoding="utf-8"))
        for pr in data["intro"]["presets"]:
            for g in pr.get("device_groups") or []:
                assert g.get("role") in valid_roles, (sol_id, pr["id"], g["id"])


def test_validate_mode_device_not_in_catalog_rejected():
    """Target.device and Mode.device must match intro.device_catalog and reject malformed values."""
    from sensecraft_solution_spec import markdown_parser as mp

    prev_provider = mp._STEP_TYPE_PROVIDER
    mp.register_step_type_provider(lambda: {"recamera_pro_app", "recamera_cpp", "docker_deploy"})
    try:
        sol_data = {"intro": {"device_catalog": {"recamera_pro": {"description": "Pro"}}}}
        bad_attr_cases = (
            ("device=unknown_cam config=devices/pro.yaml default=true", "unknown_cam"),
            ("device=false config=devices/pro.yaml default=true", "false"),
            ('device="" config=devices/pro.yaml default=true', "empty quoted"),
            ('device="   " config=devices/pro.yaml default=true', "blank quoted"),
            ('device=" recamera_pro " config=devices/pro.yaml default=true', "padded"),
            ("device= config=devices/pro.yaml default=true", "empty unquoted before attr"),
            ("config=devices/pro.yaml default=true device=", "empty unquoted at end"),
        )
        for attrs, label in bad_attr_cases:
            mode_guide = parse_single_language_guide(
                "## Preset: AI Camera {#ai_camera}\n\n"
                "## Step 1: Deploy {#deploy type=recamera_pro_app required=true config=devices/pro.yaml}\n\n"
                f"### Mode: Bad Device {{#bad {attrs}}}\n\n"
                "Deploy.\n",
                "en",
            )
            m_errs = validate._check_target_device_in_catalog(mode_guide, "guide.md", "demo_sol", sol_data)
            assert len(m_errs) == 1, (label, m_errs)
            assert "mode '#bad'" in m_errs[0], (label, m_errs)

            target_guide = parse_single_language_guide(
                "## Preset: AI Camera {#ai_camera}\n\n"
                "## Step 1: Deploy {#deploy type=docker_deploy required=true config=devices/pro.yaml}\n\n"
                f"### Target {{#bad_t type=local {attrs}}}\n\n"
                "Deploy.\n",
                "en",
            )
            t_errs = validate._check_target_device_in_catalog(target_guide, "guide.md", "demo_sol", sol_data)
            assert len(t_errs) == 1, (label, t_errs)
            assert "target '#bad_t'" in t_errs[0], (label, t_errs)
    finally:
        mp.register_step_type_provider(prev_provider)


def test_duplicate_step_id_with_different_mode_device_rejected():
    """Two presets sharing a step ID whose modes differ only by device= must be rejected."""
    from sensecraft_solution_spec import markdown_parser as mp

    prev_provider = mp._STEP_TYPE_PROVIDER
    mp.register_step_type_provider(lambda: {"recamera_pro_app"})
    try:
        guide = parse_single_language_guide(
            "## Preset: A {#preset_a}\n\n"
            "## Step 1: Deploy {#deploy type=recamera_pro_app required=true config=devices/pro.yaml}\n\n"
            "### Mode: Cam {#cam device=recamera_pro config=devices/pro.yaml default=true}\n\n"
            "Deploy.\n\n"
            "## Preset: B {#preset_b}\n\n"
            "## Step 1: Deploy {#deploy type=recamera_pro_app required=true config=devices/pro.yaml}\n\n"
            "### Mode: Cam {#cam device=recamera_2002 config=devices/pro.yaml default=true}\n\n"
            "Deploy.\n",
            "en",
        )
    finally:
        mp.register_step_type_provider(prev_provider)

    errs = validate._check_duplicate_step_ids(guide, "guide.md", "en")
    assert len(errs) == 1 and "#deploy" in errs[0]


def test_wave2_batch2_mode_cross_deployer_merge():
    """Wave 2 Batch 2: 3 cross-deployer ### Mode solutions merged with Mode.device === device_ref and EN/ZH parity."""
    import json
    import yaml
    from sensecraft_solution_spec import markdown_parser as mp

    schema = json.loads((SPEC_DIR / "solution.schema.json").read_text(encoding="utf-8"))
    valid_roles = set(schema["$defs"]["DeviceGroup"]["properties"]["role"]["anyOf"][0]["enum"])
    caps = json.loads((SPEC_DIR / "capabilities.json").read_text(encoding="utf-8"))
    valid_step_types = set((caps.get("deployers") or {}).keys())

    expected = {
        "crayfish_behavior_recognition": {
            "preset_id": "ai_camera",
            "primary_group": "camera",
            "primary_role": "edge_camera",
            "primary_devices": ["recamera_pro", "recamera_2002"],
            "mode_steps": {
                "deploy_crayfish": [("recamera_pro", "recamera_pro"), ("recamera_2002", "recamera_2002")],
            },
        },
        # recamera_2002 is temporarily withdrawn pending SG2002 rep-counting /
        # compensation-alert port; keep unified ai_camera preset with recamera_pro only.
        "rehab_posture_analysis": {
            "preset_id": "ai_camera",
            "primary_group": "camera",
            "primary_role": "edge_camera",
            "primary_devices": ["recamera_pro"],
            "mode_steps": {
                "deploy_rehab": [],
                "verify_rehab": [],
            },
        },
        "reterminal_e1003_ha": {
            "preset_id": "smart_home_panel",
            "primary_group": "panel",
            "primary_role": "display_terminal",
            "primary_devices": ["reterminal_e_series", "sensecap_indicator", "reterminal_d1001"],
            "mode_steps": {
                "flash_panel": [
                    ("e1003_usb", "reterminal_e_series"),
                    ("indicator_usb", "sensecap_indicator"),
                    ("d1001_usb", "reterminal_d1001"),
                ],
                "connect_ha": [
                    ("e1003_ha", "reterminal_e_series"),
                    ("indicator_ha", "sensecap_indicator"),
                ],
            },
        },
    }

    def _sig(guide):
        return [
            (
                pr.id,
                [
                    (
                        st.id,
                        st.type,
                        bool(st.required),
                        st.config_file,
                        bool(st.verify_override),
                        st.target_inherit_from,
                        [(t.id, t.target_type, t.device, t.config_file, bool(t.default)) for t in (st.targets or [])],
                        [(m.id, m.device, m.config_file, bool(m.default)) for m in (st.modes or [])],
                    )
                    for st in pr.steps
                ],
            )
            for pr in guide.presets
        ]

    prev_provider = mp._STEP_TYPE_PROVIDER
    mp.register_step_type_provider(lambda: valid_step_types)
    try:
        for sol_id, spec_cfg in expected.items():
            sol_dir = REPO_ROOT / "solutions" / sol_id
            assert validate.run(str(sol_dir), spec_dir=str(SPEC_DIR)) == 0, sol_id
            meta = yaml.safe_load((sol_dir / "solution.yaml").read_text(encoding="utf-8"))
            catalog = set(meta["intro"]["device_catalog"].keys())
            presets = meta["intro"]["presets"]
            assert [p["id"] for p in presets] == [spec_cfg["preset_id"]], sol_id

            pr_meta = presets[0]
            assert not pr_meta.get("verified"), f"{sol_id} must not fabricate hardware verification"
            groups_by_id = {g["id"]: g for g in pr_meta["device_groups"]}
            for g in pr_meta["device_groups"]:
                assert g.get("role") in valid_roles, (sol_id, g["id"], g.get("role"))
                for o in g.get("options") or []:
                    # Source: hardware_runs in readiness/rehab_posture_analysis.yaml
                    if (sol_id, o["device_ref"]) == ("rehab_posture_analysis", "recamera_pro"):
                        assert o.get("verified") == ["hardware"]
                    else:
                        assert not o.get("verified"), (sol_id, g["id"], o["device_ref"])

            primary = groups_by_id[spec_cfg["primary_group"]]
            assert primary["role"] == spec_cfg["primary_role"]
            assert [o["device_ref"] for o in primary["options"]] == spec_cfg["primary_devices"]

            en_text = (sol_dir / "guide.md").read_text(encoding="utf-8")
            zh_text = (sol_dir / "guide_zh.md").read_text(encoding="utf-8")
            en_g = parse_single_language_guide(en_text, "en")
            zh_g = parse_single_language_guide(zh_text, "zh")
            assert not en_g.errors and not zh_g.errors
            assert _sig(en_g) == _sig(zh_g), (sol_id, "EN/ZH structure mismatch")

            merged, validation = mp.parse_guide_multilang({"en": en_text, "zh": zh_text})
            assert not merged.errors and validation.valid and not validation.errors
            steps_by_id = {s.id: s for s in merged.presets[0].steps}
            for step_id, expected_modes in spec_cfg["mode_steps"].items():
                step = steps_by_id[step_id]
                actual_modes = [(m.id, m.device) for m in (step.modes or [])]
                assert actual_modes == expected_modes, (sol_id, step_id, actual_modes, expected_modes)
                for m in step.modes or []:
                    assert m.device in catalog, (sol_id, step_id, m.id, m.device)
                    assert m.config_file and (sol_dir / m.config_file).is_file(), (sol_id, step_id, m.id, m.config_file)
    finally:
        mp.register_step_type_provider(prev_provider)

    # Verify rehab_posture_analysis verify dashboard inherits host from unified deploy_rehab step
    for fname in ("verify_recamera_pro.yaml",):
        vdata = yaml.safe_load((REPO_ROOT / "solutions/rehab_posture_analysis/devices" / fname).read_text(encoding="utf-8"))
        assert vdata.get("inherit_host_from") == "deploy_rehab", fname


# ---------------------------------------------------------------------------
# Device-conditional steps (when_device / when_device_required) validation
# ---------------------------------------------------------------------------


def _write_conditional_solution(
    base: Path,
    sol_yaml: str,
    guide_en: str,
    guide_zh: str | None = None,
    device_files: dict[str, str] | None = None,
) -> None:
    base.mkdir(parents=True, exist_ok=True)
    (base / "solution.yaml").write_text(sol_yaml, encoding="utf-8")
    (base / "description.md").write_text("# Desc\n", encoding="utf-8")
    (base / "guide.md").write_text(guide_en, encoding="utf-8")
    if guide_zh is not None:
        (base / "guide_zh.md").write_text(guide_zh, encoding="utf-8")
    devices = base / "devices"
    devices.mkdir(exist_ok=True)
    for fname, content in (device_files or {}).items():
        (devices / fname).write_text(content, encoding="utf-8")


_COND_BASE_YAML = """\
version: "1.0"
id: cond_test
name: Conditional Test
intro:
  summary: Conditional step validation test.
  description_file: description.md
  device_catalog:
    dev_a:
      description: Device A
    dev_b:
      description: Device B
    dev_c:
      description: Device C (not in preset)
  presets:
    - id: main
      name: Main
      device_groups:
        - id: terminal
          name: Terminal
          type: single
          required: true
          options:
            - device_ref: dev_a
            - device_ref: dev_b
          default: dev_a
deployment:
  guide_file: guide.md
"""


def test_validate_when_device_happy_path_passes(tmp_path, capsys):
    base = tmp_path / "cond_ok"
    _write_conditional_solution(
        base,
        _COND_BASE_YAML,
        guide_en=(
            "## Preset: Main {#main}\n\n"
            "## Step 1: Flash A {#flash_a type=manual required=true when_device=dev_a}\n\n"
            "Only for A.\n\n"
            "## Step 2: Flash B {#flash_b type=manual required=false when_device=dev_b when_device_required=true}\n\n"
            "Only for B.\n\n"
            "## Step 3: Dashboard {#dash type=web_dashboard required=true config=devices/dash.yaml}\n\n"
            "Open dashboard.\n"
        ),
        guide_zh=(
            "## 套餐: 主套餐 {#main}\n\n"
            "## 步骤 1: 烧录 A {#flash_a type=manual required=true when_device=dev_a}\n\n"
            "仅 A。\n\n"
            "## 步骤 2: 烧录 B {#flash_b type=manual required=false when_device=dev_b when_device_required=true}\n\n"
            "仅 B。\n\n"
            "## 步骤 3: 面板 {#dash type=web_dashboard required=true config=devices/dash.yaml}\n\n"
            "打开面板。\n"
        ),
        device_files={"dash.yaml": "id: dash\nname: Dash\ntype: web_dashboard\n"},
    )
    rc = validate.run(str(base), spec_dir=str(SPEC_DIR))
    err = capsys.readouterr().err
    assert rc == 0, err


def test_validate_when_device_unknown_catalog_and_not_in_preset_fails(tmp_path, capsys):
    base = tmp_path / "cond_unknown"
    _write_conditional_solution(
        base,
        _COND_BASE_YAML,
        guide_en=(
            "## Preset: Main {#main}\n\n"
            "## Step 1: Ghost {#s1 type=manual required=true when_device=no_such_dev}\n\n"
            "Unknown.\n\n"
            "## Step 2: OutOfPreset {#s2 type=manual required=true when_device=dev_c}\n\n"
            "Not in preset groups.\n\n"
            "## Step 3: Verify {#dash type=web_dashboard required=true config=devices/dash.yaml}\n\n"
            "Open.\n"
        ),
        device_files={"dash.yaml": "id: dash\nname: Dash\ntype: web_dashboard\n"},
    )
    rc = validate.run(str(base), spec_dir=str(SPEC_DIR))
    err = capsys.readouterr().err
    assert rc == 1
    assert "no_such_dev" in err
    assert "dev_c" in err


def test_validate_when_device_duplicate_step_mismatch_across_presets_fails(tmp_path, capsys):
    base = tmp_path / "cond_dup"
    sol_yaml = """\
version: "1.0"
id: cond_dup
name: Dup Test
intro:
  summary: Test duplicate step mismatch.
  description_file: description.md
  device_catalog:
    dev_a:
      description: A
    dev_b:
      description: B
  presets:
    - id: p1
      name: P1
      device_groups:
        - id: g
          name: G
          type: single
          options:
            - device_ref: dev_a
            - device_ref: dev_b
          default: dev_a
    - id: p2
      name: P2
      device_groups:
        - id: g
          name: G
          type: single
          options:
            - device_ref: dev_a
            - device_ref: dev_b
          default: dev_a
deployment:
  guide_file: guide.md
"""
    _write_conditional_solution(
        base,
        sol_yaml,
        guide_en=(
            "## Preset: P1 {#p1}\n\n"
            "## Step 1: Shared {#shared type=manual required=true when_device=dev_a}\n\nHi.\n\n"
            "## Step 2: Verify {#v1 type=web_dashboard required=true config=devices/dash.yaml}\n\nOk.\n\n"
            "## Preset: P2 {#p2}\n\n"
            "## Step 1: Shared {#shared type=manual required=true when_device=dev_b}\n\nHi.\n\n"
            "## Step 2: Verify {#v2 type=web_dashboard required=true config=devices/dash.yaml}\n\nOk.\n"
        ),
        device_files={"dash.yaml": "id: dash\nname: Dash\ntype: web_dashboard\n"},
    )
    rc = validate.run(str(base), spec_dir=str(SPEC_DIR))
    err = capsys.readouterr().err
    assert rc == 1
    assert "shared" in err
    assert "already used in preset" in err


def test_validate_when_device_inherit_mismatch_exact_mode_target_and_aliases(tmp_path, capsys):
    # 1. Otherwise-valid fixture with mode config nested inherit_host_from -> exact step id
    base_mode = tmp_path / "cond_inherit_mode"
    _write_conditional_solution(
        base_mode,
        _COND_BASE_YAML,
        guide_en=(
            "## Preset: Main {#main}\n\n"
            "## Step 1: Host {#host type=docker_deploy required=true config=devices/host_local.yaml when_device=dev_a}\n\n"
            "Host.\n\n"
            "### Target {#host_local type=local config=devices/host_local.yaml default=true}\n\nLocal.\n\n"
            "### Target {#host_remote type=remote config=devices/host_remote.yaml}\n\nRemote.\n\n"
            "## Step 2: Dashboard {#dash type=web_dashboard required=true config=devices/dash.yaml}\n\n"
            "Dashboard.\n\n"
            "### Mode: Remote View {#m1 config=devices/dash_mode.yaml default=true}\n\n"
            "Mode inherits from conditional host.\n"
        ),
        device_files={
            "host_local.yaml": "id: host_local\nname: Host Local\ntype: docker_local\n",
            "host_remote.yaml": "id: host_remote\nname: Host Remote\ntype: docker_remote\n",
            "dash.yaml": "id: dash\nname: Dash\ntype: web_dashboard\n",
            "dash_mode.yaml": (
                "id: dash_mode\nname: Dash Mode\ntype: web_dashboard\n"
                "ssh:\n  inherit_host_from: host\n"
            ),
        },
    )
    rc = validate.run(str(base_mode), spec_dir=str(SPEC_DIR))
    err = capsys.readouterr().err
    assert rc == 1
    assert "1 error(s)" in err, err
    assert "inherit_host_from='host' (resolved to 'host')" in err
    assert "is gated by when_device=['dev_a']" in err

    # 2. Unique device YAML `id` alias (guide step is #install, YAML id is `host_alias`)
    base_alias = tmp_path / "cond_inherit_alias"
    _write_conditional_solution(
        base_alias,
        _COND_BASE_YAML,
        guide_en=(
            "## Preset: Main {#main}\n\n"
            "## Step 1: Install {#install type=docker_deploy required=true config=devices/host_alias.yaml when_device=dev_a}\n\n"
            "Install.\n\n"
            "### Target {#inst_local type=local config=devices/host_alias.yaml default=true}\n\nLocal.\n\n"
            "### Target {#inst_remote type=remote config=devices/host_alias_r.yaml}\n\nRemote.\n\n"
            "## Step 2: Verify {#dash type=web_dashboard required=true config=devices/dash.yaml}\n\n"
            "Open.\n"
        ),
        device_files={
            "host_alias.yaml": "id: host_alias\nname: Host Alias\ntype: docker_local\n",
            "host_alias_r.yaml": "id: host_alias_r\nname: Host Alias R\ntype: docker_remote\n",
            "dash.yaml": "id: dash\nname: Dash\ntype: web_dashboard\ninherit_host_from: host_alias\n",
        },
    )
    rc = validate.run(str(base_alias), spec_dir=str(SPEC_DIR))
    err = capsys.readouterr().err
    assert rc == 1
    assert "1 error(s)" in err, err
    assert "inherit_host_from='host_alias' (resolved to 'install')" in err
    assert "is gated by when_device=['dev_a']" in err

    # 3. Target-level nested inherit_host_from on an otherwise-valid docker_deploy step
    base_target = tmp_path / "cond_inherit_target"
    _write_conditional_solution(
        base_target,
        _COND_BASE_YAML,
        guide_en=(
            "## Preset: Main {#main}\n\n"
            "## Step 1: Host {#host type=docker_deploy required=true config=devices/host_l.yaml when_device=dev_a}\n\n"
            "Host.\n\n"
            "### Target {#hl type=local config=devices/host_l.yaml default=true}\n\nLocal.\n\n"
            "### Target {#hr type=remote config=devices/host_r.yaml}\n\nRemote.\n\n"
            "## Step 2: App {#app type=docker_deploy required=true config=devices/app_l.yaml}\n\n"
            "App.\n\n"
            "### Target {#al type=local config=devices/app_l.yaml default=true}\n\nLocal.\n\n"
            "### Target {#ar type=remote config=devices/app_r.yaml}\n\nRemote.\n\n"
            "## Step 3: Verify {#dash type=web_dashboard required=true config=devices/dash.yaml}\n\n"
            "Open.\n"
        ),
        device_files={
            "host_l.yaml": "id: host_l\nname: Host L\ntype: docker_local\n",
            "host_r.yaml": "id: host_r\nname: Host R\ntype: docker_remote\n",
            "app_l.yaml": "id: app_l\nname: App L\ntype: docker_local\n",
            "app_r.yaml": "id: app_r\nname: App R\ntype: docker_remote\nssh:\n  inherit_host_from: host\n",
            "dash.yaml": "id: dash\nname: Dash\ntype: web_dashboard\n",
        },
    )
    rc = validate.run(str(base_target), spec_dir=str(SPEC_DIR))
    err = capsys.readouterr().err
    assert rc == 1
    assert "1 error(s)" in err, err
    assert "inherit_host_from='host' (resolved to 'host')" in err
    assert "is gated by when_device=['dev_a']" in err

    # 4. Ambiguous YAML `id` alias matching two earlier steps where one is conditional
    base_ambig = tmp_path / "cond_inherit_ambig"
    _write_conditional_solution(
        base_ambig,
        _COND_BASE_YAML,
        guide_en=(
            "## Preset: Main {#main}\n\n"
            "## Step 1: First {#first type=docker_deploy required=true config=devices/shared_id.yaml when_device=dev_a}\n\n"
            "First.\n\n"
            "### Target {#f_l type=local config=devices/shared_id.yaml default=true}\n\nLocal.\n\n"
            "### Target {#f_r type=remote config=devices/shared_id_r.yaml}\n\nRemote.\n\n"
            "## Step 2: Second {#second type=docker_deploy required=true config=devices/shared_id.yaml}\n\n"
            "Second.\n\n"
            "### Target {#s_l type=local config=devices/shared_id.yaml default=true}\n\nLocal.\n\n"
            "### Target {#s_r type=remote config=devices/shared_id_r.yaml}\n\nRemote.\n\n"
            "## Step 3: Verify {#dash type=web_dashboard required=true config=devices/dash.yaml}\n\n"
            "Open.\n"
        ),
        device_files={
            "shared_id.yaml": "id: shared_host\nname: Shared\ntype: docker_local\n",
            "shared_id_r.yaml": "id: shared_host_r\nname: Shared R\ntype: docker_remote\n",
            "dash.yaml": "id: dash\nname: Dash\ntype: web_dashboard\ninherit_host_from: shared_host\n",
        },
    )
    rc = validate.run(str(base_ambig), spec_dir=str(SPEC_DIR))
    err = capsys.readouterr().err
    assert rc == 1
    assert "ambiguously matches multiple earlier steps" in err
    assert "['first', 'second']" in err

    # 5. Later unconditional step ID matching an earlier conditional step's YAML alias
    #    must NOT shadow the earlier conditional upstream step.
    base_shadow = tmp_path / "cond_inherit_later_shadow"
    _write_conditional_solution(
        base_shadow,
        _COND_BASE_YAML,
        guide_en=(
            "## Preset: Main {#main}\n\n"
            "## Step 1: Install {#install type=docker_deploy required=true config=devices/host_alias.yaml when_device=dev_a}\n\n"
            "Install.\n\n"
            "### Target {#inst_l type=local config=devices/host_alias.yaml default=true}\n\nLocal.\n\n"
            "### Target {#inst_r type=remote config=devices/host_alias_r.yaml}\n\nRemote.\n\n"
            "## Step 2: Verify {#dash type=web_dashboard required=true config=devices/dash.yaml}\n\n"
            "Open.\n\n"
            "## Step 3: Later Step {#host_alias type=manual required=false}\n\n"
            "Subsequent step sharing the alias id.\n"
        ),
        device_files={
            "host_alias.yaml": "id: host_alias\nname: Host Alias\ntype: docker_local\n",
            "host_alias_r.yaml": "id: host_alias_r\nname: Host Alias R\ntype: docker_remote\n",
            "dash.yaml": "id: dash\nname: Dash\ntype: web_dashboard\ninherit_host_from: host_alias\n",
        },
    )
    rc = validate.run(str(base_shadow), spec_dir=str(SPEC_DIR))
    err = capsys.readouterr().err
    assert rc == 1
    assert "1 error(s)" in err, err
    assert "inherit_host_from='host_alias' (resolved to 'install')" in err
    assert "is gated by when_device=['dev_a']" in err


def test_quantity_is_active_matches_rust_i64_semantics():
    assert validate._quantity_is_active({}) is True
    assert validate._quantity_is_active({"default_count": 0}) is False
    assert validate._quantity_is_active({"default_count": -2}) is False
    assert validate._quantity_is_active({"default_count": "0"}) is False
    assert validate._quantity_is_active({"default_count": "3"}) is True
    # Full-width zero, underscores, C0 control separators, and >4300-digit strings
    # all fail Rust i64::parse -> default active without raising ValueError
    assert validate._quantity_is_active({"default_count": "０"}) is True
    assert validate._quantity_is_active({"default_count": "0_0"}) is True
    assert validate._quantity_is_active({"default_count": "\x1f0"}) is True
    assert validate._quantity_is_active({"default_count": "9" * 4301}) is True
    assert validate._quantity_is_active({"default_count": "0" * 4301}) is False
    assert validate._quantity_is_active({"default_count": "-" + "0" * 4301 + "1"}) is False
    assert validate._quantity_is_active({"default_count": "+" + "0" * 4301 + "1"}) is True
    assert validate._quantity_is_active({"default_count": False}) is True


def test_validate_when_device_missing_verify_counterexample_with_inactive_quantity(tmp_path, capsys):
    base = tmp_path / "cond_verify_qty"
    sol_yaml = """\
version: "1.0"
id: cond_verify_qty
name: Verify Coverage Test
intro:
  summary: Conditional verify coverage.
  description_file: description.md
  device_catalog:
    dev_a:
      description: A
    dev_b:
      description: B
  presets:
    - id: main
      name: Main
      device_groups:
        - id: opt_qty
          name: Optional Quantity
          type: quantity
          device_ref: dev_a
          min_count: 0
          max_count: 2
          default_count: 0
        - id: multi
          name: Multi
          type: multiple
          options:
            - device_ref: dev_b
deployment:
  guide_file: guide.md
"""
    _write_conditional_solution(
        base,
        sol_yaml,
        guide_en=(
            "## Preset: Main {#main}\n\n"
            "## Step 1: Verify B {#vb type=web_dashboard required=true config=devices/dash.yaml when_device=dev_b}\n\n"
            "Only when B selected; empty multiple leaves no verify step.\n"
        ),
        device_files={"dash.yaml": "id: dash\nname: Dash\ntype: web_dashboard\n"},
    )
    rc = validate.run(str(base), spec_dir=str(SPEC_DIR))
    err = capsys.readouterr().err
    assert rc == 1
    assert "no verify step" in err
    assert "multi=[]" in err


def test_validate_malformed_device_groups_collections_do_not_crash(tmp_path):
    from sensecraft_solution_spec import markdown_parser as mp

    guide_en = (
        "## Preset: Main {#main}\n\n"
        "## Step 1: Verify {#v type=web_dashboard required=true config=devices/dash.yaml when_device=dev_a}\n\n"
        "Open.\n"
    )
    prev_provider = mp._STEP_TYPE_PROVIDER
    mp.register_step_type_provider(lambda: {"web_dashboard", "docker_deploy", "manual"})
    try:
        parsed = parse_single_language_guide(guide_en, "en")
    finally:
        mp.register_step_type_provider(prev_provider)
    assert parsed.errors == [], parsed.errors

    for sol_data in (
        {"intro": 1},
        {"intro": {"device_catalog": 1, "presets": 1}},
        {"intro": {"device_catalog": {"dev_a": {"description": "A"}}, "presets": [{"id": ["main"]}]}},
        {"intro": {"device_catalog": {"dev_a": {"description": "A"}}, "presets": [{"id": {"x": 1}}]}},
        {
            "intro": {
                "device_catalog": {"dev_a": {"description": "A"}},
                "presets": [{"id": "main", "name": "Main", "device_groups": 1}],
            }
        },
        {
            "intro": {
                "device_catalog": {"dev_a": {"description": "A"}},
                "presets": [
                    {
                        "id": "main",
                        "name": "Main",
                        "device_groups": [{"id": "terminal", "type": "single", "options": 1}],
                    }
                ],
            }
        },
    ):
        errs = validate._check_when_device_rules(parsed, "guide.md", "malformed", sol_data, tmp_path)
        assert any("dev_a" in e for e in errs), errs
        verify_errs = validate._check_verify_and_target_naming(
            parsed, "malformed", "guide.md", "en", frozenset({"web_dashboard"}), frozenset(), sol_data
        )
        assert any("no verify step" in e for e in verify_errs), verify_errs


def test_validate_recursive_and_shared_yaml_aliases_in_inherit_scan(tmp_path):
    devices = tmp_path / "devices"
    devices.mkdir(parents=True)
    # Cyclic YAML anchor + shared anchor referencing inherit_host_from must not raise RecursionError
    (devices / "cyclic.yaml").write_text(
        "id: dash\n"
        "name: Dashboard\n"
        "type: web_dashboard\n"
        "shared: &s\n"
        "  inherit_host_from: host_a\n"
        "copy_ref: *s\n"
        "config: &cfg\n"
        "  nested: *cfg\n",
        encoding="utf-8",
    )
    refs = validate._read_static_inherit_host_from_all(tmp_path, "devices/cyclic.yaml")
    assert refs == ["host_a"]


def test_validate_rejects_concatenated_when_device_after_quoted_verify(tmp_path, capsys):
    base = tmp_path / "concat_verify_when_device"
    _write_conditional_solution(
        base,
        _COND_BASE_YAML,
        guide_en=(
            "## Preset: Main {#main}\n\n"
            '## Step 1: Verify A {#v type=manual verify="true"when_device=dev_a}\n\n'
            "Missing whitespace between verify and when_device must fail validation.\n"
        ),
    )
    rc = validate.run(str(base), spec_dir=str(SPEC_DIR))
    err = capsys.readouterr().err
    assert rc == 1
    assert "concatenated directly onto preceding quoted attribute" in err


def test_docker_deploy_configs_declare_remote_path():
    """The engine refuses to load a docker_deploy device without remote_path, for local targets too."""
    import yaml

    missing = []
    for path in sorted((REPO_ROOT / "solutions").glob("*/devices/**/*.yaml")):
        cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(cfg, dict) or cfg.get("type") != "docker_deploy":
            continue
        declared = (cfg.get("docker") or {}).get("remote_path") or (cfg.get("remote_overrides") or {}).get("remote_path")
        if not (declared or cfg.get("remote_path")):
            missing.append(str(path.relative_to(REPO_ROOT)))
    assert not missing, f"docker_deploy without remote_path: {missing}"
