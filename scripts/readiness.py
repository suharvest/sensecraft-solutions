#!/usr/bin/env python3
"""Derive the readiness label of every preset and keep solution.yaml in step.

Input:   readiness/models.yaml            licence evidence per model
         readiness/<solution id>.yaml     models a solution installs, known issues
         solution.yaml `verified`         runs on real hardware, accepted results
Output:  intro.presets[].readiness        level and at most three reasons

A preset without a hardware run gets no label at all. Rules: docs/readiness.md.

    python scripts/readiness.py            check; exit 1 when something is missing or stale
    python scripts/readiness.py --write    update the generated blocks
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]

LEVELS = ("ready", "pilot", "demo")  # best to worst
KINDS = ("issue", "licence", "hardware", "results")  # order of reasons within a level
COMMERCIAL_USE = ("allowed", "paid_licence", "not_allowed", "unconfirmed")
MAX_REASONS = 3

MODEL_EXTENSIONS = (
    "onnx|rknn|rkllm|hef|cvimodel|engine|trt|tflite|pt|pth|gguf|safetensors|npz|weights"
)
# A complete file name: not a shell variable or glob (`$NAME.onnx`, `*.hef`), and
# not a longer name that only contains the extension (`docker-compose.rknn.yml`).
MODEL_FILE = re.compile(
    rf"(?<![\w.$*}}{{+-])([A-Za-z0-9_][\w.+-]*\.(?:{MODEL_EXTENSIONS}))(?!\.?[\w-])"
)


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8")) if path.is_file() else None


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


def reason(level: str, kind: str, text: str, zh: str, fix: str, fix_zh: str) -> dict:
    return {
        "level": level,
        "kind": kind,
        "text": text,
        "text_i18n": {"zh": zh},
        "fix": fix,
        "fix_i18n": {"zh": fix_zh},
    }


def applies(entry: dict, preset_id: str) -> bool:
    return not entry.get("presets") or preset_id in entry["presets"]


def labels(models: list[dict], lang: str) -> str:
    """At most two names: 「A、B等模型」 / "A, B and other models"."""
    names = list(dict.fromkeys(m["label"][lang] for m in models))
    if lang == "zh":
        return "、".join(names[:2]) + ("等" if len(names) > 2 else "") + "模型"
    if len(names) > 2:
        return ", ".join(names[:2]) + " and other models"
    return " and ".join(names) + (" models" if len(names) == 2 else " model")


def licence_reasons(used: list[tuple[dict, bool]]) -> list[dict]:
    """`used`: (model, optional) pairs of one preset."""

    def pick(use: str, optional: bool | None = None) -> list[dict]:
        return [
            m for m, opt in used
            if m["commercial_use"] == use and (optional is None or opt is optional)
        ]

    out = []
    if found := pick("not_allowed", optional=False):
        out.append(reason(
            "demo", "licence",
            f"For non-commercial use only: the {labels(found, 'en')}.",
            f"{labels(found, 'zh')}只许非商用。",
            "Replace it with a model you trained or licensed.",
            "换成自己训练或已获授权的模型。",
        ))
    if found := pick("not_allowed", optional=True):
        out.append(reason(
            "pilot", "licence",
            f"For non-commercial use only, in an optional feature: the {labels(found, 'en')}.",
            f"可选功能的{labels(found, 'zh')}只许非商用。",
            "Turn the feature off or replace the model.",
            "关闭该功能，或更换模型。",
        ))
    if found := pick("paid_licence"):
        out.append(reason(
            "pilot", "licence",
            f"Closed-source products need a paid licence for the {labels(found, 'en')}.",
            f"{labels(found, 'zh')}用于闭源产品需要付费许可。",
            "Buy an Ultralytics licence or replace the model.",
            "购买 Ultralytics 许可，或更换模型。",
        ))
    if found := pick("unconfirmed"):
        out.append(reason(
            "pilot", "licence",
            f"Commercial use is not confirmed for the {labels(found, 'en')}.",
            f"{labels(found, 'zh')}能否商用还没确认。",
            "Ask the publisher or replace the model.",
            "向发布方确认，或更换模型。",
        ))
    return out


def hardware_options(preset: dict) -> tuple[list[str], list[str], bool]:
    """Options with and without a hardware run, and whether the run covers the whole preset."""
    done: list[str] = []
    todo: list[str] = []
    for group in preset.get("device_groups") or []:
        options = group.get("options") or []
        run = [o["device_ref"] for o in options if "hardware" in (o.get("verified") or [])]
        if run:
            done += run
            todo += [o["device_ref"] for o in options if o["device_ref"] not in run]
    covered = "hardware" in (preset.get("verified") or []) or (done and not todo)
    return done, todo, bool(covered)


def derive(preset: dict, record: dict, models: dict, families: dict) -> dict | None:
    """The `readiness` value of a preset, or None without a hardware run."""
    done, todo, covered = hardware_options(preset)
    if not done and not covered:
        return None
    pid = preset["id"]
    reasons = [
        reason(i["level"], "issue", i["text"]["en"], i["text"]["zh"], i["fix"]["en"], i["fix"]["zh"])
        for i in record.get("issues") or []
        if applies(i, pid)
    ]
    used = [
        (models[m["id"]], bool(m.get("optional")))
        for m in record.get("models") or []
        if applies(m, pid)
    ]
    reasons += licence_reasons(used)
    if not covered:
        def names(refs: list[str], lang: str, joiner: str) -> str:
            return joiner.join(family_name(families, ref, lang) for ref in refs)

        if len(todo) < len(done):  # name the shorter list
            text = (
                f"Not checked yet on {names(todo, 'en', ' and ')}.",
                f"还没有在 {names(todo, 'zh-hans', '、')} 上验证过。",
                "Do a trial run first on these models.",
                "用这些型号时先试跑。",
            )
        else:
            text = (
                f"Only checked on {names(done, 'en', ' and ')}.",
                f"只在 {names(done, 'zh-hans', '、')} 上验证过。",
                "Do a trial run first on any other model.",
                "用其他型号时先试跑。",
            )
        en, zh, fix_en, fix_zh = text
        reasons.append(reason("pilot", "hardware", en, zh.replace("） 上", "）上"), fix_en, fix_zh))
    if used and "results" not in (preset.get("verified") or []):
        reasons.append(reason(
            "pilot", "results",
            "Accuracy has not been accepted with real site data.",
            "效果还没有用现场数据验收。",
            "Test it with your own data.",
            "用自己的数据测一遍。",
        ))
    reasons.sort(key=lambda r: (-LEVELS.index(r["level"]), KINDS.index(r["kind"])))
    level = reasons[0]["level"] if reasons else "ready"
    shown = [{k: v for k, v in r.items() if k != "level"} for r in reasons[:MAX_REASONS]]
    return {"level": level, "reasons": shown}


def family_name(families: dict, ref: str, lang: str) -> str:
    title = (families.get(ref) or {}).get("title") or {}
    name = title.get(lang) or title.get("en") or ref
    return re.sub(r"\s*(Series|系列)(?=\s|（|\(|$)", "", name)


def check_models(models: dict) -> list[str]:
    errors = []
    for mid, m in models.items():
        where = f"readiness/models.yaml: {mid}"
        if m.get("commercial_use") not in COMMERCIAL_USE:
            errors.append(f"{where}: commercial_use must be one of {', '.join(COMMERCIAL_USE)}")
        if not all((m.get("label") or {}).get(lang) for lang in ("en", "zh")):
            errors.append(f"{where}: label.en and label.zh are required")
        if m.get("commercial_use") == "allowed" and not str(m.get("source", "")).startswith("https://"):
            errors.append(f"{where}: 'allowed' needs a source URL for the licence")
    return errors


def check_record(solution_dir: Path, intro: dict, record: dict, models: dict) -> list[str]:
    errors = []
    presets = {p["id"] for p in intro.get("presets") or []}
    entries = record.get("models")
    if not isinstance(entries, list):
        return ["list every model the solution installs under `models`, or write `models: []`"]
    for m in entries:
        if m.get("id") not in models:
            errors.append(f"model '{m.get('id')}' is not in readiness/models.yaml")
    for issue in record.get("issues") or []:
        texts = [(issue.get(k) or {}).get(lang) for k in ("text", "fix") for lang in ("en", "zh")]
        if issue.get("level") not in LEVELS[1:] or not all(texts) or not issue.get("source"):
            errors.append("an issue needs level (pilot or demo), text, fix (en and zh) and source")
    for run in record.get("hardware_runs") or []:
        if not run.get("source"):
            errors.append("a hardware run needs a source")
    for entry in [*entries, *(record.get("issues") or []), *(record.get("hardware_runs") or [])]:
        for pid in entry.get("presets") or []:
            if pid not in presets:
                errors.append(f"preset '{pid}' does not exist")
    patterns = [p for m in entries for p in (models.get(m.get("id")) or {}).get("files") or []]
    for name, where in model_files(solution_dir).items():
        if not any(fnmatch.fnmatchcase(name, p) for p in patterns):
            errors.append(f"{where}: model file '{name}' is not covered by a listed model")
    return errors


def render(value: dict, indent: str) -> str:
    def q(text: str) -> str:
        return json.dumps(text, ensure_ascii=False)

    out = ["readiness:  # generated by scripts/readiness.py", f"  level: {value['level']}"]
    out.append("  reasons:" if value["reasons"] else "  reasons: []")
    for r in value["reasons"]:
        out += [
            f"    - kind: {r['kind']}",
            f"      text: {q(r['text'])}",
            f"      text_i18n: {{zh: {q(r['text_i18n']['zh'])}}}",
            f"      fix: {q(r['fix'])}",
            f"      fix_i18n: {{zh: {q(r['fix_i18n']['zh'])}}}",
        ]
    return "".join(f"{indent}{line}\n" for line in out)


GENERATED = re.compile(r"^( +)readiness:  # generated.*\n(?:\1 .*\n)*", re.M)


def rewrite(text: str, values: dict[str, dict | None]) -> str:
    """`text` with the generated block right after each preset's id line."""
    text = GENERATED.sub("", text)
    head, sep, rest = text.partition("\n  presets:\n")
    first = re.search(r"^( +)- id: ", rest, re.M)
    indent = first[1] if first else "    "  # groups and options are nested deeper
    for pid, value in values.items():
        if value is None:
            continue
        line = re.compile(rf"^{indent}- id: [\"']?{re.escape(pid)}[\"']?(?:\s+#.*)?\n", re.M)
        rest, count = line.subn(lambda m: m[0] + render(value, indent + "  "), rest, count=1)
        if not count:
            raise ValueError(f"cannot find the id line of preset '{pid}'")
    return head + sep + rest


