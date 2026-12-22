#!/usr/bin/env python3
"""Dead-link sweep over the links written in description*.md and guide*.md.

``solutionctl validate --check-urls`` reaches the URLs in solution.yaml and
devices/*.yaml only; the links a reader clicks in the description and the
deploy guide were never checked. This sweep covers them with the same status
policy: 4xx is dead except the gated 401/403/408/429; 5xx and network or
protocol errors are tolerated.

Network-bound, so it runs only from the scheduled link-check.yml, never as a
PR gate. Placeholder hosts written in commands (localhost, <host-ip>,
server-ip, $EDGE_HOST, ...) are skipped, and outbound fetches enforce public
HTTP(S) destinations across DNS resolution and every redirect hop.

Usage:
    python3 scripts/ci/lint_markdown_links.py [ROOT]
"""
from __future__ import annotations

import concurrent.futures as cf
import html
import http.client
import ipaddress
import re
import socket
import ssl
import sys
import threading
import urllib.parse
from pathlib import Path

URL = re.compile(r"""https?://[^\s"'<>\[\]{}`|，。（）【】；、\\]+""")
PLACEHOLDER_HOST = re.compile(
    r"^(?:localhost|[\w.-]*(?:[-_]ip|ip)|[A-Z_]+)$",
    re.IGNORECASE,
)
RESERVED_SUFFIXES = (
    ".localhost",
    ".local",
    ".internal",
    ".test",
    ".invalid",
    ".example",
    ".example.com",
    ".example.org",
    ".example.net",
)
RESERVED_HOSTS = {"localhost", "example.com", "example.org", "example.net"}
GATED = {401, 403, 408, 429}
REDIRECT_STATUSES = {301, 302, 303, 307, 308}
MAX_REDIRECTS = 5
USER_AGENT = "sensecraft-solution-spec-validator/1.0"
MAX_PER_HOST = 4


class BlockedURLError(ValueError):
    """Raised when a URL or redirect resolves to a non-public destination."""


def _is_public_ip(addr: str) -> bool:
    """Return True only for globally routable unicast IPv4/IPv6 addresses."""
    try:
        ip = ipaddress.ip_address(addr.split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped is not None:
            return _is_public_ip(str(ip.ipv4_mapped))
        if ip.sixtofour is not None and not _is_public_ip(str(ip.sixtofour)):
            return False
        if ip.teredo is not None and not all(_is_public_ip(str(v)) for v in ip.teredo):
            return False
    return (
        ip.is_global
        and not ip.is_private
        and not ip.is_loopback
        and not ip.is_link_local
        and not ip.is_multicast
        and not ip.is_reserved
        and not ip.is_unspecified
    )


def _is_placeholder_host(host: str) -> bool:
    lowered = host.lower().rstrip(".")
    if not lowered or lowered in RESERVED_HOSTS or lowered.startswith("example."):
        return True
    if any(lowered.endswith(suffix) for suffix in RESERVED_SUFFIXES):
        return True
    if PLACEHOLDER_HOST.match(lowered):
        return True
    return False


def _extract_raw_url(raw: str) -> str:
    """Decode HTML entities and trim surrounding Markdown/prose punctuation."""
    text = html.unescape(raw).strip()
    while text.endswith(")") and text.count(")") > text.count("("):
        text = text[:-1]
    text = text.rstrip(".;:*_,")
    while text.endswith(")") and text.count(")") > text.count("("):
        text = text[:-1]
    return text


def normalize_url(raw: str) -> str | None:
    """Normalize a URL string for reachability checking.

    Strips fragments, IDNA-encodes hostnames, percent-encodes non-ASCII
    path/query components, and rejects non-HTTP(S), malformed, placeholder,
    or non-public-IP URLs.
    """
    text = raw.strip()
    if not text or any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in text):
        return None
    if any(ch in text for ch in "<>${}"):
        return None
    try:
        parts = urllib.parse.urlsplit(text)
    except ValueError:
        return None
    scheme = parts.scheme.lower()
    if scheme not in ("http", "https"):
        return None
    if not parts.netloc or parts.username is not None or parts.password is not None:
        return None
    host = parts.hostname
    if not host:
        return None
    try:
        port = parts.port
    except ValueError:
        return None
    if _is_placeholder_host(host):
        return None
    try:
        ascii_host = host.encode("idna").decode("ascii").lower().rstrip(".")
    except UnicodeError:
        return None
    if not ascii_host or _is_placeholder_host(ascii_host):
        return None
    try:
        ipaddress.ip_address(ascii_host)
    except ValueError:
        if "." not in ascii_host:
            return None
    else:
        if not _is_public_ip(ascii_host):
            return None

    host_fmt = f"[{ascii_host}]" if ":" in ascii_host else ascii_host
    is_default_port = (scheme == "http" and port == 80) or (scheme == "https" and port == 443)
    netloc = f"{host_fmt}:{port}" if (port is not None and not is_default_port) else host_fmt
    path = urllib.parse.quote(parts.path, safe="/:@!$&'()*+,;=-._~%")
    query = urllib.parse.quote(parts.query, safe="=:&/@!$'()*+,;?-._~%")
    return urllib.parse.urlunsplit((scheme, netloc, path, query, ""))


