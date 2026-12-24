#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""Static check of a multi-device vision solution repository.

Usage: uv run check_solution_repo.py <repo-dir>
Rules: references/repo-layout.md
"""
from __future__ import annotations

import ast
import re
import subprocess
import sys
from pathlib import Path

import yaml

RECAMERA = ("recamera-pro", "recamera-2002")
CPP = {".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp"}
CONFIG = {".json", ".yaml", ".yml", ".toml", ".conf", ".ini", ".env", ".md", ".txt"}
CONFIG_NAMES = {".env", ".env.example", ".gitkeep", ".gitignore"}
SKIP = {".git", ".venv", "node_modules", "__pycache__"}
OFFLINE = {"tests", "tools", "training", "third_party"}

PLATFORM = re.compile(
    r"(?<![a-z0-9])(rknn|rockchip|rk\d{4}|rv\d{4}|hailo|tensorrt|trt(?![a-z])|jetson|orin(?![a-z])"
    r"|cuda|cvimodel|cv18\d|sg200|sophgo|recamera|aarch64|platform_machine)")
CAPTURE = re.compile(r"\bVideoCapture\b|\brtspsrc\b")


def is_platform(text: str) -> bool:
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", text)
    return bool(PLATFORM.search(text.lower()))


def files(root: Path, subdir: str = "."):
    """Files of the repository; in a git checkout, without the ignored ones."""
    if (root / ".git").exists():
        listed = subprocess.run(["git", "ls-files", "-coz", "--exclude-standard", "--", subdir],
                                cwd=root, check=True, capture_output=True, text=True).stdout
        paths = [root / name for name in set(listed.split("\0")) if name]
    else:
        paths = (root / subdir).rglob("*")
    for path in sorted(paths):
        if path.is_file() and not SKIP & set(path.relative_to(root).parts):
            yield path


def strip_cpp_comments(text: str) -> str:
    """Blank out comments, keeping string literals and line numbers."""
    pattern = r'"(?:\\.|[^"\\\n])*"|//[^\n]*|/\*.*?\*/'
    return re.sub(pattern, lambda m: m[0] if m[0][0] == '"' else "\n" * m[0].count("\n"),
                  text, flags=re.S)


# --- project.yaml ---------------------------------------------------------

def lookup(node, dotted: str):
    for key in dotted.split("."):
        node = node.get(key) if isinstance(node, dict) else None
    return node


def words(value) -> list[str]:
    return [str(v) for v in value] if isinstance(value, list) else []


def require(node, fields, where: str) -> list[str]:
    return [f"{where}{f}: missing" for f in fields if lookup(node, f) in (None, "", [], {})]


def placeholders(node, where: str = "") -> list[str]:
    if isinstance(node, dict):
        return [e for k, v in node.items() for e in placeholders(v, f"{where}.{k}" if where else str(k))]
    if isinstance(node, list):
        return [e for i, v in enumerate(node) for e in placeholders(v, f"{where}[{i}]")]
    return [f"{where}: placeholder {node!r}"] if isinstance(node, str) and re.search(r"<[^>]+>", node) else []


def entries(project: dict, key: str) -> list:
    value = project.get(key)
    return value if isinstance(value, list) else []


def check_project(root: Path, project: dict) -> list[str]:
    errors = require(project, ["id", "version", "license", "source.repo", "pipeline",
                               "contracts.schema", "contracts.samples", "models", "devices"], "")
    errors += placeholders(project)
    if project.get("pipeline") not in (None, "detect_rules", "multi_model"):
        errors.append("pipeline: must be detect_rules or multi_model")
    for field in ("contracts.schema", "contracts.samples"):
        value = lookup(project, field)
        if value and not (root / str(value)).exists():
            errors.append(f"{field}: {value} does not exist")

    device_ids = {str(lookup(d, "id")) for d in entries(project, "devices")}
    modes = words(project.get("modes"))
    for i, model in enumerate(entries(project, "models")):
        where = f"models[{i}]."
        errors += require(model, ["id", "url", "sha256"], where)
        for part in ("code", "weights", "training_data"):
            fields = [f"licenses.{part}.terms"]
            if lookup(model, fields[0]) != "not found":
                fields.append(f"licenses.{part}.evidence")
            errors += require(model, fields, where)
        errors += unknown(model, "devices", device_ids, where) + unknown(model, "modes", modes, where)

    for i, device in enumerate(entries(project, "devices")):
        errors += check_device(root, device, f"devices[{i}].") + unknown(device, "modes", modes, f"devices[{i}].")
    return errors


def unknown(node, field: str, known, where: str) -> list[str]:
    value = lookup(node, field)
    if value is not None and not isinstance(value, list):
        return [f"{where}{field}: must be a list"]
    return [f"{where}{field}: unknown {v!r}" for v in words(value) if v not in known]


def check_device(root: Path, device, where: str) -> list[str]:
    errors = require(device, ["id", "runtime"], where)
    if lookup(device, "verified") not in (None, "hardware", "partial", "none"):
        errors.append(f"{where}verified: must be hardware, partial or none")
    if lookup(device, "verified") == "partial":
        errors += require(device, ["note"], where)
    runtime = lookup(device, "runtime")
    if runtime == "box":
        errors += require(device, ["backend", "image"], where)
        board = root / "boards" / str(lookup(device, "board") or lookup(device, "id"))
        if not board.is_dir() or not any(board.iterdir()):
            errors.append(f"{where}id: boards/{board.name}/ is missing or empty")
    elif runtime in RECAMERA:
        errors += require(device, ["source.repo", "source.path", "source.commit",
                                   "package.name", "package.version"], where)
        commit = lookup(device, "source.commit")
        if commit and "<" not in str(commit) and not re.fullmatch(r"[0-9a-f]{40}", str(commit)):
            errors.append(f"{where}source.commit: must be a full 40-character commit")
    elif runtime:
        errors.append(f"{where}runtime: must be box, recamera-pro or recamera-2002")
    return errors


# --- source tree ----------------------------------------------------------

def check_boards(root: Path) -> list[str]:
    return [f"{p.relative_to(root)}: boards/ holds configuration only"
            for p in files(root, "boards")
            if p.suffix.lower() not in CONFIG and p.name not in CONFIG_NAMES]


def names(node: ast.AST):
    for sub in ast.walk(node):
        if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
            yield sub.value
        elif isinstance(sub, ast.Name):
            yield sub.id
        elif isinstance(sub, ast.Attribute):
            # platform.machine() / platform.system() style host probes
            yield f"{sub.value.id}_{sub.attr}" if isinstance(sub.value, ast.Name) else sub.attr


def python_platform_lines(tree: ast.AST):
    for node in ast.walk(tree):
        if isinstance(node, (ast.If, ast.IfExp, ast.While)):
            tested = [node.test]
        elif isinstance(node, ast.Match):
            tested = [node.subject, *(case.pattern for case in node.cases)]
        elif isinstance(node, ast.Compare):
            tested = [node]
        elif isinstance(node, ast.Dict):
            tested = [key for key in node.keys if key is not None]
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            modules = [getattr(node, "module", None) or "", *(a.name for a in node.names)]
            if any(is_platform(m) for m in modules):
                yield node.lineno
            continue
        else:
            continue
        if any(is_platform(name) for part in tested for name in names(part)):
            yield node.lineno


def scan(root: Path, paths, python_lines, cpp_match, message: str) -> list[str]:
    errors = []
    for path in paths:
        rel = path.relative_to(root)
        text = path.read_text(encoding="utf-8", errors="replace")
        if path.suffix == ".py":
            try:
                lines = set(python_lines(ast.parse(text)))
            except SyntaxError as exc:
                errors.append(f"{rel}:{exc.lineno}: cannot parse")
                continue
        elif path.suffix.lower() in CPP:
            lines = {n for n, line in enumerate(strip_cpp_comments(text).splitlines(), 1) if cpp_match(line)}
        else:
            continue
        errors += [f"{rel}:{n}: {message}" for n in sorted(lines)]
    return errors


def check_core(root: Path) -> list[str]:
    branch = re.compile(r"^\s*#\s*(if|ifdef|ifndef|elif|include)\b|\b(if|while|switch)\s*\(|\bcase\b|\?|==")
    return scan(root, files(root, "core"), python_platform_lines,
                lambda line: branch.search(line) and is_platform(line),
                "platform-specific code in core/; move it to backends/")


def python_capture_lines(tree: ast.AST):
    docs = {id(node.value) for node in ast.walk(tree)
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            text = node.attr
        elif isinstance(node, ast.Name):
            text = node.id
        elif isinstance(node, ast.ImportFrom):
            text = " ".join(a.name for a in node.names)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
            text = node.value
        else:
            continue
        if CAPTURE.search(text):
            yield node.lineno


def check_capture(root: Path) -> list[str]:
    paths = [p for p in files(root) if p.relative_to(root).parts[0] not in OFFLINE]
    return scan(root, paths, python_capture_lines, CAPTURE.search,
                "own stream capture; use the base's frame source")


def check(root: Path) -> list[str]:
    errors = []
    capture = check_capture(root)
    try:
        project = yaml.safe_load((root / "project.yaml").read_text(encoding="utf-8"))
        if isinstance(project, dict):
            errors += check_project(root, project)
            # Own capture is reported below; the base is required once it is gone.
            if not capture and any(lookup(d, "runtime") == "box" for d in entries(project, "devices")):
                errors += require(project, ["base.repo", "base.ref"], "")
        else:
            errors.append("project.yaml: must be a mapping")
    except FileNotFoundError:
        errors.append("project.yaml: missing")
    except yaml.YAMLError as exc:
        errors.append(f"project.yaml: invalid YAML: {exc}")
    license_file = root / "LICENSE"
    if not license_file.is_file() or not license_file.read_text(errors="replace").strip():
        errors.append("LICENSE: missing or empty")
    return errors + check_boards(root) + check_core(root) + capture


def main(argv: list[str]) -> int:
    if len(argv) != 1 or not Path(argv[0]).is_dir():
        print(__doc__, file=sys.stderr)
        return 2
    errors = check(Path(argv[0]))
    print("\n".join(f"FAIL {e}" for e in errors) or "OK")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
