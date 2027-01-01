"""``solutionctl export`` — package a solution into an import-ready zip.

Produces a zip with ``solution.yaml`` at its root, the format accepted by the
desktop App's "Import Solution" flow (``POST /api/solutions/import/parse``).
Use it to preview locally-edited content in the installed app without a build.

Zero engine code — this is a pure local zip of the solution directory (junk
files like ``.DS_Store`` excluded). The solution directory is taken from
``--solutions-dir`` if given, otherwise auto-discovered from the repo root above
the current working directory (same logic the engine-driven commands use).
"""

from __future__ import annotations

import re
import sys
import zipfile
from pathlib import Path
from typing import Optional

import yaml

from .._env import _find_repo_solutions_dir

_JUNK_NAMES = {
    ".DS_Store",
    "Thumbs.db",
    "__pycache__",
    ".staged",
    "config-backup",
    ".dimension_source.json",
    "calibration.state.json",
    "deployment.state.json",
}


_PARTIAL_RE = re.compile(r"\.part(?:\.\d+)?$")
_RUNTIME_ASSET_PREFIXES = ("assets/rk/models/", "assets/rk/data/", "assets/jetson/models/", "assets/edge-rk/models/")
_RUNTIME_GENERATED_EXACT_PATHS = {
    "assets/rk/.env",
    "assets/rk3576/.env",
    "assets/rk3588/.env",
    "assets/jetson/.env",
    "assets/edge-rk/.env",
    "assets/edge-rk/config/access-node.json",
}
_RK_GENERATED_CONFIG_SOLUTIONS = {"edge_inspection_assembly", "edge_inspection_surface"}


def _keep(p: Path, solution_dir: Optional[Path] = None) -> bool:
    if not p.is_file():
        return False
    rel_path = p.relative_to(solution_dir) if solution_dir is not None else Path(p.name)
    if any(part in _JUNK_NAMES or part.startswith(".tmp.") for part in rel_path.parts):
        return False
    # Runtime config.json generated alongside an immutable config.template.json,
    # or at assets/rk/config/config.json in the RK inspection solutions, can contain
    # operator RTSP/MQTT credentials and must never enter exports.
    if p.name == "config.json" and (p.parent / "config.template.json").is_file():
        return False
    if p.suffix == ".rknn" or _PARTIAL_RE.search(p.name):
        return False
    if solution_dir is not None:
        rel_posix = rel_path.as_posix()
        if rel_posix.startswith(_RUNTIME_ASSET_PREFIXES) or rel_posix in _RUNTIME_GENERATED_EXACT_PATHS:
            return False
        if solution_dir.name in _RK_GENERATED_CONFIG_SOLUTIONS and rel_posix == "assets/rk/config/config.json":
            return False
    return True


def _create_zip(solution_dir: Path, output_path: Path) -> None:
    """Zip *solution_dir* with paths relative to it (solution.yaml at root)."""
    files = sorted(p for p in solution_dir.rglob("*") if _keep(p, solution_dir))
    rel_names = {f.relative_to(solution_dir).as_posix() for f in files}
    if "solution.yaml" not in rel_names:
        raise ValueError(f"Export archive for {solution_dir} is missing root solution.yaml")
    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in files:
            zf.write(f, f.relative_to(solution_dir).as_posix())


def run(
    solution_id: str,
    solutions_dir: Optional[str] = None,
    output_dir: Optional[str] = None,
) -> int:
    if solutions_dir:
        sols = Path(solutions_dir).expanduser().resolve()
    else:
        sols = _find_repo_solutions_dir()
        if sols is None:
            print(
                "Could not find a solutions/ directory. Run from inside a clone "
                "of the sensecraft-solutions repo, or pass --solutions-dir.",
                file=sys.stderr,
            )
            return 1

    solution_dir = sols / solution_id
    yaml_path = solution_dir / "solution.yaml"
    if not yaml_path.exists():
        print(f"Error: solution.yaml not found at {yaml_path}", file=sys.stderr)
        print(
            "Hint: `solutionctl solution list` shows available ids.",
            file=sys.stderr,
        )
        return 1

    try:
        data = yaml.safe_load(yaml_path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        print(f"Error: solution.yaml is not valid YAML: {exc}", file=sys.stderr)
        return 1
    sid = data.get("id") or solution_id
    name = data.get("name") or sid

    out = (
        Path(output_dir).expanduser().resolve()
        if output_dir
        else (Path.cwd() / "dist")
    )
    out.mkdir(parents=True, exist_ok=True)
    output_path = out / f"{sid}.zip"
    _create_zip(solution_dir, output_path)

    size_kb = output_path.stat().st_size / 1024
    print(f"Exported: {name} ({sid})")
    print(f"  source: {solution_dir}")
    print(f"  zip   : {output_path}  ({size_kb:.1f} KB)")
    print()
    print("Next: open the SenseCraft app -> Solutions -> Import, select the zip")
    print("(or use the preview-solution-content skill to import via the API).")
    return 0
