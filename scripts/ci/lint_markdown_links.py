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
import html.entities
import http.client
import ipaddress
import re
import socket
import ssl
import sys
import threading
import time
import urllib.parse
from pathlib import Path
from typing import Iterator

BARE_SCHEME = re.compile(r"https?://", re.IGNORECASE)
MD_ESCAPED_PUNCT = re.compile(r"""\\([!"#$%&'()*+,\-./:;<=>?@\[\\\]^_`{|}~])""")
HTML_ENTITY = re.compile(r"&(?:#(\d{1,7})|#[xX]([0-9A-Fa-f]{1,6})|([A-Za-z][A-Za-z0-9]{1,31}));")
BARE_STOP_CHARS = set(" \t\r\n\"'<>{}`|，。（）【】；、\\")
PLACEHOLDER_IPV4 = re.compile(r"^(?:\d{1,3}|[xX*]{1,3})(?:\.(?:\d{1,3}|[xX*]{1,3})){3}$")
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


class _HostLimiter:
    """Per-host concurrency limiter acquired per individual HTTP request hop."""

    def __init__(self, limit: int = MAX_PER_HOST) -> None:
        self._limit = limit
        self._lock = threading.Lock()
        self._sems: dict[str, threading.Semaphore] = {}

    def semaphore(self, host: str) -> threading.Semaphore:
        with self._lock:
            return self._sems.setdefault(host, threading.Semaphore(self._limit))


