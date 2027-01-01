"""Positive and negative unit tests for scripts/ci/lint_guides.py."""
from __future__ import annotations

import importlib.util
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "lint_guides", ROOT / "scripts" / "ci" / "lint_guides.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)

CLEAN_YAML = """\
version: "1.0"
id: demo
name: Demo Solution
intro:
  summary: Clean demo solution.
  links:
    github: https://github.com/Seeed-Studio/demo
"""

CLEAN_GUIDE_EN = """\
## Preset: Default {#default}

## Step 1: Deploy Service {#deploy type=docker_deploy required=true config=devices/deploy.yaml}

### Target {#remote type=remote config=devices/deploy.yaml default=true}

Connect the USB cable and Ethernet cable to the device, then open `http://<device-ip>:8080`.

## Step 2: Verify {#verify type=manual required=true}

Confirm the service started in Step 1 is healthy.
"""

CLEAN_GUIDE_ZH = """\
## 套餐: 默认 {#default}

## 步骤 1: 部署服务 {#deploy type=docker_deploy required=true config=devices/deploy.yaml}

### 部署目标 {#remote type=remote config=devices/deploy.yaml default=true}

连接 USB 线和网线到设备，然后访问 `http://<设备IP>:8080`。

## 步骤 2: 验证 {#verify type=manual required=true}

确认步骤 1 启动的服务运行正常。
"""


def _write(base: pathlib.Path, rel: str, text: str) -> pathlib.Path:
    p = base / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


@pytest.fixture()
def clean_repo(tmp_path: pathlib.Path) -> pathlib.Path:
    _write(tmp_path, "solutions/demo/solution.yaml", CLEAN_YAML)
    _write(tmp_path, "solutions/demo/guide.md", CLEAN_GUIDE_EN)
    _write(tmp_path, "solutions/demo/guide_zh.md", CLEAN_GUIDE_ZH)
    return tmp_path


def _rules(root: pathlib.Path) -> dict[str, list[str]]:
    findings, _ = MODULE.collect(root)
    out: dict[str, list[str]] = {}
    for f in findings:
        out.setdefault(f.rule, []).append(f.key)
    return out


def test_clean_repo_passes_with_zero_findings_and_warnings(clean_repo: pathlib.Path) -> None:
    findings, warnings = MODULE.collect(clean_repo)
    assert findings == []
    assert warnings == []


# ---------------------------------------------------------------------------
# Hard Rule 1: internal-term-leak
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "snippet",
    [
        "Do not remove release-state/ while upgrading.",
        "Deployment relies on release hooks shipped internally.",
        "Edit devices/deploy.yaml manually to change ports.",
        "Place the file on the provisioning-station host.",
        "The model is not on CDN (licence not cleared).",
        "Saved logs to /tmp/claude-1000/run.log",
        "Contact contact@example.com for support.",
        "Email info@example.com for access.",
        "Tested on cat-remote board.",
        "请在cat-remote上部署服务。",
        "Captured from mock hub stream.",
        "Compose fails parsing ._docker-compose.yml.",
        "If broken, Report it to us.",
        "如有异常请反馈给我们。",
    ],
)
def test_internal_term_leak_flagged(clean_repo: pathlib.Path, snippet: str) -> None:
    _write(clean_repo, "solutions/demo/guide_zh.md", CLEAN_GUIDE_ZH + "\n" + snippet + "\n")
    assert "internal-term-leak" in _rules(clean_repo)


def test_heading_exempts_only_exact_config_devices_deploy_yaml(clean_repo: pathlib.Path) -> None:
    assert "internal-term-leak" not in _rules(clean_repo)

    # Double-quoted config="devices/deploy.yaml" is also valid heading syntax
    _write(
        clean_repo,
        "solutions/demo/guide.md",
        CLEAN_GUIDE_EN + '\n### Target {#q type="remote" config="devices/deploy.yaml"}\n',
    )
    assert "internal-term-leak" not in _rules(clean_repo)

    for bad_heading in (
        "### Target {#bad type=remote config=/tmp/claude-123/file.yaml}",
        "### Target {#x config=devices/deploy.yaml note=devices/deploy.yaml}",
        "### Target {#x config=devices/deploy.yaml.bak}",
        "### Target {#x config=devices/deploy.yaml/foo}",
        "### Target {#x note=config=devices/deploy.yaml}",
    ):
        _write(clean_repo, "solutions/demo/guide.md", CLEAN_GUIDE_EN + "\n" + bad_heading + "\n")
        assert "internal-term-leak" in _rules(clean_repo), bad_heading