def collect(root: Path) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for md in sorted(root.glob("solutions/*/description*.md")) + sorted(root.glob("solutions/*/guide*.md")):
        for number, line in enumerate(md.read_text(encoding="utf-8").splitlines(), 1):
            for raw in URL.findall(line):
                url = normalize_url(_extract_raw_url(raw))
                if url is None:
                    continue
                loc = f"{md.relative_to(root).as_posix()}:{number}"
                locs = out.setdefault(url, [])
                if loc not in locs:
                    locs.append(loc)
    return out


def is_dead(status: int | None) -> bool:
    return status is not None and 400 <= status < 500 and status not in GATED


def _resolve_public_ip(host: str, port: int) -> str:
    """Resolve ``host`` and verify every returned IP is globally routable."""
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise exc
    if not infos:
        raise OSError(f"DNS returned no addresses for {host}")
    ips: list[str] = []
    for info in infos:
        addr = info[4][0]
        if not _is_public_ip(addr):
            raise BlockedURLError(f"non-public destination {host} -> {addr}")
        ips.append(addr)
    return ips[0]


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    """HTTPSConnection pinned to a pre-validated IP while preserving SNI."""

    def __init__(self, connect_ip: str, sni_host: str, port: int, timeout: float, context: ssl.SSLContext) -> None:
        super().__init__(sni_host, port=port, timeout=timeout, context=context)
        self._connect_ip = connect_ip

    def connect(self) -> None:
        sock = socket.create_connection((self._connect_ip, self.port), self.timeout)
        try:
            self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
        except BaseException:
            sock.close()
            raise


def _request_once(url: str, method: str, timeout: float) -> tuple[int, str | None]:
    """Perform one HTTP(S) request without auto-redirecting, pinned to a public IP."""
    normalized = normalize_url(url)
    if normalized is None:
        raise BlockedURLError(f"blocked or invalid URL: {url}")
    parts = urllib.parse.urlsplit(normalized)
    host = parts.hostname
    assert host is not None
    port = parts.port or (443 if parts.scheme == "https" else 80)
    connect_ip = _resolve_public_ip(host, port)

    target = parts.path or "/"
    if parts.query:
        target = f"{target}?{parts.query}"

    conn: http.client.HTTPConnection
    if parts.scheme == "https":
        conn = _PinnedHTTPSConnection(connect_ip, host, port, timeout, ssl.create_default_context())
    else:
        conn = http.client.HTTPConnection(connect_ip, port, timeout=timeout)

    headers = {
        "Host": parts.netloc,
        "User-Agent": USER_AGENT,
        "Connection": "close",
    }
    try:
        conn.request(method, target, headers=headers)
        resp = conn.getresponse()
        status = resp.status
        location = resp.getheader("Location")
        resp.read(0)
        return status, location
    finally:
        conn.close()


def _fetch_with_redirects(url: str, method: str, timeout: float) -> int | None:
    current = url
    for _ in range(MAX_REDIRECTS + 1):
        status, location = _request_once(current, method, timeout)
        if status in REDIRECT_STATUSES and location:
            next_url = urllib.parse.urljoin(current, location.strip())
            if normalize_url(next_url) is None:
                raise BlockedURLError(f"blocked redirect target: {next_url}")
            current = next_url
            continue
        return status
    return None


def check_url(url: str, timeout: float = 15.0) -> int | None:
    """Return HTTP status code for ``url`` (HEAD, fallback GET), or ``None`` on
    network/protocol/blocked errors. Never raises for individual URL failures."""
    for method in ("HEAD", "GET"):
        try:
            status = _fetch_with_redirects(url, method, timeout)
        except BlockedURLError as exc:
            print(f"blocked URL: {url} ({exc})", file=sys.stderr)
            return None
        except (http.client.HTTPException, OSError, TimeoutError, ValueError, UnicodeError, ssl.SSLError):
            continue
        if status is None:
            return None
        if method == "HEAD" and status in (405, 501):
            continue
        return status
    return None


def main(argv: list[str] | None = None) -> int:
    root = Path(argv[0] if argv else ".")
    links = collect(root)

    lock = threading.Lock()
    host_sems: dict[str, threading.Semaphore] = {}

    def run_one(url: str) -> int | None:
        host = urllib.parse.urlsplit(url).hostname or ""
        with lock:
            sem = host_sems.setdefault(host, threading.Semaphore(MAX_PER_HOST))
        with sem:
            return check_url(url, 15.0)

    with cf.ThreadPoolExecutor(16) as pool:
        statuses = dict(zip(links, pool.map(run_one, links)))
    dead = sorted(u for u, s in statuses.items() if is_dead(s))
    for url in dead:
        print(f"dead URL ({statuses[url]}): {url} <- {', '.join(links[url][:3])}")
    print(f"markdown link sweep: {len(links)} URLs, {len(dead)} dead")
    return 1 if dead else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
