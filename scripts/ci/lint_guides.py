#!/usr/bin/env python3
"""CI guide quality and structure lint for sensecraft-solutions.

Hard rules (ratcheted against ``scripts/ci/guide_lint_baseline.json`` — any
new violation OR stale baseline entry fails CI with exit code 1):
  1. internal-term-leak      Internal paths, test-fixture labels, or dev-only
                             wording leaked into outward copy or solution.yaml.
  2. personal-account-ref    Non-whitelisted GitHub / Docker Hub / GHCR / HF /
                             Git-SSH / Docker-image namespaces or known
                             personal account handles.
  3. dir-completeness        Every non-hidden directory under solutions/ must
                             contain solution.yaml, guide.md, and guide_zh.md.
  4. macos-junk-file         macOS resource fork (._*) or .DS_Store files under
                             solutions/ are forbidden.
  5. long-code-block         Fenced code blocks in guide*.md exceeding 40 lines
                             (CommonMark blockquote & list-item aware).
  6. inline-sha256           64-char SHA-256 hex digests embedded in guide*.md.
  7. en-guide-cjk-leak       Consecutive CJK characters (Han / Kana / Hangul)
                             in English guide.md prose outside fenced code.
  8. ha-local-default        ha_local must never be configured as default=true
                             (in guide*.md Target headings or solution.yaml).
  9. step-ref-out-of-bounds  Explicit "Step N" / "步骤 N" references in
                             guide*.md outside the Preset's declared step set.
  10. remote-localhost-ref   ``localhost:`` referenced under a ``type=remote``
                             Target block in guide*.md (excluding only valid
                             pre-destination SSH ``-L`` forwarding arguments).

Soft warnings (printed as [WARN] summaries, never fail CI):
  - long-guide-file              guide*.md exceeding 600 lines.
  - cross-preset-duplication     Identical long prose paragraphs repeated across
                                 multiple Presets within the same guide*.md.
  - software-step-wiring-heading ``### Wiring`` / ``### 接线`` used on a step
                                 with no physical hardware/wiring content.

Usage:
    uv run --with pyyaml python scripts/ci/lint_guides.py [ROOT] [--report]
        [--update-baseline] [--baseline PATH] [--no-warnings]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import yaml
from yaml.constructor import SafeConstructor

REPO_ROOT = Path(__file__).resolve().parents[2]
BASELINE_PATH = Path(__file__).resolve().parent / "guide_lint_baseline.json"

HARD_RULES: tuple[str, ...] = (
    "internal-term-leak",
    "personal-account-ref",
    "dir-completeness",
    "macos-junk-file",
    "long-code-block",
    "inline-sha256",
    "en-guide-cjk-leak",
    "ha-local-default",
    "step-ref-out-of-bounds",
    "remote-localhost-ref",
)

REQUIRED_SOLUTION_FILES: tuple[str, ...] = (
    "solution.yaml",
    "guide.md",
    "guide_zh.md",
)

MAX_CODE_BLOCK_LINES = 40
LONG_GUIDE_LINE_THRESHOLD = 600
DUP_PARA_MIN_CHARS_EN = 160
DUP_PARA_MIN_CHARS_ZH = 80

# ASCII word boundaries (do not treat CJK characters as word chars).
_AB_L = r"(?<![A-Za-z0-9_])"
_AB_R = r"(?![A-Za-z0-9_])"

# 1. Internal terms & secret/machine paths blacklist
INTERNAL_TERM_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("release-state/", re.compile(r"release-state/", re.IGNORECASE)),
    ("release hooks", re.compile(_AB_L + r"release\s+hooks?" + _AB_R, re.IGNORECASE)),
    ("devices/deploy.yaml", re.compile(r"devices/deploy\.yaml", re.IGNORECASE)),
    ("provisioning-station", re.compile(_AB_L + r"provisioning[- ]station" + _AB_R, re.IGNORECASE)),
    ("licence not cleared", re.compile(_AB_L + r"licen[cs]e\s+not\s+cleared" + _AB_R, re.IGNORECASE)),
    ("/tmp/claude-", re.compile(r"/tmp/claude-", re.IGNORECASE)),
    ("contact@example.com", re.compile(_AB_L + r"contact@example\.com" + _AB_R, re.IGNORECASE)),
    ("info@example.com", re.compile(_AB_L + r"info@example\.com" + _AB_R, re.IGNORECASE)),
    ("cat-remote", re.compile(_AB_L + r"cat-remote" + _AB_R, re.IGNORECASE)),
    ("mock hub", re.compile(_AB_L + r"mock\s+hub" + _AB_R, re.IGNORECASE)),
    ("._docker-compose", re.compile(r"\._docker-compose", re.IGNORECASE)),
    ("Report it to us", re.compile(_AB_L + r"Report\s+it\s+to\s+us" + _AB_R, re.IGNORECASE)),
    ("反馈给我们", re.compile(r"反馈给我们")),
)

# 2. Personal account & non-whitelisted namespace detection
PERSONAL_ACCOUNTS: tuple[str, ...] = (
    "Love4yzp",
    "suharvest",
    "xr686",
    "bleaaach",
    "biancayoung",
    "chenduola6",
    "harvestsu",
)
PERSONAL_ACCOUNT_RE = re.compile(
    r"(?<![A-Za-z0-9_-])(" + "|".join(re.escape(a) for a in PERSONAL_ACCOUNTS) + r")(?![A-Za-z0-9_-])",
    re.IGNORECASE,
)
# Stop URL path matches at whitespace, ASCII delimiters, and CJK prose punctuation.
HOST_URL_RE = re.compile(
    r"(?<![A-Za-z0-9_.-])(?:https?://)?(?:www\.)?"
    r"(github\.com|hub\.docker\.com|ghcr\.io|docker\.io|huggingface\.co)"
    r"/([^\s`'\")\]>|,;，。；：！？、（）【】《》「」『』]+)",
    re.IGNORECASE,
)
GIT_SSH_RE = re.compile(
    r"(?<![A-Za-z0-9_.-])git@github\.com:([A-Za-z0-9_.-]+)(?:/([A-Za-z0-9_.-]+))?",
    re.IGNORECASE,
)
DOCKER_CMD_START_RE = re.compile(
    r"(?<![A-Za-z0-9_])docker\s+(?:image\s+(pull|push)|container\s+(run)|(pull|push|run))(?=\s)",
    re.IGNORECASE,
)
DOCKER_IMAGE_NS_RE = re.compile(r"^([a-z0-9][a-z0-9_-]{1,38})/([a-z0-9][a-z0-9_.-]*)(?:[:@]\S+)?$")

ALLOWED_OFFICIAL_NAMESPACES: frozenset[str] = frozenset(
    {
        # Official Seeed / SenseCraft organizations
        "seeed-studio",
        "seeed-projects",
        "seeed-solution",
        # Verified upstream project organizations
        "chirpstack",
        "docker",
        "eclipse-mosquitto",
        "espressif",
        "grafana",
        "hailo-ai",
        "home-assistant",
        "homeassistant",
        "huggingface",
        "influxdata",
        "library",
        "nvidia",
        "nvidia-ai-iot",
        "ollama",
        "openai",
        "openclaw",
        "prom",
        "pytorch",
        "rhasspy",
        "rockchip-linux",
        "tensorflow",
        "ultralytics",
    }
)
GITHUB_RESERVED_SEGMENTS: frozenset[str] = frozenset(
    {
        "about", "enterprise", "explore", "features", "issues", "login",
        "marketplace", "new", "notifications", "pricing", "pulls", "search",
        "security", "settings", "site", "sponsors", "topics",
    }
)
HF_RESERVED_SEGMENTS: frozenset[str] = frozenset(
    {"blog", "docs", "join", "login", "models", "pricing", "settings"}
)
ALLOWED_PERSONAL_ACCOUNT_URLS: frozenset[str] = frozenset()
# `source:` of an intro.included_models entry: it has to link to the model's upstream
# licence, whoever the publisher is. Known personal accounts are still reported.
LICENCE_SOURCE_RE = re.compile(r"^      source: https://\S+$")

# Boolean (no-value) flags for `docker run`; any other `--flag` without `=` consumes its next arg.
_DOCKER_RUN_BOOL_FLAGS: frozenset[str] = frozenset(
    {
        "-d", "--detach", "-i", "--interactive", "-t", "--tty", "--rm",
        "--init", "--privileged", "--read-only", "--publish-all", "-P",
        "--oom-kill-disable", "--sig-proxy", "--no-healthcheck", "--quiet", "-q",
    }
)
_DOCKER_RUN_SHORT_BOOL: frozenset[str] = frozenset("ditPq")
# OpenSSH short options that take an argument (per ssh(1) / OpenSSH 9.6)
_SSH_VALUE_OPTS: frozenset[str] = frozenset("BbcDEeFIiJLlmOoPpQRSWw")

# Markdown structure patterns
BLOCKQUOTE_MARKER_RE = re.compile(r"^\s*> ?")
LIST_MARKER_RE = re.compile(r"^([ ]{0,3}(?:[-*+]|\d{1,9}[.)])[ \t]+)")
FENCE_OPEN_RE = re.compile(r"^([ ]{0,3})(`{3,}|~{3,})(.*)$")
HEADING_ANCHOR_RE = re.compile(r"\{#([^\s}]+)")
HEADING_ATTRS_RE = re.compile(r"\s*\{[^}]*\}\s*$")
HEADING_EXACT_CONFIG_DEPLOY_RE = re.compile(
    r"(?<=[\s{])config\s*=\s*(['\"]?)(devices/deploy\.yaml)\1(?=[\s}])",
    re.IGNORECASE,
)
PRESET_HEADING_RE = re.compile(r"^##\s*(?:Preset\b|套餐|预设|プリセット)", re.IGNORECASE)
STEP_HEADING_RE = re.compile(r"^##\s*(?:Step\s+(\d+)|步骤\s*(\d+))(?![A-Za-z0-9_])", re.IGNORECASE)
STEP_HEADING_DECL_PREFIX_RE = re.compile(
    r"^##\s*(?:Step\s+\d+|步骤\s*\d+)(?![A-Za-z0-9_])\s*[:：\-—.]?",
    re.IGNORECASE,
)
TARGET_OR_MODE_HEADING_RE = re.compile(r"^###\s*(?:Target\b|部署目标|Mode\b|模式)", re.IGNORECASE)
TARGET_TYPE_REMOTE_RE = re.compile(r"(?<=[\s{])type\s*=\s*(['\"]?)remote\1(?=[\s}])", re.IGNORECASE)
TARGET_TYPE_LOCAL_RE = re.compile(r"(?<=[\s{])type\s*=\s*(['\"]?)local\1(?=[\s}])", re.IGNORECASE)
HA_LOCAL_ID_RE = re.compile(r"^(?:[A-Za-z0-9-]+_)?ha_local$", re.IGNORECASE)
DEFAULT_TRUE_ATTR_RE = re.compile(r"(?<=[\s{])default\s*=\s*(['\"]?)true\1(?=[\s}])", re.IGNORECASE)
STEP_REF_RE = re.compile(r"(?:(?<![A-Za-z0-9_])Step\s+(\d+)|步骤\s*(\d+))(?![A-Za-z0-9_])", re.IGNORECASE)

# Hash / CJK / localhost patterns
SHA256_RE = re.compile(r"(?<![0-9a-fA-F])[0-9a-fA-F]{64}(?![0-9a-fA-F])")
CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf\u3040-\u30ff\uac00-\ud7af]{2,}")
SSH_CMD_START_RE = re.compile(r"(?<![A-Za-z0-9_])ssh(?=\s)")
SSH_L_SPEC_RE = re.compile(
    r"^(?:(?:[A-Za-z0-9_.*-]*|\[[^\]]+\]):)?(\d+|<[^>\s]+>):localhost:(\d+|<[^>\s]+>)$",
    re.IGNORECASE,
)
LOCALHOST_REF_RE = re.compile(
    r"(?<![A-Za-z0-9_])localhost:(?:<[^>\s]+>|[^\s`'\")\]>,;。，；、]*)",
    re.IGNORECASE,
)

# Soft warning patterns
WIRING_HEADING_RE = re.compile(r"^###\s*(?:Wiring|接线)\s*$", re.IGNORECASE)
HARDWARE_WIRING_RE = re.compile(
    _AB_L
    + r"(?:usb|gpio|uart|i2c|spi|csi|hdmi|poe|ethernet|rj45|cable|wire|wiring|"
    r"pin|plug|power|adapter|antenna|lora|camera|sensor|microphone|speaker|"
    r"relay|modbus|rs485|can[\s-]?bus|can[\s-]?[hl]|canfd|can[01]|ttl|grove|"
    r"swd|jtag|sd\s*card|nvme|pcie|m\.2|barrel|dc\s*in|type-c|usb-c)"
    + _AB_R
    + r"|(?:接线|连线|插上|插入|供电|电源|网线|串口|引脚|排线|摄像头|麦克风|"
    r"扬声器|天线|继电器|传感器|接口|连接线|数据线|USB|HDMI|PoE|GPIO|RS485)",
    re.IGNORECASE,
)
NO_WIRING_EXPLICIT_RE = re.compile(r"no\s+(?:physical\s+)?wiring|无需接线|不需要接线", re.IGNORECASE)


@dataclass(frozen=True)
class Finding:
    rule: str
    solution: str
    file: str
    line: int
    key: str
    message: str
    context: str = ""
    occurrence: int = 1

    @property
    def fingerprint(self) -> str:
        return json.dumps(
            [self.file, self.context, self.key, self.occurrence],
            ensure_ascii=False,
            separators=(",", ":"),
        )


@dataclass(frozen=True)
class WarningItem:
    rule: str
    file: str
    line: int
    message: str


@dataclass
class _FenceState:
    in_fence: bool = False
    char: str = ""
    length: int = 0
    start_line: int = 0
    body_lines: int = 0
    saw_blank_in_fence: bool = False
    # Ordered container stack: each entry is ("quote", 0) or ("list", content_col_width)
    fence_containers: list[tuple[str, int]] = field(default_factory=list)
    active_containers: list[tuple[str, int]] = field(default_factory=list)


def _rel(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def _read_lines(path: Path) -> list[str]:
    try:
        return path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        raise ValueError(f"failed to read {path}: {exc}") from exc


def _heading_slug(line: str) -> str:
    anchor = HEADING_ANCHOR_RE.search(line)
    if anchor:
        return anchor.group(1)
    title = HEADING_ATTRS_RE.sub("", line.lstrip("#").strip())
    title = re.sub(r"[`*_~]+", "", title)
    title = re.sub(r"\s+", " ", title).strip()
    return title[:40]


def _is_ha_local_id(value: str) -> bool:
    return bool(HA_LOCAL_ID_RE.match(value.strip()))


def _leading_spaces(text: str) -> int:
    col = 0
    for ch in text:
        if ch == " ":
            col += 1
        elif ch == "\t":
            col += 4 - (col % 4)
        else:
            break
    return col


def _strip_columns(text: str, cols: int) -> str:
    pos = 0
    cur = 0
    while pos < len(text) and cur < cols:
        if text[pos] == " ":
            cur += 1
            pos += 1
        elif text[pos] == "\t":
            step = 4 - (cur % 4)
            cur += step
            pos += 1
        else:
            break
    return text[pos:]


def _is_closing_fence_body(body: str, fence_char: str, fence_len: int) -> bool:
    if _leading_spaces(body) > 3:
        return False
    stripped = body.lstrip(" ")
    if not stripped or stripped[0] != fence_char:
        return False
    count = len(stripped) - len(stripped.lstrip(fence_char))
    return count >= fence_len and stripped[count:].strip() == ""


def _match_containers(
    line: str,
    containers: list[tuple[str, int]],
    allow_lazy_list: bool = False,
) -> tuple[int, str]:
    """Match as many prefixes from *containers* (in order) as possible.

    Returns ``(matched_count, remaining_text)``. When ``allow_lazy_list`` is True
    (inside a fence without a preceding blank line), a list container stays matched
    even if the line has fewer leading spaces than the list marker width.
    """
    rest = line
    matched = 0
    for kind, width in containers:
        if kind == "quote":
            m = BLOCKQUOTE_MARKER_RE.match(rest)
            if not m:
                break
            rest = rest[m.end() :]
            matched += 1
        else:
            if rest.strip() == "":
                matched += 1
                continue
            if _leading_spaces(rest) >= width:
                rest = _strip_columns(rest, width)
                matched += 1
            elif allow_lazy_list:
                matched += 1
            else:
                break
    return matched, rest


def _advance_fence(state: _FenceState, line: str, lineno: int) -> tuple[str, tuple[int, int] | None]:
    """Update CommonMark ordered-container fence state (nested blockquotes & list continuations)."""
    closed_block: tuple[int, int] | None = None

    if state.in_fence:
        # Check if the fence's container stack still holds.
        strict_matched, strict_rest = _match_containers(line, state.fence_containers, allow_lazy_list=False)
        if strict_matched == len(state.fence_containers):
            if strict_rest.strip() == "":
                state.saw_blank_in_fence = True
            else:
                state.saw_blank_in_fence = False
            if _is_closing_fence_body(strict_rest, state.char, state.length):
                closed_block = (state.start_line, state.body_lines)
                state.in_fence = False
                state.saw_blank_in_fence = False
                return "close", closed_block
            state.body_lines += 1
            return "inside", None

        # Without a preceding blank line, tight list-item fenced blocks allow
        # column-0 code lines unless the line opens a new CommonMark block container/leaf
        # (blockquote, list item, ATX heading, thematic break, or new fence opener).
        if not state.saw_blank_in_fence:
            m_new_fence = FENCE_OPEN_RE.match(strict_rest)
            is_new_fence = bool(
                m_new_fence and not (m_new_fence.group(2)[0] == "`" and "`" in m_new_fence.group(3))
            )
            starts_new_block = bool(
                is_new_fence
                or BLOCKQUOTE_MARKER_RE.match(strict_rest)
                or LIST_MARKER_RE.match(strict_rest)
                or re.match(r"^[ ]{0,3}#{1,6}(?:\s|$)", strict_rest)
                or re.match(r"^[ ]{0,3}(?:(?:-[ \t]*){3,}|(?:\*[ \t]*){3,}|(?:_[ \t]*){3,})$", strict_rest)
            )
            if not starts_new_block:
                lazy_matched, _ = _match_containers(line, state.fence_containers, allow_lazy_list=True)
                if lazy_matched == len(state.fence_containers):
                    state.body_lines += 1
                    return "inside", None

        # Container ended: implicitly close fence and re-evaluate this line outside.
        closed_block = (state.start_line, state.body_lines)
        state.in_fence = False
        state.saw_blank_in_fence = False

    # Outside a fence: match existing active containers, then consume any new
    # interleaved blockquote (`>`) or list-item (`- `, `10. `) containers in order.
    matched, rest = _match_containers(line, state.active_containers, allow_lazy_list=False)
    if rest.strip() == "":
        # Blank line: keep matched containers (drop any unmatched trailing quotes)
        state.active_containers = state.active_containers[:matched]
        return "outside", closed_block

    state.active_containers = state.active_containers[:matched]
    while True:
        m_quote = BLOCKQUOTE_MARKER_RE.match(rest)
        if m_quote:
            state.active_containers.append(("quote", 0))
            rest = rest[m_quote.end() :]
            continue
        m_list = LIST_MARKER_RE.match(rest)
        if m_list:
            width = len(m_list.group(1).expandtabs(4))
            state.active_containers.append(("list", width))
            rest = rest[m_list.end() :]
            continue
        break

    m_open = FENCE_OPEN_RE.match(rest)
    if m_open:
        marker, info = m_open.group(2), m_open.group(3)
        if marker[0] == "`" and "`" in info:
            return "outside", closed_block
        state.in_fence = True
        state.char = marker[0]
        state.length = len(marker)
        state.fence_containers = list(state.active_containers)
        state.start_line = lineno
        state.body_lines = 0
        state.saw_blank_in_fence = False
        return "open", closed_block

    return "outside", closed_block


# ---------------------------------------------------------------------------
# Directory & file hygiene rules
# ---------------------------------------------------------------------------


def check_directory_hygiene(root: Path) -> list[Finding]:
    solutions_dir = root / "solutions"
    if not solutions_dir.is_dir():
        raise ValueError(f"solutions directory not found: {solutions_dir}")

    findings: list[Finding] = []
    for entry in sorted(solutions_dir.iterdir()):
        if not entry.is_dir() or entry.name.startswith("."):
            continue
        sol_rel = _rel(entry, root)
        for required in REQUIRED_SOLUTION_FILES:
            if not (entry / required).is_file():
                findings.append(
                    Finding(
                        rule="dir-completeness",
                        solution=entry.name,
                        file=sol_rel,
                        line=1,
                        key=f"missing:{required}",
                        message=f"{entry.name}: missing required file '{required}' under {sol_rel}/",
                    )
                )

    for dirpath, dirnames, filenames in os.walk(solutions_dir):
        dirnames[:] = sorted(d for d in dirnames if d != ".git")
        cur = Path(dirpath)
        for fname in sorted(filenames):
            if fname.startswith("._") or fname == ".DS_Store":
                full = cur / fname
                rel_path = _rel(full, root)
                rel_parts = full.relative_to(solutions_dir).parts
                sol_name = rel_parts[0] if len(rel_parts) > 1 else "solutions"
                findings.append(
                    Finding(
                        rule="macos-junk-file",
                        solution=sol_name,
                        file=rel_path,
                        line=1,
                        key=f"junk:{fname}",
                        message=f"{sol_name}: forbidden macOS junk file '{rel_path}'",
                    )
                )
    return findings


# ---------------------------------------------------------------------------
# Internal terms & personal account rules
# ---------------------------------------------------------------------------


def _scan_line_internal_terms(
    sol_name: str,
    rel_path: str,
    lineno: int,
    line: str,
    context: str,
    is_md_heading: bool,
) -> list[Finding]:
    findings: list[Finding] = []
    exempt_deploy_spans: list[tuple[int, int]] = []
    if is_md_heading:
        m_attrs = HEADING_ATTRS_RE.search(line)
        if m_attrs:
            a_start = m_attrs.start()
            for m_cfg in HEADING_EXACT_CONFIG_DEPLOY_RE.finditer(m_attrs.group(0)):
                exempt_deploy_spans.append((a_start + m_cfg.start(2), a_start + m_cfg.end(2)))

    for label, rx in INTERNAL_TERM_PATTERNS:
        for match in rx.finditer(line):
            if label == "devices/deploy.yaml" and (match.start(), match.end()) in exempt_deploy_spans:
                continue
            matched = match.group(0)
            findings.append(
                Finding(
                    rule="internal-term-leak",
                    solution=sol_name,
                    file=rel_path,
                    line=lineno,
                    key=f"{label}:{matched.lower()}",
                    message=f"{sol_name}: banned internal term '{label}' ('{matched}')",
                    context=context,
                )
            )
    return findings


def _extract_host_namespace(host: str, raw_path: str) -> tuple[str, str] | None:
    clean_path = raw_path.split("?", 1)[0].split("#", 1)[0].rstrip(".,;:!?*_~")
    segs = [s.rstrip(".,;:!?*_~") for s in clean_path.split("/") if s.rstrip(".,;:!?*_~")]
    if not segs:
        return None
    h = host.lower()
    if h == "github.com":
        if segs[0].lower() in ("orgs", "sponsors"):
            if len(segs) >= 2:
                return segs[1], f"{h}/{segs[0].lower()}/{segs[1]}"
            return None
        if segs[0].lower() in GITHUB_RESERVED_SEGMENTS:
            return None
        owner = segs[0]
        repo = segs[1] if len(segs) >= 2 else ""
        return owner, f"{h}/{owner}" + (f"/{repo}" if repo else "")
    if h == "hub.docker.com":
        if segs[0].lower() in ("r", "u") and len(segs) >= 2:
            owner = segs[1]
            repo = segs[2] if len(segs) >= 3 else ""
            return owner, f"{h}/{segs[0].lower()}/{owner}" + (f"/{repo}" if repo else "")
        if len(segs) >= 3 and segs[0].lower() == "repository" and segs[1].lower() == "docker":
            owner = segs[2]
            repo = segs[3] if len(segs) >= 4 else ""
            return owner, f"{h}/repository/docker/{owner}" + (f"/{repo}" if repo else "")
        return None
    if h in ("ghcr.io", "docker.io"):
        owner = segs[0]
        repo = segs[1] if len(segs) >= 2 else ""
        return owner, f"{h}/{owner}" + (f"/{repo}" if repo else "")
    if h == "huggingface.co":
        if segs[0].lower() in ("datasets", "spaces"):
            if len(segs) >= 2:
                owner = segs[1]
                repo = segs[2] if len(segs) >= 3 else ""
                return owner, f"{h}/{segs[0].lower()}/{owner}" + (f"/{repo}" if repo else "")
            return None
        if segs[0].lower() in HF_RESERVED_SEGMENTS:
            return None
        owner = segs[0]
        repo = segs[1] if len(segs) >= 2 else ""
        return owner, f"{h}/{owner}" + (f"/{repo}" if repo else "")
    return None


def _strip_quote_prefix_with_offset(line: str, max_depth: int | None = None) -> tuple[int, int, str]:
    """Strip up to *max_depth* Markdown blockquote prefixes, returning ``(depth, start_col, rest)``."""
    depth = 0
    offset = 0
    rest = line
    while max_depth is None or depth < max_depth:
        m = BLOCKQUOTE_MARKER_RE.match(rest)
        if not m:
            break
        depth += 1
        offset += m.end()
        rest = rest[m.end() :]
    return depth, offset, rest


def _iter_logical_lines(lines: list[str], is_markdown: bool = False) -> list[tuple[str, list[tuple[int, int]]]]:
    """Assemble POSIX backslash-continued physical lines into ``(logical_text, pos_map)`` pairs.

    When *is_markdown* is True, matching leading blockquote prefixes (``> ``) on
    continuation lines are stripped while preserving exact physical ``(lineno, col)``.
    """
    out: list[tuple[str, list[tuple[int, int]]]] = []
    idx = 0
    total = len(lines)
    while idx < total:
        parts: list[str] = []
        pos_map: list[tuple[int, int]] = []
        cur = idx
        base_qdepth = 0
        while cur < total:
            raw = lines[cur]
            lineno = cur + 1
            col_offset = 0
            if is_markdown:
                if cur == idx:
                    base_qdepth, col_offset, raw = _strip_quote_prefix_with_offset(raw)
                elif base_qdepth > 0:
                    _, col_offset, raw = _strip_quote_prefix_with_offset(raw, max_depth=base_qdepth)
            stripped_r = raw.rstrip()
            bs_count = len(stripped_r) - len(stripped_r.rstrip("\\"))
            has_cont = (bs_count % 2 == 1) and (cur + 1 < total)
            seg = stripped_r[:-1] if has_cont else raw
            for col, ch in enumerate(seg):
                parts.append(ch)
                pos_map.append((lineno, col_offset + col))
            cur += 1
            if not has_cont:
                break
        out.append(("".join(parts), pos_map))
        idx = cur
    return out


_REDIR_AT_POS_RE = re.compile(r"(?:\d*)(?:>&|<&|>>|<<|<>|>|<(?![^>\s]+>))")
_PLACEHOLDER_AT_POS_RE = re.compile(r"<[^>\s]+>")


def _consume_cmd_subst(text: str, i: int, buf: list[str]) -> int:
    """Consume a balanced ``$(...)`` substitution starting at ``$(`` (respecting nested quotes/substs)."""
    n = len(text)
    buf.append("$(")
    i += 2
    depth = 1
    while i < n and depth > 0:
        ch = text[i]
        if ch == "'":
            buf.append(ch)
            i += 1
            while i < n and text[i] != "'":
                buf.append(text[i])
                i += 1
            if i < n:
                buf.append("'")
                i += 1
        elif ch == '"':
            i = _consume_double_quoted(text, i, buf, keep_quotes=True)
        elif ch == "\\" and i + 1 < n:
            buf.append(ch)
            buf.append(text[i + 1])
            i += 2
        elif ch == "$" and i + 1 < n and text[i + 1] == "(":
            i = _consume_cmd_subst(text, i, buf)
        elif ch == "(":
            depth += 1
            buf.append(ch)
            i += 1
        elif ch == ")":
            depth -= 1
            buf.append(ch)
            i += 1
        else:
            buf.append(ch)
            i += 1
    return i


def _consume_double_quoted(text: str, i: int, buf: list[str], keep_quotes: bool = False) -> int:
    """Consume a double-quoted string starting at ``\"``, recursively handling ``$(...)`` inside."""
    n = len(text)
    if keep_quotes:
        buf.append('"')
    i += 1
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n and text[i + 1] in ('"', "\\", "$", "`"):
            buf.append(text[i + 1])
            i += 2
        elif ch == "$" and i + 1 < n and text[i + 1] == "(":
            i = _consume_cmd_subst(text, i, buf)
        elif ch == '"':
            if keep_quotes:
                buf.append('"')
            return i + 1
        else:
            buf.append(ch)
            i += 1
    return i


def _scan_shell_command_tokens(text: str, start_pos: int) -> list[tuple[str, str, int, int]]:
    """Lex one shell command starting at *start_pos* into ``(kind, value, abs_start, abs_end)``.

    ``kind`` is ``'REDIR'`` for shell redirection operators (``2>&1``, ``>``, ``>>``, ``<``)
    or ``'WORD'`` for normal words (respecting quotes, escapes, and nested ``$(...)``).
    Stops at unquoted command separators (``;``, ``|``, ``&``, backtick, newline) or ``#`` comments.
    """
    tokens: list[tuple[str, str, int, int]] = []
    n = len(text)
    i = start_pos
    while i < n:
        while i < n and text[i] in " \t":
            i += 1
        if i >= n or text[i] in ";|&`\n#，。；：！？、（）【】《》「」『』":
            break

        # Redirection operator at token start (e.g. `2>&1`, `>`, `>>`, `>"file"`, `<file`)
        m_redir = _REDIR_AT_POS_RE.match(text, i)
        if m_redir:
            tokens.append(("REDIR", m_redir.group(0), i, m_redir.end()))
            i = m_redir.end()
            continue

        tok_start = i
        buf: list[str] = []
        while i < n:
            ch = text[i]
            if ch in " \t;|&`\n，。；：！？、（）【】《》「」『』":
                break
            # Consume complete documentation placeholders like `<name>` or `<port>` atomically
            # so their closing `>` is never misread as a shell redirection operator.
            if ch == "<":
                m_ph = _PLACEHOLDER_AT_POS_RE.match(text, i)
                if m_ph:
                    buf.append(m_ph.group(0))
                    i = m_ph.end()
                    continue
            # Unquoted redirection attached after a word (e.g. `newperson/demo>pull.log`)
            if ch in (">", "<") and _REDIR_AT_POS_RE.match(text, i):
                break
            if ch == "'":
                i += 1
                while i < n and text[i] != "'":
                    buf.append(text[i])
                    i += 1
                if i < n:
                    i += 1
            elif ch == '"':
                i = _consume_double_quoted(text, i, buf, keep_quotes=False)
            elif ch == "$" and i + 1 < n and text[i + 1] == "(":
                i = _consume_cmd_subst(text, i, buf)
            elif ch == "\\" and i + 1 < n:
                buf.append(text[i + 1])
                i += 2
            else:
                buf.append(ch)
                i += 1
        tokens.append(("WORD", "".join(buf), tok_start, i))
    return tokens


def _extract_docker_cmd_image(subcmd: str, tokens: list[tuple[str, str, int, int]]) -> tuple[str, int, int] | None:
    i = 0
    while i < len(tokens):
        kind, tok, start, end = tokens[i]
        if kind == "REDIR":
            # Skip redirection operator and its target operand word (e.g. `2>&` + `1`, `>` + `pull.log`)
            i += 2 if (i + 1 < len(tokens) and tokens[i + 1][0] == "WORD") else 1
            continue
        if tok == "--":
            j = i + 1
            while j < len(tokens):
                if tokens[j][0] == "REDIR":
                    j += 2 if (j + 1 < len(tokens) and tokens[j + 1][0] == "WORD") else 1
                    continue
                return tokens[j][1], tokens[j][2], tokens[j][3]
            return None
        if tok.startswith("-") and tok != "-":
            if "=" in tok:
                i += 1
                continue
            if subcmd == "run":
                if tok in _DOCKER_RUN_BOOL_FLAGS:
                    i += 1
                    continue
                if not tok.startswith("--"):
                    consumed_next = False
                    for idx_ch, ch in enumerate(tok[1:]):
                        if ch in _DOCKER_RUN_SHORT_BOOL:
                            continue
                        if idx_ch + 2 >= len(tok):
                            consumed_next = True
                        break
                    i += 2 if consumed_next else 1
                    continue
                i += 2
                continue
            if subcmd in ("pull", "push"):
                i += 2 if tok in ("--platform",) else 1
                continue
        return tok, start, end
    return None


def _scan_multiline_docker_images(
    sol_name: str,
    rel_path: str,
    lines: list[str],
    line_contexts: list[str],
    is_markdown: bool = False,
) -> tuple[list[Finding], dict[int, list[tuple[int, int]]]]:
    """Scan single- and multi-line (POSIX backslash-continued) docker pull/push/run commands."""
    findings: list[Finding] = []
    claimed_by_line: dict[int, list[tuple[int, int]]] = {}
    for logical, pos_map in _iter_logical_lines(lines, is_markdown=is_markdown):
        for m_cmd in DOCKER_CMD_START_RE.finditer(logical):
            subcmd = (m_cmd.group(1) or m_cmd.group(2) or m_cmd.group(3)).lower()
            cmd_tokens = _scan_shell_command_tokens(logical, m_cmd.end())
            extracted = _extract_docker_cmd_image(subcmd, cmd_tokens)
            if not extracted:
                continue
            raw_img, img_start, img_end = extracted
            img = raw_img.rstrip(".,;:!?，。；：！？、）)】》」』*_~")
            if len(img) < len(raw_img):
                img_end -= len(raw_img) - len(img)
            m_ns = DOCKER_IMAGE_NS_RE.match(img)
            if not m_ns:
                continue
            owner_low = m_ns.group(1).lower()
            if owner_low in ALLOWED_OFFICIAL_NAMESPACES:
                continue
            if img_start < len(pos_map):
                img_lineno, _ = pos_map[img_start]
                by_line: dict[int, list[int]] = {}
                for p in range(img_start, min(img_end, len(pos_map))):
                    ln, col = pos_map[p]
                    by_line.setdefault(ln, []).append(col)
                for ln, cols in by_line.items():
                    claimed_by_line.setdefault(ln, []).append((min(cols), max(cols) + 1))
                ctx = line_contexts[img_lineno - 1] if 0 < img_lineno <= len(line_contexts) else ""
                findings.append(
                    Finding(
                        rule="personal-account-ref",
                        solution=sol_name,
                        file=rel_path,
                        line=img_lineno,
                        key=f"{owner_low}:docker:{img.lower()}",
                        message=f"{sol_name}: non-whitelisted Docker image namespace '{img}'",
                        context=ctx,
                    )
                )
    return findings, claimed_by_line


def _scan_line_personal_accounts(
    sol_name: str,
    rel_path: str,
    lineno: int,
    line: str,
    context: str,
    preclaimed_spans: list[tuple[int, int]] | None = None,
) -> list[Finding]:
    findings: list[Finding] = []
    clean_line = line
    for allowed in ALLOWED_PERSONAL_ACCOUNT_URLS:
        if allowed in clean_line:
            clean_line = clean_line.replace(allowed, " " * len(allowed))

    claimed_spans: list[tuple[int, int]] = list(preclaimed_spans or [])

    for match in HOST_URL_RE.finditer(clean_line):
        extracted = _extract_host_namespace(match.group(1), match.group(2))
        if extracted is None:
            continue
        owner, ref = extracted
        owner_low = owner.lower()
        if owner_low in ALLOWED_OFFICIAL_NAMESPACES:
            continue
        if (
            rel_path.endswith("/solution.yaml")
            and LICENCE_SOURCE_RE.match(line)
            and not PERSONAL_ACCOUNT_RE.fullmatch(owner)
        ):
            continue
        claimed_spans.append(match.span())
        findings.append(
            Finding(
                rule="personal-account-ref",
                solution=sol_name,
                file=rel_path,
                line=lineno,
                key=f"{owner_low}:{ref.lower()}",
                message=f"{sol_name}: non-whitelisted account/namespace '{ref}'",
                context=context,
            )
        )

    for match in GIT_SSH_RE.finditer(clean_line):
        owner = match.group(1).rstrip(".,;:!?")
        repo = (match.group(2) or "").rstrip(".,;:!?")
        claimed_spans.append(match.span())
        owner_low = owner.lower()
        if owner_low in ALLOWED_OFFICIAL_NAMESPACES:
            continue
        ref = f"git@github.com:{owner}" + (f"/{repo}" if repo else "")
        findings.append(
            Finding(
                rule="personal-account-ref",
                solution=sol_name,
                file=rel_path,
                line=lineno,
                key=f"{owner_low}:{ref.lower()}",
                message=f"{sol_name}: non-whitelisted Git SSH namespace '{ref}'",
                context=context,
            )
        )

    for match in PERSONAL_ACCOUNT_RE.finditer(clean_line):
        if any(s <= match.start() and match.end() <= e for s, e in claimed_spans):
            continue
        acct = match.group(1).lower()
        findings.append(
            Finding(
                rule="personal-account-ref",
                solution=sol_name,
                file=rel_path,
                line=lineno,
                key=f"{acct}:{match.group(0).lower()}",
                message=f"{sol_name}: personal account reference '{match.group(1)}'",
                context=context,
            )
        )
    return findings


def check_terms_and_accounts(
    sol: Path,
    root: Path,
    yaml_claimed_spans: dict[int, list[tuple[int, int]]] | None = None,
) -> list[Finding]:
    findings: list[Finding] = []
    targets: list[Path] = []
    yaml_path = sol / "solution.yaml"
    if yaml_path.is_file():
        targets.append(yaml_path)
    targets.extend(sorted(sol.glob("description*.md")))
    targets.extend(sorted(sol.glob("guide*.md")))

    for path in targets:
        rel_path = _rel(path, root)
        lines = _read_lines(path)
        is_md = path.suffix == ".md"
        fence = _FenceState()
        preset = ""
        context = ""
        line_contexts: list[str] = []
        md_heading_flags: list[bool] = []

        for lineno, line in enumerate(lines, 1):
            is_md_heading = False
            if is_md:
                kind, _ = _advance_fence(fence, line, lineno)
                if kind == "outside":
                    if line.startswith("## "):
                        slug = _heading_slug(line)
                        if PRESET_HEADING_RE.match(line):
                            preset = slug
                            context = slug
                        else:
                            context = f"{preset}/{slug}" if preset else slug
                    if line.lstrip().startswith("#"):
                        is_md_heading = True
            line_contexts.append(context)
            md_heading_flags.append(is_md_heading)

        docker_findings, docker_claimed = _scan_multiline_docker_images(
            sol.name, rel_path, lines, line_contexts, is_markdown=is_md
        )
        findings.extend(docker_findings)

        extra_claimed = yaml_claimed_spans if path == yaml_path else None
        for lineno, line in enumerate(lines, 1):
            ctx = line_contexts[lineno - 1]
            preclaimed = list(docker_claimed.get(lineno, []))
            if extra_claimed and lineno in extra_claimed:
                preclaimed.extend(extra_claimed[lineno])
            findings.extend(
                _scan_line_internal_terms(sol.name, rel_path, lineno, line, ctx, md_heading_flags[lineno - 1])
            )
            findings.extend(
                _scan_line_personal_accounts(sol.name, rel_path, lineno, line, ctx, preclaimed or None)
            )
    return findings


# ---------------------------------------------------------------------------
# solution.yaml AST checks (PyYAML SafeConstructor: merges, booleans, cycles,
# exact key line numbers, plus flow-style YAML `image:` namespace checks)
# ---------------------------------------------------------------------------


def _safe_scalar_value(constructor: SafeConstructor, node: yaml.Node) -> Any:
    if not isinstance(node, yaml.ScalarNode):
        return None
    try:
        return constructor.construct_object(node, deep=False)
    except yaml.YAMLError:
        return node.value


_LOCAL_ASSET_PREFIXES: frozenset[str] = frozenset(
    {"assets", "gallery", "images", "media", "static", "docs"}
)
_MEDIA_FILE_SUFFIXES: tuple[str, ...] = (
    ".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif", ".bmp", ".ico", ".pdf", ".mp4",
)


def _check_yaml_mapping_entries(
    constructor: SafeConstructor,
    node: yaml.MappingNode,
    entries: dict[str, tuple[yaml.Node, yaml.Node]],
    sol_name: str,
    rel_path: str,
    path_prefix: str,
    parent_key: str | None,
    parent_key_node: yaml.Node | None,
    findings: list[Finding],
    emitted: set[tuple[str, int, int]],
    claimed_spans: dict[int, list[tuple[int, int]]],
) -> None:
    node_id = id(node)
    default_pair = entries.get("default")
    if default_pair is not None:
        def_key_node, def_val_node = default_pair
        def_line = def_key_node.start_mark.line + 1
        def_val = _safe_scalar_value(constructor, def_val_node)
        if isinstance(def_val, str) and _is_ha_local_id(def_val):
            key_path = f"{path_prefix}.default={def_val}" if path_prefix else f"default={def_val}"
            sig = ("ha-local-default", id(def_key_node), id(def_val_node))
            if sig not in emitted:
                emitted.add(sig)
                findings.append(
                    Finding(
                        "ha-local-default", sol_name, rel_path, def_line, key_path,
                        f"{sol_name}: ha_local must not be default=true in solution.yaml ({key_path})",
                    )
                )
        elif def_val is True:
            id_pair = entries.get("id")
            id_val = _safe_scalar_value(constructor, id_pair[1]) if id_pair is not None else None
            is_parent_ha = parent_key is not None and _is_ha_local_id(parent_key)
            is_id_ha = isinstance(id_val, str) and _is_ha_local_id(id_val)
            if is_parent_ha or is_id_ha:
                label = path_prefix or (str(id_val) if is_id_ha else (parent_key or "ha_local"))
                ident = str(id_val).lower() if is_id_ha else str(parent_key or "ha_local").lower()
                parent_line = parent_key_node.start_mark.line + 1 if parent_key_node is not None else None
                hit_line = parent_line if (is_parent_ha and parent_line and parent_line > def_line) else def_line
                key_str = f"{label}:{ident}:default=true"
                sig = ("ha-local-default", node_id, 0 if is_id_ha else id(parent_key_node))
                if sig not in emitted:
                    emitted.add(sig)
                    findings.append(
                        Finding(
                            "ha-local-default", sol_name, rel_path, hit_line, key_str,
                            f"{sol_name}: ha_local must not be default=true in solution.yaml ({key_str})",
                        )
                    )

    # Check ALL non-whitelisted Docker Hub `image:` values (including known personal accounts)
    # and claim their exact source span so generic handle scanning does not collapse image identity.
    image_pair = entries.get("image")
    if image_pair is not None:
        img_key_node, img_val_node = image_pair
        img_val = _safe_scalar_value(constructor, img_val_node)
        if isinstance(img_val, str):
            img_clean = img_val.strip()
            m_ns = DOCKER_IMAGE_NS_RE.match(img_clean)
            has_tag_or_digest = ":" in img_clean or "@" in img_clean
            is_local_media = img_clean.lower().endswith(_MEDIA_FILE_SUFFIXES)
            if m_ns and not is_local_media:
                owner_low = m_ns.group(1).lower()
                is_local_asset_dir = (owner_low in _LOCAL_ASSET_PREFIXES) and not has_tag_or_digest
                if owner_low not in ALLOWED_OFFICIAL_NAMESPACES and not is_local_asset_dir:
                    sig = ("personal-account-ref", id(img_key_node), id(img_val_node))
                    if sig not in emitted:
                        emitted.add(sig)
                        start_ln = img_val_node.start_mark.line + 1
                        end_ln = img_val_node.end_mark.line + 1
                        end_col = img_val_node.end_mark.column
                        if start_ln == end_ln:
                            claimed_spans.setdefault(start_ln, []).append((img_val_node.start_mark.column, end_col))
                        else:
                            # PyYAML end_mark is exclusive: column 0 on end_ln means scalar ended on end_ln - 1.
                            last_full_ln = end_ln - 1
                            for ln in range(start_ln, last_full_ln + 1):
                                claimed_spans.setdefault(ln, []).append((0, 10_000))
                            if end_col > 0:
                                claimed_spans.setdefault(end_ln, []).append((0, end_col))
                        findings.append(
                            Finding(
                                "personal-account-ref", sol_name, rel_path, start_ln,
                                f"{owner_low}:docker:{img_clean.lower()}",
                                f"{sol_name}: non-whitelisted Docker image namespace '{img_clean}'",
                            )
                        )


def _walk_yaml_ast(
    constructor: SafeConstructor,
    node: yaml.Node | None,
    sol_name: str,
    rel_path: str,
    findings: list[Finding],
    active_stack: set[int],
    emitted: set[tuple[str, int, int]],
    claimed_spans: dict[int, list[tuple[int, int]]],
    path_prefix: str = "",
    parent_key: str | None = None,
    parent_key_node: yaml.Node | None = None,
) -> None:
    if node is None:
        return
    node_id = id(node)
    if node_id in active_stack:
        return
    active_stack.add(node_id)
    try:
        if isinstance(node, yaml.MappingNode):
            constructor.flatten_mapping(node)
            entries: dict[str, tuple[yaml.Node, yaml.Node]] = {}
            for k_node, v_node in node.value:
                k_val = _safe_scalar_value(constructor, k_node)
                if isinstance(k_val, str):
                    entries[k_val] = (k_node, v_node)
            _check_yaml_mapping_entries(
                constructor, node, entries, sol_name, rel_path, path_prefix,
                parent_key, parent_key_node, findings, emitted, claimed_spans,
            )
            for k_node, v_node in node.value:
                k_val = _safe_scalar_value(constructor, k_node)
                k_str = str(k_val) if k_val is not None else ""
                sub = f"{path_prefix}.{k_str}" if path_prefix else k_str
                _walk_yaml_ast(
                    constructor, v_node, sol_name, rel_path, findings, active_stack,
                    emitted, claimed_spans, sub, parent_key=k_str, parent_key_node=k_node,
                )
        elif isinstance(node, yaml.SequenceNode):
            for idx, item in enumerate(node.value):
                _walk_yaml_ast(
                    constructor, item, sol_name, rel_path, findings, active_stack,
                    emitted, claimed_spans, f"{path_prefix}[{idx}]",
                )
    finally:
        active_stack.discard(node_id)


def check_solution_yaml_ast(sol: Path, root: Path) -> tuple[list[Finding], dict[int, list[tuple[int, int]]]]:
    yaml_path = sol / "solution.yaml"
    if not yaml_path.is_file():
        return [], {}
    rel_path = _rel(yaml_path, root)
    lines = _read_lines(yaml_path)
    findings: list[Finding] = []
    claimed_spans: dict[int, list[tuple[int, int]]] = {}
    try:
        root_node = yaml.compose("\n".join(lines))
        constructor = SafeConstructor()
        _walk_yaml_ast(
            constructor, root_node, sol.name, rel_path, findings,
            active_stack=set(), emitted=set(), claimed_spans=claimed_spans,
        )
    except yaml.YAMLError as exc:
        raise ValueError(f"invalid YAML in {yaml_path}: {exc}") from exc
    return findings, claimed_spans


# ---------------------------------------------------------------------------
# Guide-specific hard rules
# ---------------------------------------------------------------------------


def _split_preset_sections(lines: list[str]) -> list[tuple[str | None, list[tuple[int, str]]]]:
    sections: list[tuple[str | None, list[tuple[int, str]]]] = []
    cur_name: str | None = None
    cur_lines: list[tuple[int, str]] = []
    fence = _FenceState()

    for lineno, line in enumerate(lines, 1):
        kind, _ = _advance_fence(fence, line, lineno)
        if kind == "outside" and PRESET_HEADING_RE.match(line):
            if cur_lines:
                sections.append((cur_name, cur_lines))
            cur_name = _heading_slug(line)
            cur_lines = [(lineno, line)]
        else:
            cur_lines.append((lineno, line))

    if cur_lines:
        sections.append((cur_name, cur_lines))
    return sections


def _check_step_refs_oob(sol_name: str, rel_path: str, lines: list[str]) -> list[Finding]:
    findings: list[Finding] = []
    for preset_slug, slines in _split_preset_sections(lines):
        step_nums: set[int] = set()
        fence = _FenceState()
        for lineno, line in slines:
            kind, _ = _advance_fence(fence, line, lineno)
            if kind == "outside":
                m_step = STEP_HEADING_RE.match(line)
                if m_step:
                    step_nums.add(int(m_step.group(1) or m_step.group(2)))

        if not step_nums and preset_slug is None:
            continue

        ctx_label = preset_slug if preset_slug is not None else ""
        fence = _FenceState()
        for lineno, line in slines:
            kind, _ = _advance_fence(fence, line, lineno)
            if kind != "outside":
                continue
            scan_line = STEP_HEADING_DECL_PREFIX_RE.sub("", line) if STEP_HEADING_RE.match(line) else line
            for m_ref in STEP_REF_RE.finditer(scan_line):
                num = int(m_ref.group(1) or m_ref.group(2))
                if num not in step_nums:
                    findings.append(
                        Finding(
                            rule="step-ref-out-of-bounds",
                            solution=sol_name,
                            file=rel_path,
                            line=lineno,
                            key=f"step:{num}",
                            message=(
                                f"{sol_name}: references Step {num}, which is not among "
                                f"declared steps {sorted(step_nums)} in preset '{ctx_label or '<root>'}'"
                            ),
                            context=ctx_label,
                        )
                    )
    return findings


def _is_valid_ssh_l_spec(spec: str) -> bool:
    m = SSH_L_SPEC_RE.match(spec)
    if not m:
        return False
    for port_str in (m.group(1), m.group(2)):
        if port_str.isdigit():
            port = int(port_str)
            if port < 1 or port > 65535:
                return False
    return True


def _strip_valid_ssh_tunnels(line: str) -> str:
    """Strip only valid pre-destination ``-L`` forwarding args inside ``ssh`` commands."""
    chars = list(line)
    for match in SSH_CMD_START_RE.finditer(line):
        tokens = _scan_shell_command_tokens(line, match.end())
        remove_spans: list[tuple[int, int]] = []
        found_destination = False
        i = 0
        while i < len(tokens):
            kind, tok, start, end = tokens[i]
            if kind == "REDIR":
                i += 2 if (i + 1 < len(tokens) and tokens[i + 1][0] == "WORD") else 1
                continue
            if tok == "--":
                j = i + 1
                while j < len(tokens):
                    if tokens[j][0] == "REDIR":
                        j += 2 if (j + 1 < len(tokens) and tokens[j + 1][0] == "WORD") else 1
                        continue
                    found_destination = True
                    break
                break
            if not tok.startswith("-") or tok == "-":
                found_destination = True
                break
            if tok.startswith("--"):
                i += 1
                continue
            consumed_next = False
            for idx_ch, ch in enumerate(tok[1:]):
                if ch not in _SSH_VALUE_OPTS:
                    continue
                attached = tok[idx_ch + 2 :]
                if ch == "L":
                    if attached:
                        if _is_valid_ssh_l_spec(attached):
                            remove_spans.append((start, end))
                    elif i + 1 < len(tokens) and tokens[i + 1][0] == "WORD":
                        _, spec, _, spec_end = tokens[i + 1]
                        if _is_valid_ssh_l_spec(spec):
                            remove_spans.append((start, spec_end))
                        consumed_next = True
                elif not attached and i + 1 < len(tokens) and tokens[i + 1][0] == "WORD":
                    consumed_next = True
                break
            i += 2 if consumed_next else 1

        if found_destination:
            for s, e in remove_spans:
                for idx in range(s, e):
                    chars[idx] = " "
    return "".join(chars)


def _scan_remote_localhost_lines(
    sol_name: str,
    rel_path: str,
    lines: list[str],
    remote_meta: dict[int, tuple[str, str]],
) -> list[Finding]:
    """Scan remote-Target lines for ``localhost:`` using shared POSIX line-continuation assembly."""
    findings: list[Finding] = []
    for logical, pos_map in _iter_logical_lines(lines, is_markdown=True):
        if not pos_map:
            continue
        if not any(ln in remote_meta for ln, _ in pos_map):
            continue
        cleaned = _strip_valid_ssh_tunnels(logical)
        for match in LOCALHOST_REF_RE.finditer(cleaned):
            pos = match.start()
            if pos >= len(pos_map):
                continue
            lineno = pos_map[pos][0]
            if lineno not in remote_meta:
                continue
            target_slug, ctx = remote_meta[lineno]
            tok = match.group(0).rstrip(".,;:!?").lower()
            findings.append(
                Finding(
                    "remote-localhost-ref", sol_name, rel_path, lineno, f"localhost:{tok}",
                    f"{sol_name}: '{match.group(0)}' referenced inside remote Target '{target_slug}'",
                    context=ctx,
                )
            )
    return findings


def _record_long_fence_if_needed(
    findings: list[Finding],
    sol_name: str,
    rel_path: str,
    context: str,
    closed_block: tuple[int, int] | None,
    unclosed: bool = False,
) -> None:
    if closed_block is None:
        return
    start_line, body_lines = closed_block
    if body_lines > MAX_CODE_BLOCK_LINES:
        prefix = "unclosed fenced" if unclosed else "fenced"
        findings.append(
            Finding(
                rule="long-code-block",
                solution=sol_name,
                file=rel_path,
                line=start_line,
                key=f"codeblock:{body_lines}lines",
                message=f"{sol_name}: {prefix} code block has {body_lines} lines (limit {MAX_CODE_BLOCK_LINES})",
                context=context,
            )
        )


def check_guide_hard_rules(sol: Path, guide: Path, root: Path) -> list[Finding]:
    rel_path = _rel(guide, root)
    lines = _read_lines(guide)
    is_en_guide = guide.name == "guide.md"
    findings: list[Finding] = []

    fence = _FenceState()
    preset = ""
    section = ""
    target_slug = ""
    target_type: str | None = None
    remote_meta: dict[int, tuple[str, str]] = {}

    def _ctx() -> str:
        return f"{section}/{target_slug}" if (section and target_slug) else (target_slug or section)

    for lineno, line in enumerate(lines, 1):
        for m_sha in SHA256_RE.finditer(line):
            digest = m_sha.group(0).lower()
            findings.append(
                Finding(
                    rule="inline-sha256",
                    solution=sol.name,
                    file=rel_path,
                    line=lineno,
                    key=f"sha256:{digest}",
                    message=f"{sol.name}: inline 64-char SHA-256 hash '{digest[:16]}...' in guide",
                    context=_ctx(),
                )
            )

        kind, closed_block = _advance_fence(fence, line, lineno)
        _record_long_fence_if_needed(findings, sol.name, rel_path, _ctx(), closed_block)

        if kind == "outside":
            if line.startswith("# "):
                target_slug = ""
                target_type = None
                section = _heading_slug(line)
            elif line.startswith("## "):
                slug = _heading_slug(line)
                target_slug = ""
                target_type = None
                if PRESET_HEADING_RE.match(line):
                    preset = slug
                    section = slug
                else:
                    section = f"{preset}/{slug}" if preset else slug
            elif line.startswith("### ") and TARGET_OR_MODE_HEADING_RE.match(line):
                m_anchor = HEADING_ANCHOR_RE.search(line)
                target_slug = m_anchor.group(1) if m_anchor else _heading_slug(line)
                if TARGET_TYPE_REMOTE_RE.search(line):
                    target_type = "remote"
                elif TARGET_TYPE_LOCAL_RE.search(line):
                    target_type = "local"
                else:
                    target_type = None
                if m_anchor and _is_ha_local_id(m_anchor.group(1)) and DEFAULT_TRUE_ATTR_RE.search(line):
                    findings.append(
                        Finding(
                            rule="ha-local-default",
                            solution=sol.name,
                            file=rel_path,
                            line=lineno,
                            key=f"target:{target_slug}",
                            message=f"{sol.name}: Target '{target_slug}' sets ha_local as default=true; use ha_remote",
                            context=section,
                        )
                    )

            if is_en_guide:
                for m_cjk in CJK_RUN_RE.finditer(line):
                    cjk_text = m_cjk.group(0)
                    findings.append(
                        Finding(
                            rule="en-guide-cjk-leak",
                            solution=sol.name,
                            file=rel_path,
                            line=lineno,
                            key=f"cjk:{cjk_text}",
                            message=f"{sol.name}: CJK text '{cjk_text}' in English guide.md",
                            context=_ctx(),
                        )
                    )

        if target_type == "remote":
            remote_meta[lineno] = (target_slug, _ctx())

    if fence.in_fence:
        _record_long_fence_if_needed(
            findings, sol.name, rel_path, _ctx(), (fence.start_line, fence.body_lines), unclosed=True
        )

    findings.extend(_scan_remote_localhost_lines(sol.name, rel_path, lines, remote_meta))
    findings.extend(_check_step_refs_oob(sol.name, rel_path, lines))
    return findings


# ---------------------------------------------------------------------------
# Soft warnings (non-blocking)
# ---------------------------------------------------------------------------


def _extract_prose_paragraphs(slines: list[tuple[int, str]]) -> list[str]:
    paragraphs: list[str] = []
    buf: list[str] = []
    fence = _FenceState()

    def _flush() -> None:
        if buf:
            norm = re.sub(r"\s+", " ", " ".join(buf).strip())
            if norm:
                paragraphs.append(norm)
            buf.clear()

    for lineno, line in slines:
        kind, _ = _advance_fence(fence, line, lineno)
        if kind != "outside":
            _flush()
            continue
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            _flush()
            continue
        buf.append(stripped)
    _flush()
    return paragraphs


def _collect_software_wiring_warnings(sol_name: str, rel_path: str, lines: list[str]) -> list[WarningItem]:
    warnings: list[WarningItem] = []
    fence = _FenceState()
    idx = 0
    while idx < len(lines):
        line = lines[idx]
        kind, _ = _advance_fence(fence, line, idx + 1)
        if kind != "outside" or not WIRING_HEADING_RE.match(line.strip()):
            idx += 1
            continue
        start_lineno = idx + 1
        body_lines: list[str] = []
        inner_fence = _FenceState()
        j = idx + 1
        while j < len(lines):
            cand = lines[j]
            inner_kind, _ = _advance_fence(inner_fence, cand, j + 1)
            if inner_kind == "outside" and cand.startswith("#"):
                break
            body_lines.append(cand)
            j += 1
        body = "\n".join(body_lines).strip()
        if body and (not HARDWARE_WIRING_RE.search(body) or NO_WIRING_EXPLICIT_RE.search(body)):
            warnings.append(
                WarningItem(
                    rule="software-step-wiring-heading",
                    file=rel_path,
                    line=start_lineno,
                    message=(
                        f"{sol_name}: '{line.strip()}' section appears software-only; "
                        "consider renaming to a preparation/deployment heading"
                    ),
                )
            )
        idx = j
    return warnings


def collect_guide_warnings(sol: Path, guide: Path, root: Path) -> list[WarningItem]:
    rel_path = _rel(guide, root)
    lines = _read_lines(guide)
    warnings: list[WarningItem] = []

    if len(lines) > LONG_GUIDE_LINE_THRESHOLD:
        warnings.append(
            WarningItem(
                rule="long-guide-file",
                file=rel_path,
                line=1,
                message=f"{sol.name}: {rel_path} has {len(lines)} lines (>{LONG_GUIDE_LINE_THRESHOLD}); consider deduplicating",
            )
        )

    preset_sections = [(n, sl) for n, sl in _split_preset_sections(lines) if n is not None]
    if len(preset_sections) >= 2:
        min_chars = DUP_PARA_MIN_CHARS_ZH if guide.stem.endswith("_zh") else DUP_PARA_MIN_CHARS_EN
        para_to_presets: dict[str, set[str]] = {}
        for pname, slines in preset_sections:
            for para in _extract_prose_paragraphs(slines):
                if len(para) >= min_chars:
                    para_to_presets.setdefault(para, set()).add(pname)
        dup_count = sum(1 for presets in para_to_presets.values() if len(presets) >= 2)
        if dup_count > 0:
            warnings.append(
                WarningItem(
                    rule="cross-preset-duplication",
                    file=rel_path,
                    line=1,
                    message=f"{sol.name}: {dup_count} long paragraph(s) duplicated across {len(preset_sections)} presets in {rel_path}",
                )
            )

    warnings.extend(_collect_software_wiring_warnings(sol.name, rel_path, lines))
    return warnings


# ---------------------------------------------------------------------------
# Collection, strict monotonic ratchet baseline & CLI runner
# ---------------------------------------------------------------------------


def _assign_occurrences(findings: list[Finding]) -> list[Finding]:
    ordered = sorted(findings, key=lambda f: (f.rule, f.file, f.context, f.key, f.line))
    counts: dict[tuple[str, str, str, str], int] = {}
    out: list[Finding] = []
    for finding in ordered:
        sig = (finding.rule, finding.file, finding.context, finding.key)
        occ = counts.get(sig, 0) + 1
        counts[sig] = occ
        out.append(replace(finding, occurrence=occ))
    return sorted(out, key=lambda f: (f.rule, f.file, f.line, f.context, f.key, f.occurrence))


def collect(root: Path) -> tuple[list[Finding], list[WarningItem]]:
    findings: list[Finding] = []
    warnings: list[WarningItem] = []

    findings.extend(check_directory_hygiene(root))

    solutions_dir = root / "solutions"
    for sol in sorted(p for p in solutions_dir.iterdir() if p.is_dir() and not p.name.startswith(".")):
        yaml_findings, yaml_claimed = check_solution_yaml_ast(sol, root)
        findings.extend(yaml_findings)
        findings.extend(check_terms_and_accounts(sol, root, yaml_claimed))
        for guide in sorted(sol.glob("guide*.md")):
            findings.extend(check_guide_hard_rules(sol, guide, root))
            warnings.extend(collect_guide_warnings(sol, guide, root))

    return _assign_occurrences(findings), warnings


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate key '{key}'")
        obj[key] = value
    return obj


def load_baseline(path: Path) -> dict[str, list[str]]:
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_no_duplicate_keys)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        raise ValueError(f"invalid baseline JSON {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ValueError(f"invalid baseline JSON {path}: root must be an object")
    rules_obj = raw.get("rules")
    if not isinstance(rules_obj, dict):
        raise ValueError(f"invalid baseline JSON {path}: 'rules' must be an object")
    out: dict[str, list[str]] = {}
    for rule, entries in rules_obj.items():
        if rule not in HARD_RULES:
            raise ValueError(f"invalid baseline JSON {path}: unknown rule '{rule}'")
        if not isinstance(entries, list) or not all(isinstance(e, str) for e in entries):
            raise ValueError(f"invalid baseline JSON {path}: rule '{rule}' must map to a list of strings")
        out[rule] = list(entries)
    return out


def write_baseline(path: Path, findings: list[Finding]) -> None:
    rules: dict[str, list[str]] = {rule: [] for rule in HARD_RULES}
    for finding in findings:
        rules[finding.rule].append(finding.fingerprint)
    payload = {
        "_comment": (
            "Strict ratchet baseline for scripts/ci/lint_guides.py. Any new violation "
            "or stale (fixed) baseline entry fails CI; regenerate with --update-baseline "
            "only to drop fixed entries or record a reviewed decision."
        ),
        "rules": {rule: sorted(set(entries)) for rule, entries in rules.items()},
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run(
    root: Path,
    baseline_path: Path,
    report: bool = False,
    update: bool = False,
    show_warnings: bool = True,
) -> int:
    findings, warnings = collect(root)
    if update:
        write_baseline(baseline_path, findings)
        print(f"baseline written: {baseline_path}")
    baseline = load_baseline(baseline_path)

    new_findings: list[Finding] = []
    stale_entries: list[tuple[str, str]] = []
    for rule in HARD_RULES:
        current = [f for f in findings if f.rule == rule]
        known = set(baseline.get(rule, []))
        current_fps = {f.fingerprint for f in current}
        fresh = [f for f in current if f.fingerprint not in known]
        stale = sorted(known - current_fps)
        new_findings.extend(fresh)
        stale_entries.extend((rule, fp) for fp in stale)
        stale_note = f" | stale (must drop) {len(stale)}" if stale else ""
        print(f"  {rule:<25} current {len(current):>3} | baseline {len(known):>3} | new {len(fresh):>3}{stale_note}")
        if report:
            for f in current:
                print(f"      {f.file}:{f.line}: {f.message}")

    if show_warnings and warnings:
        by_rule: dict[str, list[WarningItem]] = {}
        for w in warnings:
            by_rule.setdefault(w.rule, []).append(w)
        print(f"\nSoft warnings (non-blocking): {len(warnings)} total")
        for wrule, items in sorted(by_rule.items()):
            print(f"  [WARN] {wrule}: {len(items)} item(s)")
            if report:
                for item in items:
                    print(f"      {item.file}:{item.line}: {item.message}")

    for f in new_findings:
        print(f"{f.file}:{f.line}: [{f.rule}] {f.message}")
    for rule, fp in stale_entries:
        print(f"stale baseline [{rule}]: {fp} (violation fixed; run --update-baseline to ratchet down)")

    print(
        f"guide lint: {len(new_findings)} new error(s), "
        f"{len(stale_entries)} stale baseline entry(ies), {len(warnings)} soft warning(s)"
    )
    return 1 if (new_findings or stale_entries) else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("root", nargs="?", default=str(REPO_ROOT))
    parser.add_argument("--report", action="store_true", help="print every current finding and warning")
    parser.add_argument("--update-baseline", action="store_true", help="regenerate baseline JSON from current findings")
    parser.add_argument("--baseline", type=Path, default=BASELINE_PATH)
    parser.add_argument("--no-warnings", action="store_true", help="suppress soft warning summary output")
    args = parser.parse_args(argv)
    try:
        return run(
            Path(args.root),
            args.baseline,
            report=args.report,
            update=args.update_baseline,
            show_warnings=not args.no_warnings,
        )
    except ValueError as exc:
        print(f"guide lint error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