# ---------------------------------------------------------------------------
# Hard Rule 2: personal-account-ref
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "acct",
    ["Love4yzp", "suharvest", "xr686", "bleaaach", "biancayoung", "chenduola6", "harvestsu"],
)
def test_known_personal_account_ref_flagged(clean_repo: pathlib.Path, acct: str) -> None:
    _write(clean_repo, "solutions/demo/solution.yaml", CLEAN_YAML.replace("Seeed-Studio", acct))
    keys = _rules(clean_repo)["personal-account-ref"]
    assert any(k.startswith(f"{acct.lower()}:") for k in keys)


@pytest.mark.parametrize(
    "snippet",
    [
        "https://github.com/new-person/demo",
        "https://github.com/orgs/newperson/repositories",
        "https://github.com/sponsors/suharvest",
        "https://github.com/Seeed-Studio/demo/commits?author=suharvest",
        "https://github.com/Seeed-Studio/demo，https://github.com/newperson/demo",
        "|https://github.com/Seeed-Studio/demo|https://github.com/newperson/demo|",
        "git@github.com:newperson/demo.git",
        "https://hub.docker.com/r/randomuser/image",
        "https://hub.docker.com/repository/docker/newperson/demo/general",
        "https://ghcr.io/somebody/tool",
        "https://ghcr.io/docs/image",
        "https://huggingface.co/individual/model",
        "Run `docker pull newperson/demo:latest` on the host.",
        "Run `docker image pull newperson/demo` on the host.",
        "Run `docker container run --rm newperson/demo` on the host.",
        "Run docker pull newperson/demo, then start the service.",
        "执行 docker pull newperson/demo，然后启动服务。",
        "Run `docker pull newperson/demo>pull.log` on the host.",
        "Run `docker run --name <name> newperson/demo` on the host.",
        "Run `docker run 2>&1 newperson/demo` on the host.",
        "Run `docker run --dns 1.1.1.1 newperson/demo` on the host.",
        "Run `docker run -p8080:80 newperson/demo` on the host.",
        "Run `docker run -dp 8080:80 newperson/demo` on the host.",
        'Run `docker run -e "A=x&y" newperson/demo` on the host.',
        "Run `docker run -e BUILD=$(git rev-parse HEAD) newperson/demo` on the host.",
        'Run `docker run -e BUILD="$(git log -1 --format="%h %s")" newperson/demo` on the host.',
        "```bash\ndocker run --rm \\\n  -p 8080:80 \\\n  newperson/demo:latest\n```",
        "```bash\ndocker pull newperson/\\\ndemo\n```",
        "> docker run \\\n>   newperson/demo",
    ],
)
def test_unlisted_personal_namespace_blocked(clean_repo: pathlib.Path, snippet: str) -> None:
    _write(clean_repo, "solutions/demo/guide.md", CLEAN_GUIDE_EN + f"\n{snippet}\n")
    assert "personal-account-ref" in _rules(clean_repo)


@pytest.mark.parametrize(
    "line,blocked",
    [
        ("      source: https://github.com/newperson/model/blob/main/LICENSE", False),
        ("      source: https://github.com/suharvest/model", True),
        ("      image: https://github.com/newperson/model", True),
    ],
)
def test_licence_source_may_link_upstream_but_not_personal_accounts(
    clean_repo: pathlib.Path, line: str, blocked: bool
) -> None:
    path = clean_repo / "solutions/demo/solution.yaml"
    text = path.read_text(encoding="utf-8")
    entry = f"intro:\n  included_models:\n    - name: M\n{line}\n"
    path.write_text(text.replace("intro:\n", entry, 1) if "intro:\n" in text else text + entry, encoding="utf-8")
    assert ("personal-account-ref" in _rules(clean_repo)) is blocked


def test_docker_cmd_claims_only_image_span_not_trailing_comment(clean_repo: pathlib.Path) -> None:
    _write(clean_repo, "solutions/demo/guide.md", CLEAN_GUIDE_EN + "\ndocker run newperson/demo # @suharvest\n")
    keys = _rules(clean_repo)["personal-account-ref"]
    assert any(k.startswith("newperson:") for k in keys)
    assert any(k.startswith("suharvest:") for k in keys)


