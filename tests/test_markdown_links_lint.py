"""Offline tests for the markdown dead-link sweep (extraction, SSRF safety, error isolation, CLI)."""
from __future__ import annotations

import http.client
import importlib.util
import pathlib
import socket
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("lint_markdown_links", ROOT / "scripts" / "ci" / "lint_markdown_links.py")
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


def _addrinfo(ips: list[str]) -> list[tuple]:
    out = []
    for ip in ips:
        family = socket.AF_INET6 if ":" in ip else socket.AF_INET
        sockaddr = (ip, 443, 0, 0) if family == socket.AF_INET6 else (ip, 443)
        out.append((family, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", sockaddr))
    return out


class _FakeResponse:
    def __init__(self, status: int, location: str | None = None) -> None:
        self.status = status
        self._location = location

    def getheader(self, name: str, default: str | None = None) -> str | None:
        if name.lower() == "location":
            return self._location
        return default

    def read(self, _amt: int = -1) -> bytes:
        return b""


def test_collects_reader_links_and_skips_placeholders(tmp_path: pathlib.Path) -> None:
    guide = tmp_path / "solutions" / "demo" / "guide.md"
    guide.parent.mkdir(parents=True)
    guide.write_text(
        "See [docs](https://wiki.seeedstudio.com/x/) and [wiki](https://en.wikipedia.org/wiki/Edge_(computing)).\n"
        "Open http://localhost:8080, http://<host-ip>:8123, http://&lt;host-ip&gt;:8123**, http://server-ip:2125,\n"
        "http://Jetson-IP:8000/v1, http://camera.local:8080/a.jpg, http://$EDGE_HOST:8290,\n"
        "http://服务器IP:2125, http://127.0.0.1:8080, http://169.254.169.254/latest, https://example.org/a and curl http://\\\n",
        encoding="utf-8",
    )
    assert MODULE.collect(tmp_path) == {
        "https://wiki.seeedstudio.com/x/": ["solutions/demo/guide.md:1"],
        "https://en.wikipedia.org/wiki/Edge_(computing)": ["solutions/demo/guide.md:1"],
    }


def test_collects_chinese_fragments_paths_and_idn_and_deduplicates(tmp_path: pathlib.Path) -> None:
    guide = tmp_path / "solutions" / "demo" / "guide_zh.md"
    guide.parent.mkdir(parents=True)
    guide.write_text(
        "见 [部署](https://wiki.seeedstudio.com/cn/solutions/edge-fall-detection/#现场怎么部署)。\n"
        "见 [性能](https://wiki.seeedstudio.com/cn/solutions/edge-fall-detection/#性能与实测数据)。\n"
        "见 [路径](https://wiki.seeedstudio.com/cn/文档/说明?q=测试#锚点)。\n"
        "见 [域名](https://测试.seeedstudio.com/guide)。\n",
        encoding="utf-8",
    )
    collected = MODULE.collect(tmp_path)
    assert collected == {
        "https://wiki.seeedstudio.com/cn/solutions/edge-fall-detection/": [
            "solutions/demo/guide_zh.md:1",
            "solutions/demo/guide_zh.md:2",
        ],
        "https://wiki.seeedstudio.com/cn/%E6%96%87%E6%A1%A3/%E8%AF%B4%E6%98%8E?q=%E6%B5%8B%E8%AF%95": [
            "solutions/demo/guide_zh.md:3",
        ],
        "https://xn--0zwm56d.seeedstudio.com/guide": [
            "solutions/demo/guide_zh.md:4",
        ],
    }


def test_dead_policy_matches_check_urls_reachable() -> None:
    assert MODULE.is_dead(400)
    assert MODULE.is_dead(404)
    assert MODULE.is_dead(410)
    assert not MODULE.is_dead(200)
    assert not MODULE.is_dead(301)
    assert not MODULE.is_dead(401)
    assert not MODULE.is_dead(403)
    assert not MODULE.is_dead(408)
    assert not MODULE.is_dead(429)
    assert not MODULE.is_dead(503)
    assert not MODULE.is_dead(None)


@pytest.mark.parametrize(
    "resolved_ips",
    [
        ["127.0.0.1"],
        ["10.0.0.5"],
        ["172.16.0.1"],
        ["192.168.1.1"],
        ["169.254.169.254"],
        ["100.64.0.1"],
        ["224.0.0.1"],
        ["::1"],
        ["fe80::1"],
        ["::ffff:127.0.0.1"],
        ["93.184.216.34", "10.0.0.1"],
    ],
)
def test_blocks_non_public_dns_resolution_before_connecting(
    monkeypatch: pytest.MonkeyPatch, resolved_ips: list[str]
) -> None:
    connected: list[tuple] = []

    def fake_getaddrinfo(host: str, port: int, type: int = 0) -> list[tuple]:
        return _addrinfo(resolved_ips)

    def fail_connect(*args, **kwargs):
        connected.append((args, kwargs))
        raise AssertionError("must not connect to non-public IP")

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
    monkeypatch.setattr(MODULE, "_PinnedHTTPSConnection", fail_connect)
    monkeypatch.setattr(http.client, "HTTPConnection", fail_connect)

    assert MODULE.check_url("https://public.seeedstudio.com/docs") is None
    assert connected == []


@pytest.mark.parametrize(
    "redirect_location",
    [
        "http://169.254.169.254/latest/meta-data",
        "https://rebind.seeedstudio.com/secret",
        "file:///etc/passwd",
        "//127.0.0.1/admin",
    ],
)
def test_blocks_redirect_to_non_public_or_non_http_target(
    monkeypatch: pytest.MonkeyPatch, redirect_location: str
) -> None:
    calls: list[tuple[str, str]] = []

    def fake_getaddrinfo(host: str, port: int, type: int = 0) -> list[tuple]:
        if host == "rebind.seeedstudio.com":
            return _addrinfo(["127.0.0.1"])
        return _addrinfo(["93.184.216.34"])

    class FakeHTTPS:
        def __init__(self, connect_ip: str, sni_host: str, port: int, timeout: float, context) -> None:
            self.connect_ip = connect_ip
            self.sni_host = sni_host

        def request(self, method: str, target: str, headers: dict[str, str]) -> None:
            calls.append((self.sni_host, target))

        def getresponse(self) -> _FakeResponse:
            return _FakeResponse(302, location=redirect_location)

        def close(self) -> None:
            pass

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
    monkeypatch.setattr(MODULE, "_PinnedHTTPSConnection", FakeHTTPS)

    assert MODULE.check_url("https://start.seeedstudio.com/page") is None
    assert calls == [("start.seeedstudio.com", "/page")]


def test_follows_public_redirect_and_falls_back_head_to_get(monkeypatch: pytest.MonkeyPatch) -> None:
    events: list[tuple[str, str, str]] = []

    def fake_getaddrinfo(host: str, port: int, type: int = 0) -> list[tuple]:
        return _addrinfo(["93.184.216.34"])

    class FakeHTTPS:
        def __init__(self, connect_ip: str, sni_host: str, port: int, timeout: float, context) -> None:
            self.sni_host = sni_host
            self.last_method = ""
            self.last_target = ""

        def request(self, method: str, target: str, headers: dict[str, str]) -> None:
            self.last_method = method
            self.last_target = target
            events.append((method, self.sni_host, target))

        def getresponse(self) -> _FakeResponse:
            if self.sni_host == "old.seeedstudio.com":
                return _FakeResponse(301, location="https://new.seeedstudio.com/docs")
            if self.last_method == "HEAD":
                return _FakeResponse(405)
            return _FakeResponse(200)

        def close(self) -> None:
            pass

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
    monkeypatch.setattr(MODULE, "_PinnedHTTPSConnection", FakeHTTPS)

    assert MODULE.check_url("https://old.seeedstudio.com/legacy") == 200
    assert events == [
        ("HEAD", "old.seeedstudio.com", "/legacy"),
        ("HEAD", "new.seeedstudio.com", "/docs"),
        ("GET", "old.seeedstudio.com", "/legacy"),
        ("GET", "new.seeedstudio.com", "/docs"),
    ]


def test_redirect_loop_returns_none(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(socket, "getaddrinfo", lambda h, p, type=0: _addrinfo(["93.184.216.34"]))

    class LoopHTTPS:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def request(self, method: str, target: str, headers: dict[str, str]) -> None:
            pass

        def getresponse(self) -> _FakeResponse:
            return _FakeResponse(302, location="https://loop.seeedstudio.com/a")

        def close(self) -> None:
            pass

    monkeypatch.setattr(MODULE, "_PinnedHTTPSConnection", LoopHTTPS)
    assert MODULE.check_url("https://loop.seeedstudio.com/a") is None


def test_bad_status_line_does_not_abort_sweep(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    guide = tmp_path / "solutions" / "demo" / "guide.md"
    guide.parent.mkdir(parents=True)
    guide.write_text(
        "[ok](https://ok.seeedstudio.com/a)\n"
        "[bad](https://broken.seeedstudio.com/b)\n"
        "[gone](https://dead.seeedstudio.com/c)\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(socket, "getaddrinfo", lambda h, p, type=0: _addrinfo(["93.184.216.34"]))

    class MixedHTTPS:
        def __init__(self, connect_ip: str, sni_host: str, port: int, timeout: float, context) -> None:
            self.sni_host = sni_host

        def request(self, method: str, target: str, headers: dict[str, str]) -> None:
            pass

        def getresponse(self) -> _FakeResponse:
            if self.sni_host == "broken.seeedstudio.com":
                raise http.client.BadStatusLine("MALFORMED")
            if self.sni_host == "dead.seeedstudio.com":
                return _FakeResponse(404)
            return _FakeResponse(200)

        def close(self) -> None:
            pass

    monkeypatch.setattr(MODULE, "_PinnedHTTPSConnection", MixedHTTPS)

    rc = MODULE.main([str(tmp_path)])
    out = capsys.readouterr().out
    assert rc == 1
    assert "dead URL (404): https://dead.seeedstudio.com/c <- solutions/demo/guide.md:3" in out
    assert "markdown link sweep: 3 URLs, 1 dead" in out


def test_main_returns_zero_for_live_and_gated_links(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    guide = tmp_path / "solutions" / "demo" / "guide.md"
    guide.parent.mkdir(parents=True)
    guide.write_text(
        "[a](https://a.seeedstudio.com/1) [b](https://b.seeedstudio.com/2) [c](https://c.seeedstudio.com/3)\n",
        encoding="utf-8",
    )
    responses = {
        "https://a.seeedstudio.com/1": 200,
        "https://b.seeedstudio.com/2": 401,
        "https://c.seeedstudio.com/3": 408,
    }
    monkeypatch.setattr(MODULE, "check_url", lambda u, timeout=15.0: responses[u])

    assert MODULE.main([str(tmp_path)]) == 0
    assert "markdown link sweep: 3 URLs, 0 dead" in capsys.readouterr().out
