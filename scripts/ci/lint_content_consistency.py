#!/usr/bin/env python3
"""Consistency lint across one solution's solution.yaml, description and guide.

The solution page, the deploy guide and the site that renders them are read by
the same buyer. These rules catch disagreements inside one solution package
that are visible in its structure:

  estimated-time-missing     F8  intro.stats.estimated_time is absent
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
                                 without requiring form: industrial
  relative-link-target       F3  a relative link or image in description /
                                 guide markdown points at a missing file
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
from dataclasses import dataclass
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

    @property
    def fingerprint(self) -> str:
        return f"{self.file}|{self.key}"


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def outward_markdown(sol: Path) -> list[Path]:
    return sorted(sol.glob("description*.md")) + sorted(sol.glob("guide*.md"))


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
STEP_HEADING = re.compile(r"^##\s*(?:Step|步骤|ステップ)\s*\d+")
STEP_DURATION = re.compile(r"(?i)(?:allow|takes?|预留|需要?|约|大约)\s*(?:about|around|约)?\s*\**" + DUR
                           + r"\s*\**\s*(?:minutes?|mins?\b|分钟)")


def estimated_minutes(data: dict) -> int | None:
    stats = ((data or {}).get("intro") or {}).get("stats") or {}
    match = re.match(r"\s*(\d+)\s*min", str(stats.get("estimated_time") or ""))
    return int(match.group(1)) if match else None


def duration_findings(sol: Path, data: dict, root: Path) -> list[Finding]:
    findings: list[Finding] = []
    name = sol.name
    total = estimated_minutes(data)
    yaml_rel = rel(sol / "solution.yaml", root)
    if total is None:
        findings.append(Finding("estimated-time-missing", name, yaml_rel, 1, "estimated_time",
                                f"{name}: intro.stats.estimated_time is missing; the RD page and the guide "
                                "link show no deploy time"))
        return findings
    for md in outward_markdown(sol):
        in_step = False
        for number, line in enumerate(read(md).splitlines(), 1):
            if line.startswith("## "):
                in_step = bool(STEP_HEADING.match(line))
            if line.count("|") >= 2:
                continue  # per-preset table cells state per-preset times
            for rx in TOTAL_PATTERNS:
                for match in rx.finditer(line):
                    low, high = int(match.group(1)), int(match.group(2) or match.group(1))
                    if not low <= total <= high:
                        findings.append(Finding(
                            "duration-claim", name, rel(md, root), number, f"total:{match.group(0)}",
                            f"{name}: '{match.group(0)}' but estimated_time is {total}min"))
            if in_step:
                for match in STEP_DURATION.finditer(line):
                    value = int(match.group(2) or match.group(1))
                    if value > total:
                        findings.append(Finding(
                            "step-duration-exceeds", name, rel(md, root), number, f"step:{match.group(0)}",
                            f"{name}: a step says '{match.group(0)}', longer than estimated_time {total}min"))
    return findings


# ---------------------------------------------------------------------------
# F1 restrictions
# ---------------------------------------------------------------------------

MANUAL_ASSET = re.compile(
    r"未上\s*CDN|not (?:yet )?on the CDN|手工(?:放|拷|复制)|手动(?:放|拷|复制)"
    r"|(?:copied|copy|place[ds]?|put)\b[^.\n]{0,80}\bby hand",
    re.IGNORECASE,
)
SOURCE = re.compile(r"https?://|\]\(|下载地址|download (?:it )?from|获取地址|从\s*\S+\s*(?:下载|获取)", re.IGNORECASE)
INTERNAL_ONLY = re.compile(r"仅限内部|internal (?:validation|use|evaluation) only", re.IGNORECASE)
SUMMARY_DISCLOSURE = re.compile(r"evaluation|demo|internal|not for production|retrain|评估|演示|内部|重训",
                                re.IGNORECASE)


def restriction_findings(sol: Path, data: dict, root: Path) -> list[Finding]:
    findings: list[Finding] = []
    name = sol.name
    internal_hit = None
    for md in outward_markdown(sol):
        for number, line in enumerate(read(md).splitlines(), 1):
            if line.count("|") >= 2:
                continue  # troubleshooting tables: "install X by hand" is an action, not an asset
            match = MANUAL_ASSET.search(line)
            if match and not SOURCE.search(line):
                findings.append(Finding(
                    "manual-asset-no-source", name, rel(md, root), number, f"{match.group(0)}:{line.strip()}",
                    f"{name}: '{match.group(0)}' with no link or source for the file: {line.strip()[:120]}"))
            if md.name.startswith("guide") and internal_hit is None and INTERNAL_ONLY.search(line):
                internal_hit = (md, number, INTERNAL_ONLY.search(line).group(0))
    if internal_hit:
        intro = (data or {}).get("intro") or {}
        texts = {"summary": str(intro.get("summary") or ""),
                 "summary_i18n.zh": str((intro.get("summary_i18n") or {}).get("zh") or "")}
        for field, text in texts.items():
            if text and not SUMMARY_DISCLOSURE.search(text):
                md, number, marker = internal_hit
                findings.append(Finding(
                    "restriction-not-in-summary", name, rel(sol / "solution.yaml", root), 1, field,
                    f"{name}: {rel(md, root)}:{number} says '{marker}' but intro.{field} does not disclose it"))
    return findings


# ---------------------------------------------------------------------------
# F4 preset hardware
# ---------------------------------------------------------------------------

INDUSTRIAL_CLAIM = re.compile(r"industrial|fanless|工业|无风扇", re.IGNORECASE)


def load_form_families(root: Path) -> set[str]:
    """Families whose purchase profile offers more than one enclosure form."""
    try:
        manifest = json.loads((root / "spec" / "product-family-manifest.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()
    families = manifest.get("families") or {}
    if isinstance(families, list):
        families = {f.get("id"): f for f in families if isinstance(f, dict)}
    out = set()
    for family_id, family in families.items():
        values = (((family or {}).get("axes") or {}).get("form") or {}).get("values") or []
        if len(values) > 1:
            out.add(family_id)
    return out


def preset_findings(sol: Path, data: dict, root: Path, form_families: set[str]) -> list[Finding]:
    findings: list[Finding] = []
    intro = (data or {}).get("intro") or {}
    catalog = intro.get("device_catalog") or {}
    for preset in intro.get("presets") or []:
        if not isinstance(preset, dict):
            continue
        title = " ".join([str(preset.get("name") or "")] + [str(v) for v in (preset.get("name_i18n") or {}).values()])
        claim = INDUSTRIAL_CLAIM.search(title)
        if not claim:
            continue
        refs = []
        for group in preset.get("device_groups") or []:
            refs += [o.get("device_ref") for o in (group or {}).get("options") or [] if isinstance(o, dict)]
            if (group or {}).get("device_ref"):
                refs.append(group["device_ref"])
        for ref in refs:
            if ref not in form_families:
                continue
            require = (((catalog.get(ref) or {}).get("purchase") or {}).get("require") or {})
            forms = require.get("form")
            forms = forms if isinstance(forms, list) else [forms] if forms else []
            if forms != ["industrial"]:
                findings.append(Finding(
                    "industrial-preset-form", sol.name, rel(sol / "solution.yaml", root),
                    find_line(sol / "solution.yaml", f"id: {preset.get('id')}"), f"{preset.get('id')}:{ref}",
                    f"{sol.name}: preset '{preset.get('id')}' says '{claim.group(0)}' but device {ref} "
                    f"does not require form: industrial (requires {forms or 'any form'})"))
    return findings


# ---------------------------------------------------------------------------
# F3 relative links, F9 names
# ---------------------------------------------------------------------------

MD_LINK = re.compile(r"!?\[[^\]]*\]\(\s*(?!https?:|mailto:|#|/)([^)\s#?]+)")
TOOL_NAMES = re.compile(r"\bsolutionctl\b|sensecraft-engine|SenseCraft 技能工具|技能工具")
ZH_TERMS = re.compile(
    r"参考设计|(?<![A-Za-z])Preset(?![A-Za-z])|套餐预设"
    r"|(?:[一二两三四五六七八九十\d]+个|每个|各个?|这个|该|其[他它])预设|(?<=\| )预设(?= \|)"
)


def link_and_name_findings(sol: Path, root: Path) -> list[Finding]:
    findings: list[Finding] = []
    in_fence = False
    for md in outward_markdown(sol):
        zh = md.stem.endswith("_zh")
        for number, line in enumerate(read(md).splitlines(), 1):
            if line.lstrip().startswith("```"):
                in_fence = not in_fence
            if in_fence:
                continue
            for target in MD_LINK.findall(line):
                if not (sol / target).exists():
                    findings.append(Finding("relative-link-target", sol.name, rel(md, root), number, f"link:{target}",
                                            f"{sol.name}: link target '{target}' does not exist"))
            for match in TOOL_NAMES.finditer(line):
                findings.append(Finding("tool-name", sol.name, rel(md, root), number,
                                        f"{match.group(0)}:{line.strip()[:50]}",
                                        f"{sol.name}: tool name '{match.group(0)}' in outward copy"))
            if zh:
                for match in ZH_TERMS.finditer(line):
                    snippet = line[max(0, match.start() - 8): match.end() + 8].strip()
                    findings.append(Finding("zh-term", sol.name, rel(md, root), number, f"{match.group(0)}:{snippet}",
                                            f"{sol.name}: '{match.group(0)}' in zh copy: …{snippet}…"))
        in_fence = False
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


def load_solution(sol: Path) -> dict:
    try:
        data = yaml.safe_load(read(sol / "solution.yaml"))
    except yaml.YAMLError:
        return {}
    return data if isinstance(data, dict) else {}


def collect(root: Path) -> list[Finding]:
    form_families = load_form_families(root)
    findings: list[Finding] = []
    for sol in sorted(p for p in (root / "solutions").iterdir() if (p / "solution.yaml").is_file()):
        data = load_solution(sol)
        findings += duration_findings(sol, data, root)
        findings += restriction_findings(sol, data, root)
        findings += preset_findings(sol, data, root, form_families)
        findings += link_and_name_findings(sol, root)
    unique = {(f.rule, f.fingerprint): f for f in findings}
    return sorted(unique.values(), key=lambda f: (f.rule, f.file, f.line, f.key))


def load_baseline(path: Path) -> dict[str, list[str]]:
    if not path.exists():
        return {}
    return dict((json.loads(path.read_text(encoding="utf-8")).get("rules") or {}))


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
    return run(Path(args.root), args.baseline, args.report, args.update_baseline)


if __name__ == "__main__":
    raise SystemExit(main())
