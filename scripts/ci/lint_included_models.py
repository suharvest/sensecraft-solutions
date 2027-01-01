#!/usr/bin/env python3
"""Check that every model a solution installs says whether it may be used commercially.

`intro.included_models` in solution.yaml lists the models. This check fails when:
  - the field is missing (a solution without models writes `included_models: []`);
  - a model file named in devices/**/*.yaml is not covered by an entry's `files`;
  - an entry is incomplete: unknown `commercial_use`, no note in English or Chinese,
    `allowed` without a `source` URL, or a preset id that does not exist.

Models packed inside container images, app packages and firmware cannot be seen
from here. Authors list those by hand.
"""

from __future__ import annotations

import fnmatch
import re
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]

COMMERCIAL_USE = ("allowed", "validation_only", "unconfirmed")
MODEL_EXTENSIONS = (
    "onnx|rknn|rkllm|hef|cvimodel|engine|trt|tflite|pt|pth|gguf|safetensors|npz|weights"
)
# A complete file name: not a shell variable or glob (`$NAME.onnx`, `*.hef`), and
# not a longer name that only contains the extension (`docker-compose.rknn.yml`).
MODEL_FILE = re.compile(
    rf"(?<![\w.$*}}{{+-])([A-Za-z0-9_][\w.+-]*\.(?:{MODEL_EXTENSIONS}))(?!\.?[\w-])"
)


def model_files(solution_dir: Path) -> dict[str, str]:
    """Model file names in the device configs, each with the first file naming it."""
    found: dict[str, str] = {}
    for path in sorted((solution_dir / "devices").rglob("*.yaml")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.lstrip().startswith("#"):
                continue
            for name in MODEL_FILE.findall(line):
                found.setdefault(name, path.relative_to(solution_dir).as_posix())
    return found


def check_entry(entry: object, preset_ids: set[str]) -> list[str]:
    if not isinstance(entry, dict) or not entry.get("name"):
        return ["every entry needs a name"]
    name = entry["name"]
    errors = []
    use = entry.get("commercial_use")
    if use not in COMMERCIAL_USE:
        errors.append(f"{name}: commercial_use must be one of {', '.join(COMMERCIAL_USE)}")
    if not entry.get("note") or not (entry.get("note_i18n") or {}).get("zh"):
        errors.append(f"{name}: note and note_i18n.zh are required")
    source = entry.get("source")
    if source is not None and not str(source).startswith(("https://", "http://")):
        errors.append(f"{name}: source must be a URL")
    if use == "allowed" and not source:
        errors.append(f"{name}: commercial_use 'allowed' needs a source URL for the licence")
    for preset in entry.get("presets") or []:
        if preset not in preset_ids:
            errors.append(f"{name}: preset '{preset}' does not exist")
    return errors


def check_solution(solution_dir: Path) -> list[str]:
    data = yaml.safe_load((solution_dir / "solution.yaml").read_text(encoding="utf-8")) or {}
    intro = data.get("intro") or {}
    entries = intro.get("included_models")
    if not isinstance(entries, list):
        return [
            "intro.included_models is missing: list every model the solution installs, "
            "or write `included_models: []` when there are none"
        ]
    preset_ids = {p.get("id") for p in intro.get("presets") or []}
    errors = [e for entry in entries for e in check_entry(entry, preset_ids)]
    patterns = [
        p for entry in entries if isinstance(entry, dict) for p in entry.get("files") or []
    ]
    for name, where in model_files(solution_dir).items():
        if not any(fnmatch.fnmatchcase(name, p) for p in patterns):
            errors.append(f"{where}: model file '{name}' is not covered by intro.included_models")
    return errors


def main(root: Path = REPO_ROOT) -> int:
    failed = 0
    count = 0
    for path in sorted((root / "solutions").glob("*/solution.yaml")):
        count += 1
        for error in check_solution(path.parent):
            failed += 1
            print(f"{path.parent.name}: {error}")
    if failed:
        print(f"\n{failed} included_models problem(s). See docs/included-models.md.")
        return 1
    print(f"✓ included_models is complete in {count} solutions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