def test_flow_yaml_image_namespace_blocked_and_preserves_personal_repo_identity(
    clean_repo: pathlib.Path,
) -> None:
    _write(
        clean_repo,
        "solutions/demo/solution.yaml",
        CLEAN_YAML + "\nservices: {app: {image: newperson/demo}}\n",
    )
    assert "personal-account-ref" in _rules(clean_repo)

    # Known personal account Docker images must preserve full image repo identity in fingerprints
    _write(clean_repo, "solutions/demo/solution.yaml", CLEAN_YAML + "\nimage: suharvest/foo\n")
    fp_foo = [f.fingerprint for f in MODULE.collect(clean_repo)[0] if f.rule == "personal-account-ref"]
    _write(clean_repo, "solutions/demo/solution.yaml", CLEAN_YAML + "\nimage: suharvest/bar\n")
    fp_bar = [f.fingerprint for f in MODULE.collect(clean_repo)[0] if f.rule == "personal-account-ref"]
    assert len(fp_foo) == 1 and len(fp_bar) == 1 and fp_foo != fp_bar

    # Block scalar YAML image emits ONE finding and does NOT swallow the following line (`author: xr686`)
    _write(clean_repo, "solutions/demo/solution.yaml", CLEAN_YAML + "\nimage: |\n  suharvest/foo\nauthor: xr686\n")
    keys = _rules(clean_repo)["personal-account-ref"]
    assert len(keys) == 2
    assert any(k.startswith("suharvest:docker:") for k in keys)
    assert any(k.startswith("xr686:") for k in keys)

    # Local media asset paths under YAML `image:` are allowed, but tagged Docker images under `docs/` are flagged
    _write(clean_repo, "solutions/demo/solution.yaml", CLEAN_YAML + "\nimage: assets/banner.png\n")
    assert "personal-account-ref" not in _rules(clean_repo)
    _write(clean_repo, "solutions/demo/solution.yaml", CLEAN_YAML + "\nimage: docs/demo:latest\n")
    assert "personal-account-ref" in _rules(clean_repo)


def test_personal_account_fingerprint_includes_preset_context(clean_repo: pathlib.Path) -> None:
    guide_a = "## Preset: A {#a}\n\n## Step 1: Deploy {#deploy}\n\nContact @harvestsu.\n\n## Preset: B {#b}\n\n## Step 1: Deploy {#deploy}\n\nClean.\n"
    guide_b = "## Preset: A {#a}\n\n## Step 1: Deploy {#deploy}\n\nClean.\n\n## Preset: B {#b}\n\n## Step 1: Deploy {#deploy}\n\nContact @harvestsu.\n"
    _write(clean_repo, "solutions/demo/guide.md", guide_a)
    fp_a = [f.fingerprint for f in MODULE.collect(clean_repo)[0] if f.rule == "personal-account-ref"]
    _write(clean_repo, "solutions/demo/guide.md", guide_b)
    fp_b = [f.fingerprint for f in MODULE.collect(clean_repo)[0] if f.rule == "personal-account-ref"]
    assert fp_a != fp_b


def test_official_orgs_subdomains_and_collection_routes_allowed(clean_repo: pathlib.Path) -> None:
    _write(
        clean_repo,
        "solutions/demo/guide.md",
        CLEAN_GUIDE_EN
        + "\nSee **https://github.com/Seeed-Studio** and https://github.com/Seeed-Studio. "
        + "and https://docs.github.com/en/actions "
        + "and https://huggingface.co/datasets and https://github.com/openclaw/openclaw.\n",
    )
    assert "personal-account-ref" not in _rules(clean_repo)


# ---------------------------------------------------------------------------
# Hard Rules 3 & 4: dir-completeness & macos-junk-file
# ---------------------------------------------------------------------------


def test_dir_completeness_flags_missing_files(clean_repo: pathlib.Path) -> None:
    _write(clean_repo, "solutions/incomplete/README.md", "# Draft\n")
    keys = sorted(_rules(clean_repo)["dir-completeness"])
    assert keys == ["missing:guide.md", "missing:guide_zh.md", "missing:solution.yaml"]


@pytest.mark.parametrize("junk_rel", ["solutions/demo/._solution.yaml", "solutions/demo/assets/.DS_Store"])
def test_macos_junk_file_flagged(clean_repo: pathlib.Path, junk_rel: str) -> None:
    _write(clean_repo, junk_rel, "junk")
    assert "macos-junk-file" in _rules(clean_repo)


# ---------------------------------------------------------------------------
# Hard Rules 5 & 6: long-code-block (CommonMark containers) & inline-sha256
# ---------------------------------------------------------------------------


