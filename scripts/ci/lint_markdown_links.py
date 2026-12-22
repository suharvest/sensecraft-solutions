#!/usr/bin/env python3
"""Dead-link sweep over the links written in description*.md and guide*.md.

``solutionctl validate --check-urls`` reaches the URLs in solution.yaml and
devices/*.yaml only; the links a reader clicks in the description and the
deploy guide were never checked. This sweep covers them with the same status
policy (``sensecraft_solution_spec.checks._url_status``): 4xx is dead except
the gated 401/403/408/429; 5xx and network errors are tolerated.

Network-bound, so it runs only from the scheduled link-check.yml, never as a
PR gate. Placeholder hosts written in commands (localhost, <host-ip>,
server-ip, $EDGE_HOST, ...) are skipped.

Usage:
    uv run --package sensecraft-solution-spec python scripts/ci/lint_markdown_links.py [ROOT]
"""
from __future__ import annotations

import concurrent.futures as cf
import re
import sys
from pathlib import Path

URL = re.compile(r"https?://[^\s\"'<>()\[\]{}`|,，。）\\]+")
PLACEHOLDER = re.compile(
    r"^https?://(?:localhost|127\.|0\.0\.0\.0|10\.|192\.168\.|172\.(?:1[6-9]|2\d|3[01])\.|"
    r"[\w.-]*(?:-ip|_ip|IP)\b|[A-Z_]+[:/]|\$|<|\{|example\.|[\w-]+\.local\b)",
    re.IGNORECASE,
)
GATED = {401, 403, 408, 429}


def collect(root: Path) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for md in sorted(root.glob("solutions/*/description*.md")) + sorted(root.glob("solutions/*/guide*.md")):
        for number, line in enumerate(md.read_text(encoding="utf-8").splitlines(), 1):
            for url in URL.findall(line):
                url = url.rstrip(".;:*_")
                if PLACEHOLDER.match(url) or not url.isascii():
                    continue
                out.setdefault(url, []).append(f"{md.relative_to(root).as_posix()}:{number}")
    return out


def is_dead(status: int | None) -> bool:
    return status is not None and 400 <= status < 500 and status not in GATED


def main(argv: list[str] | None = None) -> int:
    from sensecraft_solution_spec.checks import _url_status

    root = Path(argv[0] if argv else ".")
    links = collect(root)
    with cf.ThreadPoolExecutor(16) as pool:
        statuses = dict(zip(links, pool.map(lambda u: _url_status(u, 15), links)))
    dead = sorted(u for u, s in statuses.items() if is_dead(s))
    for url in dead:
        print(f"dead URL ({statuses[url]}): {url} <- {', '.join(links[url][:3])}")
    print(f"markdown link sweep: {len(links)} URLs, {len(dead)} dead")
    return 1 if dead else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
