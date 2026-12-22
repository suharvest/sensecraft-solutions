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
        "Also HTTPS://docs.zip/x, https://example.seeedstudio.com/docs, https://wiki.seeedstudio.com/releases/$latest,\n"
        "http://[2001:4860:4860:0000:0000:0000:0000:8888]/a, and https://wiki.seeedstudio.com/?x=1&copy=2&copycat;v=3&amp;y=4.\n"
        "Escaped/nested: [esc](https://wiki.seeedstudio.com/edge\\(a\\)) and [![img](a.png)](https://wiki.seeedstudio.com/path_).\n"
        "Entities & comma: [hi](https://wiki.seeedstudio.com/&#X4E2D;) [lo](https://wiki.seeedstudio.com/&#x4E2D;) https://a.seeedstudio.com/1,https://b.seeedstudio.com/2\n"
        "Malformed entity: https://wiki.seeedstudio.com/?n=&#" + ("9" * 4305) + ";\n"
        "Surrogates: [s1](https://wiki.seeedstudio.com/&#55296;) [s2](https://wiki.seeedstudio.com/&#xD800;) [ok](https://wiki.seeedstudio.com/after)\n"
        "Open http://localhost:8080, http://<host-ip>:8123, http://&lt;host-ip&gt;:8123**, http://server-ip:2125,\n"
        "http://Jetson-IP:8000/v1, http://camera.local:8080/a.jpg, http://$EDGE_HOST:8290, http://[fec0::1]/admin,\n"
        "http://服务器IP:2125, http://192.168.x.x:8123, http://127.0.0.1:8080, http://169.254.169.254/latest,\n"
        "https://wiki.seeedstudio.com:0/a, https://example.org/a and curl http://\\\n",
        encoding="utf-8",
    )
    collected = MODULE.collect(tmp_path)
    assert collected == {
        "https://wiki.seeedstudio.com/x/": ["solutions/demo/guide.md:1"],
        "https://en.wikipedia.org/wiki/Edge_(computing)": ["solutions/demo/guide.md:1"],
        "https://docs.zip/x": ["solutions/demo/guide.md:2"],
        "https://example.seeedstudio.com/docs": ["solutions/demo/guide.md:2"],
        "https://wiki.seeedstudio.com/releases/$latest": ["solutions/demo/guide.md:2"],
        "http://[2001:4860:4860::8888]/a": ["solutions/demo/guide.md:3"],
        "https://wiki.seeedstudio.com/?x=1&copy=2&copycat;v=3&y=4": ["solutions/demo/guide.md:3"],
        "https://wiki.seeedstudio.com/edge(a)": ["solutions/demo/guide.md:4"],
        "https://wiki.seeedstudio.com/path_": ["solutions/demo/guide.md:4"],
        "https://wiki.seeedstudio.com/%E4%B8%AD": ["solutions/demo/guide.md:5"],
        "https://a.seeedstudio.com/1": ["solutions/demo/guide.md:5"],
        "https://b.seeedstudio.com/2": ["solutions/demo/guide.md:5"],
        "https://wiki.seeedstudio.com/?n=&": ["solutions/demo/guide.md:6"],
        "https://wiki.seeedstudio.com/after": ["solutions/demo/guide.md:7"],
    }
    assert "https://wiki.seeedstudio.com/&" not in collected
    assert MODULE.normalize_url("https://wiki.seeedstudio.com/\ud800") is None
    assert MODULE.normalize_url("http://[fec0::1]/admin") is None