def test_long_code_block_and_fence_container_boundaries(clean_repo: pathlib.Path) -> None:
    ok_block = "```bash\n" + "\n".join(f"echo {i}" for i in range(40)) + "\n```\n"
    _write(clean_repo, "solutions/demo/guide.md", CLEAN_GUIDE_EN + "\n" + ok_block)
    assert "long-code-block" not in _rules(clean_repo)

    bad_block = "```bash\n" + "\n".join(f"echo {i}" for i in range(41)) + "\n```\n"
    _write(clean_repo, "solutions/demo/guide.md", CLEAN_GUIDE_EN + "\n" + bad_block)
    assert _rules(clean_repo)["long-code-block"] == ["codeblock:41lines"]

    # Fenced block inside a blockquote
    quoted_bad = "> ```bash\n" + "".join(f"> echo {i}\n" for i in range(41)) + "> ```\n"
    _write(clean_repo, "solutions/demo/guide.md", CLEAN_GUIDE_EN + "\n" + quoted_bad)
    assert _rules(clean_repo)["long-code-block"] == ["codeblock:41lines"]

    # Unclosed blockquote fence closes when blockquote ends
    quoted_ends = "## Preset: A {#a}\n\n## Step 1: One {#one}\n\n> ```bash\n> echo test\n\nStep 9 中文\n"
    _write(clean_repo, "solutions/demo/guide.md", quoted_ends)
    found = _rules(clean_repo)
    assert "step-ref-out-of-bounds" in found
    assert "en-guide-cjk-leak" in found

    # Single-line ```inline``` code span does NOT open a fence
    inline_span = "## Preset: A {#a}\n\n## Step 1: One {#one}\n\n```inline```\n\nStep 9 中文\n"
    _write(clean_repo, "solutions/demo/guide.md", inline_span)
    found = _rules(clean_repo)
    assert "step-ref-out-of-bounds" in found
    assert "en-guide-cjk-leak" in found

    # 4-space indented ~~~ is NOT a fence opener
    indented_tilde = "## Preset: A {#a}\n\n## Step 1: One {#one}\n\n    ~~~\n\nStep 9 中文\n"
    _write(clean_repo, "solutions/demo/guide.md", indented_tilde)
    found = _rules(clean_repo)
    assert "step-ref-out-of-bounds" in found
    assert "en-guide-cjk-leak" in found

    # List-contained fence ignores Step 9 inside and catches Step 8 outside
    list_fence = "## Preset: A {#a}\n\n## Step 1: One {#one}\n\n- ~~~\n  Step 9\n  ~~~\n\nStep 8\n"
    _write(clean_repo, "solutions/demo/guide.md", list_fence)
    assert _rules(clean_repo)["step-ref-out-of-bounds"] == ["step:8"]

    # List continuation fence (indented under numbered item) ignores Step 9 inside and catches Step 8 outside
    list_cont = "## Preset: A {#a}\n\n## Step 1: Deploy {#d}\n\n10. Run this\n\n    ~~~\n    Step 9\n    ~~~\n\nStep 8\n"
    _write(clean_repo, "solutions/demo/guide.md", list_cont)
    assert _rules(clean_repo)["step-ref-out-of-bounds"] == ["step:8"]

    # Unclosed list continuation fence closes when list ends after blank line so Step 8 is still caught
    list_cont_unclosed = "## Preset: A {#a}\n\n## Step 1: Deploy {#d}\n\n10. Run this\n\n    ~~~\n    Step 9\n\nStep 8\n"
    _write(clean_repo, "solutions/demo/guide.md", list_cont_unclosed)
    assert _rules(clean_repo)["step-ref-out-of-bounds"] == ["step:8"]

    # List-item fenced block with column-0 lines (no blank line) stays open until closing fence
    list_unindented_body = (
        "## Preset: A {#a}\n\n## Step 1: Deploy {#d}\n\n- Item:\n  ```bash\n"
        + "\n".join(f"line_{i}" for i in range(41))
        + "\n  ```\n"
    )
    _write(clean_repo, "solutions/demo/guide.md", list_unindented_body)
    assert _rules(clean_repo)["long-code-block"] == ["codeblock:41lines"]

    # Nested list -> blockquote -> fence ignores Step 9 中文 inside and reports only Step 8 outside
    list_quote_fence = "## Preset: A {#a}\n\n## Step 1: Deploy {#d}\n\n- > ~~~\n  > Step 9 中文\n  > ~~~\n\nStep 8\n"
    _write(clean_repo, "solutions/demo/guide.md", list_quote_fence)
    found = _rules(clean_repo)
    assert found.get("step-ref-out-of-bounds") == ["step:8"]
    assert "en-guide-cjk-leak" not in found

    # Unclosed list-contained fence ends at sibling list item OR blockquote
    sibling_item = "## Preset: A {#a}\n\n## Step 1: Deploy {#d}\n\n- ~~~\n  echo ok\n- Step 9 中文\n"
    _write(clean_repo, "solutions/demo/guide.md", sibling_item)
    found = _rules(clean_repo)
    assert found.get("step-ref-out-of-bounds") == ["step:9"]
    assert "en-guide-cjk-leak" in found

    quote_after_list = "## Preset: A {#a}\n\n## Step 1: Deploy {#d}\n\n- ~~~\n  echo ok\n> Step 9 中文\n"
    _write(clean_repo, "solutions/demo/guide.md", quote_after_list)
    found = _rules(clean_repo)
    assert found.get("step-ref-out-of-bounds") == ["step:9"]
    assert "en-guide-cjk-leak" in found

    # Top-level fence opener after unclosed list fence interrupts list fence so subsequent prose is checked
    top_fence_after_list = (
        "## Step 1: Deploy\n\n- ~~~\n  echo ok\n~~~bash\necho ok\n~~~\nStep 9 中文\n"
    )
    _write(clean_repo, "solutions/demo/guide.md", top_fence_after_list)
    found = _rules(clean_repo)
    assert found.get("step-ref-out-of-bounds") == ["step:9"]
    assert "en-guide-cjk-leak" in found