def _is_public_ip(addr: str) -> bool:
    """Return True only for globally routable unicast IPv4/IPv6 addresses."""
    try:
        ip = ipaddress.ip_address(addr.split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.is_site_local:
            return False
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
    if not lowered or lowered in RESERVED_HOSTS:
        return True
    if any(lowered.endswith(suffix) for suffix in RESERVED_SUFFIXES):
        return True
    if PLACEHOLDER_IPV4.match(lowered) and any(ch in lowered for ch in "x*"):
        return True
    return False


def _unescape_entities(text: str) -> str | None:
    """Decode only valid, bounded, non-surrogate semicolon-terminated HTML entities.

    Returns ``None`` if a numeric entity encodes an invalid or surrogate scalar.
    """
    invalid = False

    def _replace(match: re.Match[str]) -> str:
        nonlocal invalid
        dec, hx, named = match.group(1), match.group(2), match.group(3)
        if dec is not None:
            code = int(dec)
            if 0 <= code <= 0x10FFFF and not (0xD800 <= code <= 0xDFFF):
                return chr(code)
            invalid = True
            return match.group(0)
        if hx is not None:
            code = int(hx, 16)
            if 0 <= code <= 0x10FFFF and not (0xD800 <= code <= 0xDFFF):
                return chr(code)
            invalid = True
            return match.group(0)
        assert named is not None
        return html.entities.html5.get(f"{named};", match.group(0))

    result = HTML_ENTITY.sub(_replace, text)
    return None if invalid else result


def _scan_markdown_urls(
    line: str, start_pos: int, end_pos: int, consumed: list[tuple[int, int]] | None
) -> Iterator[str]:
    """Scan Markdown link/image HTTP(S) destinations within ``line[start_pos:end_pos]``."""
    pos = start_pos
    while pos < end_pos:
        if line[pos] == "\\" and pos + 1 < end_pos:
            pos += 2
            continue
        link_start = pos
        bracket = pos
        if line[pos] == "!" and pos + 1 < end_pos and line[pos + 1] == "[":
            bracket = pos + 1
        elif line[pos] != "[":
            pos += 1
            continue
        bdepth = 1
        idx = bracket + 1
        while idx < end_pos and bdepth > 0:
            ch = line[idx]
            if ch == "\\" and idx + 1 < end_pos:
                idx += 2
                continue
            if ch == "[":
                bdepth += 1
            elif ch == "]":
                bdepth -= 1
            idx += 1
        close_bracket = idx - 1
        if bdepth == 0 and idx < end_pos and line[idx] == "(":
            dest_idx = idx + 1
            while dest_idx < end_pos and line[dest_idx].isspace():
                dest_idx += 1
            dest = ""
            span_end = dest_idx
            if dest_idx < end_pos and line[dest_idx] == "<":
                end = line.find(">", dest_idx + 1, end_pos)
                if end != -1:
                    dest = line[dest_idx + 1:end].strip()
                    close_paren = line.find(")", end + 1, end_pos)
                    span_end = close_paren + 1 if close_paren != -1 else end + 1
            else:
                pdepth = 0
                start = dest_idx
                while dest_idx < end_pos:
                    ch = line[dest_idx]
                    if ch == "\\" and dest_idx + 1 < end_pos:
                        dest_idx += 2
                        continue
                    if ch == "(":
                        pdepth += 1
                    elif ch == ")":
                        if pdepth == 0:
                            break
                        pdepth -= 1
                    elif ch.isspace() and pdepth == 0:
                        break
                    dest_idx += 1
                dest = line[start:dest_idx]
                close_idx = dest_idx
                while close_idx < end_pos and line[close_idx] != ")":
                    if line[close_idx] == "\\" and close_idx + 1 < end_pos:
                        close_idx += 2
                        continue
                    close_idx += 1
                span_end = close_idx + 1 if close_idx < end_pos and line[close_idx] == ")" else close_idx
            if consumed is not None:
                consumed.append((link_start, span_end))
            if BARE_SCHEME.match(dest):
                unescaped = MD_ESCAPED_PUNCT.sub(r"\1", dest.strip())
                decoded = _unescape_entities(unescaped)
                if decoded is not None:
                    yield decoded
            # Recursively scan ONLY the label span (never the destination) for nested images/links
            yield from _scan_markdown_urls(line, bracket + 1, close_bracket, None)
            pos = max(span_end, bracket + 1)
            continue
        pos = bracket + 1


def _iter_urls_on_line(line: str) -> Iterator[str]:
    """Extract Markdown link/image HTTP(S) destinations (including nested linked images) and bare HTTP(S) URLs."""
    consumed: list[tuple[int, int]] = []
    length = len(line)
    yield from _scan_markdown_urls(line, 0, length, consumed)

    # Merge overlapping consumed spans and scan bare URLs outside Markdown links
    merged: list[tuple[int, int]] = []
    for start, end in sorted(consumed):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))

    segments: list[str] = []
    cursor = 0
    for start, end in merged:
        if start > cursor:
            segments.append(line[cursor:start])
        cursor = max(cursor, end)
    if cursor < length:
        segments.append(line[cursor:])

    for seg in segments:
        s_pos = 0
        s_len = len(seg)
        while s_pos < s_len:
            m = BARE_SCHEME.search(seg, s_pos)
            if not m:
                break
            idx = m.end()
            # Support bracketed IPv6 literal at the start of the authority
            if idx < s_len and seg[idx] == "[":
                rb = seg.find("]", idx + 1)
                if rb != -1:
                    idx = rb + 1
            depth = 0
            while idx < s_len:
                ch = seg[idx]
                if ch in BARE_STOP_CHARS or ch in "[]":
                    break
                if ch == "," and BARE_SCHEME.match(seg, idx + 1):
                    break
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    if depth == 0:
                        break
                    depth -= 1
                idx += 1
            decoded = _unescape_entities(seg[m.start():idx])
            if decoded is not None:
                raw = decoded.rstrip(".;:*_,")
                while raw.endswith(")") and raw.count(")") > raw.count("("):
                    raw = raw[:-1]
                if raw:
                    yield raw
            s_pos = max(idx, m.end())


def normalize_url(raw: str) -> str | None:
    """Normalize a URL string for reachability checking.

    Strips fragments, IDNA-encodes hostnames, percent-encodes non-ASCII
    path/query components, and rejects non-HTTP(S), malformed, placeholder,
    port-0, surrogate, or non-public-IP URLs.
    """
    text = raw.strip()
    if not text or any(ord(ch) < 0x20 or ord(ch) == 0x7F or 0xD800 <= ord(ch) <= 0xDFFF for ch in text):
        return None
    if any(ch in text for ch in "<>"):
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
    if any(ch in parts.netloc for ch in "${}"):
        return None
    host = parts.hostname
    if not host:
        return None
    try:
        port = parts.port
    except ValueError:
        return None
    if port is not None and (port <= 0 or port > 65535):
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
        ip_obj = ipaddress.ip_address(ascii_host)
    except ValueError:
        if "." not in ascii_host:
            return None
    else:
        if not _is_public_ip(ascii_host):
            return None
        ascii_host = str(ip_obj)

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
            for raw in _iter_urls_on_line(line):
                url = normalize_url(raw)
                if url is None:
                    continue
                loc = f"{md.relative_to(root).as_posix()}:{number}"
                locs = out.setdefault(url, [])
                if loc not in locs:
                    locs.append(loc)
    return out