def main(argv: list[str] | None = None, root: Path = REPO_ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", action="store_true", help="update the generated blocks")
    args = parser.parse_args(argv)

    models = load_yaml(root / "readiness" / "models.yaml") or {}
    families = json.loads(
        (root / "spec" / "product-family-manifest.json").read_text(encoding="utf-8")
    )["families"]
    errors = check_models(models)
    labelled = total = 0
    for path in sorted((root / "solutions").glob("*/solution.yaml")):
        sid = path.parent.name
        text = path.read_text(encoding="utf-8")
        intro = (yaml.safe_load(text) or {}).get("intro") or {}
        presets = intro.get("presets") or []
        record = load_yaml(root / "readiness" / f"{sid}.yaml")
        if record is None:
            errors.append(f"{sid}: readiness/{sid}.yaml is missing")
            continue
        found = check_record(path.parent, intro, record, models)
        errors += [f"{sid}: {e}" for e in found]
        if found:
            continue
        values = {p["id"]: derive(p, record, models, families) for p in presets}
        total += len(values)
        labelled += sum(v is not None for v in values.values())
        if values == {p["id"]: p.get("readiness") for p in presets}:
            continue
        if args.write:
            path.write_text(rewrite(text, values), encoding="utf-8")
        else:
            errors.append(f"{sid}: readiness is out of date, run scripts/readiness.py --write")
    for error in errors:
        print(error)
    if errors:
        print(f"\n{len(errors)} readiness problem(s). See docs/readiness.md.")
        return 1
    print(f"✓ readiness is current: {labelled} of {total} presets have a label")
    return 0


if __name__ == "__main__":
    sys.exit(main())