@pytest.mark.parametrize(
    "digest",
    [
        "251cb7fef080f489bf311b0c4f8ef3eaa2d7a81c4f8ef3eaa20123456789abcd",
        "abcdef" * 10 + "abcd",
        "0" * 64,
    ],
)
def test_inline_sha256_full_digest_key(clean_repo: pathlib.Path, digest: str) -> None:
    _write(clean_repo, "solutions/demo/guide.md", CLEAN_GUIDE_EN + f"\nsha256:{digest}\n")
    assert _rules(clean_repo)["inline-sha256"] == [f"sha256:{digest}"]


def test_inline_sha256_baseline_detects_suffix_change(clean_repo: pathlib.Path) -> None:
    baseline = clean_repo / "baseline.json"
    d1 = "0123456789abcdef" + "0" * 48
    d2 = "0123456789abcdef" + "1" * 48
    _write(clean_repo, "solutions/demo/guide.md", CLEAN_GUIDE_EN + f"\n{d1}\n")
    assert MODULE.run(clean_repo, baseline, update=True) == 0
    _write(clean_repo, "solutions/demo/guide.md", CLEAN_GUIDE_EN + f"\n{d2}\n")
    assert MODULE.run(clean_repo, baseline) == 1


# ---------------------------------------------------------------------------
# Hard Rule 7: en-guide-cjk-leak
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("sample", ["中文残留文本", "これはテストです", "테스트입니다"])
def test_en_guide_cjk_leak_flagged_in_prose_not_code(clean_repo: pathlib.Path, sample: str) -> None:
    _write(clean_repo, "solutions/demo/guide.md", CLEAN_GUIDE_EN + f"\n{sample}\n")
    assert "en-guide-cjk-leak" in _rules(clean_repo)

    _write(clean_repo, "solutions/demo/guide.md", CLEAN_GUIDE_EN + f"\n```\n# {sample}\n```\n")
    assert "en-guide-cjk-leak" not in _rules(clean_repo)


# ---------------------------------------------------------------------------
# Hard Rule 8: ha-local-default (exact anchors, YAML merges/booleans/aliases)
# ---------------------------------------------------------------------------


def test_ha_local_default_in_guide_exact_identifier_only(clean_repo: pathlib.Path) -> None:
    for bad_target in (
        "### Target {#ha_local type=local default=true}",
        '### Target {#ha_local type=local default="true"}',
        "### Target {#rk_ha_local type=local default=true}",
    ):
        _write(clean_repo, "solutions/demo/guide.md", CLEAN_GUIDE_EN + f"\n{bad_target}\n")
        assert "ha-local-default" in _rules(clean_repo)

    # alpha_local, ha_local-, use-default=true, and ha_remote referencing devices/ha_local.yaml must NOT trigger
    ok_targets = (
        CLEAN_GUIDE_EN
        + "\n### Target {#alpha_local type=local default=true}\n"
        + "\n### Target {#ha_local- type=local default=true}\n"
        + "\n### Target {#ha_local type=local use-default=true}\n"
        + "\n### Target {#ha_remote type=remote config=devices/ha_local.yaml default=true}\n"
    )
    _write(clean_repo, "solutions/demo/guide.md", ok_targets)
    assert "ha-local-default" not in _rules(clean_repo)