def test_markdown_link_adjacent_to_chinese_prose(tmp_path: pathlib.Path) -> None:
    guide = tmp_path / "solutions" / "demo" / "guide_zh.md"
    guide.parent.mkdir(parents=True)
    guide.write_text(
        "打开[控制台](https://xiaozhi.me)或点击[导入蓝图](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fa%2Fb.yaml)并创建自动化。\n"
        "也可以直接访问(https://xiaozhi.me)或查看文档。\n",
        encoding="utf-8",
    )
    assert MODULE.collect(tmp_path) == {
        "https://xiaozhi.me": ["solutions/demo/guide_zh.md:1", "solutions/demo/guide_zh.md:2"],
        "https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fa%2Fb.yaml": [
            "solutions/demo/guide_zh.md:1"
        ],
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
        ["fec0::1"],
        ["::ffff:127.0.0.1"],
        ["2002:7f00:0001::1"],
        ["2001:0000:4136:e378:8000:63bf:3fff:fdd2"],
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
        "http://[fec0::1]/admin",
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
    monkeypatch.setattr(MODULE, "check_url", lambda u, timeout=15.0, limiter=None: responses[u])

    assert MODULE.main([str(tmp_path)]) == 0
    assert "markdown link sweep: 3 URLs, 0 dead" in capsys.readouterr().out


def test_redirect_destination_respects_per_host_concurrency_limit(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import threading
    import time

    guide = tmp_path / "solutions" / "demo" / "guide.md"
    guide.parent.mkdir(parents=True)
    guide.write_text(
        "\n".join(f"[s{i}](https://src{i}.seeedstudio.com/go)" for i in range(8)) + "\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(socket, "getaddrinfo", lambda h, p, type=0: _addrinfo(["93.184.216.34"]))

    lock = threading.Lock()
    active_dest = 0
    peak_dest = 0

    class FanInHTTPS:
        def __init__(self, connect_ip: str, sni_host: str, port: int, timeout: float, context) -> None:
            self.sni_host = sni_host

        def request(self, method: str, target: str, headers: dict[str, str]) -> None:
            nonlocal active_dest, peak_dest
            if self.sni_host == "dest.seeedstudio.com":
                with lock:
                    active_dest += 1
                    peak_dest = max(peak_dest, active_dest)
                time.sleep(0.05)

        def getresponse(self) -> _FakeResponse:
            nonlocal active_dest
            if self.sni_host == "dest.seeedstudio.com":
                with lock:
                    active_dest -= 1
                return _FakeResponse(200)
            return _FakeResponse(302, location="https://dest.seeedstudio.com/final")

        def close(self) -> None:
            pass

    monkeypatch.setattr(MODULE, "_PinnedHTTPSConnection", FanInHTTPS)
    assert MODULE.main([str(tmp_path)]) == 0
    assert 1 <= peak_dest <= MODULE.MAX_PER_HOST


def test_pinned_https_connection_pins_ip_sni_and_closes_socket_on_tls_error(monkeypatch: pytest.MonkeyPatch) -> None:
    import ssl

    closed = 0
    created: list[tuple] = []
    wrapped: list[str | None] = []

    class FakeSock:
        def close(self) -> None:
            nonlocal closed
            closed += 1

    class FakeContext:
        verify_mode = ssl.CERT_REQUIRED
        check_hostname = True

        def wrap_socket(self, sock, server_hostname: str | None = None):
            wrapped.append(server_hostname)
            raise ssl.SSLError("handshake failed")

    def fake_create_connection(addr, timeout):
        created.append((addr, timeout))
        return FakeSock()

    monkeypatch.setattr(socket, "create_connection", fake_create_connection)
    conn = MODULE._PinnedHTTPSConnection("93.184.216.34", "wiki.seeedstudio.com", 443, 5.0, FakeContext())
    with pytest.raises(ssl.SSLError):
        conn.connect()
    assert created == [(("93.184.216.34", 443), 5.0)]
    assert wrapped == ["wiki.seeedstudio.com"]
    assert closed == 1


def test_dual_stack_falls_back_to_next_validated_public_ip(monkeypatch: pytest.MonkeyPatch) -> None:
    attempted: list[str] = []

    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda h, p, type=0: _addrinfo(["2001:4860:4860::8888", "93.184.216.34"]),
    )

    class FallbackHTTPS:
        def __init__(self, connect_ip: str, sni_host: str, port: int, timeout: float, context) -> None:
            self.connect_ip = connect_ip

        def request(self, method: str, target: str, headers: dict[str, str]) -> None:
            attempted.append(self.connect_ip)
            if self.connect_ip == "2001:4860:4860::8888":
                raise OSError("Network is unreachable")

        def getresponse(self) -> _FakeResponse:
            return _FakeResponse(404)

        def close(self) -> None:
            pass

    monkeypatch.setattr(MODULE, "_PinnedHTTPSConnection", FallbackHTTPS)
    assert MODULE.check_url("https://dualstack.seeedstudio.com/missing") == 404
    assert attempted == ["2001:4860:4860::8888", "93.184.216.34"]
