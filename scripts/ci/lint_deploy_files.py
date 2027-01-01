#!/usr/bin/env python3
"""Check that downloaded files end up in the directory the containers run from.

sensecraft-engine deploys over SSH to <remote_path>/<device id>, and `./models` in
a compose file means a folder in there. A model downloaded to <remote_path>/models
is never seen: the container mounts an empty folder, yet reports itself healthy.
A local deployment ignores `files:`, so it needs its own action for the same files.

Usage: python scripts/ci/lint_deploy_files.py [solutions_dir]
"""

from __future__ import annotations

import posixpath
import re
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
_TARGET_RE = re.compile(r"^#{2,3} (?:Target|Step)\b.*?\{(.*)\}\s*$", re.M)
_CONFIG_RE = re.compile(r"\bconfig=(\S+)")
_WORKDIR_RE = re.compile(r"""--workdir[ =]["']?([^"'\s]+)""")
_SCRIPT_RE = re.compile(r"assets/[\w./-]+\.(?:sh|py)")
_VARIABLE_RE = re.compile(r"\$\{\w+\}|\$\w+")


def _strings(node: object) -> list[str]:
    if isinstance(node, dict):
        return [s for value in node.values() for s in _strings(value)]
    if isinstance(node, list):
        return [s for value in node for s in _strings(value)]
    return [node] if isinstance(node, str) else []


def _local_configs(solution: Path) -> set[str]:
    """Device files that the guide offers for a deployment on this computer."""
    configs, step_config = set(), ""
    for attrs in _TARGET_RE.findall((solution / "guide.md").read_text(encoding="utf-8")):
        config = _CONFIG_RE.search(attrs)
        if "type=local" in attrs.split():
            configs.add(config[1] if config else step_config)
        elif "type=remote" not in attrs.split():
            step_config = config[1] if config else ""
    return configs


def _mentions(text: str, filename: str) -> bool:
    """True when a script names the file, also as `model_${BOARD}.onnx`."""
    if filename in text:
        return True
    for word in re.findall(r"[\w.${}-]+", text):
        name = [re.escape(part) for part in _VARIABLE_RE.split(word)]
        if len(name) > 1 and len("".join(name)) >= 6 and re.fullmatch(".+".join(name), filename):
            return True
    return False


def check_device(solution: Path, path: Path, local: bool) -> list[str]:
    device = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(device, dict) or device.get("type") != "docker_deploy":
        return []
    errors = []
    remote = {**device, **(device.get("remote_overrides") or {})}
    base = remote.get("remote_path") or (device.get("docker") or {}).get("remote_path") or ""
    deploy_dir = f"{base}/{device.get('id')}"
    remote_steps = "\n".join(_strings([remote.get("actions"), remote.get("environment")]))

    for entry in remote.get("files") or []:
        target = posixpath.normpath(posixpath.join(deploy_dir, entry["remote_path"]))
        folder = posixpath.dirname(target)
        # A folder outside the deployment is fine when the solution passes it on.
        if not target.startswith(deploy_dir + "/") and (folder == base or folder not in remote_steps):
            errors.append(
                f"{entry['remote_path']} is outside {deploy_dir}, where the engine runs the containers. "
                "Use a path relative to that directory, such as models/<file>."
            )
    for workdir in _WORKDIR_RE.findall(remote_steps):
        if base and (workdir + "/").startswith(base + "/") and not (workdir + "/").startswith(deploy_dir + "/"):
            errors.append(f"--workdir {workdir} is not the directory the engine deploys to ({deploy_dir}).")

    if local:
        steps = "\n".join(_strings(device.get("actions")))
        for script in sorted(set(_SCRIPT_RE.findall(steps))):
            if (solution / script).is_file():
                steps += "\n" + (solution / script).read_text(encoding="utf-8")
        for entry in device.get("files") or []:
            filename = posixpath.basename(entry["url"])
            if not _mentions(steps, filename):
                errors.append(
                    f"{filename} is not downloaded in a local deployment, which ignores files:. "
                    "Download it in the top-level actions too."
                )
    return errors


def check_all(solutions: Path) -> tuple[int, list[str]]:
    count, errors = 0, []
    for solution in sorted(p.parent for p in solutions.glob("*/guide.md")):
        local = _local_configs(solution)
        for path in sorted((solution / "devices").rglob("*.yaml")):
            count += 1
            config = path.relative_to(solution).as_posix()
            errors += [f"{solution.name}/{config}: {e}" for e in check_device(solution, path, config in local)]
    return count, errors


def main() -> int:
    solutions = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO_ROOT / "solutions"
    count, errors = check_all(solutions)
    for error in errors:
        print(f"ERROR {error}", file=sys.stderr)
    print(f"{count} device files checked, {len(errors)} problems")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