@pytest.mark.parametrize(
    "yaml_extra",
    [
        "\ntargets:\n  - id: ha_local\n    default: true\n  - id: ha_remote\n",
        "\ntargets: [{id: ha_local, default: true}]\n",
        "\ntargets: [{id: ha_local, default: yes}]\n",
        "\nbase: &b {id: ha_local}\ntargets: [{<<: *b, default: true}]\n",
        "\nbase: &b {default: on}\nha_local: *b\n",
        "\ntargets:\n  - id: ha_local\n    options:\n      - id: a\n    default: true\n",
        "\nintro:\n  default: ha_local\n",
    ],
)
def test_ha_local_default_in_solution_yaml_flagged(clean_repo: pathlib.Path, yaml_extra: str) -> None:
    _write(clean_repo, "solutions/demo/solution.yaml", CLEAN_YAML + yaml_extra)
    assert "ha-local-default" in _rules(clean_repo)


def test_ha_local_yaml_line_attribution_dedup_and_alias_cycles(clean_repo: pathlib.Path) -> None:
    # Single default assignment under both key `ha_local` and `id: ha_local` emits ONE finding at key line
    dup_yaml = CLEAN_YAML + "\nha_local:\n  id: ha_local\n  default: true\n"
    _write(clean_repo, "solutions/demo/solution.yaml", dup_yaml)
    findings, _ = MODULE.collect(clean_repo)
    ha_hits = [f for f in findings if f.rule == "ha-local-default"]
    assert len(ha_hits) == 1
    assert ha_hits[0].line == len(CLEAN_YAML.splitlines()) + 4

    # Alias flag attributes to the `default: *flag` assignment line, not the anchor line 1
    alias_yaml = "f: &flag true\n" + CLEAN_YAML + "targets:\n  - id: ha_local\n    default: *flag\n"
    _write(clean_repo, "solutions/demo/solution.yaml", alias_yaml)
    findings, _ = MODULE.collect(clean_repo)
    ha_hits = [f for f in findings if f.rule == "ha-local-default"]
    assert len(ha_hits) == 1
    assert ha_hits[0].line == len(alias_yaml.splitlines())

    # Distinct target IDs at the same YAML path must produce distinct fingerprints
    _write(clean_repo, "solutions/demo/solution.yaml", CLEAN_YAML + "\ntargets: [{id: ha_local, default: true}]\n")
    fp1 = [f.fingerprint for f in MODULE.collect(clean_repo)[0] if f.rule == "ha-local-default"]
    _write(clean_repo, "solutions/demo/solution.yaml", CLEAN_YAML + "\ntargets: [{id: rk_ha_local, default: true}]\n")
    fp2 = [f.fingerprint for f in MODULE.collect(clean_repo)[0] if f.rule == "ha-local-default"]
    assert fp1 != fp2

    # Two distinct ha_local mappings on ONE flow-style YAML line must emit TWO findings
    two_on_one = CLEAN_YAML + "\ntargets: [{id: ha_local, default: true}, {id: rk_ha_local, default: true}]\n"
    _write(clean_repo, "solutions/demo/solution.yaml", two_on_one)
    findings, _ = MODULE.collect(clean_repo)
    ha_hits = [f for f in findings if f.rule == "ha-local-default"]
    assert len(ha_hits) == 2

    # Alias revisit of an already-ha_local mapping under an ha_local parent key emits ONE finding
    alias_revisit = CLEAN_YAML + "\nbase: &b {id: ha_local, default: true}\nha_local: *b\n"
    _write(clean_repo, "solutions/demo/solution.yaml", alias_revisit)
    findings, _ = MODULE.collect(clean_repo)
    assert len([f for f in findings if f.rule == "ha-local-default"]) == 1

    # Cyclic YAML alias must not raise RecursionError
    cycle_yaml = CLEAN_YAML + "\ntarget: &t {child: *t}\n"
    _write(clean_repo, "solutions/demo/solution.yaml", cycle_yaml)
    assert "ha-local-default" not in _rules(clean_repo)

    ok_yaml = (
        CLEAN_YAML
        + "\ntargets:\n"
        + "  - id: alpha_local\n    default: true\n"
        + "  - id: ha_local\n    settings:\n      default: true\n"
        + "  - id: ha_remote\n    default: true\n"
    )
    _write(clean_repo, "solutions/demo/solution.yaml", ok_yaml)
    assert "ha-local-default" not in _rules(clean_repo)


# ---------------------------------------------------------------------------
# Hard Rule 9: step-ref-out-of-bounds
# ---------------------------------------------------------------------------


