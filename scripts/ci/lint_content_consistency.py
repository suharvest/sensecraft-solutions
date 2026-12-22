#!/usr/bin/env python3
"""Consistency lint across one solution's solution.yaml, description and guide.

The solution page, the deploy guide and the site that renders them are read by
the same buyer. These rules catch disagreements inside one solution package
that are visible in its structure:

  estimated-time-missing     F8  intro.stats.estimated_time is absent/invalid
  duration-claim             F8  a first-deploy time stated in description*.md
                                 or guide*.md differs from estimated_time
  step-duration-exceeds      F8  one guide step is said to take longer than
                                 the whole deployment (estimated_time)
  manual-asset-no-source     F1  the reader must copy a model/file onto the
                                 device by hand, and the same line gives no
                                 link or path to get it from
  restriction-not-in-summary F1  the guide limits use (internal validation
                                 only) and intro.summary / summary_i18n.zh do
                                 not say so
  industrial-preset-form     F4  a preset titled industrial / fanless uses a
                                 host family that has several enclosure forms
                                 including industrial without requiring form: industrial
  relative-link-target       F3  a relative link or image in description /
                                 guide markdown points at a missing or escaped file
  tool-name                  F9  a retired or internal tool name in outward copy
  zh-term                    F9  a non-canonical zh term for a page type
                                 (参考设计 -> 可部署方案, 预设 -> 套餐)

Ratchet: current violations live in ``content-consistency-baseline.json`` next
to this file. A finding not in the baseline fails; a rule whose baseline is
empty therefore fails on its first violation. Regenerate with
``--update-baseline`` only to drop fixed entries or record a reviewed decision.

Usage:
    python scripts/ci/lint_content_consistency.py [ROOT] [--report] [--update-baseline]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.parse
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Iterator

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
BASELINE_PATH = Path(__file__).resolve().parent / "content-consistency-baseline.json"

RULES = (
    "estimated-time-missing",
    "duration-claim",
    "step-duration-exceeds",
    "manual-asset-no-source",
    "restriction-not-in-summary",
    "industrial-preset-form",
    "relative-link-target",
    "tool-name",
    "zh-term",
)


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
        base = f"{self.file}|{self.context}|{self.key}" if self.context else f"{self.file}|{self.key}"
        return f"{base}#{self.occurrence}" if self.occurrence > 1 else base


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ValueError(f"failed to read {path}: {exc}") from exc


def outward_markdown(sol: Path) -> list[Path]:
    return sorted(sol.glob("description*.md")) + sorted(sol.glob("guide*.md"))


# ---------------------------------------------------------------------------
# Markdown section context helper
# ---------------------------------------------------------------------------

HEADING_ANCHOR = re.compile(r"\{#([A-Za-z0-9_.-]+)\b")
HEADING_ATTRS = re.compile(r"\s*\{[^}]*\}\s*$")
PRESET_HEADING = re.compile(r"^##\s*(?:Preset\b|套餐|预设|プリセット)", re.IGNORECASE)
STEP_HEADING = re.compile(r"^##\s*(?:Step|步骤|ステップ)\s*\d+", re.IGNORECASE)


def _heading_slug(line: str) -> str:
    anchor = HEADING_ANCHOR.search(line)
    if anchor:
        return anchor.group(1)
    title = HEADING_ATTRS.sub("", line.lstrip("#").strip())
    title = re.sub(r"[`*_~]+", "", title)
    title = re.sub(r"\s+", " ", title).strip()
    return title[:40]


def _iter_markdown_lines(md: Path) -> Iterator[tuple[int, str, str, bool]]:
    """Yield ``(line_number, line, section_context, in_step)`` skipping fenced code blocks."""
    in_fence = False
    preset = ""
    section = ""
    target = ""
    in_step = False
    for number, line in enumerate(read(md).splitlines(), 1):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if line.startswith("## "):
            slug = _heading_slug(line)
            target = ""
            if PRESET_HEADING.match(line):
                preset = slug
                section = slug
                in_step = False
            elif STEP_HEADING.match(line):
                section = f"{preset}/{slug}" if preset else slug
                in_step = True
            else:
                section = f"{preset}/{slug}" if preset else slug
                in_step = False
        elif line.startswith("### "):
            anchor = HEADING_ANCHOR.search(line)
            if anchor:
                target = anchor.group(1)
        ctx = f"{section}/{target}" if (section and target) else (target or section)
        yield number, line, ctx, in_step


# ---------------------------------------------------------------------------
# F8 durations
# ---------------------------------------------------------------------------

DUR = r"(\d+)(?:\s*[–\-~]\s*(\d+))?"
TOTAL_PATTERNS = (
    re.compile(r"(?:首次部署|初次部署|部署耗时|完整部署)[^。\n；]{0,12}?" + DUR + r"\s*\**\s*分钟"),
    re.compile(r"(?i)(?:first|full|whole|complete) deploy(?:ment)? (?:takes|needs|is)[^.\n;]{0,20}?" + DUR
               + r"\s*\**\s*min(?:ute)?s?\b"),
    re.compile(r"(?i)" + DUR + r"\s*\**\s*minutes?\**\s*for (?:a|the) (?:first|full|whole|complete) deploy"),
)
STEP_DURATION = re.compile(r"(?i)(?:allow|takes?|预留|需要?|约|大约)\s*(?:about|around|约)?\s*\**" + DUR
                           + r"\s*\**\s*(?:minutes?|mins?\b|分钟)")
ESTIMATED_TIME_RE = re.compile(r"\s*(\d+)\s*(min(?:ute)?s?|h(?:ours?|rs?)?)\s*", re.IGNORECASE)


def parse_estimated_minutes(data: dict[str, Any]) -> tuple[int | None, str | None]:
    stats = _as_dict(_as_dict(data.get("intro")).get("stats"))
    raw = stats.get("estimated_time")
    if raw is None or str(raw).strip() == "":
        return None, None
    raw_str = str(raw)
    match = ESTIMATED_TIME_RE.fullmatch(raw_str)
    if not match:
        return None, raw_str
    value = int(match.group(1))
    if value <= 0:
        return None, raw_str
    unit = match.group(2).lower()
    return (value * 60 if unit.startswith("h") else value), None


def estimated_minutes(data: dict[str, Any]) -> int | None:
    minutes, _ = parse_estimated_minutes(data)
    return minutes


def duration_findings(sol: Path, data: dict[str, Any], root: Path) -> list[Finding]:
    findings: list[Finding] = []
    name = sol.name
    total, invalid_raw = parse_estimated_minutes(data)
    yaml_rel = rel(sol / "solution.yaml", root)
    if total is None:
        detail = (
            f"intro.stats.estimated_time has invalid value '{invalid_raw}' (expected e.g. 30min)"
            if invalid_raw is not None
            else "intro.stats.estimated_time is missing; the RD page and the guide link show no deploy time"
        )
        findings.append(Finding("estimated-time-missing", name, yaml_rel, 1, "estimated_time", f"{name}: {detail}"))
        return findings
    for md in outward_markdown(sol):
        md_rel = rel(md, root)
        for number, line, ctx, in_step in _iter_markdown_lines(md):
            if line.count("|") >= 2:
                continue  # per-preset table cells state per-preset times
            total_spans: list[tuple[int, int]] = []
            for rx in TOTAL_PATTERNS:
                for match in rx.finditer(line):
                    total_spans.append(match.span())
                    low, high = int(match.group(1)), int(match.group(2) or match.group(1))
                    if not low <= total <= high:
                        findings.append(Finding(
                            "duration-claim", name, md_rel, number, f"total:{match.group(0)}",
                            f"{name}: '{match.group(0)}' but estimated_time is {total}min",
                            context=ctx))
            if in_step:
                for match in STEP_DURATION.finditer(line):
                    start, end = match.span()
                    if any(not (end <= ts or start >= te) for ts, te in total_spans):
                        continue  # span already belongs to a total-deployment duration claim
                    value = max(int(match.group(1)), int(match.group(2) or match.group(1)))
                    if value > total:
                        findings.append(Finding(
                            "step-duration-exceeds", name, md_rel, number, f"step:{match.group(0)}",
                            f"{name}: a step says '{match.group(0)}', longer than estimated_time {total}min",
                            context=ctx))
    return findings


# ---------------------------------------------------------------------------
# F1 restrictions
# ---------------------------------------------------------------------------

MANUAL_ASSET_DIRECT = re.compile(
    r"未上\s*CDN|not (?:yet )?on the CDN|(?:手工|手动)(?:(?:把|将)[^。\n]{0,40}?)?(?:放|拷|复制)",
    re.IGNORECASE,
)
MANUAL_BY_HAND = re.compile(
    r"(?:copied|copy|place[ds]?|put)\b(?:[^.\n]|\.(?!\s|$)){0,120}\bby hand",
    re.IGNORECASE,
)
DIGITAL_ASSET_HINT = re.compile(
    r"\.(?:onnx|pt|pth|rknn|hef|engine|cvimodel|bin|safetensors|gguf|weights|ckpt|tflite|tar(?:\.gz)?|zip|deb)\b"
    r"|\b(?:onnx|hef|rknn|model|models|weight|weights|checkpoint|firmware|prototype bank|meta file)\b"
    r"|`[^`\n]*(?:/|\.[A-Za-z0-9]+)[^`\n]*`|模型|权重|原型库|固件",
    re.IGNORECASE,
)
LOCAL_SOURCE_PATH = (
    r"\bfrom\s+(?:the\s+)?(?:`[^`\n]*(?:[/\\]|\.[A-Za-z0-9]+)[^`\n]*`"
    r"|(?:[A-Za-z]:[/\\]|[/~]|(?:[\w.~-]+[/\\]))(?:[\w.~-]+[/\\])*[\w.*-]*"
    r"|[\w.-]+\.(?:onnx|hef|bin|pt|pth|rknn|engine|cvimodel|safetensors|gguf|tar(?:\.gz)?|zip|deb|json|yaml|yml|md)\b)"
    r"|从\s*(?:`[^`\n]*(?:[/\\]|\.[A-Za-z0-9]+)[^`\n]*`"
    r"|(?:[A-Za-z]:[/\\]|[/~]|(?:[\w.~-]+[/\\]))(?:[\w.~-]+[/\\])*[\w.*-]*)"
)
DIRECT_SOURCE = re.compile(
    r"https?://|下载地址|download (?:it )?from|获取地址|从\s*\S+\s*(?:下载|获取)|" + LOCAL_SOURCE_PATH,
    re.IGNORECASE,
)
MD_SOURCE_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
UNRELATED_LINK_HINT = re.compile(r"troubleshoot|faq|常见问题|故障排查|排错", re.IGNORECASE)
SENTENCE_SPLIT = re.compile(r"(?<=[。！？])|(?<!\b\d)(?<=[.!?])\s+")
INTERNAL_ONLY = re.compile(r"仅限内部|internal (?:validation|use|evaluation) only", re.IGNORECASE)
SUMMARY_DISCLOSURE_CORE = re.compile(
    r"\bevaluation\s+(?:demo|only|purposes?|use|prototype|reference)\b"
    r"|\bfor\s+(?:evaluation|internal|validation|research|lab|demo|demonstration)\s+(?:only|purposes?)\b"
    r"|\b(?:internal|validation|reference|research|lab|demo|demonstration|non-production)\s+"
    r"(?:use|validation|evaluation|testing)?\s*only\b"
    r"|\bnot\s+(?:intended\s+)?for\s+(?:production|commercial)\b|\bnon-production\b"
    r"|\bproof[- ]of[- ]concept\b|\bprototype\s+(?:only|demo)\b"
    r"|仅限内部|仅供(?:内部|评估|验证|演示|参考)"
    r"|(?:算法|模型|技术)?评估演示|演示(?:用途|版本|专用)|原型(?:演示|验证)"
    r"|非(?:商用|生产|量产)|仅供参考|实验(?:室)?(?:用途|专用|阶段)",
    re.IGNORECASE,
)
SUMMARY_RETRAIN_PREREQ = re.compile(
    r"\bretrain(?:ing)?\b[^.\n;]{0,60}\b(?:production|commercial|deployment)\b"
    r"|\b(?:before|for)\s+(?:production|commercial)\b[^.\n;]{0,40}\bretrain\b"
    r"|(?:商用|生产|上线)前[^。\n；]{0,20}(?:重训|重新训练|确认许可)"
    r"|需要?(?:自有|自己)[^。\n；]{0,12}(?:重训|重新训练)",
    re.IGNORECASE,
)
SUMMARY_NEGATED_RETRAIN = re.compile(
    r"\b(?:no|without|not\s+requiring)\s+retrain(?:ing)?\b|无需重训|不用重训|不需要重训|免重训",
    re.IGNORECASE,
)
SUMMARY_CONTRADICTS_RESTRICTION = re.compile(
    r"\bready\s+for\b[^.\n;]{0,40}\b(?:commercial|production)\b|\bproduction[- ]ready\b"
    r"|\bcommercial\s+deployment\b|商业部署|可直接商用",
    re.IGNORECASE,
)


def _match_manual_asset(sentence: str) -> re.Match[str] | None:
    direct = MANUAL_ASSET_DIRECT.search(sentence)
    if direct:
        return direct
    by_hand = MANUAL_BY_HAND.search(sentence)
    if by_hand and DIGITAL_ASSET_HINT.search(sentence):
        return by_hand
    return None


def _sentence_has_asset_source(sentence: str) -> bool:
    # Classify Markdown links first and remove their spans so unrelated external
    # links (e.g. [troubleshooting](https://.../faq)) cannot match bare https://.
    has_valid_md_link = False
    for label, target in MD_SOURCE_LINK.findall(sentence):
        if UNRELATED_LINK_HINT.search(label) or UNRELATED_LINK_HINT.search(target):
            continue
        has_valid_md_link = True
    if has_valid_md_link:
        return True
    stripped = MD_SOURCE_LINK.sub(" ", sentence)
    return bool(DIRECT_SOURCE.search(stripped))


def _summary_discloses_restriction(text: str) -> bool:
    if SUMMARY_CONTRADICTS_RESTRICTION.search(text):
        return False
    if SUMMARY_DISCLOSURE_CORE.search(text):
        return True
    if SUMMARY_RETRAIN_PREREQ.search(text) and not SUMMARY_NEGATED_RETRAIN.search(text):
        return True
    return False


def restriction_findings(sol: Path, data: dict[str, Any], root: Path) -> list[Finding]:
    findings: list[Finding] = []
    name = sol.name
    internal_hit: tuple[Path, int, str] | None = None
    has_zh_docs = any(md.stem.endswith("_zh") for md in outward_markdown(sol))
    for md in outward_markdown(sol):
        md_rel = rel(md, root)
        for number, line, ctx, _ in _iter_markdown_lines(md):
            if md.name.startswith("guide") and internal_hit is None:
                internal_match = INTERNAL_ONLY.search(line)
                if internal_match:
                    internal_hit = (md, number, internal_match.group(0))
            if line.count("|") >= 2:
                continue  # troubleshooting tables: "install X by hand" is an action, not an asset
            for sentence in SENTENCE_SPLIT.split(line):
                match = _match_manual_asset(sentence)
                if match and not _sentence_has_asset_source(sentence):
                    findings.append(Finding(
                        "manual-asset-no-source", name, md_rel, number, f"{match.group(0)}:{line.strip()}",
                        f"{name}: '{match.group(0)}' with no link or source for the file: {line.strip()[:120]}",
                        context=ctx))
                    break
    if internal_hit:
        intro = _as_dict(data.get("intro"))
        summary_i18n = _as_dict(intro.get("summary_i18n"))
        fields_to_check: list[tuple[str, str]] = [("summary", str(intro.get("summary") or "").strip())]
        if "zh" in summary_i18n or has_zh_docs:
            fields_to_check.append(("summary_i18n.zh", str(summary_i18n.get("zh") or "").strip()))
        md, number, marker = internal_hit
        for field, text in fields_to_check:
            if not text or not _summary_discloses_restriction(text):
                reason = "is empty/missing" if not text else "does not disclose it"
                findings.append(Finding(
                    "restriction-not-in-summary", name, rel(sol / "solution.yaml", root), 1, field,
                    f"{name}: {rel(md, root)}:{number} says '{marker}' but intro.{field} {reason}"))
    return findings


# ---------------------------------------------------------------------------
# F4 preset hardware
# ---------------------------------------------------------------------------

INDUSTRIAL_CLAIM = re.compile(r"industrial|fanless|工业|无风扇", re.IGNORECASE)


def load_form_families(root: Path) -> set[str]:
    """Families whose purchase profile offers industrial among multiple enclosure forms."""
    manifest_path = root / "spec" / "product-family-manifest.json"
    if not manifest_path.is_file():
        raise ValueError(f"missing product-family manifest: {manifest_path}")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid product-family manifest {manifest_path}: {exc}") from exc
    if not isinstance(manifest, dict):
        raise ValueError(f"invalid product-family manifest {manifest_path}: root must be an object")
    families_raw = manifest.get("families")
    families: dict[str, dict[str, Any]] = {}
    if isinstance(families_raw, list):
        for idx, entry in enumerate(families_raw):
            if not isinstance(entry, dict):
                raise ValueError(f"invalid product-family manifest {manifest_path}: families[{idx}] must be an object")
            fid = entry.get("id")
            if not isinstance(fid, str) or not fid:
                raise ValueError(
                    f"invalid product-family manifest {manifest_path}: families[{idx}].id must be a non-empty string"
                )
            families[fid] = entry
    elif isinstance(families_raw, dict):
        for fid, entry in families_raw.items():
            if not isinstance(fid, str) or not isinstance(entry, dict):
                raise ValueError(
                    f"invalid product-family manifest {manifest_path}: family '{fid}' must be an object"
                )
            families[fid] = entry
    else:
        raise ValueError(f"invalid product-family manifest {manifest_path}: 'families' must be an object or list")
    out: set[str] = set()
    for family_id, family in families.items():
        axes = family.get("axes")
        if axes is None:
            continue
        if not isinstance(axes, dict):
            raise ValueError(
                f"invalid product-family manifest {manifest_path}: family '{family_id}'.axes must be an object"
            )
        form_axis = axes.get("form")
        if form_axis is None:
            continue
        if not isinstance(form_axis, dict):
            raise ValueError(
                f"invalid product-family manifest {manifest_path}: family '{family_id}'.axes.form must be an object"
            )
        if "values" not in form_axis:
            continue
        values = form_axis["values"]
        if not isinstance(values, list) or not all(isinstance(v, str) and v for v in values):
            raise ValueError(
                f"invalid product-family manifest {manifest_path}: family '{family_id}'.axes.form.values must be a list of strings"
            )
        if len(values) > 1 and "industrial" in values:
            out.add(family_id)
    return out


def preset_findings(sol: Path, data: dict[str, Any], root: Path, form_families: set[str]) -> list[Finding]:
    findings: list[Finding] = []
    intro = _as_dict(data.get("intro"))
    catalog = _as_dict(intro.get("device_catalog"))
    for preset in _as_list(intro.get("presets")):
        if not isinstance(preset, dict):
            continue
        title = " ".join(
            [str(preset.get("name") or "")] + [str(v) for v in _as_dict(preset.get("name_i18n")).values()]
        )
        claim = INDUSTRIAL_CLAIM.search(title)
        if not claim:
            continue
        refs: list[str] = []
        for group in _as_list(preset.get("device_groups")):
            group_dict = _as_dict(group)
            refs += [
                str(o.get("device_ref"))
                for o in _as_list(group_dict.get("options"))
                if isinstance(o, dict) and o.get("device_ref")
            ]
            if group_dict.get("device_ref"):
                refs.append(str(group_dict["device_ref"]))
        for ref in refs:
            if ref not in form_families:
                continue
            require = _as_dict(_as_dict(_as_dict(catalog.get(ref)).get("purchase")).get("require"))
            forms = require.get("form")
            forms_list = forms if isinstance(forms, list) else [forms] if forms else []
            if forms_list != ["industrial"]:
                findings.append(Finding(
                    "industrial-preset-form", sol.name, rel(sol / "solution.yaml", root),
                    find_line(sol / "solution.yaml", f"id: {preset.get('id')}"), f"{preset.get('id')}:{ref}",
                    f"{sol.name}: preset '{preset.get('id')}' says '{claim.group(0)}' but device {ref} "
                    f"does not require form: industrial (requires {forms_list or 'any form'})"))
    return findings


# ---------------------------------------------------------------------------
# F3 relative links, F9 names
# ---------------------------------------------------------------------------

EXTERNAL_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
TOOL_NAMES = re.compile(r"(?<![A-Za-z0-9_])solutionctl(?![A-Za-z0-9_])|sensecraft-engine|SenseCraft 技能工具|技能工具")
ZH_TERMS = re.compile(
    r"参考设计|(?<![A-Za-z])Preset(?![A-Za-z])|套餐预设"
    r"|(?:[一二两三四五六七八九十\d]+个|每个|各个?|这个|该|其[他它])预设|(?<=\| )预设(?= \|)"
)


def _iter_markdown_links(line: str) -> Iterator[tuple[bool, str]]:
    """Yield ``(is_image, destination)`` for markdown links/images on ``line``,
    including nested linked images such as ``[![alt](img.png)](target.md)``."""
    length = len(line)
    pos = 0
    while pos < length:
        if line[pos] == "\\" and pos + 1 < length:
            pos += 2
            continue
        is_image = False
        bracket = pos
        if line[pos] == "!" and pos + 1 < length and line[pos + 1] == "[":
            is_image = True
            bracket = pos + 1
        elif line[pos] != "[":
            pos += 1
            continue
        # Find matching closing ']' with balanced nested brackets
        depth = 1
        idx = bracket + 1
        while idx < length and depth > 0:
            ch = line[idx]
            if ch == "\\" and idx + 1 < length:
                idx += 2
                continue
            if ch == "[":
                depth += 1
            elif ch == "]":
                depth -= 1
            idx += 1
        if depth == 0 and idx < length and line[idx] == "(":
            dest_idx = idx + 1
            while dest_idx < length and line[dest_idx].isspace():
                dest_idx += 1
            dest = ""
            if dest_idx < length and line[dest_idx] == "<":
                end = line.find(">", dest_idx + 1)
                if end != -1:
                    dest = line[dest_idx + 1:end].strip()
            else:
                pdepth = 0
                start = dest_idx
                while dest_idx < length:
                    ch = line[dest_idx]
                    if ch == "\\" and dest_idx + 1 < length:
                        dest_idx += 2
                        continue
                    if ch == "(":
                        pdepth += 1
                    elif ch == ")":
                        if pdepth == 0:
                            break
                        pdepth -= 1
                    elif ch.isspace() and pdepth == 0:
                        break
                    dest_idx += 1
                dest = line[start:dest_idx]
            if dest:
                yield is_image, dest
        # Advance past the opening marker so inner images/links inside [...] are also visited
        pos = bracket + 1


def _check_relative_target(sol: Path, sol_resolved: Path, is_image: bool, dest: str) -> tuple[bool, str | None]:
    if dest.startswith(("#", "/")) or EXTERNAL_SCHEME.match(dest):
        return True, None
    clean_dest = dest.split("#", 1)[0].split("?", 1)[0]
    if not clean_dest:
        return True, None
    decoded = urllib.parse.unquote(clean_dest)
    trailing_slash = decoded.endswith("/")
    target_path = (sol / decoded).resolve()
    if not target_path.is_relative_to(sol_resolved):
        return False, f"escapes solution directory ('{clean_dest}')"
    if not target_path.exists():
        return False, f"link target '{clean_dest}' does not exist"
    if is_image and not target_path.is_file():
        return False, f"image target '{clean_dest}' is not a file"
    if trailing_slash and not target_path.is_dir():
        return False, f"link target '{clean_dest}' ends with '/' but is not a directory"
    if not is_image and target_path.is_dir() and not trailing_slash:
        return False, f"link target '{clean_dest}' is a directory"
    return True, None


def link_and_name_findings(sol: Path, root: Path) -> list[Finding]:
    findings: list[Finding] = []
    sol_resolved = sol.resolve()
    for md in outward_markdown(sol):
        md_rel = rel(md, root)
        zh = md.stem.endswith("_zh")
        for number, line, ctx, _ in _iter_markdown_lines(md):
            for is_image, dest in _iter_markdown_links(line):
                ok, reason = _check_relative_target(sol, sol_resolved, is_image, dest)
                if not ok and reason is not None:
                    clean_dest = dest.split("#", 1)[0].split("?", 1)[0]
                    findings.append(Finding(
                        "relative-link-target", sol.name, md_rel, number, f"link:{clean_dest}",
                        f"{sol.name}: {reason}", context=ctx))
            for match in TOOL_NAMES.finditer(line):
                findings.append(Finding(
                    "tool-name", sol.name, md_rel, number,
                    f"{match.group(0)}:{line.strip()[:50]}",
                    f"{sol.name}: tool name '{match.group(0)}' in outward copy",
                    context=ctx))
            if zh:
                for match in ZH_TERMS.finditer(line):
                    snippet = line[max(0, match.start() - 8): match.end() + 8].strip()
                    findings.append(Finding(
                        "zh-term", sol.name, md_rel, number, f"{match.group(0)}:{snippet}",
                        f"{sol.name}: '{match.group(0)}' in zh copy: …{snippet}…",
                        context=ctx))
    return findings


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------


def rel(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def find_line(path: Path, needle: str) -> int:
    for number, line in enumerate(read(path).splitlines(), 1):
        if needle in line:
            return number
    return 1


def load_solution(sol: Path) -> dict[str, Any]:
    yaml_path = sol / "solution.yaml"
    try:
        data = yaml.safe_load(read(yaml_path))
    except yaml.YAMLError as exc:
        raise ValueError(f"invalid YAML in {yaml_path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"invalid solution.yaml {yaml_path}: root must be a mapping")
    return data


def _assign_occurrences(findings: list[Finding]) -> list[Finding]:
    """Assign 1-based occurrence numbers for identical (rule, file, context, key)
    tuples in deterministic order so duplicate findings are never collapsed."""
    ordered = sorted(findings, key=lambda f: (f.rule, f.file, f.context, f.key, f.line))
    counts: dict[tuple[str, str, str, str], int] = {}
    out: list[Finding] = []
    for finding in ordered:
        sig = (finding.rule, finding.file, finding.context, finding.key)
        occ = counts.get(sig, 0) + 1
        counts[sig] = occ
        out.append(replace(finding, occurrence=occ))
    return sorted(out, key=lambda f: (f.rule, f.file, f.line, f.context, f.key, f.occurrence))


def collect(root: Path) -> list[Finding]:
    form_families = load_form_families(root)
    solutions_dir = root / "solutions"
    if not solutions_dir.is_dir():
        raise ValueError(f"solutions directory not found: {solutions_dir}")
    findings: list[Finding] = []
    for sol in sorted(p for p in solutions_dir.iterdir() if (p / "solution.yaml").is_file()):
        data = load_solution(sol)
        findings += duration_findings(sol, data, root)
        findings += restriction_findings(sol, data, root)
        findings += preset_findings(sol, data, root, form_families)
        findings += link_and_name_findings(sol, root)
    return _assign_occurrences(findings)


def load_baseline(path: Path) -> dict[str, list[str]]:
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid baseline JSON {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ValueError(f"invalid baseline JSON {path}: root must be an object")
    if "rules" not in raw or not isinstance(raw["rules"], dict):
        raise ValueError(f"invalid baseline JSON {path}: 'rules' must be an object")
    rules_obj = raw["rules"]
    out: dict[str, list[str]] = {}
    for rule, entries in rules_obj.items():
        if rule not in RULES:
            raise ValueError(f"invalid baseline JSON {path}: unknown rule '{rule}'")
        if not isinstance(entries, list) or not all(isinstance(e, str) for e in entries):
            raise ValueError(f"invalid baseline JSON {path}: rule '{rule}' must map to a list of strings")
        out[rule] = list(entries)
    return out


def write_baseline(path: Path, findings: list[Finding]) -> None:
    rules: dict[str, list[str]] = {rule: [] for rule in RULES}
    for finding in findings:
        rules[finding.rule].append(finding.fingerprint)
    payload = {
        "_comment": "Known violations of scripts/ci/lint_content_consistency.py. New findings fail; "
                    "regenerate with --update-baseline only to drop fixed entries or record a reviewed decision.",
        "rules": {rule: sorted(set(entries)) for rule, entries in rules.items()},
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run(root: Path, baseline_path: Path, report: bool = False, update: bool = False) -> int:
    findings = collect(root)
    if update:
        write_baseline(baseline_path, findings)
        print(f"baseline written: {baseline_path}")
    baseline = load_baseline(baseline_path)
    new: list[Finding] = []
    for rule in RULES:
        current = [f for f in findings if f.rule == rule]
        known = set(baseline.get(rule, []))
        fresh = [f for f in current if f.fingerprint not in known]
        stale = known - {f.fingerprint for f in current}
        new += fresh
        print(f"  {rule:<27} current {len(current):>3} | baseline {len(known):>3} | new {len(fresh):>3}"
              + (f" | fixed (drop from baseline) {len(stale)}" if stale else ""))
        if report:
            for f in current:
                print(f"      {f.file}:{f.line}: {f.message}")
    for f in new:
        print(f"{f.file}:{f.line}: {f.rule}: {f.message}")
    print(f"content-consistency lint: {len(new)} new error(s)")
    return 1 if new else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("root", nargs="?", default=str(REPO_ROOT))
    parser.add_argument("--report", action="store_true", help="print every current finding")
    parser.add_argument("--update-baseline", action="store_true")
    parser.add_argument("--baseline", type=Path, default=BASELINE_PATH)
    args = parser.parse_args(argv)
    try:
        return run(Path(args.root), args.baseline, args.report, args.update_baseline)
    except ValueError as exc:
        print(f"content-consistency lint error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
