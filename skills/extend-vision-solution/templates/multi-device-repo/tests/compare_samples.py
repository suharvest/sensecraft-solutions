#!/usr/bin/env python3
"""Compare one platform's results with contracts/samples.

Usage: compare_samples.py <results-dir>   (one <sample>.json per sample)
"""
import json
import sys
from pathlib import Path

SAMPLES = Path(__file__).resolve().parent.parent / "contracts" / "samples"


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def diff(want, got, tol, ignore, at="$"):
    if is_number(want) and is_number(got):
        return [] if abs(want - got) <= tol else [f"{at}: expected {want}, got {got}"]
    if type(want) is not type(got):
        return [f"{at}: expected {want!r}, got {got!r}"]
    if isinstance(want, dict):
        out = [f"{at}: keys differ: {sorted(k)}" for k in [(want.keys() ^ got.keys()) - ignore] if k]
        for key in (want.keys() & got.keys()) - ignore:
            out += diff(want[key], got[key], tol, ignore, f"{at}.{key}")
        return out
    if isinstance(want, list):
        if len(want) != len(got):
            return [f"{at}: expected {len(want)} entries, got {len(got)}"]
        return [d for i, (w, g) in enumerate(zip(want, got)) for d in diff(w, g, tol, ignore, f"{at}[{i}]")]
    return [] if want == got else [f"{at}: expected {want!r}, got {got!r}"]


def main(results, samples=SAMPLES):
    rules = json.loads((samples / "tolerance.json").read_text())
    expected = sorted(samples.glob("*/expected.json"))
    if not expected:
        print("no samples found")
        return 1
    failed = 0
    for path in expected:
        name = path.parent.name
        result = Path(results) / f"{name}.json"
        if result.is_file():
            errors = diff(json.loads(path.read_text()), json.loads(result.read_text()),
                          rules["absolute"], set(rules["ignore"]))
        else:
            errors = ["result missing"]
        failed += bool(errors)
        print(f"{'FAIL' if errors else 'ok'} {name}", *errors, sep="\n  " if errors else " ")
    return 1 if failed else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))