def test_step_ref_out_of_bounds_headings_empty_root_and_zh_adjacent(clean_repo: pathlib.Path) -> None:
    guide = """\
## Preset: Alpha {#alpha}

## Step 1: Repeat Step 9 {#setup}

## Step 9abc: Not a real step declaration {#fake}

See Step 3 and Step 9 for verification.

## Step 2: Run {#run}

Done.

## Preset: Empty {#_root}

See Step 4.
"""
    _write(clean_repo, "solutions/demo/guide.md", guide)
    assert sorted(_rules(clean_repo)["step-ref-out-of-bounds"]) == ["step:3", "step:4", "step:9", "step:9"]

    _write(clean_repo, "solutions/demo/guide.md", CLEAN_GUIDE_EN)
    _write(
        clean_repo,
        "solutions/demo/guide_zh.md",
        "## 套餐: A {#a}\n\n## 步骤 1: 部署 {#deploy}\n\n## 步骤 9abc: 非法步骤声明\n\n参见 Step 9进行检查，参见步骤 9。\n",
    )
    assert _rules(clean_repo)["step-ref-out-of-bounds"] == ["step:9", "step:9"]


# ---------------------------------------------------------------------------
# Hard Rule 10: remote-localhost-ref
# ---------------------------------------------------------------------------


def test_remote_localhost_ref_ssh_rules_and_placeholders(clean_repo: pathlib.Path) -> None:
    # Placeholder port -> flagged
    _write(
        clean_repo,
        "solutions/demo/guide.md",
        CLEAN_GUIDE_EN.replace("http://<device-ip>:8080", "http://localhost:<port>"),
    )
    assert _rules(clean_repo)["remote-localhost-ref"] == ["localhost:localhost:<port>"]

    # Quoted type="remote" must also trigger remote-localhost-ref, while `# Deployment Complete` resets target
    _write(
        clean_repo,
        "solutions/demo/guide.md",
        '## Step 1: Deploy {#d}\n\n### Target {#r type="remote"}\n\nOpen http://localhost:80.\n\n# Deployment Complete\n\nOpen http://localhost:90.\n',
    )
    assert _rules(clean_repo)["remote-localhost-ref"] == ["localhost:localhost:80"]

    # Pure SSH tunnels (separated, attached, empty bind, uppercase LOCALHOST, grouped -NL, -B, 2>&1, quoted, multiline) -> allowed
    for cmd in (
        "run `ssh -L 8080:localhost:8080 user@<device-ip>`",
        "run `ssh -L 8080:localhost:<port> host`",
        "run `ssh -L :8080:localhost:80 host`",
        "run `ssh -L 8080:LOCALHOST:80 host`",
        "run `ssh -L8080:localhost:80 host`",
        "run `ssh -NL 8080:localhost:80 host`",
        "run `ssh -B eth0 -L 8080:localhost:80 host`",
        "run `ssh -L 8080:localhost:80 2>&1 host`",
        'run `ssh -L "8080:localhost:80" host`',
        "```bash\nssh -N \\\n  -L 8080:localhost:80 host\n```",
        "\n\n> ssh -N \\\n>   -L 8080:localhost:80 host\n",
    ):
        _write(clean_repo, "solutions/demo/guide.md", CLEAN_GUIDE_EN.replace("open `http://<device-ip>:8080`", cmd))
        assert "remote-localhost-ref" not in _rules(clean_repo), cmd

    # curl -L, invalid ports, missing destination, -B/-P without host, quoted redirection, multiline incomplete -> fail
    for bad_cmd, expected_key in (
        ("run `curl -L localhost:8080`", "localhost:localhost:8080"),
        ("run `ssh -L 99999:localhost:80 host`", "localhost:localhost:80"),
        ("run `ssh -L 8080:localhost:80`", "localhost:localhost:80"),
        ("run `ssh -L 8080:localhost:80 -B eth0`", "localhost:localhost:80"),
        ("run `ssh -L 8080:localhost:80 -P work`", "localhost:localhost:80"),
        ("run `ssh -L 8080:localhost:80 # add destination here`", "localhost:localhost:80"),
        ("run `ssh -L 8080:localhost:80 -p # add destination`", "localhost:localhost:80"),
        ("run `ssh -L 8080:localhost:80 > tunnel.log`", "localhost:localhost:80"),
        ('run `ssh -L 8080:localhost:80 >"tunnel.log"`', "localhost:localhost:80"),
        ("```bash\nssh -N -L 8080:localhost:80 \\\n  -p 22 # add destination\n```", "localhost:localhost:80"),
        ("run `ssh host echo -L 8080:localhost:80`", "localhost:localhost:80"),
        ("run `ssh -L 80:localhost:80 me@server` then open `localhost:8000`", "localhost:localhost:8000"),
        ("run `ssh -L 80:localhost:80,localhost:9999 host`", "localhost:localhost:9999"),
    ):
        _write(clean_repo, "solutions/demo/guide.md", CLEAN_GUIDE_EN.replace("open `http://<device-ip>:8080`", bad_cmd))
        assert expected_key in _rules(clean_repo).get("remote-localhost-ref", []), bad_cmd


