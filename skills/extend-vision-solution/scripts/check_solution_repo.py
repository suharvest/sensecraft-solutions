#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""Static check of a multi-device vision solution repository.

Usage:
  uv run check_solution_repo.py [--scope {full,code-only}] [--repo-id owner/repo]
                                [--baseline FILE] [--base-baseline FILE] <repo-dir>
Rules: references/repo-layout.md
"""
from __future__ import annotations

import argparse
import ast
from collections import defaultdict
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Iterable, NamedTuple

import yaml

RECAMERA = ("recamera-pro", "recamera-2002")
CPP = {".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp"}
CONFIG = {".json", ".yaml", ".yml", ".toml", ".conf", ".ini", ".env", ".md", ".txt"}
CONFIG_NAMES = {".env", ".env.example", ".gitkeep", ".gitignore"}
SKIP = {".git", ".venv", "node_modules", "__pycache__"}
OFFLINE = {"tests", "tools", "training", "third_party"}
VISION_BASE_OWNER_REPO = "seeed-solution/retail-vision"
BASELINE_ALLOWED_RULES = {"capture", "npu_core_0"}

PLATFORM = re.compile(
    r"(?<![a-z0-9])(rknn|rockchip|rk\d{4}|rv\d{4}|hailo|tensorrt|trt(?![a-z])|jetson|orin(?![a-z])"
    r"|cuda|cvimodel|cv18\d|sg200|sophgo|recamera|aarch64|platform_machine)"
)
CAPTURE = re.compile(r"\b(VideoCapture|rtspsrc)\b")


class Finding(NamedTuple):
    rule: str
    path: str
    lineno: int | None
    symbol: str
    message: str

    def format_error(self) -> str:
        if self.lineno is not None:
            return f"{self.path}:{self.lineno}: {self.message}"
        return f"{self.path}: {self.message}"


def is_platform(text: str) -> bool:
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", text)
    return bool(PLATFORM.search(text.lower()))


def files(root: Path, subdir: str = "."):
    """Files of the repository; in a git checkout, without the ignored ones."""
    if (root / ".git").exists():
        listed = subprocess.run(
            ["git", "ls-files", "-coz", "--exclude-standard", "--", subdir],
            cwd=root,
            check=True,
            capture_output=True,
            text=True,
        ).stdout
        paths = [root / name for name in set(listed.split("\0")) if name]
    else:
        target = root / subdir
        paths = target.rglob("*") if target.exists() else []
    for path in sorted(paths):
        if path.is_file() and not SKIP & set(path.relative_to(root).parts):
            yield path


def strip_cpp_comments(text: str) -> str:
    """Blank out comments, keeping string literals and line numbers."""
    pattern = r'"(?:\\.|[^"\\\n])*"|//[^\n]*|/\*.*?\*/'
    return re.sub(
        pattern,
        lambda m: m[0] if m[0][0] == '"' else "\n" * m[0].count("\n"),
        text,
        flags=re.S,
    )


# --- trusted repo identity ------------------------------------------------

def normalize_repo_id(raw: str | None) -> str | None:
    if not raw:
        return None
    s = raw.strip()
    if not s:
        return None
    # Strip git URL prefixes (https://github.com/owner/repo.git, git@github.com:owner/repo.git)
    m = re.search(r"(?:github\.com[:/])([^/\s]+/[^/\s]+?)(?:\.git)?/?$", s, re.I)
    if m:
        return m.group(1).lower()
    if "/" in s and "://" not in s and not s.startswith("/"):
        cleaned = s.removesuffix(".git").strip("/")
        parts = cleaned.split("/")
        if len(parts) == 2 and all(parts):
            return f"{parts[0].lower()}/{parts[1].lower()}"
    return s.lower()


def resolve_repo_id(root: Path, explicit_repo_id: str | None = None) -> str | None:
    if explicit_repo_id:
        return normalize_repo_id(explicit_repo_id)
    if (root / ".git").exists():
        proc = subprocess.run(
            ["git", "remote", "get-url", "origin"],
            cwd=root,
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0:
            return normalize_repo_id(proc.stdout)
    return None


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
    errors = require(
        project,
        ["id", "version", "license", "source.repo", "pipeline",
         "contracts.schema", "contracts.samples", "models", "devices"],
        "",
    )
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
        errors += require(
            device,
            ["source.repo", "source.path", "source.commit", "package.name", "package.version"],
            where,
        )
        commit = lookup(device, "source.commit")
        if commit and "<" not in str(commit) and not re.fullmatch(r"[0-9a-f]{40}", str(commit)):
            errors.append(f"{where}source.commit: must be a full 40-character commit")
    elif runtime:
        errors.append(f"{where}runtime: must be box, recamera-pro or recamera-2002")
    return errors


# --- source tree ----------------------------------------------------------

def check_boards(root: Path) -> list[str]:
    return [
        f"{p.relative_to(root)}: boards/ holds configuration only"
        for p in files(root, "boards")
        if p.suffix.lower() not in CONFIG and p.name not in CONFIG_NAMES
    ]


def names(node: ast.AST):
    for sub in ast.walk(node):
        if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
            yield sub.value
        elif isinstance(sub, ast.Name):
            yield sub.id
        elif isinstance(sub, ast.Attribute):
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
        rel = path.relative_to(root).as_posix()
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
    return scan(
        root,
        files(root, "core"),
        python_platform_lines,
        lambda line: branch.search(line) and is_platform(line),
        "platform-specific code in core/; move it to backends/",
    )


def check_vision_base_collision(root: Path, repo_id: str | None) -> list[Finding]:
    """Disallow any vision_base/ package directory outside Seeed-Solution/retail-vision."""
    if repo_id == VISION_BASE_OWNER_REPO:
        return []
    colliding_dirs: set[str] = set()
    for path in files(root):
        rel = path.relative_to(root)
        parts = rel.parts
        if parts[0] in OFFLINE:
            continue
        for idx, part in enumerate(parts[:-1]):
            if part == "vision_base":
                colliding_dirs.add("/".join(parts[: idx + 1]) + "/")
                break
    return [
        Finding(
            rule="vision_base_collision",
            path=d,
            lineno=None,
            symbol="vision_base",
            message="collides with retail-vision vision_base package",
        )
        for d in sorted(colliding_dirs)
    ]


# --- AST single-core NPU_CORE_0 / 1 detector ------------------------------

def _expr_is_single_core(node: ast.AST, env: dict[str, bool], rknn_aliases: set[str]) -> bool:
    """Return True iff `node` statically evaluates to hardcoded single-core 1 / NPU_CORE_0."""
    if isinstance(node, ast.Constant):
        return isinstance(node.value, int) and not isinstance(node.value, bool) and node.value == 1
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.UAdd):
        return _expr_is_single_core(node.operand, env, rknn_aliases)
    if isinstance(node, ast.Name):
        return bool(env.get(node.id, False))
    if isinstance(node, ast.Attribute):
        if node.attr == "NPU_CORE_0":
            return True
        return False
    if isinstance(node, ast.Call):
        if isinstance(node.func, ast.Name) and node.func.id == "getattr" and len(node.args) >= 2:
            attr_arg = node.args[1]
            if isinstance(attr_arg, ast.Constant) and attr_arg.value == "NPU_CORE_0":
                return True
        if isinstance(node.func, ast.Name) and node.func.id == "int" and len(node.args) == 1:
            return _expr_is_single_core(node.args[0], env, rknn_aliases)
    return False


def _clear_target(target: ast.AST, env: dict[str, bool]) -> None:
    if isinstance(target, ast.Name):
        env[target.id] = False
    elif isinstance(target, (ast.Tuple, ast.List)):
        for elt in target.elts:
            _clear_target(elt, env)


def _walk_npu_scope(
    stmts: list[ast.stmt],
    env: dict[str, bool],
    rknn_aliases: set[str],
    findings: list[tuple[int, str]],
) -> None:
    local_env = dict(env)
    local_aliases = set(rknn_aliases)

    def _scan_expr(expr: ast.AST | None) -> None:
        if expr is None:
            return
        for sub in ast.walk(expr):
            if isinstance(sub, ast.Call):
                callee = sub.func
                is_init_runtime = (
                    (isinstance(callee, ast.Attribute) and callee.attr == "init_runtime")
                    or (isinstance(callee, ast.Name) and callee.id == "init_runtime")
                )
                if not is_init_runtime:
                    continue
                core_arg: ast.AST | None = None
                for kw in sub.keywords:
                    if kw.arg == "core_mask":
                        core_arg = kw.value
                        break
                if core_arg is None:
                    # RKNNLite.init_runtime(self, target=None, device_id=None, async_mode=False, core_mask=0)
                    if len(sub.args) >= 6:
                        core_arg = sub.args[5]
                    elif len(sub.args) >= 4:
                        core_arg = sub.args[3]
                if core_arg is not None and _expr_is_single_core(core_arg, local_env, local_aliases):
                    findings.append((sub.lineno, "NPU_CORE_0"))

    for stmt in stmts:
        if isinstance(stmt, ast.Import):
            for alias in stmt.names:
                if "rknnlite" in alias.name:
                    local_aliases.add(alias.asname or alias.name.split(".")[0])
        elif isinstance(stmt, ast.ImportFrom):
            mod = stmt.module or ""
            if "rknnlite" in mod:
                for alias in stmt.names:
                    bound = alias.asname or alias.name
                    if alias.name == "NPU_CORE_0":
                        local_env[bound] = True
                    else:
                        local_aliases.add(bound)
        elif isinstance(stmt, ast.Assign):
            _scan_expr(stmt.value)
            is_bad = _expr_is_single_core(stmt.value, local_env, local_aliases)
            for tgt in stmt.targets:
                if isinstance(tgt, ast.Name):
                    local_env[tgt.id] = is_bad
                else:
                    _clear_target(tgt, local_env)
        elif isinstance(stmt, ast.AnnAssign):
            _scan_expr(stmt.value)
            if isinstance(stmt.target, ast.Name):
                local_env[stmt.target.id] = (
                    _expr_is_single_core(stmt.value, local_env, local_aliases)
                    if stmt.value is not None
                    else False
                )
            else:
                _clear_target(stmt.target, local_env)
        elif isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for dec in stmt.decorator_list:
                _scan_expr(dec)
            fn_env = dict(local_env)
            all_args = (
                list(stmt.args.posonlyargs)
                + list(stmt.args.args)
                + list(stmt.args.kwonlyargs)
            )
            if stmt.args.vararg:
                all_args.append(stmt.args.vararg)
            if stmt.args.kwarg:
                all_args.append(stmt.args.kwarg)
            for a in all_args:
                fn_env[a.arg] = False
            # Handle default values like def f(mask=1): ...
            pos_args = list(stmt.args.posonlyargs) + list(stmt.args.args)
            if stmt.args.defaults:
                for a, dval in zip(pos_args[-len(stmt.args.defaults):], stmt.args.defaults):
                    _scan_expr(dval)
            for dval in stmt.args.kw_defaults:
                _scan_expr(dval)
            _walk_npu_scope(stmt.body, fn_env, local_aliases, findings)
        elif isinstance(stmt, ast.ClassDef):
            for dec in stmt.decorator_list:
                _scan_expr(dec)
            _walk_npu_scope(stmt.body, local_env, local_aliases, findings)
        elif isinstance(stmt, (ast.If, ast.While, ast.For, ast.AsyncFor)):
            if isinstance(stmt, (ast.If, ast.While)):
                _scan_expr(stmt.test)
            else:
                _scan_expr(stmt.iter)
                _clear_target(stmt.target, local_env)
            _walk_npu_scope(stmt.body, local_env, local_aliases, findings)
            _walk_npu_scope(stmt.orelse, local_env, local_aliases, findings)
        elif isinstance(stmt, (ast.With, ast.AsyncWith)):
            for item in stmt.items:
                _scan_expr(item.context_expr)
                if item.optional_vars is not None:
                    _clear_target(item.optional_vars, local_env)
            _walk_npu_scope(stmt.body, local_env, local_aliases, findings)
        elif isinstance(stmt, ast.Try):
            _walk_npu_scope(stmt.body, local_env, local_aliases, findings)
            for h in stmt.handlers:
                h_env = dict(local_env)
                if h.name:
                    h_env[h.name] = False
                _walk_npu_scope(h.body, h_env, local_aliases, findings)
            _walk_npu_scope(stmt.orelse, local_env, local_aliases, findings)
            _walk_npu_scope(stmt.finalbody, local_env, local_aliases, findings)
        elif hasattr(ast, "TryStar") and isinstance(stmt, ast.TryStar):
            _walk_npu_scope(stmt.body, local_env, local_aliases, findings)
            for h in stmt.handlers:
                h_env = dict(local_env)
                if h.name:
                    h_env[h.name] = False
                _walk_npu_scope(h.body, h_env, local_aliases, findings)
            _walk_npu_scope(stmt.orelse, local_env, local_aliases, findings)
            _walk_npu_scope(stmt.finalbody, local_env, local_aliases, findings)
        elif hasattr(ast, "Match") and isinstance(stmt, ast.Match):
            _scan_expr(stmt.subject)
            for case in stmt.cases:
                _scan_expr(case.guard)
                _walk_npu_scope(case.body, local_env, local_aliases, findings)
        else:
            _scan_expr(stmt)


def python_npu_core_0_occurrences(tree: ast.Module) -> list[tuple[int, str]]:
    findings: list[tuple[int, str]] = []
    _walk_npu_scope(tree.body, {}, set(), findings)
    return sorted(findings)


def check_npu_core_0(root: Path) -> tuple[list[Finding], list[str]]:
    findings: list[Finding] = []
    parse_errors: list[str] = []
    paths = [p for p in files(root) if p.suffix == ".py" and p.relative_to(root).parts[0] not in OFFLINE]
    for path in paths:
        rel = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8", errors="replace")
        try:
            tree = ast.parse(text)
        except SyntaxError as exc:
            parse_errors.append(f"{rel}:{exc.lineno}: cannot parse")
            continue
        for lineno, sym in python_npu_core_0_occurrences(tree):
            findings.append(
                Finding(
                    rule="npu_core_0",
                    path=rel,
                    lineno=lineno,
                    symbol=sym,
                    message="hardcoded single-core NPU_CORE_0/1 in init_runtime(core_mask=...); use SoC-aware core_mask resolution",
                )
            )
    return findings, parse_errors


# --- capture detector -----------------------------------------------------

def python_capture_occurrences(tree: ast.AST) -> list[tuple[int, str]]:
    docs = {
        id(node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
    }
    hits: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            text = node.attr
        elif isinstance(node, ast.Name):
            text = node.id
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                for m in CAPTURE.finditer(alias.name):
                    hits.append((node.lineno, m.group(1)))
            continue
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
            text = node.value
        else:
            continue
        for m in CAPTURE.finditer(text):
            hits.append((node.lineno, m.group(1)))
    return sorted(hits)


def python_capture_lines(tree: ast.AST):
    for lineno, _sym in python_capture_occurrences(tree):
        yield lineno


def check_capture_findings(root: Path) -> tuple[list[Finding], list[str]]:
    findings: list[Finding] = []
    parse_errors: list[str] = []
    paths = [p for p in files(root) if p.relative_to(root).parts[0] not in OFFLINE]
    for path in paths:
        rel = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8", errors="replace")
        if path.suffix == ".py":
            try:
                occs = python_capture_occurrences(ast.parse(text))
            except SyntaxError as exc:
                parse_errors.append(f"{rel}:{exc.lineno}: cannot parse")
                continue
            for lineno, sym in occs:
                findings.append(
                    Finding(
                        rule="capture",
                        path=rel,
                        lineno=lineno,
                        symbol=sym,
                        message="own stream capture; use the base's frame source",
                    )
                )
        elif path.suffix.lower() in CPP:
            for lineno, line in enumerate(strip_cpp_comments(text).splitlines(), 1):
                for m in CAPTURE.finditer(line):
                    findings.append(
                        Finding(
                            rule="capture",
                            path=rel,
                            lineno=lineno,
                            symbol=m.group(1),
                            message="own stream capture; use the base's frame source",
                        )
                    )
    return findings, parse_errors


def check_capture(root: Path) -> list[str]:
    findings, parse_errors = check_capture_findings(root)
    seen: set[tuple[str, int | None]] = set()
    out = list(parse_errors)
    for f in findings:
        key = (f.path, f.lineno)
        if key not in seen:
            seen.add(key)
            out.append(f.format_error())
    return out


# --- baseline count-based reconciliation & ratchet ------------------------

def load_baseline(path: Path, label: str = "baseline") -> tuple[dict[tuple[str, str, str], int], list[str]]:
    errors: list[str] = []
    entries_map: dict[tuple[str, str, str], int] = {}
    if not path.is_file():
        return entries_map, [f"{label}: file not found: {path}"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return entries_map, [f"{label}: invalid JSON ({exc})"]
    if not isinstance(data, dict):
        return entries_map, [f"{label}: root must be a JSON object"]
    if data.get("schema_version") != 1:
        return entries_map, [f"{label}: schema_version must be 1"]
    raw_entries = data.get("entries")
    if not isinstance(raw_entries, list):
        return entries_map, [f"{label}: entries must be a list"]

    for idx, item in enumerate(raw_entries):
        where = f"{label}.entries[{idx}]"
        if not isinstance(item, dict):
            errors.append(f"{where}: must be an object")
            continue
        rule = item.get("rule")
        rel_path = item.get("path")
        symbol = item.get("symbol")
        max_count = item.get("max_count")
        if rule not in BASELINE_ALLOWED_RULES:
            errors.append(f"{where}: unsupported or non-allowlistable rule {rule!r}")
            continue
        if not isinstance(rel_path, str) or not rel_path.strip() or rel_path.startswith("/") or ".." in Path(rel_path).parts:
            errors.append(f"{where}: invalid relative path {rel_path!r}")
            continue
        if not isinstance(symbol, str) or not symbol.strip():
            errors.append(f"{where}: invalid symbol {symbol!r}")
            continue
        if not isinstance(max_count, int) or isinstance(max_count, bool) or max_count < 1:
            errors.append(f"{where}: max_count must be a positive integer")
            continue
        norm_path = Path(rel_path).as_posix()
        key = (rule, norm_path, symbol)
        if key in entries_map:
            errors.append(f"{where}: duplicate baseline key {key}")
            continue
        entries_map[key] = max_count
    return entries_map, errors


def reconcile_findings(
    findings: Iterable[Finding],
    baseline_map: dict[tuple[str, str, str], int] | None,
    base_baseline_map: dict[tuple[str, str, str], int] | None,
) -> list[str]:
    errors: list[str] = []

    if base_baseline_map is not None:
        if baseline_map is None:
            errors.append("baseline ratchet: --base-baseline provided without candidate --baseline")
        else:
            for key, cand_max in sorted(baseline_map.items()):
                if key not in base_baseline_map:
                    errors.append(
                        f"baseline ratchet: new entry ({key[0]}, {key[1]}, {key[2]}) is forbidden"
                    )
                elif cand_max > base_baseline_map[key]:
                    errors.append(
                        f"baseline ratchet: ({key[0]}, {key[1]}, {key[2]}) max_count increased "
                        f"from {base_baseline_map[key]} to {cand_max}"
                    )

    grouped: dict[tuple[str, str, str], list[Finding]] = defaultdict(list)
    for f in findings:
        grouped[(f.rule, f.path, f.symbol)].append(f)

    if baseline_map is None:
        seen_lines: set[tuple[str, str, int | None]] = set()
        for f in findings:
            dedup = (f.rule, f.path, f.lineno)
            if dedup not in seen_lines:
                seen_lines.add(dedup)
                errors.append(f.format_error())
        return errors

    for key, items in sorted(grouped.items()):
        if key not in baseline_map:
            seen_lines = set()
            for f in items:
                dedup = (f.rule, f.path, f.lineno)
                if dedup not in seen_lines:
                    seen_lines.add(dedup)
                    errors.append(f.format_error())
        else:
            max_count = baseline_map[key]
            actual = len(items)
            if actual > max_count:
                lines_str = ",".join(str(f.lineno) for f in items if f.lineno is not None)
                errors.append(
                    f"{key[1]}:{lines_str}: {key[0]} count for {key[2]} is {actual}, "
                    f"exceeds baseline max_count={max_count}"
                )
            elif actual < max_count:
                errors.append(
                    f"baseline: over-provisioned entry ({key[0]}, {key[1]}, {key[2]}) "
                    f"has actual_count={actual} < max_count={max_count}; tighten max_count"
                )

    for key in sorted(baseline_map):
        if key not in grouped:
            errors.append(
                f"baseline: stale entry ({key[0]}, {key[1]}, {key[2]}) has actual_count=0; remove it"
            )

    return errors


# --- main check entrypoints -----------------------------------------------

def check(
    root: Path,
    *,
    scope: str = "full",
    repo_id: str | None = None,
    baseline: Path | None = None,
    base_baseline: Path | None = None,
) -> list[str]:
    if scope not in {"full", "code-only"}:
        return [f"scope: unsupported scope {scope!r} (expected 'full' or 'code-only')"]

    errors: list[str] = []
    resolved_repo_id = resolve_repo_id(root, explicit_repo_id=repo_id)

    baseline_map: dict[tuple[str, str, str], int] | None = None
    if baseline is not None:
        baseline_map, b_errs = load_baseline(baseline, label="baseline")
        errors += b_errs

    base_baseline_map: dict[tuple[str, str, str], int] | None = None
    if base_baseline is not None:
        base_baseline_map, bb_errs = load_baseline(base_baseline, label="base-baseline")
        errors += bb_errs

    capture_findings, capture_parse_errs = check_capture_findings(root)
    npu_findings, npu_parse_errs = check_npu_core_0(root)
    collision_findings = check_vision_base_collision(root, resolved_repo_id)

    # Deduplicate parse errors across scanners
    parse_errors: list[str] = []
    for pe in capture_parse_errs + npu_parse_errs:
        if pe not in parse_errors:
            parse_errors.append(pe)

    if scope == "full":
        try:
            project = yaml.safe_load((root / "project.yaml").read_text(encoding="utf-8"))
            if isinstance(project, dict):
                errors += check_project(root, project)
                # Own capture is reported below; the base is required once it is gone.
                if not capture_findings and any(lookup(d, "runtime") == "box" for d in entries(project, "devices")):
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

    if scope == "full":
        errors += check_boards(root)
        errors += check_core(root)

    # Avoid duplicate parse error if check_core already emitted it on core/*.py
    for pe in parse_errors:
        if pe not in errors:
            errors.append(pe)

    all_findings = [*collision_findings, *npu_findings, *capture_findings]
    errors += reconcile_findings(all_findings, baseline_map, base_baseline_map)
    return errors


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Static check of a multi-device vision solution repository."
    )
    ap.add_argument("repo_dir", help="Path to repository root directory")
    ap.add_argument(
        "--scope",
        choices=("full", "code-only"),
        default="full",
        help="Validation scope: 'full' (default, requires project.yaml) or 'code-only'",
    )
    ap.add_argument(
        "--repo-id",
        default=None,
        help="Trusted owner/repo identifier (e.g. ${{ github.repository }}); falls back to git remote origin",
    )
    ap.add_argument(
        "--baseline",
        default=None,
        help="Path to candidate .solution-gate-baseline.json count-based allowlist",
    )
    ap.add_argument(
        "--base-baseline",
        default=None,
        help="Path to trusted base .solution-gate-baseline.json for monotonic ratchet check",
    )
    return ap


def main(argv: list[str]) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2

    repo_root = Path(args.repo_dir)
    if not repo_root.is_dir():
        print(f"Repository directory does not exist: {repo_root}", file=sys.stderr)
        return 2

    errors = check(
        repo_root,
        scope=args.scope,
        repo_id=args.repo_id,
        baseline=Path(args.baseline) if args.baseline else None,
        base_baseline=Path(args.base_baseline) if args.base_baseline else None,
    )
    print("\n".join(f"FAIL {e}" for e in errors) or "OK")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
