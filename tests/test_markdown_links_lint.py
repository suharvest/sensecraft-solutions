"""Offline cases for the markdown dead-link sweep (extraction and policy)."""
from __future__ import annotations

import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("lint_markdown_links", ROOT / "scripts" / "ci" / "lint_markdown_links.py")
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


def test_collects_reader_links_and_skips_placeholders(tmp_path: pathlib.Path) -> None:
    guide = tmp_path / "solutions" / "demo" / "guide.md"
    guide.parent.mkdir(parents=True)
    guide.write_text(
        "See [docs](https://wiki.seeedstudio.com/x/).\n"
        "Open http://localhost:8080, http://<host-ip>:8123, http://server-ip:2125, http://Jetson-IP:8000/v1,\n"
        "http://camera.local:8080/a.jpg, http://$EDGE_HOST:8290, http://服务器IP:2125 and curl http://\\\n",
        encoding="utf-8",
    )
    assert MODULE.collect(tmp_path) == {"https://wiki.seeedstudio.com/x/": ["solutions/demo/guide.md:1"]}


def test_dead_policy_matches_check_urls_reachable() -> None:
    assert MODULE.is_dead(404)
    assert MODULE.is_dead(410)
    assert not MODULE.is_dead(403)
    assert not MODULE.is_dead(429)
    assert not MODULE.is_dead(503)
    assert not MODULE.is_dead(None)