# ---------------------------------------------------------------------------
# Soft warnings (non-blocking)
# ---------------------------------------------------------------------------


def test_soft_warnings_reported_without_failing(clean_repo: pathlib.Path) -> None:
    long_para = " ".join(["This paragraph explains detailed deployment steps."] * 6)
    guide = (
        "## Preset: A {#_root}\n"
        f"{long_para}\n\n"
        "## Step 1: Deploy {#deploy_a}\n\n"
        "### Wiring\n\n"
        "You can click Deploy once Docker is installed.\n\n"
        "## Preset: B {#b}\n"
        f"{long_para}\n\n"
        "## Step 1: Deploy {#deploy_b}\n\n"
        + "\n".join(f"Line {i}" for i in range(605))
        + "\n"
    )
    _write(clean_repo, "solutions/demo/guide.md", guide)
    findings, warnings = MODULE.collect(clean_repo)
    assert findings == []
    assert {w.rule for w in warnings} == {
        "long-guide-file",
        "cross-preset-duplication",
        "software-step-wiring-heading",
    }
    assert MODULE.run(clean_repo, clean_repo / "baseline.json") == 0


# ---------------------------------------------------------------------------
# Ratchet integrity: collision resistance, same-line multiplicity, strict stale
# ---------------------------------------------------------------------------


def test_ratchet_collision_resistance_and_strict_contraction(clean_repo: pathlib.Path) -> None:
    baseline = clean_repo / "baseline.json"
    two_refs = CLEAN_GUIDE_EN.replace(
        "http://<device-ip>:8080",
        "http://localhost:18789` and `http://localhost:18789",
    )
    _write(clean_repo, "solutions/demo/guide.md", two_refs)
    assert MODULE.run(clean_repo, baseline, update=True) == 0
    assert MODULE.run(clean_repo, baseline) == 0

    # Literal `#2` suffix in a 3rd URL inside the same remote Target must NOT collide with occurrence #2
    three_refs = two_refs.replace(
        "http://localhost:18789`.",
        "http://localhost:18789` and `http://localhost:18789#2`.",
    )
    _write(clean_repo, "solutions/demo/guide.md", three_refs)
    assert MODULE.run(clean_repo, baseline) == 1

    # Appending a different localhost port on the SAME baselined line MUST fail
    same_line_add = two_refs.replace("18789`.", "18789` or `http://localhost:9999`.")
    _write(clean_repo, "solutions/demo/guide.md", same_line_add)
    assert MODULE.run(clean_repo, baseline) == 1

    # Fixing the violation without shrinking baseline MUST fail CI
    _write(clean_repo, "solutions/demo/guide.md", CLEAN_GUIDE_EN)
    assert MODULE.run(clean_repo, baseline) == 1

    # Shrinking baseline succeeds; reintroducing the violation fails
    assert MODULE.run(clean_repo, baseline, update=True) == 0
    assert MODULE.run(clean_repo, baseline) == 0
    _write(clean_repo, "solutions/demo/guide.md", two_refs)
    assert MODULE.run(clean_repo, baseline) == 1


def test_malformed_baseline_returns_exit_2(
    clean_repo: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bad = clean_repo / "bad.json"
    for payload in (
        "{not-json",
        json.dumps({"rules": None}),
        json.dumps({"rules": {"unknown-rule": []}}),
        json.dumps({"rules": {"internal-term-leak": "not-a-list"}}),
        '{"rules":{"internal-term-leak":[],"internal-term-leak":[]}}',
    ):
        bad.write_text(payload, encoding="utf-8")
        assert MODULE.main([str(clean_repo), "--baseline", str(bad)]) == 2
        assert "invalid baseline JSON" in capsys.readouterr().err


    # Invalid YAML merge (`<<: 42`) must return clean exit code 2, not uncaught ConstructorError
    _write(clean_repo, "solutions/demo/solution.yaml", "a: {<<: 42}\n")
    assert MODULE.main([str(clean_repo), "--baseline", str(clean_repo / "none.json")]) == 2
    assert "invalid YAML" in capsys.readouterr().err


def test_repository_has_no_new_violations() -> None:
    assert MODULE.run(ROOT, MODULE.BASELINE_PATH) == 0