def is_dead(status: int | None) -> bool:
    return status is not None and 400 <= status < 500 and status not in GATED


def _resolve_public_ips(host: str, port: int) -> list[str]:
    """Resolve ``host``, verify every returned IP is globally routable, and return
    the deduplicated list of validated IPs in DNS order."""
    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    if not infos:
        raise OSError(f"DNS returned no addresses for {host}")
    ips: list[str] = []
    seen: set[str] = set()
    for info in infos:
        addr = info[4][0]
        if not _is_public_ip(addr):
            raise BlockedURLError(f"non-public destination {host} -> {addr}")
        canonical = str(ipaddress.ip_address(addr.split("%", 1)[0]))
        if canonical not in seen:
            seen.add(canonical)
            ips.append(canonical)
    return ips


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


def _request_once(
    url: str, method: str, timeout: float, limiter: _HostLimiter | None = None
) -> tuple[int, str | None]:
    """Perform one HTTP(S) request without auto-redirecting, pinned to validated
    public IPs with dual-stack/multi-address fallback within ``timeout``."""
    normalized = normalize_url(url)
    if normalized is None:
        raise BlockedURLError(f"blocked or invalid URL: {url}")
    parts = urllib.parse.urlsplit(normalized)
    host = parts.hostname
    assert host is not None
    port = parts.port if parts.port is not None else (443 if parts.scheme == "https" else 80)

    target = parts.path or "/"
    if parts.query:
        target = f"{target}?{parts.query}"

    headers = {
        "Host": parts.netloc,
        "User-Agent": USER_AGENT,
        "Connection": "close",
    }

    sem = limiter.semaphore(host) if limiter is not None else None
    if sem is not None:
        sem.acquire()
    try:
        ips = _resolve_public_ips(host, port)
        deadline = time.monotonic() + timeout
        last_exc: BaseException | None = None
        for connect_ip in ips:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(f"timed out connecting to {host}")
            conn: http.client.HTTPConnection
            if parts.scheme == "https":
                conn = _PinnedHTTPSConnection(connect_ip, host, port, remaining, ssl.create_default_context())
            else:
                conn = http.client.HTTPConnection(connect_ip, port, timeout=remaining)
            try:
                conn.request(method, target, headers=headers)
                resp = conn.getresponse()
                status = resp.status
                location = resp.getheader("Location")
                resp.read(0)
                return status, location
            except (OSError, TimeoutError) as exc:
                last_exc = exc
                continue
            finally:
                conn.close()
        assert last_exc is not None
        raise last_exc
    finally:
        if sem is not None:
            sem.release()


def _fetch_with_redirects(
    url: str, method: str, timeout: float, limiter: _HostLimiter | None = None
) -> int | None:
    current = url
    for _ in range(MAX_REDIRECTS + 1):
        status, location = _request_once(current, method, timeout, limiter=limiter)
        if status in REDIRECT_STATUSES and location:
            next_url = urllib.parse.urljoin(current, location.strip())
            normalized_next = normalize_url(next_url)
            if normalized_next is None:
                raise BlockedURLError(f"blocked redirect target: {next_url}")
            current = normalized_next
            continue
        return status
    return None


def check_url(url: str, timeout: float = 15.0, limiter: _HostLimiter | None = None) -> int | None:
    """Return HTTP status code for ``url`` (HEAD, fallback GET), or ``None`` on
    network/protocol/blocked errors. Never raises for individual URL failures."""
    for method in ("HEAD", "GET"):
        try:
            status = _fetch_with_redirects(url, method, timeout, limiter=limiter)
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
    limiter = _HostLimiter(MAX_PER_HOST)

    def run_one(url: str) -> int | None:
        return check_url(url, 15.0, limiter=limiter)

    with cf.ThreadPoolExecutor(16) as pool:
        statuses = dict(zip(links, pool.map(run_one, links)))
    dead = sorted(u for u, s in statuses.items() if is_dead(s))
    for url in dead:
        print(f"dead URL ({statuses[url]}): {url} <- {', '.join(links[url][:3])}")
    print(f"markdown link sweep: {len(links)} URLs, {len(dead)} dead")
    return 1 if dead else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
