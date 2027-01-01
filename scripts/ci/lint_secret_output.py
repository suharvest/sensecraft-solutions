#!/usr/bin/env python3
"""Check that deployment steps do not print a password, token or key.

What a step prints goes to the deployment log, which is kept and can be shared.
Show the command that reads the secret on the device instead.

Three patterns are reported when their output is not redirected or captured:
reading a secret file (`cat /data/initial-password.txt`), printing a secret
variable (`echo "$TOKEN"`), and searching a container log for a password.

This catches common forms only, so a pass does not prove that nothing leaks. Not
covered: commands inside quotes (`sh -c "cat ..."`, `echo "$(cat ...)"`), variables
with an ordinary name, `sed`, and printing a whole `.env` file.

Usage: python scripts/ci/lint_secret_output.py [solutions_dir]
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
_SECRET = r"(?:password|passwd|passphrase|secret|token|api_?key|credential|private_?key)"
_SECRET_NAME = rf"[\w-]*{_SECRET}s?(?:_(?!file|path|dir|id)\w+)?"
_VARIABLE_RE = re.compile(rf"\$\{{?(?:{_SECRET_NAME}|\w*_?(?:PW|PASS))(?![\w])[^}}\s\"']*\}}?|\{{\{{\s*{_SECRET_NAME}\s*\}}\}}", re.I)
_READ_FILE_RE = re.compile(rf"\b(?:cat|head|tail|more|less|tac|nl)\b[^|;&]*?[\w./${{}}-]*{_SECRET}[\w.-]*", re.I)
_LOG_SEARCH_RE = re.compile(rf"\blogs\b.*\|\s*grep\b[^|]*{_SECRET}", re.I)
_PRINT_RE = re.compile(r"(?:^|[;&|{(]|\bthen\b|\belse\b|\bdo\b)\s*(?:echo|printf)\b|\bprint\(")
_QUIET_RE = re.compile(r"(?:^|[^0-9&>])1?>>?\s*(?!&)\S")
_FILTERS = re.compile(r"\|\s*(?:grep|sed|awk|head|tail|tee|cut|tr|sort|cat)\b(?!.*\s-\w*q)")
_HEREDOC_RE = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?")


def _blocks(lines: list[str]) -> tuple[set[int], set[int]]:
    """Line numbers of blocks that go to a file or a pipe, and of here-documents that are printed."""
    hidden: set[int] = set()
    printed: set[int] = set()
    for end, line in enumerate(lines):
        closing = re.match(r"(\s*)(?:\}|done|fi|\))\s*(?:[|]\s*(?!grep|sed|tee)\w|1?>>?\s*(?!&))", line)
        if closing:
            start = next(
                (i for i in range(end - 1, -1, -1) if lines[i].strip() and lines[i].startswith(closing[1]) and not lines[i][len(closing[1])].isspace()),
                0,
            )
            hidden.update(range(start, end))
        heredoc = _HEREDOC_RE.search(line)
        if heredoc and not re.search(r"\b(?:python3?|sh|bash)\b", line):
            stop = next((i for i in range(end + 1, len(lines)) if lines[i].strip() == heredoc[1]), len(lines))
            if _QUIET_RE.search(line.replace(heredoc[0], "")) or "|" in line:
                hidden.update(range(end + 1, stop))
            elif re.match(r"\s*cat\b", line):
                printed.update(range(end + 1, stop))
    return hidden, printed


def _without_captures(line: str) -> str:
    """Drop `$( ... )` and single-quoted text: neither reaches the log as a secret."""
    line = re.sub(r"'[^']*'", "''", line)
    while (shorter := re.sub(r"\$\([^()]*\)", "", line)) != line:
        line = shorter
    return re.sub(r"\$\(.*", "", line)


def find_output(script: str) -> list[str]:
    """Lines of a shell script that put a secret on standard output."""
    lines = re.sub(r"\\\n", lambda _: "  ", script).split("\n")
    hidden, printed = _blocks(lines)
    found = []
    for number, line in enumerate(lines):
        if number in hidden or line.lstrip().startswith("#"):
            continue
        if number in printed and _VARIABLE_RE.search(line):
            found.append(line.strip())
            continue
        code = _without_captures(line)
        if _LOG_SEARCH_RE.search(code) and not re.search(r"grep\s+-\w*q", code):
            found.append(line.strip())
            continue
        for part in re.split(r"&&|\|\||;", code):
            reads = _READ_FILE_RE.search(re.sub(r'"[^"]*"', lambda m: m[0] if " " not in m[0] else '""', part))
            prints = _PRINT_RE.search(part) and _VARIABLE_RE.search(part)
            piped = "|" in part and not _FILTERS.search(part)
            if (reads or prints) and not piped and not _QUIET_RE.search(part):
                found.append(line.strip())
                break
    return found


def _scripts(node: object, name: str = "") -> list[tuple[str, str]]:
    if isinstance(node, dict):
        name = node.get("name") or name
        own = [(str(name), node["run"])] if isinstance(node.get("run"), str) else []
        return own + [s for value in node.values() for s in _scripts(value, name)]
    if isinstance(node, list):
        return [s for value in node for s in _scripts(value, name)]
    return []


def check_all(solutions: Path) -> tuple[int, list[str]]:
    count, errors = 0, []
    for path in sorted(solutions.glob("*/devices/**/*.yaml")):
        for name, script in _scripts(yaml.safe_load(path.read_text(encoding="utf-8"))):
            count += 1
            for line in find_output(script):
                errors.append(f"{path.relative_to(solutions)} [{name}]: {line[:160]}")
    return count, errors


def main() -> int:
    solutions = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO_ROOT / "solutions"
    count, errors = check_all(solutions)
    for error in errors:
        print(f"ERROR {error}\n      A secret would go to the deployment log. Show the command that reads it instead.", file=sys.stderr)
    print(f"{count} deployment scripts checked, {len(errors)} print a secret")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
